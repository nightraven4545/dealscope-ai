"""Replay independently reviewed cases against their exact manifest."""

import hashlib
import json
import math
import os
import platform
from collections import Counter, defaultdict
from datetime import UTC, date, datetime
from decimal import Decimal
from time import perf_counter
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import select

from app.embeddings import INDEX_REVISION, EmbeddingUnavailable
from app.models import DocumentChunk, EvaluationRun, SourceSnapshot
from app.retrieval import Question, scoped_rows, source_ref
from app.routes.benchmarks import Filters, benchmark_panel
from app.routes.questions import run_question
from app.routes.sources import verified_passage


class Judgment(BaseModel):
    text: str
    citation_ids: list[str] = Field(min_length=1)
    quoted_spans: list[str] = Field(min_length=1)
    label: Literal["supported", "partially_supported", "unsupported"]


TARGETS = {"operating": 8, "risk": 6, "comparative": 6, "numerical": 5, "unanswerable": 5}


class CaseIssue(ValueError):
    """A fixed validation reason safe to display without printing case contents."""


class EvidenceSpan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ticker: str
    fiscal_year: int
    href: str
    canonical_url: str | None
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    quote: str = Field(min_length=1)


class GoldCase(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1)
    status: Literal["draft", "reviewed"]
    snapshot_id: str
    question: str
    ticker: str
    fiscal_year: int
    expected_source_accession: str | None
    expected_section: str | None
    expected_supporting_chunk_ids: list[str]
    answerable: bool | None
    expected_answer: str | None
    reviewer: str | None = None
    reviewed_on: date | None = None
    category: Literal["operating", "risk", "comparative", "numerical", "unanswerable"] | None = None
    spans: dict[str, EvidenceSpan] = {}
    evidence_groups: list[list[str]] = []
    boundary: str | None = None
    # Comparative cases may add companies/years and per-passage accession/section pairs.
    additional_tickers: list[str] = []
    additional_years: list[int] = []
    other_sources: dict[str, tuple[str | None, str]] = {}
    judgments: list[Judgment] = []
    expected_metric: str | None = None
    expected_unit: str | None = None
    fact_ids: list[str] = []
    expected_value: Decimal | None = None
    tolerance: Decimal = Field(default=Decimal(0), ge=0)

    def request(self, mode, answer_mode):
        return Question(
            question=self.question,
            tickers=[self.ticker, *self.additional_tickers],
            years=[self.fiscal_year, *self.additional_years],
            top_k=5,
            retrieval_mode=mode,
            answer_mode=answer_mode,
        )

    def groups(self):
        return self.evidence_groups or [
            [chunk_id] for chunk_id in self.expected_supporting_chunk_ids
        ]


def selected_snapshot(session, selector):
    snapshot = session.get(SourceSnapshot, selector)
    if not snapshot:
        try:
            cutoff = date.fromisoformat(selector)
        except ValueError:
            raise ValueError("snapshot_unavailable") from None
        snapshot = session.scalar(
            select(SourceSnapshot).where(
                SourceSnapshot.dataset_mode == "sec",
                SourceSnapshot.active,
                SourceSnapshot.snapshot_date == cutoff,
            )
        )
    if not snapshot:
        raise ValueError("snapshot_unavailable")
    return snapshot


