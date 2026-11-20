import argparse
import hashlib
import json
import os
from datetime import date
from functools import partial
from pathlib import Path

from sqlalchemy import text, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db import BACKEND_DIR, get_engine
from app.embeddings import index_embeddings
from app.evaluate import CaseIssue, evaluate, selected_snapshot
from app.finance.mapping import FinanceError
from app.finance.reconcile import reconcile, reconcile_sec
from app.models import (
    Company,
    DocumentChunk,
    Filing,
    FilingSection,
    SnapshotCompany,
    SnapshotFiling,
    SourceSnapshot,
)
from app.sec.client import SecClient, SecError
from app.sec.discovery import DEFAULT_CUTOFF
from app.sec.ingest import run_ingest
from app.sec.parser import digest as text_digest


def seed_passages(session, manifest):
    for company in manifest["companies"].values():
        filing = company["filing"]
        passage = filing.get("passage")
        if passage is None:
            continue
        member = session.get(SnapshotFiling, (manifest["snapshot_id"], filing["id"]))
        member.parser_version = member.chunker_version = "fixture-v1"
        member.role = "fixture"
        content = passage["text"]
        checksum = text_digest(content)
        if session.get(FilingSection, passage["section_id"]) is None:
            session.add(
                FilingSection(
                    id=passage["section_id"],
                    filing_id=filing["id"],
                    parser_version="fixture-v1",
                    section_key=passage["section_id"],
                    label=passage["section"],
                    ordinal=0,
                    content=content,
                    sha256=checksum,
                )
            )
            session.flush()
        if session.get(DocumentChunk, passage["chunk_id"]) is None:
            session.add(
                DocumentChunk(
                    id=passage["chunk_id"],
                    section_id=passage["section_id"],
                    chunker_version="fixture-v1",
                    start_offset=0,
                    end_offset=len(content),
                    sha256=checksum,
                )
            )


