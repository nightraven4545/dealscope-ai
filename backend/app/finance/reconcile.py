"""Offline publication from exact M2 memberships. The caller owns the transaction."""

import hashlib
import json
from datetime import date
from decimal import Decimal

from sqlalchemy import insert, literal, select, text, update
from sqlalchemy.orm import Session

from app.finance.mapping import TABLES, TAGS, VERSION, YEARS, FinanceError
from app.finance.selection import Report, eligible, issuer_period, observations, select_cell
from app.finance.statements import statement_lines
from app.models import (
    Company,
    FactReconciliation,
    Filing,
    FinancialFact,
    SnapshotArtifact,
    SnapshotCompany,
    SnapshotFiling,
    SourceArtifact,
    SourceSnapshot,
)
from app.sec.client import retained_bytes
from app.sec.discovery import DATA
from app.sec.ingest import LOCK_NAME
from app.sec.parser import stable_id


def source_snapshot(session, selector):
    try:
        cutoff = date.fromisoformat(selector)
    except ValueError:
        snapshot = session.get(SourceSnapshot, selector)
    else:
        snapshot = session.scalar(
            select(SourceSnapshot).where(
                SourceSnapshot.dataset_mode == "sec",
                SourceSnapshot.active,
                SourceSnapshot.snapshot_date == cutoff,
            )
        )
    if not snapshot or snapshot.dataset_mode != "sec":
        raise FinanceError("sec_snapshot_unavailable")
    if snapshot.mapping_version:
        snapshot = session.get(SourceSnapshot, snapshot.coverage["source_snapshot_id"])
    return snapshot


def archived_sources(session, base, raw):
    artifacts = session.scalars(
        select(SourceArtifact).join(SnapshotArtifact).where(SnapshotArtifact.snapshot_id == base.id)
    ).all()
    blobs = {}
    for artifact in artifacts:
        body = retained_bytes(raw, artifact.sha256, artifact.source_bytes)
        if artifact.role in ("companyfacts", "filing_html"):
            blobs[artifact.url] = (artifact, body)
    return blobs


def sec_inputs(company, memberships, blobs):
    reports = []
    for filing, member in memberships:
        source = blobs.get(filing.canonical_url)
        if not source or source[0].role != "filing_html" or source[0].id != member.artifact_id:
            raise FinanceError("filing_receipt_missing")
        artifact, body = source
        layout = TABLES.get(artifact.sha256)
        lines = statement_lines(body, company.cik, layout) if layout else []
        reports.append(
            Report(filing, artifact.id, artifact.id, artifact.sha256, lines, layout is not None)
        )
    source = blobs.get(f"{DATA}/api/xbrl/companyfacts/CIK{company.cik}.json")
    if not source or source[0].role != "companyfacts":
        raise FinanceError("companyfacts_receipt_missing")
    artifact, body = source
    facts = observations(
        json.loads(body, parse_float=Decimal), company, reports, artifact.id, artifact.sha256
    )
    return reports, facts


def fixture_inputs(company, memberships, directory):
    if company.ticker == "FXB":
        return [Report(f, None, f.fixture_source_id, "", []) for f, _ in memberships], []
    (filing,) = [f for f, _ in memberships if f.fixture_source_id == "fxa-v1"]
    body = (directory / "annual_cases.json").read_bytes()
    html = (directory / "annual_statements.xhtml").read_bytes()
    report = Report(
        filing,
        None,
        "fixture/finance/annual_statements.xhtml",
        hashlib.sha256(html).hexdigest(),
        statement_lines(html, "FXA", (0, 1, 2)),
    )
    facts = observations(
        json.loads(body, parse_float=Decimal),
        company,
        [report],
        None,
        hashlib.sha256(body).hexdigest(),
    )
    return [report], facts


def copy_members(session, table, base_id, new_id):
    names = [c.name for c in table.__table__.columns if c.name != "snapshot_id"]
    rows = select(literal(new_id), *(getattr(table, name) for name in names)).where(
        table.snapshot_id == base_id
    )
    session.execute(insert(table).from_select(["snapshot_id", *names], rows))