def validate_cases(session, snapshot, cases):
    for number, case in enumerate(cases, 1):
        ids = set(case.expected_supporting_chunk_ids)
        if case.snapshot_id != snapshot.id:
            raise CaseIssue(f"checked row {number}: wrong_case_snapshot")
        if case.status == "reviewed" and (
            not (case.reviewer or "").strip()
            or not (case.expected_answer or "").strip()
            or case.answerable is None
            or bool(ids) != case.answerable
            or (case.category is not None and case.reviewed_on is None)
        ):
            raise CaseIssue(f"checked row {number}: invalid_reviewed_case")
        grouped = [i for group in case.groups() for i in group]
        if (
            len(ids) != len(case.expected_supporting_chunk_ids)
            or sorted(grouped) != sorted(ids)
            or any(not g for g in case.groups())
            or (case.category == "comparative" and len(case.groups()) < 2)
        ):
            raise CaseIssue(f"checked row {number}: invalid_evidence_groups")
        if case.category is not None and (
            set(case.spans) != ids
            or (case.category == "unanswerable") == bool(ids)
            or (not ids and not (case.boundary or "").strip())
            or (
                case.category == "numerical"
                and not (
                    case.expected_metric
                    and case.expected_unit
                    and case.fact_ids
                    and case.expected_value is not None
                )
            )
        ):
            raise CaseIssue(f"checked row {number}: incomplete_case_evidence")
        rows = scoped_rows(snapshot, case.request("keyword", "passages")).where(
            DocumentChunk.id.in_(ids)
        )
        passages = [verified_passage(snapshot, row) for row in session.execute(rows)]
        if {p.chunk_id for p in passages} != ids or not case.other_sources.keys() <= ids:
            raise CaseIssue(f"checked row {number}: unresolved_gold_passage")
        for p in passages:
            accession, section = case.other_sources.get(
                p.chunk_id, (case.expected_source_accession, case.expected_section)
            )
            if section != p.section or accession != p.accession:
                raise CaseIssue(f"checked row {number}: wrong_gold_source")
            span = case.spans.get(p.chunk_id)
            if span and (
                (span.ticker, span.fiscal_year, span.href, span.canonical_url)
                != (p.ticker, p.fiscal_year, source_ref(p)["href"], p.canonical_url)
                or not p.start_offset <= span.start < span.end <= p.end_offset
                or p.excerpt[span.start - p.start_offset : span.end - p.start_offset] != span.quote
            ):
                raise CaseIssue(f"checked row {number}: wrong_case_span")


def financial_checks(session, snapshot, cases):
    checks = []
    for number, case in enumerate(cases, 1):
        if case.category != "numerical":
            continue
        panel = benchmark_panel(
            session,
            snapshot,
            Filters(tickers=case.ticker, years=str(case.fiscal_year), metrics=case.expected_metric),
        )
        (row,) = panel.rows
        (cell,) = row.cells
        operands = [o.fact_id for o in cell.operands]
        if (
            operands != case.fact_ids
            or cell.unit != case.expected_unit
            or not all(
                i in panel.facts
                and panel.facts[i].statement_reference["reconciliation_status"] == "matched"
                for i in operands
            )
        ):
            raise CaseIssue(f"checked row {number}: wrong_metric_receipts")
        checks.append(
            dict(
                id=case.id,
                metric=cell.metric,
                expected=str(case.expected_value),
                actual=cell.value,
                unit=cell.unit,
                tolerance=str(case.tolerance),
                operands=operands,
                period_end=row.period_end.isoformat(),
                matches=cell.value is not None
                and abs(Decimal(cell.value) - case.expected_value) <= case.tolerance,
            )
        )
    return checks


def latency(samples):
    ordered = sorted(samples)
    return (
        {f"p{p}_ms": round(ordered[math.ceil(len(ordered) * p / 100) - 1], 3) for p in (50, 95)}
        if samples
        else None
    )