def seed_source_fixture(session: Session, path: Path) -> str:
    manifest = json.loads(path.read_text(encoding="utf-8"))
    if manifest["dataset_mode"] != "fixture" or set(manifest["companies"]) != {"FXA", "FXB"}:
        raise ValueError("The M1 seed requires the fictional FXA and FXB fixture.")
    digest = hashlib.sha256(
        json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    snapshot_id = manifest["snapshot_id"]
    cutoff = date.fromisoformat(manifest["snapshot_date"])

    # Serialize fixture publication even when neither process can see a snapshot yet.
    session.execute(text("SELECT pg_advisory_xact_lock(hashtext('dealscope:fixture:publish'))"))
    snapshot = session.get(SourceSnapshot, snapshot_id)
    if snapshot is not None:
        if snapshot.dataset_mode != "fixture" or snapshot.manifest_digest != digest:
            raise ValueError("The fixture differs from the published snapshot with this ID.")
        seed_passages(session, manifest)
        return snapshot_id

    session.execute(
        update(SourceSnapshot)
        .where(SourceSnapshot.dataset_mode == "fixture", SourceSnapshot.active)
        .values(active=False)
    )
    session.add(
        SourceSnapshot(
            id=snapshot_id,
            dataset_mode="fixture",
            snapshot_date=cutoff,
            manifest_digest=digest,
            active=True,
        )
    )
    session.flush()
    for ticker, record in manifest["companies"].items():
        company_id = f"fixture-{ticker}"
        filing = record["filing"]
        filed_date = date.fromisoformat(filing["filed_date"])
        if filed_date > cutoff:
            raise ValueError("The fixture filing is later than the snapshot cutoff.")
        session.add(
            Company(id=company_id, dataset_mode="fixture", ticker=ticker, name=record["name"])
        )
        session.flush()
        session.add(
            Filing(
                id=filing["id"],
                company_id=company_id,
                fixture_source_id=filing["source_version_id"],
                form=filing["form"],
                fiscal_year=filing["fiscal_year"],
                period_end=date.fromisoformat(filing["period_end"]),
                filed_date=filed_date,
                parse_status="fixture",
            )
        )
        session.flush()
        session.add(SnapshotCompany(snapshot_id=snapshot_id, company_id=company_id))
        session.add(SnapshotFiling(snapshot_id=snapshot_id, filing_id=filing["id"]))
    session.flush()
    seed_passages(session, manifest)
    return snapshot_id


def seed_fixtures(session: Session, fixture_path: Path | None = None) -> str:
    path = fixture_path or Path(
        os.environ.get("FIXTURE_PATH", BACKEND_DIR.parent / "fixtures" / "demo.json")
    )
    parent = session.get(SourceSnapshot, seed_source_fixture(session, path))
    return reconcile(session, parent, path.parent / "finance")["snapshot_id"]


def main() -> None:
    parser = argparse.ArgumentParser(description="DealScope local data commands")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("seed-fixtures")
    index = commands.add_parser(
        "index-embeddings", help="Index an immutable snapshot using local MiniLM files"
    )
    index.add_argument("--snapshot", required=True)
    evaluation = commands.add_parser(
        "evaluate", help="Replay reviewed cases against their pinned sources"
    )
    evaluation.add_argument("--snapshot", required=True)
    evaluation.add_argument("--gold", type=Path, required=True)
    evaluation.add_argument(
        "--diagnostics",
        action="store_true",
        help="Replay draft workload and report actual rankers separately from reviewed quality",
    )
    evaluation.add_argument("--mode", choices=("all", "keyword", "vector", "hybrid"), default="all")
    evaluation.add_argument("--answer-mode", choices=("passages", "synthesize"), default="passages")
    finance = commands.add_parser(
        "reconcile", help="Reconcile annual metrics from retained SEC bytes"
    )
    finance.add_argument(
        "--snapshot", required=True, help="Published SEC manifest ID or active cutoff date"
    )
    ingest = commands.add_parser(
        "ingest-sec", help="Discover and freeze a batch of official SEC filings"
    )
    ingest.add_argument("--tickers", required=True, help="Comma-separated pilot tickers")
    ingest.add_argument("--fiscal-years", required=True, help="Comma-separated issuer fiscal years")
    ingest.add_argument("--as-of", type=date.fromisoformat, default=DEFAULT_CUTOFF)
    cache = ingest.add_mutually_exclusive_group()
    cache.add_argument(
        "--cache-only",
        action="store_true",
        help="Require existing job receipts and verified local bytes; never open HTTP",
    )
    cache.add_argument(
        "--refresh", action="store_true", help="Fetch new bytes and retain prior published versions"
    )
    args = parser.parse_args()
    if args.command in {"index-embeddings", "evaluate"}:
        try:
            with Session(get_engine()) as session, session.begin():
                snapshot = selected_snapshot(session, args.snapshot)
                if args.command == "index-embeddings":
                    result = index_embeddings(session, snapshot)
                else:
                    modes = ["keyword", "vector", "hybrid"] if args.mode == "all" else [args.mode]
                    result = evaluate(
                        session,
                        snapshot,
                        args.gold,
                        modes,
                        args.answer_mode,
                        diagnostics=args.diagnostics,
                    )
        except CaseIssue as exc:
            print(json.dumps({"event": "evaluation_case_invalid", "reason": str(exc)}))
            raise SystemExit(1) from None
        except (OSError, ValueError, SQLAlchemyError) as exc:
            print(json.dumps({"event": "evidence_command_failed", "reason": type(exc).__name__}))
            raise SystemExit(1) from None
        print(json.dumps(result))
        if result.get("status") == "embedding_unavailable":
            raise SystemExit(2)
        return
    if args.command == "reconcile":
        try:
            with Session(get_engine()) as session, session.begin():
                result = reconcile_sec(
                    session, args.snapshot, BACKEND_DIR.parent / "data" / "raw" / "sec"
                )
        except (FinanceError, SecError, OSError, SQLAlchemyError, KeyError, ValueError) as exc:
            code = (
                str(exc)
                if isinstance(exc, (FinanceError, SecError))
                else "storage_unavailable"
                if isinstance(exc, (OSError, SQLAlchemyError))
                else "invalid_source"
            )
            print(json.dumps({"event": "reconciliation_failed", "code": code}))
            raise SystemExit(1) from None
        print(json.dumps({"event": "reconciliation_committed", **result}))
        return
    if args.command == "ingest-sec":
        try:
            years = [int(year.strip()) for year in args.fiscal_years.split(",")]
        except ValueError:
            ingest.error("--fiscal-years requires comma-separated integers")
        try:
            result = run_ingest(
                get_engine(),
                [ticker.strip().upper() for ticker in args.tickers.split(",")],
                years,
                args.as_of,
                BACKEND_DIR.parent / "data",
                refresh=args.refresh,
                client_factory=partial(SecClient, cache_only=True)
                if args.cache_only
                else SecClient,
            )
        except (SecError, SQLAlchemyError, OSError) as exc:
            code = exc.code if isinstance(exc, SecError) else "storage_unavailable"
            print(json.dumps({"event": "sec_ingest_failed", "code": code}))
            raise SystemExit(1) from None
        print(
            json.dumps(
                {
                    k: result[k]
                    for k in ("job_id", "status", "active_snapshot_id", "counts", "errors")
                }
            )
        )
        if result["status"] != "committed":
            raise SystemExit(1)
        return
    with Session(get_engine()) as session, session.begin():
        snapshot_id = seed_fixtures(session)
    print(
        json.dumps(
            {
                "event": "fixture_seed_committed",
                "dataset_mode": "fixture",
                "snapshot_id": snapshot_id,
            }
        )
    )


if __name__ == "__main__":
    main()
