"""Read the original retrieved set again before accepting or exporting a finding."""

from datetime import UTC, datetime
from decimal import DecimalException
from typing import Annotated, Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select

from app.models import (
    Company,
    DiligenceQuery,
    DocumentChunk,
    Filing,
    Finding,
    FindingCitation,
    SnapshotCompany,
    SnapshotFiling,
    SourceSnapshot,
)
from app.retrieval import Question, Ticker, scoped_rows, source_ref
from app.routes import ApiError, Db, ResourceId, Snapshot, published_snapshot
from app.routes.benchmarks import FactDetail
from app.routes.questions import ReviewedClaim
from app.routes.sources import Passage, verified_passage
from app.synthesis import (
    Proposal,
    Support,
    Unsupported,
    metric_options,
    validate_claim,
)

router = APIRouter()


class CompanyFilter(BaseModel):
    model_config = ConfigDict(extra="forbid")
    company: Ticker


def review_company(session, snapshot, params):
    company = session.scalar(
        select(Company)
        .join(SnapshotCompany)
        .where(
            SnapshotCompany.snapshot_id == snapshot.id,
            Company.dataset_mode == snapshot.dataset_mode,
            Company.ticker == params.company,
        )
    )
    if company is None:
        raise ApiError(404, "not_found", "Company not found.")
    return company


def envelope(snapshot):
    return dict(
        snapshot_id=snapshot.id,
        snapshot_date=snapshot.snapshot_date,
        dataset_mode=snapshot.dataset_mode,
    )


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    review_status: Literal["accepted", "rejected"]


class ReviewResponse(ReviewedClaim, Snapshot):
    review_status: Literal["accepted", "rejected"]


class SourceLog(Passage):
    href: str


class OpenQuestion(BaseModel):
    question_id: str
    text: str


class Brief(Snapshot):
    company: str
    findings: list[ReviewedClaim]
    open_questions: list[OpenQuestion]
    source_log: list[SourceLog]
    facts: dict[str, FactDetail]
    limitations: list[str]
    exportable: bool
    blocking_finding_ids: list[str]


def conflict():
    return ApiError(409, "evidence_conflict", "The original evidence could not be validated.")


def citations(session, finding):
    return session.scalars(
        select(FindingCitation)
        .where(FindingCitation.finding_id == finding.id)
        .order_by(FindingCitation.chunk_id)
    ).all()


def recheck(session, snapshot, query, finding):
    stored = query.result
    if query.snapshot_id != snapshot.id or stored.get("snapshot_id") != snapshot.id:
        raise Unsupported()
    ranked = {s["chunk_id"]: s for s in stored["sources"]}
    refs = citations(session, finding)
    ids = [ref.chunk_id for ref in refs]
    if not ids or len(set(ids)) != len(ids) or not set(ids) <= ranked.keys():
        raise Unsupported()
    rows = scoped_rows(snapshot, Question.model_validate(query.request)).where(
        DocumentChunk.id.in_(ids)
    )
    current = {}
    for row in session.execute(rows):
        p = verified_passage(snapshot, row)
        if any(ranked[p.chunk_id].get(k) != v for k, v in source_ref(p).items()):
            raise Unsupported()
        current[p.chunk_id] = p
    if (
        set(ids) != current.keys()
        or sorted({p.ticker for p in current.values()}) != finding.tickers
    ):
        raise Unsupported()
    supports = {}
    for ref in refs:
        p = current[ref.chunk_id]
        if not p.start_offset <= ref.start_offset < ref.end_offset <= p.end_offset:
            raise Unsupported()
        quote = p.excerpt[ref.start_offset - p.start_offset : ref.end_offset - p.start_offset]
        supports[p.chunk_id] = Support(chunk_id=p.chunk_id, quote=quote)
    if finding.kind == "passage":
        if (
            len(ids) != 1
            or ranked[ids[0]]["finding_id"] != finding.id
            or finding.text != current[ids[0]].excerpt
            or finding.metric_evidence is not None
        ):
            raise Unsupported()
        ordered = ids
    elif finding.kind == "claim":
        original = next((c for c in stored["claims"] if c["finding_id"] == finding.id), None)
        if (
            not original
            or original["text"] != finding.text
            or original["metric_evidence"] != finding.metric_evidence
        ):
            raise Unsupported()
        ordered = original["citation_ids"]
        if (
            set(ordered) != set(ids)
            or [supports[i].model_dump() for i in ordered] != original["supports"]
        ):
            raise Unsupported()
    else:
        raise Unsupported()
    proposal = Proposal(
        text=finding.text,
        supports=[supports[i] for i in ordered],
        metric_evidence=finding.metric_evidence,
    )
    options = (
        metric_options(session, snapshot, current.values())
        if finding.metric_evidence is not None
        else []
    )
    _, facts = validate_claim(proposal, list(current.values()), options)
    return (
        ReviewedClaim(
            finding_id=finding.id,
            text=finding.text,
            citation_ids=ordered,
            metric_evidence=finding.metric_evidence,
        ),
        [source_ref(current[i]) for i in ordered],
        facts,
    )