def observe(session, snapshot, case, mode, answer_mode, *, strict):
    request = case.request(mode, answer_mode)
    # The normal question handler inserts pending findings. Only its measurements leave this savepoint.
    savepoint = session.begin_nested()
    try:
        started = perf_counter()
        result = run_question(request, session, snapshot, strict_mode=strict)
        total_ms = (perf_counter() - started) * 1000
        got = {p.chunk_id: p for p in result.sources}
        cited = (
            [i for claim in result.claims for i in claim.citation_ids]
            if strict and answer_mode == "synthesize"
            else list(got)
        )
        rows = scoped_rows(snapshot, request).where(DocumentChunk.id.in_(cited))
        references = {
            p.chunk_id: source_ref(p)
            for p in (verified_passage(snapshot, row) for row in session.execute(rows))
        }
        emitted = {
            i: p.model_dump(mode="json", exclude={"rank", "finding_id", "review_limitation"})
            for i, p in got.items()
        }
        valid = sum(i in references and emitted.get(i) == references[i] for i in cited)
        grades = Counter()
        for claim in result.claims:
            grade = next(
                (
                    j.label
                    for j in case.judgments
                    if j.text == claim.text
                    and j.citation_ids == claim.citation_ids
                    and j.quoted_spans == [s.quote for s in claim.supports]
                ),
                "ungraded",
            )
            grades[grade] += 1
        numeric = None
        if case.expected_value is not None and answer_mode == "synthesize" and strict:
            numeric = any(
                r
                and (r.metric, r.ticker, r.fiscal_year)
                == (case.expected_metric, case.ticker, case.fiscal_year)
                and (case.expected_unit is None or r.unit == case.expected_unit)
                and (not case.fact_ids or [o.fact_id for o in r.operands] == case.fact_ids)
                and abs(Decimal(r.value) - case.expected_value) <= case.tolerance
                for r in (claim.metric_evidence for claim in result.claims)
            )
        groups = case.groups()
        return dict(
            id=case.id,
            effective_mode=result.retrieval_mode_used,
            status=result.status,
            synthesis_status=result.synthesis_status,
            warnings=result.warnings,
            ranked_ids=list(got),
            required_groups=len(groups),
            groups_hit=sum(not set(group).isdisjoint(got) for group in groups),
            citations=len(cited),
            valid_citations=valid,
            grades=dict(grades),
            numeric=numeric,
            retrieval_ms=round(result._retrieval_ms, 3),
            total_ms=round(total_ms, 3),
        )
    finally:
        savepoint.rollback()


def summarize(rows):
    citations = sum(r["citations"] for r in rows)
    valid = sum(r["valid_citations"] for r in rows)
    return dict(
        sample_size=len(rows),
        citations=citations,
        valid_citations=valid,
        citation_validity=valid / citations if citations else None,
        abstentions=sum(r["status"] == "insufficient_evidence" for r in rows),
        retrieval_latency=latency([r["retrieval_ms"] for r in rows]),
        total_latency=latency([r["total_ms"] for r in rows]),
    )


def measure(session, snapshot, cases, mode, answer_mode, *, diagnostic=False):
    by_mode = defaultdict(list)
    for case in cases:
        try:
            row = observe(session, snapshot, case, mode, answer_mode, strict=not diagnostic)
        except EmbeddingUnavailable:
            return {"status": "unavailable", "reason": ["embedding_unavailable"], "metrics": None}
        if not diagnostic and row["effective_mode"] != mode:
            raise ValueError("unexpected_effective_mode")
        if not diagnostic and row["synthesis_status"] == "unavailable":
            return {"status": "unavailable", "reason": row["warnings"], "metrics": None}
        by_mode[row["effective_mode"]].append(row)
    if diagnostic:
        effective = {}
        for used, rows in by_mode.items():
            anchored = [r for r in rows if r["required_groups"]]
            effective[used] = dict(
                **summarize(rows),
                cases=rows,
                anchored_cases=len(anchored),
                candidate_any_hit=sum(r["groups_hit"] > 0 for r in anchored),
                candidate_all_groups=sum(r["groups_hit"] == r["required_groups"] for r in anchored),
            )
        return dict(requested_mode=mode, effective_modes=effective)
    rows = by_mode[mode]
    summary = summarize(rows)
    positives = [r for r in rows if r["required_groups"]]
    negatives = [r for r in rows if not r["required_groups"]]
    any_hits = sum(r["groups_hit"] > 0 for r in positives)
    misses = [r["id"] for r in positives if r["groups_hit"] != r["required_groups"]]
    grades = Counter()
    for r in rows:
        grades.update(r["grades"])
    return dict(
        status="measured",
        **summary,
        effective_mode=mode,
        cases=rows,
        counts=dict(
            answerable=len(positives),
            any_hit=any_hits,
            all_required=len(positives) - len(misses),
            unanswerable=len(negatives),
            correct_abstentions=sum(r["status"] == "insufficient_evidence" for r in negatives),
            false_refusals=sum(r["status"] == "insufficient_evidence" for r in positives),
            citations=summary["citations"],
            valid_citations=summary["valid_citations"],
            **{
                label: grades[label]
                for label in ("supported", "partially_supported", "unsupported", "ungraded")
            },
            numeric_cases=sum(r["numeric"] is not None for r in rows),
            numeric_matches=sum(r["numeric"] is True for r in rows),
        ),
        recall_at_5=any_hits / len(positives) if positives else None,
        all_required_at_5=(len(positives) - len(misses)) / len(positives) if positives else None,
        misses=misses,
    )


