"""Replay the retained corpus offline. DATABASE_URL must name a private M6 clone on loopback."""

import hashlib
import json
import os
import re
import shutil
import socket
import tempfile
import threading
import time
from datetime import UTC, date, datetime
from functools import partial
from http.client import HTTPConnection
from pathlib import Path

import uvicorn
from sqlalchemy import select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.db import get_engine
from app.evaluate import GoldCase, latency
from app.main import app
from app.models import SourceSnapshot
from app.sec.client import SecClient
from app.sec.ingest import run_ingest

SEC = "sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361"
ROOT = Path(__file__).resolve().parents[2]
API = "/api/v1"
TICKERS = ["AIT", "FAST", "GWW", "MSM"]


def request(port, path, body=None, expected=200):
    assert path.startswith(API + "/")
    conn = HTTPConnection("127.0.0.1", port, timeout=60)
    try:
        conn.request(
            "POST" if body else "GET",
            path,
            json.dumps(body) if body else None,
            {"Content-Type": "application/json"} if body else {},
        )
        response = conn.getresponse()
        assert response.status == expected and response.getheader("X-Request-ID"), (
            path,
            response.status,
        )
        return json.loads(response.read())
    finally:
        conn.close()


def signature(profile):
    evidence = [
        sorted((a["url"], a["sha256"]) for a in profile["artifacts"]),
        sorted((f["accession"], f["chunk_ids_sha256"]) for f in profile["parse"]),
    ]
    return hashlib.sha256(json.dumps(evidence).encode()).hexdigest()


def ingestion(engine, temp):
    original = json.loads((ROOT / "data/data_profile.json").read_bytes())
    assert original["status"] == "committed" and original["counts"]["originals"] == 8
    raw = temp / "raw/sec"
    raw.mkdir(parents=True)
    for a in original["artifacts"]:
        h = a["sha256"]
        assert re.fullmatch("[a-f0-9]{64}", h)
        shutil.copyfile(ROOT / "data/raw/sec" / h, raw / h)
    records = []
    for _ in range(2):
        r = run_ingest(
            engine,
            TICKERS,
            [2024, 2025],
            date(2026, 11, 20),
            temp,
            client_factory=partial(SecClient, cache_only=True),
        )
        assert r["status"] == "committed" and r["active_snapshot_id"] == SEC, r["errors"]
        assert r["counts"]["http_attempts"] == 0 and all(a["cache_hit"] for a in r["artifacts"])
        assert signature(r) == signature(original)
        records.append(
            {
                "counts": r["counts"],
                "source_signature": signature(r),
                "active": r["active_snapshot_id"],
            }
        )
    return records


def readers():
    for port, identity in ((8000, "fx-v1"), (5173, "fx-v1"), (8001, SEC), (5174, SEC)):
        assert request(port, API + "/companies")["snapshot_id"] == identity
    fx = API + "/filings/fxa-f25/sources/fxa-item1-p1?snapshot_id=fx-v1"
    assert request(8000, fx)["excerpt"] == "The fixture company holds spare parts."
    request(8001, fx, expected=404)
    count = pairs = 0
    for ticker in TICKERS:
        register = request(8001, API + "/risks?company=" + ticker)
        assert register["snapshot_id"] == SEC and len(register["items"]) == 8
        for item in register["items"]:
            pairs += item["wording_change"] is not None
            for period in item["periods"]:
                for ref in period["citations"]:
                    replay = request(8001, ref["href"])
                    assert all(replay[k] == ref[k] for k in replay)
                    assert (
                        replay["ticker"] == ticker
                        and replay["fiscal_year"] == period["fiscal_year"]
                    )
                    start, end = (
                        ref["quote_start"] - replay["start_offset"],
                        ref["quote_end"] - replay["start_offset"],
                    )
                    assert (
                        0 <= start < end <= len(replay["excerpt"])
                        and replay["excerpt"][start:end] == ref["quote"]
                    )
                    count += 1
    return {
        "native_ports": [8000, 5173, 8001, 5174],
        "risk_citations": count,
        "comparable_wording_pairs": pairs,
    }


def http_workload(port, cases):
    started_at = datetime.now(UTC).isoformat()
    times = []
    cited = 0
    distinct = set()
    by_case = []
    for case in cases:
        started = time.perf_counter()
        result = request(port, API + "/questions", case.request("keyword", "passages").model_dump())
        elapsed = (time.perf_counter() - started) * 1000
        assert result["snapshot_id"] == SEC and result["retrieval_mode_used"] == "keyword"
        times.append(elapsed)
        by_case.append({"id": case.id, "elapsed_ms": round(elapsed, 3), "status": result["status"]})
        for passage in result["sources"]:
            replay = request(8001, passage["href"])
            assert all(replay[k] == passage[k] for k in replay)
            cited += 1
            distinct.add(passage["href"])
    finished_at = datetime.now(UTC).isoformat()
    assert distinct
    request(8000, sorted(distinct)[0], expected=404)
    synth = request(port, API + "/questions", cases[0].request("hybrid", "synthesize").model_dump())
    assert (
        synth["synthesis_status"] == "unavailable"
        and "provider_disabled" in synth["warnings"]
        and not synth["claims"]
    )
    return dict(
        started_at=started_at,
        finished_at=finished_at,
        n=len(times),
        requested_mode="keyword",
        effective_mode="keyword",
        http_latency=latency(times),
        replayed=cited,
        distinct_urls=len(distinct),
        cases=by_case,
        synthesis_probe={
            k: synth[k] for k in ("status", "synthesis_status", "retrieval_mode_used", "warnings")
        },
    )


def main():
    url = make_url(os.environ["DATABASE_URL"])
    if (
        url.host not in {"127.0.0.1", "localhost"}
        or not re.fullmatch(r"dealscope_m6_[a-f0-9]{32}", url.database or "")
        or os.getenv("DATASET_MODE") != "sec"
        or os.getenv("SYNTHESIS_ENABLED") != "0"
    ):
        raise SystemExit(
            "Use a disposable M6 database on loopback, DATASET_MODE=sec and SYNTHESIS_ENABLED=0."
        )
    engine = get_engine()
    with Session(engine) as s:
        assert (
            s.scalar(
                select(SourceSnapshot.id).where(
                    SourceSnapshot.active, SourceSnapshot.dataset_mode == "sec"
                )
            )
            == SEC
        )
    packet = ROOT / "eval/gold.draft.jsonl"
    cases = [GoldCase.model_validate_json(line) for line in packet.read_bytes().splitlines()]
    report = dict(
        snapshot_id=SEC, case_sha256=hashlib.sha256(packet.read_bytes()).hexdigest(), **readers()
    )
    with tempfile.TemporaryDirectory(prefix="dealscope-m6-") as tmp:
        report["ingestion"] = ingestion(engine, Path(tmp))
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(app, log_level="warning", access_log=False))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        try:
            deadline = time.monotonic() + 10
            while not server.started:
                if not thread.is_alive() or time.monotonic() > deadline:
                    raise RuntimeError("Temporary SEC API failed to start")
                time.sleep(0.02)
            report["http"] = http_workload(listener.getsockname()[1], cases)
        finally:
            server.should_exit = True
            thread.join(timeout=15)
            assert not thread.is_alive()
    print(json.dumps(report))


if __name__ == "__main__":
    main()
