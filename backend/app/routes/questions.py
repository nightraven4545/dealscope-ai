from time import perf_counter
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter
from pydantic import BaseModel, PrivateAttr

from app import synthesis
from app.models import DiligenceQuery, Finding, FindingCitation
from app.retrieval import Mode, Question, retrieve, source_ref
from app.routes import Db, Snapshot, published_snapshot
from app.routes.sources import Passage

router = APIRouter()
SUGGESTION = "Can management provide supporting records for this question?"


class RankedPassage(Passage):
    rank: int
    href: str
    finding_id: str
    review_limitation: str | None = None


class ReviewedClaim(BaseModel):
    finding_id: str
    text: str
    citation_ids: list[str]
    metric_evidence: synthesis.MetricEvidence | None = None


class Claim(ReviewedClaim):
    supports: list[synthesis.Support]


class QuestionResult(Snapshot):
    _retrieval_ms: float = PrivateAttr()
    question_id: str
    status: Literal["answered", "passages_only", "insufficient_evidence"]
    retrieval_mode_used: Mode
    synthesis_status: Literal["not_requested", "not_run", "completed", "unavailable", "rejected"]
    answer: str | None = None
    claims: list[Claim]
    confidence_label: Literal["cited", "insufficient_evidence", "not_assessed"]
    sources: list[RankedPassage]
    limitations: list[str]
    warnings: list[str]
    suggested_question: str | None = None


def save_finding(session, query_id, kind, text, supports, metric=None):
    finding = Finding(
        id=uuid4().hex,
        query_id=query_id,
        text=text,
        kind=kind,
        tickers=sorted({p.ticker for p, _ in supports}),
        metric_evidence=metric.model_dump() if metric else None,
    )
    session.add(finding)
    session.flush()
    for passage, quote in supports:
        start = passage.start_offset + passage.excerpt.index(quote)
        session.add(
            FindingCitation(
                finding_id=finding.id,
                chunk_id=passage.chunk_id,
                start_offset=start,
                end_offset=start + len(quote),
            )
        )
    return finding.id


def run_question(q, session, snapshot, *, strict_mode=False):
    started = perf_counter()
    passages, mode, warnings = retrieve(session, snapshot, q, strict_mode=strict_mode)
    retrieval_ms = (perf_counter() - started) * 1000
    query = DiligenceQuery(
        id=uuid4().hex, snapshot_id=snapshot.id, request=q.model_dump(), result={}
    )
    session.add(query)
    session.flush()
    sources = []
    for rank, p in enumerate(passages, 1):
        fid = save_finding(session, query.id, "passage", p.excerpt, [(p, p.excerpt)])
        reason = None
        if synthesis.INSTRUCTION.search(p.excerpt):
            reason = "instruction_like_text"
        elif synthesis.QUANTITY.search(p.excerpt):
            reason = "quantitative_claim_requires_metric_receipt"
        sources.append(
            RankedPassage(**source_ref(p), rank=rank, finding_id=fid, review_limitation=reason)
        )
    result = QuestionResult(
        dataset_mode=snapshot.dataset_mode,
        snapshot_date=snapshot.snapshot_date,
        snapshot_id=snapshot.id,
        question_id=query.id,
        status="passages_only" if passages else "insufficient_evidence",
        retrieval_mode_used=mode,
        synthesis_status="not_requested" if passages else "not_run",
        confidence_label="not_assessed" if passages else "insufficient_evidence",
        sources=sources,
        claims=[],
        warnings=warnings,
        limitations=[] if passages else ["No supporting passage found in the selected filings."],
        suggested_question=None if passages else SUGGESTION,
    )
    metadata = None
    if passages and q.answer_mode == "synthesize":
        safe = [p for p in passages if not synthesis.INSTRUCTION.search(p.excerpt)]
        try:
            settings = synthesis.provider_settings()
            if not safe:
                raise synthesis.Unsupported()
            options = synthesis.metric_options(session, snapshot, safe)
            output, metadata = synthesis.call_provider(settings, q.question, safe, options)
            validated = [
                (claim, synthesis.validate_claim(claim, safe, options)[0])
                for claim in output.claims
            ]
            if not validated:
                raise synthesis.Unsupported()
        except synthesis.ProviderUnavailable as exc:
            result.synthesis_status = "unavailable"
            result.warnings.append(str(exc))
        except synthesis.Unsupported:
            result.status = result.confidence_label = "insufficient_evidence"
            result.synthesis_status = "rejected"
            result.limitations.append("The supplied evidence did not validate an answer.")
            result.suggested_question = SUGGESTION
        else:
            for claim, supports in validated:
                fid = save_finding(
                    session, query.id, "claim", claim.text, supports, claim.metric_evidence
                )
                result.claims.append(
                    Claim(
                        finding_id=fid,
                        text=claim.text,
                        citation_ids=[p.chunk_id for p, _ in supports],
                        supports=claim.supports,
                        metric_evidence=claim.metric_evidence,
                    )
                )
            result.answer = " ".join(claim.text for claim in result.claims)
            result.status, result.synthesis_status, result.confidence_label = (
                "answered",
                "completed",
                "cited",
            )
    query.result = {**result.model_dump(mode="json"), "provider": metadata}
    result._retrieval_ms = retrieval_ms
    return result


@router.post("/questions")
def ask(q: Question, session: Db) -> QuestionResult:
    result = run_question(q, session, published_snapshot(session))
    session.commit()
    return result