def evaluate(session, snapshot, path, modes, answer_mode, *, diagnostics=False):
    data = path.read_bytes()
    cases = []
    for line_number, line in enumerate(data.splitlines(), 1):
        if line.strip():
            try:
                cases.append(GoldCase.model_validate_json(line))
            except ValidationError as exc:
                reason = exc.errors(include_input=False)[0]["type"]
                raise CaseIssue(f"line {line_number}: invalid_case_schema ({reason})") from None
    unique_questions = {
        (
            " ".join(c.question.casefold().split()),
            tuple(sorted([c.ticker, *c.additional_tickers])),
            tuple(sorted([c.fiscal_year, *c.additional_years])),
        )
        for c in cases
    }
    if not cases or len({c.id for c in cases}) != len(cases) or len(unique_questions) != len(cases):
        raise CaseIssue("empty_or_duplicate_cases")
    reviewed = [case for case in cases if case.status == "reviewed"]
    checked = cases if diagnostics else reviewed
    validate_cases(session, snapshot, checked)
    categories = Counter(c.category for c in reviewed if c.category)
    release_set = (
        snapshot.dataset_mode == "sec"
        and sum(categories.values()) == len(cases)
        and all(categories[k] >= n for k, n in TARGETS.items())
    )
    report = dict(
        snapshot_id=snapshot.id,
        started_at=datetime.now(UTC).isoformat(),
        gold_sha256=hashlib.sha256(data).hexdigest(),
        reviewed=len(reviewed),
        draft=len(cases) - len(reviewed),
        quality_scope="release_gold"
        if release_set
        else ("reviewed_subset" if reviewed else "no_reviewed_gold"),
        reviewed_by_category=dict(categories),
        parser=snapshot.parser_version,
        chunker=snapshot.chunker_version,
        mapping=snapshot.mapping_version,
        embedding_revision=INDEX_REVISION,
        environment=f"{platform.system()} {platform.release()}, {platform.machine()}, Python {platform.python_version()}",
        processor=platform.processor() or platform.machine(),
        logical_cpus=os.cpu_count(),
        cache_state="uncontrolled",
        timing_scope="in-process retrieval and question handler; excludes HTTP, commit and validation replay",
        top_k=5,
        answer_mode=answer_mode,
        provider_model=os.getenv("SYNTHESIS_MODEL") if answer_mode == "synthesize" else None,
        financial_checks=financial_checks(session, snapshot, checked),
        modes={
            mode: measure(session, snapshot, reviewed, mode, answer_mode)
            if reviewed
            else {"status": "unavailable", "reason": "no_reviewed_gold", "metrics": None}
            for mode in modes
        },
    )
    if diagnostics:
        report["diagnostics"] = {
            mode: measure(session, snapshot, cases, mode, answer_mode, diagnostic=True)
            for mode in modes
        }
    report["finished_at"] = datetime.now(UTC).isoformat()
    digest = hashlib.sha256(json.dumps(report, sort_keys=True).encode()).hexdigest()
    session.add(
        EvaluationRun(id=uuid4().hex, snapshot_id=snapshot.id, report=report, digest=digest)
    )
    return report
