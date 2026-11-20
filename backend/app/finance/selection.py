"""Normalize source observations and select only reconciled annual presentations."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.finance.mapping import INSTANTS, TAGS, YEARS, FinanceError
from app.finance.metrics import exact_difference
from app.models import Filing, FinancialFact
from app.sec.discovery import EASTERN, issuer_cik
from app.sec.parser import stable_id


@dataclass
class Report:
    filing: Filing
    artifact_id: str | None
    source_version: str
    sha256: str
    lines: list[dict]
    reviewed: bool = True


def eligible(filing, cutoff, originals, fixture=False):
    if filing.fiscal_year not in (2024, 2025) or filing.filed_date > cutoff:
        return False
    if filing.accepted_at and filing.accepted_at.astimezone(EASTERN).date() > cutoff:
        return False
    if fixture:
        return filing.fixture_source_id is not None
    if filing.form == "10-K":
        return filing.original_filing_id is None
    parent = originals.get(filing.original_filing_id)
    return bool(
        filing.form == "10-K/A"
        and parent
        and parent.company_id == filing.company_id
        and parent.period_end == filing.period_end
    )


def observations(data, company, reports, artifact_id, checksum):
    if company.cik:
        if issuer_cik(data["cik"]) != company.cik:
            raise FinanceError("companyfacts_cik_mismatch")
    elif data.get("fixture_ticker") != company.ticker:
        raise FinanceError("fixture_issuer_mismatch")
    filings = {r.filing.accession: r.filing for r in reports}
    concepts = data["facts"].get("us-gaap", {})
    result = []
    for metric, tags in TAGS.items():
        for tag in tags:
            for unit, rows in concepts.get(tag, {}).get("units", {}).items():
                for index, raw in enumerate(rows):
                    filing = filings.get(raw["accn"])
                    if (
                        not filing
                        or raw["form"] != filing.form
                        or raw["filed"] != filing.filed_date.isoformat()
                    ):
                        continue
                    end = date.fromisoformat(raw["end"])
                    if end.year not in YEARS or end > filing.period_end:
                        continue
                    start = date.fromisoformat(raw["start"]) if raw.get("start") else None
                    value = raw["val"]
                    if (
                        isinstance(value, bool)
                        or not isinstance(value, (int, Decimal))
                        or not Decimal(value).is_finite()
                        or (start and start > end)
                    ):
                        raise FinanceError("invalid_financial_observation")
                    unit_key = unit.replace("~", "~0").replace("/", "~1")
                    pointer = f"/facts/us-gaap/{tag}/units/{unit_key}/{index}"
                    context = {
                        k: raw[k]
                        for k in ("fy", "fp", "frame", "accn", "form", "filed")
                        if k in raw
                    }
                    context["whole_entity"] = not any(
                        raw.get(k) for k in ("segment", "dimensions", "scenario")
                    )
                    result.append(
                        (
                            metric,
                            FinancialFact(
                                id=stable_id(artifact_id or filing.id, checksum, pointer),
                                filing_id=filing.id,
                                artifact_id=artifact_id,
                                source_hash=checksum,
                                source_locator=pointer,
                                taxonomy="us-gaap",
                                tag=tag,
                                unit=unit,
                                start_date=start,
                                end_date=end,
                                value=Decimal(value),
                                filing_context=context,
                            ),
                        )
                    )
    return result


def issuer_period(year, reports):
    periods = {
        (
            date.fromisoformat(line["start"]) if line["start"] else None,
            date.fromisoformat(line["end"]),
        )
        for r in reports
        for line in r.lines
        if line["year"] == year and line["end"]
    }
    ends = {r.filing.period_end for r in reports if r.filing.fiscal_year == year}
    if not ends:
        ends = {end for _, end in periods}
    if len(ends) != 1:
        return None, None
    end = ends.pop()
    starts = {s for s, e in periods if e == end and s}
    return starts.pop() if len(starts) == 1 else None, end


def check_fact(fact, metric, start, end, lines):
    matches = [
        line
        for line in lines
        if (line["concept"] == f"{fact.taxonomy}:{fact.tag}" or line["evidence_kind"] == "printed")
        and line["end"] == fact.end_date.isoformat()
        and line["start"] == (fact.start_date.isoformat() if fact.start_date else None)
    ]
    ref = dict(next(iter(matches or lines), {}))
    if fact.unit != "USD":
        return "incompatible_unit", ref
    if (
        fact.end_date != end
        or fact.start_date != (None if metric in INSTANTS else start)
        or (metric not in INSTANTS and start is None)
    ):
        return "missing_period", ref
    if not fact.filing_context["whole_entity"]:
        return "unreconciled_source", ref
    matches = [m for m in matches if m["valid"]]
    exact = [m for m in matches if m["evidence_kind"] == "inline"]
    matches = exact or matches
    values = {Decimal(m["normalized_usd"]) for m in matches}
    if len(values) > 1:
        return "ambiguous_fact", ref
    if not values or (metric == "capex" and fact.value < 0):
        return "unreconciled_source", ref
    ref = dict(matches[0])
    delta = exact_difference(fact.value, Decimal(ref["normalized_usd"]))
    ref["difference_usd"] = format(delta, "f")
    return (
        "unreconciled_source" if delta.copy_abs() > Decimal(ref["rounding_tolerance_usd"]) else None
    ), ref


def select_cell(company_id, year, metric, period, reports, facts):
    start, end = period
    reviews, relevant = [], []
    for report in reports:
        filing = report.filing
        lines = [line for line in report.lines if line["year"] == year and line["metric"] == metric]
        # An unreviewed revision might contain a newer presentation. Abstain over its possible columns.
        unreviewed = not report.reviewed and 0 <= filing.fiscal_year - year <= (
            1 if metric in INSTANTS else 2
        )
        rows = []
        for name, fact in facts:
            if name != metric or fact.filing_id != filing.id or fact.end_date.year != year:
                continue
            reason, ref = check_fact(fact, metric, start, end, lines)
            rows.append(
                dict(
                    fact_id=fact.id,
                    filing_artifact_id=report.artifact_id,
                    disposition="rejected" if reason else "superseded",
                    reason=reason or "earlier_presentation",
                    statement_reference={
                        **ref,
                        "filing_id": filing.id,
                        "filing_artifact_id": report.source_version,
                        "filing_sha256": report.sha256,
                        "reconciliation_status": "rejected" if reason else "matched",
                    },
                )
            )
        reviews.extend(rows)
        if lines or unreviewed or any(r["reason"] != "missing_period" for r in rows):
            relevant.append((report, rows, lines))
    by_id = {f.id: f for _, f in facts}
    missing = "missing_period" if end is None or (not relevant and reviews) else "missing_tag"
    if not any(r.sha256 for r in reports):
        missing = "missing_source"
    missing_ref = {}
    if relevant:
        newest = max(r.filing.filed_date for r, _, _ in relevant)
        latest = [r for r in relevant if r[0].filing.filed_date == newest]
        if all(r.filing.accepted_at for r, _, _ in latest):
            accepted = max(r.filing.accepted_at for r, _, _ in latest)
            latest = [r for r in latest if r[0].filing.accepted_at == accepted]
        matched = [
            row for _, rows, _ in latest for row in rows if row["disposition"] == "superseded"
        ]
        values = {by_id[r["fact_id"]].value for r in matched}
        unresolved = any(
            not any(row["disposition"] == "superseded" for row in rows) for _, rows, _ in latest
        )
        if len(values) == 1 and not unresolved:
            selected = min(
                matched, key=lambda r: (TAGS[metric].index(by_id[r["fact_id"]].tag), r["fact_id"])
            )
            selected.update(disposition="selected", reason=None)
            for row in matched:
                if row is not selected:
                    row["reason"] = "equivalent_observation"
            for row in reviews:
                if row["disposition"] == "superseded" and by_id[row["fact_id"]].value not in values:
                    row["reason"] = "changed_comparative"
            missing = None
        else:
            report, _, lines = latest[0]
            missing_ref = {
                **next(iter(lines), {}),
                "filing_id": report.filing.id,
                "filing_artifact_id": report.source_version,
                "filing_sha256": report.sha256,
            }
            reasons = {r["reason"] for _, rows, _ in latest for r in rows}
            disagree = {
                by_id[r["fact_id"]].value
                for _, rows, _ in latest
                for r in rows
                if r["reason"] == "unreconciled_source"
                and by_id[r["fact_id"]].filing_context["whole_entity"]
            }
            if (
                len(values) > 1
                or len(disagree) > 1
                or (matched and unresolved)
                or "ambiguous_fact" in reasons
            ):
                missing = "ambiguous_fact"
                for row in matched:
                    row.update(disposition="conflict", reason=missing)
            elif (
                any(
                    not r.reviewed
                    or any(line["evidence_kind"] == "unverified_inline" for line in lines)
                    for r, _, lines in latest
                )
                or "unreconciled_source" in reasons
            ):
                missing = "unreconciled_source"
            elif "incompatible_unit" in reasons:
                missing = "incompatible_unit"
            elif "missing_period" in reasons:
                missing = "missing_period"
            else:
                missing = "missing_tag"
    if missing:
        reviews.append(
            dict(
                fact_id=None,
                filing_artifact_id=None,
                disposition="missing",
                reason=missing,
                statement_reference=missing_ref,
            )
        )
    return [
        dict(
            company_id=company_id,
            fiscal_year=year,
            metric=metric,
            period_start=start,
            period_end=end,
            **row,
        )
        for row in reviews
    ]
