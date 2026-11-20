import json
import os
import tempfile
from datetime import UTC, date, datetime
from pathlib import Path
from uuid import uuid4

from sqlalchemy import func, insert, select, text, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.models import (
    Company,
    DocumentChunk,
    Filing,
    FilingSection,
    IngestionJob,
    SnapshotArtifact,
    SnapshotCompany,
    SnapshotFiling,
    SourceArtifact,
    SourceSnapshot,
)
from app.sec.client import SecClient, SecError
from app.sec.discovery import (
    COHORT,
    DATA,
    DEFAULT_CUTOFF,
    TICKERS_URL,
    companyfacts,
    discover,
    tickers,
)
from app.sec.parser import CHUNKER, PARSER, digest, parse_filing, spans, stable_id

LOCK_NAME = "dealscope:sec:ingest"


def write_profile(root, profile):
    root.mkdir(parents=True, exist_ok=True)
    path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=root, suffix=".part", delete=False
        ) as f:
            path = Path(f.name)
            json.dump(profile, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(path, root / "data_profile.json")
    finally:
        if path is not None:
            path.unlink(missing_ok=True)


def save_passages(session, filing_id, artifact_id, sections):
    chunk_ids = []
    for ordinal, (key, label, content) in enumerate(sections):
        text_hash = digest(content)
        section_id = stable_id(filing_id, artifact_id, PARSER, key, text_hash)
        stored = session.get(FilingSection, section_id)
        if stored is None:
            session.add(
                FilingSection(
                    id=section_id,
                    filing_id=filing_id,
                    artifact_id=artifact_id,
                    parser_version=PARSER,
                    section_key=key,
                    label=label,
                    ordinal=ordinal,
                    content=content,
                    sha256=text_hash,
                )
            )
            session.flush()
        elif stored.content != content or stored.sha256 != text_hash or stored.label != label:
            raise SecError("stored_passage_mismatch")
        chunks = []
        for start, end in spans(content):
            excerpt = content[start:end]
            if not excerpt or not (0 <= start < end <= len(content)):
                raise SecError("invalid_coordinates")
            chunk_id = stable_id(section_id, CHUNKER, start, end)
            chunk_ids.append(chunk_id)
            chunks.append(
                dict(
                    id=chunk_id,
                    section_id=section_id,
                    chunker_version=CHUNKER,
                    start_offset=start,
                    end_offset=end,
                    sha256=digest(excerpt),
                )
            )
        if stored is not None:
            previous = session.execute(
                select(
                    DocumentChunk.id,
                    DocumentChunk.start_offset,
                    DocumentChunk.end_offset,
                    DocumentChunk.sha256,
                )
                .where(
                    DocumentChunk.section_id == section_id, DocumentChunk.chunker_version == CHUNKER
                )
                .order_by(DocumentChunk.start_offset)
            ).all()
            if previous:
                if previous != [
                    (c["id"], c["start_offset"], c["end_offset"], c["sha256"]) for c in chunks
                ]:
                    raise SecError("stored_passage_mismatch")
                continue
        session.execute(insert(DocumentChunk), chunks)
    return chunk_ids


def stage_filing(session, annual, company, receipt, sections, stats, original_id):
    existing = session.get(Filing, annual.id)
    metadata = dict(
        company_id=company.id,
        accession=annual.accession,
        canonical_url=annual.url,
        form=annual.form,
        fiscal_year=annual.year,
        period_end=annual.period,
        filed_date=annual.filed,
        accepted_at=annual.accepted,
        original_filing_id=original_id,
    )
    if existing is None:
        session.add(
            Filing(
                id=annual.id,
                parse_status="parsed",
                retrieved_at=datetime.fromisoformat(receipt["retrieved_at"]),
                **metadata,
            )
        )
        session.flush()
    elif any(getattr(existing, k) != value for k, value in metadata.items()):
        raise SecError("filing_metadata_changed")
    ids = save_passages(session, annual.id, receipt["id"], sections)
    return dict(
        stats,
        filing_id=annual.id,
        accession=annual.accession,
        period_end=annual.period.isoformat(),
        canonical_url=annual.url,
        source_version_id=receipt["id"],
        form=annual.form,
        chunks=len(ids),
        chunk_ids_sha256=stable_id(*ids),
        parser_version=PARSER,
        chunker_version=CHUNKER,
        sample={"chunk_id": ids[0]},
    )


def active_id(session):
    return session.scalar(
        select(SourceSnapshot.id).where(SourceSnapshot.dataset_mode == "sec", SourceSnapshot.active)
    )


def publish(session, profile, members):
    requested = {(t["ticker"], t["fiscal_year"]) for t in profile["requested_targets"]}
    originals = [(f["ticker"], f["fiscal_year"]) for f in profile["parse"] if f["form"] == "10-K"]
    if set(originals) != requested or len(originals) != len(requested):
        raise SecError("incomplete_batch")
    artifacts = sorted({r["id"] for r in profile["artifacts"]})
    manifest = stable_id(
        "sec",
        profile["as_of"],
        PARSER,
        CHUNKER,
        profile["requested_targets"],
        artifacts,
        sorted(members),
        None,
    )
    snapshot_id = f"sec-{manifest}"
    existing = session.get(SourceSnapshot, snapshot_id)
    if existing is not None and not existing.active:
        successor = session.scalar(
            select(SourceSnapshot.id).where(
                SourceSnapshot.dataset_mode == "sec",
                SourceSnapshot.active,
                SourceSnapshot.coverage["source_snapshot_id"].astext == snapshot_id,
            )
        )
        if successor is not None:
            return successor
    if existing is None or not existing.active:
        session.execute(
            update(SourceSnapshot)
            .where(SourceSnapshot.dataset_mode == "sec", SourceSnapshot.active)
            .values(active=False)
        )
    if existing is None:
        session.add(
            SourceSnapshot(
                id=snapshot_id,
                dataset_mode="sec",
                manifest_digest=manifest,
                snapshot_date=date.fromisoformat(profile["as_of"]),
                parser_version=PARSER,
                chunker_version=CHUNKER,
                active=True,
                coverage={
                    "requested": profile["requested_targets"],
                    "originals": profile["counts"]["originals"],
                },
            )
        )
        session.flush()
        for company_id in sorted({m[0] for m in members}):
            session.add(SnapshotCompany(snapshot_id=snapshot_id, company_id=company_id))
        for artifact_id in artifacts:
            session.add(SnapshotArtifact(snapshot_id=snapshot_id, artifact_id=artifact_id))
        for _, filing_id, artifact_id, role in members:
            session.add(
                SnapshotFiling(
                    snapshot_id=snapshot_id,
                    filing_id=filing_id,
                    artifact_id=artifact_id,
                    parser_version=PARSER,
                    chunker_version=CHUNKER,
                    role=role,
                )
            )
    else:
        existing.active = True
    return snapshot_id


def checkpoint(session, job, profile):
    job.profile = profile
    flag_modified(job, "profile")
    job.state = profile["status"]
    session.commit()


def acquire(session, job, profile, client, wanted, years, cutoff, refresh, context):
    pinned = {}
    if not refresh:
        # Prefer this exact request's pinned bytes, then other receipts at the same cutoff.
        # ponytail: the pilot reads job receipts directly. Index by URL if the job history grows.
        exact = IngestionJob.profile["requested_targets"] == profile["requested_targets"]
        previous = session.execute(
            select(IngestionJob.state, IngestionJob.profile, exact)
            .where(
                IngestionJob.id != job.id,
                IngestionJob.profile["as_of"].astext == cutoff.isoformat(),
            )
            .order_by(exact.desc(), IngestionJob.started_at.desc())
        )
        for state, old, same_request in previous:
            for entry in old["artifacts"]:
                if entry.get("id"):
                    pinned.setdefault(entry["url"], entry)
            if same_request and state == "committed":
                break
    targets = {(t["ticker"], t["fiscal_year"]): t for t in profile["targets"]}

    def get(role, url, validator):
        context.update(source_role=role, url=url, stage="fetching")
        try:
            value, receipt = client.fetch(url, validator, pinned.get(url))
        except SecError as exc:
            profile["artifacts"].append(
                dict(
                    id=None,
                    role=role,
                    url=url,
                    retrieved_at=None,
                    http_status=exc.http_status,
                    source_bytes=exc.source_bytes,
                    sha256=None,
                    cache_hit=False,
                    attempts=exc.attempts,
                    reason=exc.code,
                )
            )
            raise
        aid = stable_id(url, receipt["sha256"])
        receipt.update(id=aid, role=role, cache_path=f"raw/sec/{receipt['sha256']}")
        if session.get(SourceArtifact, aid) is None:
            fields = {
                k: receipt[k]
                for k in (
                    "id",
                    "role",
                    "url",
                    "sha256",
                    "source_bytes",
                    "http_status",
                    "content_type",
                    "etag",
                    "last_modified",
                )
            }
            session.add(
                SourceArtifact(
                    **fields, retrieved_at=datetime.fromisoformat(receipt["retrieved_at"])
                )
            )
        profile["artifacts"].append(receipt)
        profile["counts"]["http_attempts"] += receipt["attempts"]
        checkpoint(session, job, profile)
        return value, receipt

    names, _ = get("ticker_mapping", TICKERS_URL, lambda b: tickers(b, wanted))
    pending = []
    for ticker in wanted:
        cik = COHORT[ticker]
        context.update(ticker=ticker, fiscal_year=None)
        records = discover(get, cik, years, cutoff)
        for record in records:
            if record.form == "10-K":
                targets[ticker, record.year].update(
                    accession=record.accession,
                    form=record.form,
                    filed_date=record.filed.isoformat(),
                    period_end=record.period.isoformat(),
                    last_completed_stage="discovered",
                )
        get(
            "companyfacts",
            f"{DATA}/api/xbrl/companyfacts/CIK{cik}.json",
            lambda b: companyfacts(b, cik),
        )
        profile["counts"]["companyfacts"] += 1
        pending.extend((ticker, record) for record in records)
    profile["status"] = "parsing"
    checkpoint(session, job, profile)
    members = []
    originals = {}
    for ticker, annual in pending:
        context.update(ticker=ticker, fiscal_year=annual.year)

        def parse(body):
            context["stage"] = "parsing"
            return parse_filing(body, annual)

        (sections, stats), receipt = get("filing_html", annual.url, parse)
        targets[ticker, annual.year]["last_completed_stage"] = "fetched"
        company_id = f"sec-{annual.cik}"
        company = session.get(Company, company_id)
        if company is None:
            company = Company(
                id=company_id, dataset_mode="sec", ticker=ticker, name=names[ticker], cik=annual.cik
            )
            session.add(company)
            session.flush()
        if company.dataset_mode != "sec" or company.cik != annual.cik or company.ticker != ticker:
            raise SecError("cik_mismatch")
        original_id = None
        if annual.form == "10-K":
            originals[ticker, annual.year] = annual.id
            role = "original"
        else:
            original_id = originals[ticker, annual.year]
            role = "amendment"
        report = stage_filing(session, annual, company, receipt, sections, stats, original_id)
        report.update(
            ticker=ticker,
            fiscal_year=annual.year,
            cik=annual.cik,
            filed_date=annual.filed.isoformat(),
            original_filing_id=original_id,
        )
        profile["parse"].append(report)
        profile["counts"][role + "s"] += 1
        profile["counts"]["chunks"] += report["chunks"]
        target = targets[ticker, annual.year]
        target.update(last_completed_stage="parsed", outcome="validated")
        if role == "original":
            target["parse"] = {k: report[k] for k in ("sections", "words", "chunks")}
        members.append((company_id, annual.id, receipt["id"], role))
        checkpoint(session, job, profile)
    context.update(stage="publishing", ticker=None, fiscal_year=None, source_role=None, url=None)
    return publish(session, profile, members)


def finish(session, job, profile):
    job.finished_at = datetime.now(UTC)
    profile["run_finished_at"] = job.finished_at.isoformat()
    profile["counts"]["unique_source_bytes"] = sum(
        {a["sha256"]: a["source_bytes"] for a in profile["artifacts"] if a.get("id")}.values()
    )
    checkpoint(session, job, profile)


def initial_profile(wanted, years, cutoff):
    requested = [{"ticker": t, "fiscal_year": y} for t in wanted for y in years]
    return dict(
        job_id=uuid4().hex,
        dataset_mode="sec",
        as_of=cutoff.isoformat(),
        status="queued",
        run_started_at=datetime.now(UTC).isoformat(),
        run_finished_at=None,
        active_snapshot_id=None,
        requested_targets=requested,
        targets=[
            dict(
                t,
                cik=COHORT[t["ticker"]],
                form=None,
                accession=None,
                filed_date=None,
                period_end=None,
                parse=None,
                last_completed_stage=None,
                outcome="pending",
            )
            for t in requested
        ],
        artifacts=[],
        parse=[],
        errors=[],
        counts=dict(originals=0, amendments=0, companyfacts=0, chunks=0, http_attempts=0),
    )


def run_ingest(engine, wanted, years, cutoff, root, *, client_factory=SecClient, refresh=False):
    wanted, years = sorted(set(wanted)), sorted(set(years))
    if (
        not wanted
        or set(wanted) - COHORT.keys()
        or not years
        or set(years) - {2024, 2025}
        or cutoff > DEFAULT_CUTOFF
    ):
        raise SecError("invalid_targets")
    root = Path(root)
    profile = initial_profile(wanted, years, cutoff)
    try:
        with engine.connect() as connection:
            if not connection.scalar(
                text("SELECT pg_try_advisory_lock(hashtext(:key))"), {"key": LOCK_NAME}
            ):
                raise SecError("ingest_busy", retryable=True)
            connection.commit()
            try:
                with Session(bind=connection, expire_on_commit=False) as session:
                    return locked_run(
                        session, profile, wanted, years, cutoff, root, client_factory, refresh
                    )
            finally:
                connection.rollback()
                connection.execute(
                    text("SELECT pg_advisory_unlock(hashtext(:key))"), {"key": LOCK_NAME}
                )
                connection.commit()
    except SQLAlchemyError:
        # With an unreachable database neither the publication outcome nor the active pointer can be certified.
        profile.update(
            status="failed",
            run_finished_at=datetime.now(UTC).isoformat(),
            active_snapshot_id=None,
            active_snapshot_reason="database_unavailable",
            publication_outcome="unverified",
        )
        profile["errors"] = [
            {"stage": "database", "code": "database_unavailable", "retryable": True}
        ]
        for target in profile["targets"]:
            target.update(outcome="unverified", reason="database_unavailable")
        write_profile(root, profile)
        return profile


def locked_run(session, profile, wanted, years, cutoff, root, client_factory, refresh):
    profile["active_snapshot_id"] = active_id(session)
    for abandoned in session.scalars(
        select(IngestionJob).where(IngestionJob.state.in_(["queued", "fetching", "parsing"]))
    ):
        old = abandoned.profile
        old["errors"] = [{"code": "interrupted", "stage": abandoned.state, "retryable": True}]
        old.update(status="failed", active_snapshot_id=profile["active_snapshot_id"])
        for target in old["targets"]:
            if target["outcome"] == "pending":
                target.update(outcome="unverified", reason="interrupted")
        finish(session, abandoned, old)
    job = IngestionJob(
        id=profile["job_id"],
        state="queued",
        started_at=datetime.fromisoformat(profile["run_started_at"]),
        profile=profile,
    )
    session.add(job)
    checkpoint(session, job, profile)
    context = dict(stage="configuration", ticker=None, fiscal_year=None, source_role=None, url=None)
    try:
        with client_factory(root, os.environ.get("SEC_USER_AGENT")) as client:
            cooldown = session.scalar(select(func.max(IngestionJob.retry_at)))
            if cooldown and cooldown > datetime.now(UTC):
                raise SecError("sec_throttled", retryable=True, retry_at=cooldown)
            profile["status"] = "fetching"
            checkpoint(session, job, profile)
            snapshot_id = acquire(
                session, job, profile, client, wanted, years, cutoff, refresh, context
            )
        profile.update(status="committed", active_snapshot_id=snapshot_id)
        job.snapshot_id = snapshot_id
        for t in profile["targets"]:
            t["outcome"] = "committed"
        for filing in profile["parse"]:
            filing["sample"]["href"] = (
                f"/api/v1/filings/{filing['filing_id']}/sources/"
                f"{filing['sample']['chunk_id']}?snapshot_id={snapshot_id}"
            )
        finish(session, job, profile)
    except (SecError, SQLAlchemyError, OSError, KeyboardInterrupt) as exc:
        session.rollback()
        if isinstance(exc, SecError):
            failure = exc
        elif isinstance(exc, KeyboardInterrupt):
            failure = SecError("interrupted", retryable=True)
        else:
            failure = SecError("storage_failure", retryable=True)
        if getattr(failure, "fiscal_year", None):
            context["fiscal_year"] = failure.fiscal_year
        profile["errors"] = [
            dict(
                context,
                code=failure.code,
                attempts=failure.attempts,
                http_status=failure.http_status,
                source_bytes=failure.source_bytes,
                retryable=failure.retryable,
                retry_at=failure.retry_at.isoformat() if failure.retry_at else None,
            )
        ]
        profile["counts"]["http_attempts"] += failure.attempts
        if failure.parse_diagnostics is not None:
            profile["errors"][0]["parse_diagnostics"] = failure.parse_diagnostics
        profile.update(status="failed", active_snapshot_id=active_id(session))
        for filing in profile["parse"]:
            filing["sample"].pop("href", None)
        for t in profile["targets"]:
            if t["outcome"] != "validated":
                t.update(
                    outcome="unverified",
                    reason=failure.code
                    if (
                        context["ticker"] in (None, t["ticker"])
                        and context["fiscal_year"] in (None, t["fiscal_year"])
                    )
                    else "batch_incomplete",
                )
        job.snapshot_id = None
        job.retry_at = failure.retry_at
        finish(session, job, profile)
        if failure.code == "interrupted":
            write_profile(root, profile)
            raise KeyboardInterrupt from exc
    write_profile(root, profile)
    return profile
