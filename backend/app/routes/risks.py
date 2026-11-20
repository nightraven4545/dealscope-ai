import re
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel
from sqlalchemy import case, func, select

from app.models import DocumentChunk, Filing, FilingSection, SnapshotFiling
from app.retrieval import source_ref
from app.routes import Db, Snapshot, published_snapshot
from app.routes.brief import CompanyFilter, SourceLog, envelope, review_company
from app.routes.sources import passage_rows, verified_passage

router = APIRouter()

# These terms identify a disclosure topic. They do not measure its financial impact.
TOPICS = {
    "customer_concentration": r"customer concentration|concentration of (?:sales|customers)|(?:single|largest|one) customer.{0,65}(?:account|represent)",
    "supplier_concentration": r"supplier concentration|(?:single|sole|limited) (?:source|supplier)|dependen.{0,25}(?:supplier|vendor)",
    "demand_cyclicality": r"cyclical|cyclicality|fluctuations in demand|economic downturn",
    "pricing_pressure": r"pricing pressure|price competition|competitive pricing|price pressure",
    "inventory_working_capital": r"inventory management|inventory levels|excess inventory|working capital",
    "cybersecurity": r"cybersecurity|cyber.attack|data breach",
    "geographic_exposure": r"foreign currency|international operations|geographic concentration",
    "acquisitions_integration": r"integrat.{0,35}acqui|acqui.{0,35}integrat",
}


class RiskCitation(SourceLog):
    quote: str
    quote_start: int
    quote_end: int


class Period(BaseModel):
    fiscal_year: int
    period_end: date | None
    citations: list[RiskCitation]
    missing_reason: str | None


class Risk(BaseModel):
    risk: str
    status: Literal["disclosed", "not_found_in_sources", "requires_primary_diligence"]
    periods: list[Period]
    wording_change: str | None
    limitations: list[str]


class Risks(Snapshot):
    items: list[Risk]


@router.get("/risks")
def risks(params: Annotated[CompanyFilter, Query()], session: Db) -> Risks:
    snapshot = published_snapshot(session)
    company = review_company(session, snapshot, params)
    filings = session.scalars(
        select(Filing)
        .join(SnapshotFiling)
        .where(
            SnapshotFiling.snapshot_id == snapshot.id,
            Filing.company_id == company.id,
        )
        .order_by(Filing.filed_date, Filing.id)
    ).all()
    available = set(
        session.scalars(
            passage_rows(snapshot)
            .with_only_columns(Filing.id)
            .where(Filing.company_id == company.id)
            .distinct()
        )
    )
    excerpt = func.substr(
        FilingSection.content,
        DocumentChunk.start_offset + 1,
        DocumentChunk.end_offset - DocumentChunk.start_offset,
    )
    items = []
    for code, pattern in TOPICS.items():
        periods, keys = [], []
        for year in (2024, 2025):
            annual = [f for f in filings if f.fiscal_year == year]
            ids = [f.id for f in annual if f.id in available]
            period = Period(
                fiscal_year=year,
                period_end=annual[-1].period_end if annual else None,
                citations=[],
                missing_reason="no_supporting_passage" if ids else "missing_source",
            )
            if ids:
                rows = passage_rows(snapshot).where(Filing.id.in_(ids))
                row = session.execute(
                    rows.where(excerpt.op("~*")("(?n)" + pattern))
                    .order_by(
                        case((FilingSection.section_key == "1A", 0), else_=1),
                        case((Filing.form == "10-K/A", 1), else_=0),
                        FilingSection.ordinal,
                        DocumentChunk.start_offset,
                        DocumentChunk.id,
                    )
                    .limit(1)
                ).first()
                if row:
                    p = verified_passage(snapshot, row)
                    match = re.search(pattern, p.excerpt, re.I)
                    # Compare the complete matched line, preserving its original coordinates.
                    left = p.excerpt.rfind("\n", 0, match.start()) + 1
                    right = p.excerpt.find("\n", match.end())
                    quote = p.excerpt[left : right if right >= 0 else len(p.excerpt)]
                    start = p.start_offset + left
                    period.citations.append(
                        RiskCitation(
                            **source_ref(p),
                            quote=quote,
                            quote_start=start,
                            quote_end=start + len(quote),
                        )
                    )
                    period.missing_reason = None
                    keys.append((row[1].section_key, row[2].form, match.group().casefold()))
            periods.append(period)
        change = None
        limits = []
        if len(keys) == 2 and keys[0] == keys[1]:
            a, b = [period.citations[0].quote for period in periods]
            change = "identical_wording" if a == b else "different_wording"
            limits.append("Comparison covers only the two selected disclosure excerpts.")
        else:
            limits.append(
                "Comparable excerpts from the same item and topic were unavailable for both years."
            )
        status = (
            "disclosed"
            if keys
            else (
                "requires_primary_diligence"
                if code in {"customer_concentration", "supplier_concentration"}
                else "not_found_in_sources"
            )
        )
        if not keys:
            limits.append(
                "The selected filings do not establish exposure. Obtain supporting details from management."
            )
        items.append(
            Risk(
                risk=code, status=status, periods=periods, wording_change=change, limitations=limits
            )
        )
    return Risks(**envelope(snapshot), items=items)
