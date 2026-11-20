from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict, Field, JsonValue
from sqlalchemy import select

from app.finance.mapping import TAGS, VERSION, YEARS
from app.finance.metrics import FORMULAS, derived, dollars, exact_difference
from app.models import (
    Company,
    FactReconciliation,
    Filing,
    FinancialFact,
    SnapshotArtifact,
    SnapshotCompany,
    SnapshotFiling,
    SourceArtifact,
)
from app.routes import ApiError, Db, Snapshot, published_snapshot
from app.sec.discovery import DATA

router = APIRouter()


class Filters(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tickers: str | None = Field(None, max_length=40)
    years: str | None = Field(None, max_length=20)
    metrics: str | None = Field(None, max_length=220)


class Operand(BaseModel):
    role: str
    fact_id: str | None
    missing_reason: str | None = None


class SelectionNote(BaseModel):
    fact_id: str
    accession: str | None
    reason: str


class Cell(BaseModel):
    metric: str
    kind: Literal["as_filed", "derived"]
    formula_id: str | None = None
    value: str | None
    unit: str
    operands: list[Operand]
    missing_reason: str | None
    selection_notes: list[SelectionNote]
    statement_reference: dict[str, JsonValue] | None = None


class BenchmarkRow(BaseModel):
    ticker: str
    fiscal_year: int
    period_start: date | None
    period_end: date | None
    cautions: list[str]
    cells: list[Cell]


class FactDetail(BaseModel):
    ticker: str
    cik: str | None
    dataset_mode: str
    fiscal_year: int
    taxonomy: str
    tag: str
    value: str
    unit: str
    period_type: str
    start_date: date | None
    end_date: date
    period_days: int | None
    form: str
    accession: str | None
    filed_date: date
    accepted_at: datetime | None
    canonical_url: str | None
    companyfacts_url: str | None
    artifact_sha256: str
    source_version_id: str
    source_locator: str
    json_pointer: str
    filing_context: dict[str, JsonValue]
    statement_reference: dict[str, JsonValue]


class Benchmarks(Snapshot):
    mapping_version: str | None
    rows: list[BenchmarkRow]
    facts: dict[str, FactDetail]


def requested(field, value, allowed):
    if value is None:
        return list(allowed)
    items = value.split(",")
    if (
        (field == "tickers" and len(items) > 4)
        or len(items) != len(set(items))
        or any(item not in allowed for item in items)
    ):
        raise ApiError(
            422,
            "invalid_request",
            "Unsupported benchmark filter.",
            [{"field": field, "reason": "unsupported_value"}],
        )
    return items


def unavailable():
    return ApiError(
        503, "dataset_unavailable", "Financial evidence is unavailable for this snapshot."
    )


def fact_detail(fact, review, company, filing, member, artifacts, snapshot):
    ref = review.statement_reference
    src = artifacts.get(fact.artifact_id)
    if filing.company_id != company.id or ref.get("filing_id") != filing.id:
        raise unavailable()
    if snapshot.dataset_mode == "sec":
        html = artifacts.get(member.artifact_id)
        if (
            not src
            or src.sha256 != fact.source_hash
            or src.role != "companyfacts"
            or src.url != f"{DATA}/api/xbrl/companyfacts/CIK{company.cik}.json"
            or not html
            or html.role != "filing_html"
            or html.url != filing.canonical_url
            or html.id != review.filing_artifact_id
            or html.sha256 != ref.get("filing_sha256")
        ):
            raise unavailable()
    if review.disposition == "selected" and (
        ref.get("reconciliation_status") != "matched"
        or not ref.get("valid")
        or (
            ref.get("evidence_kind") != "printed"
            and ref.get("concept") != f"{fact.taxonomy}:{fact.tag}"
        )
        or ref.get("end") != fact.end_date.isoformat()
        or ref.get("start") != (fact.start_date.isoformat() if fact.start_date else None)
        or exact_difference(fact.value, Decimal(ref["normalized_usd"])).copy_abs()
        > Decimal(ref["rounding_tolerance_usd"])
        or not ref.get("row_locator")
    ):
        raise unavailable()
    return dict(
        ticker=company.ticker,
        cik=company.cik,
        dataset_mode=snapshot.dataset_mode,
        fiscal_year=review.fiscal_year,
        taxonomy=fact.taxonomy,
        tag=fact.tag,
        value=dollars(fact.value),
        unit=fact.unit,
        period_type="duration" if fact.start_date else "instant",
        start_date=fact.start_date,
        end_date=fact.end_date,
        period_days=(fact.end_date - fact.start_date).days + 1 if fact.start_date else None,
        form=filing.form,
        accession=filing.accession,
        filed_date=filing.filed_date,
        accepted_at=filing.accepted_at,
        canonical_url=filing.canonical_url,
        companyfacts_url=src.url if src else None,
        artifact_sha256=fact.source_hash,
        source_version_id=member.artifact_id or filing.fixture_source_id,
        source_locator=fact.source_locator
        if src
        else "fixture/finance/annual_cases.json#" + fact.source_locator,
        json_pointer=fact.source_locator,
        filing_context=fact.filing_context,
        statement_reference={**ref, "mapping_version": snapshot.mapping_version},
    )


@router.get("/benchmarks")
def benchmarks(params: Annotated[Filters, Query()], session: Db) -> Benchmarks:
    return benchmark_panel(session, published_snapshot(session), params)


def benchmark_panel(session, snapshot, params) -> Benchmarks:
    companies = {
        c.ticker: c
        for c in session.scalars(
            select(Company)
            .join(SnapshotCompany)
            .where(
                SnapshotCompany.snapshot_id == snapshot.id,
                Company.dataset_mode == snapshot.dataset_mode,
            )
            .order_by(Company.ticker)
        )
    }
    tickers = requested("tickers", params.tickers, companies)
    years = [int(y) for y in requested("years", params.years, [str(y) for y in YEARS])]
    metrics = requested("metrics", params.metrics, [*TAGS, *FORMULAS])
    response = dict(
        dataset_mode=snapshot.dataset_mode,
        snapshot_date=snapshot.snapshot_date,
        snapshot_id=snapshot.id,
        mapping_version=snapshot.mapping_version,
        rows=[],
        facts={},
    )
    if not tickers:
        return Benchmarks(**response)
    if snapshot.mapping_version != VERSION:
        raise unavailable()
    artifacts = {
        a.id: a
        for a in session.scalars(
            select(SourceArtifact)
            .join(SnapshotArtifact)
            .where(SnapshotArtifact.snapshot_id == snapshot.id)
        )
    }
    rows = session.execute(
        select(FactReconciliation, FinancialFact, Filing, SnapshotFiling)
        .outerjoin(FinancialFact, FinancialFact.id == FactReconciliation.fact_id)
        .outerjoin(Filing, Filing.id == FinancialFact.filing_id)
        .outerjoin(
            SnapshotFiling,
            (SnapshotFiling.filing_id == Filing.id) & (SnapshotFiling.snapshot_id == snapshot.id),
        )
        .where(
            FactReconciliation.snapshot_id == snapshot.id,
            FactReconciliation.company_id.in_([companies[t].id for t in tickers]),
        )
        .order_by(FactReconciliation.id)
    ).all()
    for ticker in tickers:
        company = companies[ticker]
        cells, facts, notes, periods = {}, {}, {}, {}
        for review, fact, filing, member in rows:
            if review.company_id != company.id:
                continue
            key = (review.fiscal_year, review.metric)
            if fact:
                if member is None:
                    raise unavailable()
                facts[fact.id] = fact_detail(
                    fact, review, company, filing, member, artifacts, snapshot
                )
            if review.disposition in ("missing", "selected"):
                periods[review.fiscal_year] = (review.period_start, review.period_end)
                operand = {"role": review.metric, "fact_id": review.fact_id}
                if review.reason:
                    operand["missing_reason"] = review.reason
                cells[key] = dict(
                    metric=review.metric,
                    kind="as_filed",
                    unit="USD",
                    value=facts[fact.id]["value"] if fact else None,
                    missing_reason=review.reason,
                    operands=[operand],
                    selection_notes=[],
                )
                if not fact and review.statement_reference.get("row_locator"):
                    ref = review.statement_reference
                    html = artifacts.get(ref["filing_artifact_id"])
                    if snapshot.dataset_mode == "sec" and (
                        not html
                        or html.role != "filing_html"
                        or html.sha256 != ref["filing_sha256"]
                    ):
                        raise unavailable()
                    cells[key]["statement_reference"] = {
                        **ref,
                        "canonical_url": html.url if html else None,
                        "mapping_version": snapshot.mapping_version,
                    }
            else:
                notes.setdefault(key, []).append(
                    dict(fact_id=fact.id, accession=filing.accession, reason=review.reason)
                )
        if any((y, m) not in cells for y in YEARS for m in TAGS):
            raise unavailable()
        for key, entries in notes.items():
            cells[key]["selection_notes"] = entries
        for year in years:
            start, end = periods[year]
            cautions = ["Fiscal year-ends and business mix differ across issuers."]
            if ticker == "MSM" and start and end:
                cautions.append(
                    f"52/53-week calendar. This fiscal year has {(end - start).days // 7 + 1} weeks. Growth is unadjusted."
                )
            result = [
                derived(m, year, cells, facts) if m in FORMULAS else cells[(year, m)]
                for m in metrics
            ]
            for cell in result:
                for item in [*cell["operands"], *cell["selection_notes"]]:
                    if item["fact_id"]:
                        response["facts"][item["fact_id"]] = facts[item["fact_id"]]
            response["rows"].append(
                dict(
                    ticker=ticker,
                    fiscal_year=year,
                    period_start=start,
                    period_end=end,
                    cautions=cautions,
                    cells=result,
                )
            )
    return Benchmarks(**response)