def publish(session, base, all_facts, reviews):
    ordered = sorted(
        reviews, key=lambda r: (r["company_id"], r["fiscal_year"], r["metric"], r["fact_id"] or "")
    )
    receipt_digest = hashlib.sha256(
        json.dumps(ordered, default=date.isoformat, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    manifest = stable_id(base.id, VERSION, receipt_digest)
    new_id = f"{base.dataset_mode}-{manifest}"
    existing = session.get(SourceSnapshot, new_id)
    if not existing or not existing.active:
        session.execute(
            update(SourceSnapshot)
            .where(SourceSnapshot.dataset_mode == base.dataset_mode, SourceSnapshot.active)
            .values(active=False)
        )
    if existing:
        existing.active = True
    else:
        session.add(
            SourceSnapshot(
                id=new_id,
                dataset_mode=base.dataset_mode,
                snapshot_date=base.snapshot_date,
                manifest_digest=manifest,
                active=True,
                parser_version=base.parser_version,
                chunker_version=base.chunker_version,
                mapping_version=VERSION,
                coverage={
                    **(base.coverage or {}),
                    "source_snapshot_id": base.id,
                    "receipt_digest": receipt_digest,
                },
            )
        )
        session.flush()
        for table in (SnapshotCompany, SnapshotFiling, SnapshotArtifact):
            copy_members(session, table, base.id, new_id)
        if all_facts:
            known = set(
                session.scalars(
                    select(FinancialFact.id).where(FinancialFact.id.in_([f.id for f in all_facts]))
                )
            )
            session.add_all(f for f in all_facts if f.id not in known)
            session.flush()
        if ordered:
            session.execute(
                insert(FactReconciliation), [dict(snapshot_id=new_id, **r) for r in ordered]
            )
    return dict(
        source_snapshot_id=base.id,
        snapshot_id=new_id,
        mapping_version=VERSION,
        receipt_digest=receipt_digest,
        reused=existing is not None,
        reviewed_observations=len(all_facts),
        selected=sum(r["disposition"] == "selected" for r in reviews),
        missing=sum(r["disposition"] == "missing" for r in reviews),
    )


def reconcile(session: Session, base: SourceSnapshot, directory):
    companies = session.scalars(
        select(Company)
        .join(SnapshotCompany)
        .where(SnapshotCompany.snapshot_id == base.id)
        .order_by(Company.ticker)
    ).all()
    members = session.execute(
        select(Filing, SnapshotFiling)
        .join(SnapshotFiling)
        .where(SnapshotFiling.snapshot_id == base.id)
    ).all()
    fixture = base.dataset_mode == "fixture"
    blobs = {} if fixture else archived_sources(session, base, directory)
    reviews, all_facts = [], []
    for company in companies:
        if company.dataset_mode != base.dataset_mode:
            raise FinanceError("snapshot_membership_mismatch")
        originals = {
            f.id: f
            for f, _ in members
            if f.company_id == company.id
            and f.form == "10-K"
            and eligible(f, base.snapshot_date, {})
        }
        filings = [
            (f, m)
            for f, m in members
            if f.company_id == company.id and eligible(f, base.snapshot_date, originals, fixture)
        ]
        reports, facts = (
            fixture_inputs(company, filings, directory)
            if fixture
            else sec_inputs(company, filings, blobs)
        )
        all_facts.extend(f for _, f in facts)
        for year in YEARS:
            period = issuer_period(year, reports)
            for metric in TAGS:
                reviews.extend(select_cell(company.id, year, metric, period, reports, facts))
    return publish(session, base, all_facts, reviews)


def reconcile_sec(session, selector, directory):
    if not session.scalar(
        text("SELECT pg_try_advisory_xact_lock(hashtext(:key))"), {"key": LOCK_NAME}
    ):
        raise FinanceError("sec_publication_busy")
    return reconcile(session, source_snapshot(session, selector), directory)