@router.patch("/findings/{id}")
def decide(id: ResourceId, decision: Decision, session: Db) -> ReviewResponse:
    snapshot = published_snapshot(session, lock=True)
    row = session.execute(
        select(Finding, DiligenceQuery)
        .join(DiligenceQuery)
        .join(SourceSnapshot)
        .where(Finding.id == id, SourceSnapshot.dataset_mode == snapshot.dataset_mode)
        .with_for_update(of=Finding)
    ).one_or_none()
    if row is None:
        raise ApiError(404, "not_found", "Finding not found.")
    finding, query = row
    if query.snapshot_id != snapshot.id:
        raise conflict()
    if decision.review_status == "accepted":
        try:
            claim, _, _ = recheck(session, snapshot, query, finding)
        except (ApiError, DecimalException, KeyError, TypeError, ValueError):
            raise conflict() from None
    else:
        claim = ReviewedClaim(
            finding_id=id,
            text=finding.text,
            citation_ids=[c.chunk_id for c in citations(session, finding)],
            metric_evidence=finding.metric_evidence,
        )
    if finding.review_status != decision.review_status:
        finding.review_status, finding.decided_at = decision.review_status, datetime.now(UTC)
    result = ReviewResponse(
        **envelope(snapshot), **claim.model_dump(), review_status=decision.review_status
    )
    session.commit()
    return result


@router.get("/brief")
def brief(params: Annotated[CompanyFilter, Query()], session: Db) -> Brief:
    snapshot = published_snapshot(session, lock=True)
    company = review_company(session, snapshot, params)
    rows = session.execute(
        select(Finding, DiligenceQuery)
        .join(DiligenceQuery)
        .where(
            DiligenceQuery.snapshot_id == snapshot.id,
            Finding.review_status == "accepted",
            Finding.tickers.contains([company.ticker]),
        )
        .order_by(Finding.decided_at, Finding.id)
    )
    findings, sources, facts, blocked = [], {}, {}, []
    for finding, query in rows:
        try:
            claim, refs, receipts = recheck(session, snapshot, query, finding)
        except (ApiError, DecimalException, KeyError, TypeError, ValueError):
            blocked.append(finding.id)
            continue
        findings.append(claim)
        sources.update({r["chunk_id"]: r for r in refs})
        facts.update(receipts)
    questions = session.scalars(
        select(DiligenceQuery)
        .where(
            DiligenceQuery.snapshot_id == snapshot.id,
            DiligenceQuery.result["status"].astext == "insufficient_evidence",
        )
        .order_by(DiligenceQuery.created_at, DiligenceQuery.id)
    )
    filings = set(
        session.scalars(
            select(Filing.id)
            .join(SnapshotFiling)
            .where(Filing.company_id == company.id, SnapshotFiling.snapshot_id == snapshot.id)
        )
    )
    unresolved = []
    for q in questions:
        req = q.request
        scoped = (
            (req["tickers"] or req["ciks"] or req["filing_ids"])
            and (not req["tickers"] or company.ticker in req["tickers"])
            and (not req["ciks"] or company.cik in req["ciks"])
            and (not req["filing_ids"] or not filings.isdisjoint(req["filing_ids"]))
        )
        if scoped or any(p["ticker"] == company.ticker for p in q.result["sources"]):
            unresolved.append(OpenQuestion(question_id=q.id, text=req["question"]))
    return Brief(
        **envelope(snapshot),
        company=company.ticker,
        findings=findings,
        open_questions=unresolved,
        facts=facts,
        source_log=list(sources.values()),
        exportable=bool(findings) and not blocked,
        blocking_finding_ids=blocked,
        limitations=(["Fictional offline fixture."] if snapshot.dataset_mode == "fixture" else [])
        + [
            "Sources cover the selected public disclosures. Reviewer acceptance records a local decision."
        ],
    )
