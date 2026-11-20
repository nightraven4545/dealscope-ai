"""All SEC requests in these tests go through the in-memory fixture transport."""

import gzip
import hashlib
import json
import socket
import sys
from datetime import UTC, date, datetime
from email.utils import format_datetime
from pathlib import Path

import httpx2 as http
import pytest
from conftest import migrate
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.orm import Session

from app import cli, main
from app.cli import seed_fixtures
from app.models import DocumentChunk, Filing, IngestionJob, SourceSnapshot
from app.sec import client as sec_client
from app.sec.client import SecClient, SecError, retry_delay, validate_url
from app.sec.discovery import COHORT, TICKERS_URL, annuals, companyfacts, tickers
from app.sec.ingest import LOCK_NAME, run_ingest
from app.sec.parser import CHUNK_LIMIT, parse_filing, spans

FIX = Path(__file__).resolve().parents[2] / "fixtures" / "sec"
CONTACT = "DealScope fixture operator (test@offline-fixture.unit)"
CUTOFF = date(2026, 11, 20)
API = "/api/v1"


class Wire:
    def __init__(self):
        self.now = 0.0
        self.calls = []
        self.overrides = {}

    def sleep(self, seconds):
        self.now += seconds

    def handle(self, request):
        path = request.url.path
        self.calls.append((path, self.now))
        assert request.headers["User-Agent"] == CONTACT
        if path in self.overrides:
            return self.overrides[path](request)
        if path == "/files/company_tickers.json":
            name = "tickers.json"
        elif path.endswith("-submissions-001.json"):
            name = "history.json"
        elif path.startswith("/submissions/") and path.endswith("0000815556.json"):
            name = "submissions.json"
        elif path.startswith("/api/xbrl/companyfacts/") and path.endswith("0000815556.json"):
            name = "companyfacts.json"
        elif path.startswith("/Archives/") and path.split("/")[-1] in {
            "fixture-annual.htm",
            "fixture-older.htm",
            "fixture-amendment.htm",
        }:
            body = (FIX / "filing.htm").read_bytes()
            if not path.endswith("fixture-annual.htm"):
                body = body.replace(b"2025", b"2024")
            if path.endswith("fixture-amendment.htm"):
                body = body.replace(b"10-K", b"10-K/A")
            return http.Response(200, content=body, headers={"Content-Type": "text/html"})
        else:
            raise AssertionError(f"Unexpected fixture path {path}")
        return http.Response(
            200, content=(FIX / name).read_bytes(), headers={"Content-Type": "application/json"}
        )

    def client(self, root, contact):
        return SecClient(
            root,
            contact,
            transport=http.MockTransport(self.handle),
            clock=lambda: self.now,
            sleep=self.sleep,
        )


@pytest.fixture
def pilot(empty_database, tmp_path, monkeypatch):
    migrate(empty_database)
    monkeypatch.setenv("SEC_USER_AGENT", CONTACT)
    wire = Wire()

    def run(years=(2025,), tickers=("FAST",), **options):
        return run_ingest(
            empty_database, tickers, years, CUTOFF, tmp_path, client_factory=wire.client, **options
        )

    return run, wire


@pytest.mark.parametrize(
    "url",
    [
        "http://www.sec.gov/files/company_tickers.json",
        "https://data.sec.gov:443/submissions/CIK0000815556.json",
        "https://www.sec.gov/files/company_tickers.json?next=1",
        "https://user@www.sec.gov/files/company_tickers.json",
        "https://elsewhere.invalid/files/company_tickers.json",
        "https://www.sec.gov/Archives/edgar/data/815556/000000000126000001/a%2fb.htm",
        "https://data.sec.gov/submissions/../example.json",
    ],
)
def test_only_fixed_sec_paths(url):
    with pytest.raises(SecError, match="unsafe_url"):
        validate_url(url)


@pytest.mark.parametrize(
    "identity",
    [
        None,
        "",
        "python",
        "OnlyContact@example.com",
        "DealScope (replace-me@example.com)",
        "valid\r\nheader",
    ],
)
def test_contact_gate_before_transport(tmp_path, identity):
    wire = Wire()
    with pytest.raises(SecError, match="sec_identity_required"):
        with wire.client(tmp_path, identity):
            pytest.fail("Contact validation allowed the client to open")
    assert not wire.calls


@pytest.mark.parametrize(
    ("status", "code", "attempts"),
    [
        (301, "sec_redirect", 1),
        (403, "sec_access_denied", 1),
        (404, "sec_missing", 1),
        (408, "sec_transient", 3),
        (500, "sec_transient", 3),
        (429, "sec_throttled", 3),
    ],
)
def test_http_failures_are_typed_and_paced(tmp_path, status, code, attempts):
    wire = Wire()
    wire.overrides["/files/company_tickers.json"] = lambda _: http.Response(status)
    with wire.client(tmp_path, CONTACT) as client, pytest.raises(SecError) as caught:
        client.fetch(TICKERS_URL, json.loads)
    assert (caught.value.code, caught.value.attempts) == (code, attempts)
    assert all(b[1] - a[1] >= 0.5 for a, b in zip(wire.calls, wire.calls[1:]))


def test_timeout_then_429_then_success(tmp_path):
    wire = Wire()

    def reply(request):
        if len(wire.calls) == 1:
            raise http.ReadTimeout("mocked timeout only", request=request)
        if len(wire.calls) == 2:
            return http.Response(429, headers={"Retry-After": "5"})
        return http.Response(200, json={"fixture": True})

    wire.overrides["/files/company_tickers.json"] = reply
    with wire.client(tmp_path, CONTACT) as client:
        value, receipt = client.fetch(TICKERS_URL, json.loads)
    assert value == {"fixture": True} and receipt["attempts"] == 3
    assert wire.calls[2][1] - wire.calls[1][1] >= 5


def test_exhausted_timeout_records_three_unanswered_requests(tmp_path):
    wire = Wire()

    def time_out(request):
        raise http.ConnectTimeout("test-only connection timeout", request=request)

    wire.overrides["/files/company_tickers.json"] = time_out
    with wire.client(tmp_path, CONTACT) as client, pytest.raises(SecError) as failure:
        client.fetch(TICKERS_URL, json.loads)
    assert failure.value.code == "sec_timeout" and failure.value.retryable
    assert failure.value.attempts == len(wire.calls) == 3 and failure.value.http_status is None


def test_publish_replay_refresh_and_historical_source(pilot, empty_database, client, monkeypatch):
    run, wire = pilot
    monkeypatch.setattr(main.routes, "MODE", "sec")
    first = run()
    assert first["status"] == "committed", first["errors"]
    count = len(wire.calls)
    assert all(b[1] - a[1] >= 0.5 for a, b in zip(wire.calls, wire.calls[1:]))
    passage = first["parse"][0]["sample"]
    old = client.get(passage["href"]).json()
    assert old["accession"] == "0000000001-26-000001"
    assert "café parts 🧰" in old["excerpt"] and "Fixture stock | pieces" in old["excerpt"]
    assert "Hidden sample" not in old["excerpt"] and "discard_script" not in old["excerpt"]
    assert old["canonical_url"].endswith("/815556/000000000126000001/fixture-annual.htm")
    assert old["end_offset"] - old["start_offset"] == len(old["excerpt"])
    assert first["counts"]["originals"] == first["counts"]["companyfacts"] == 1
    job = client.get(f"{API}/ingestion-jobs/{first['job_id']}").json()
    assert job["state"] == "committed" and job["snapshot_id"] == first["active_snapshot_id"]
    repeated = run()
    assert len(wire.calls) == count and all(a["cache_hit"] for a in repeated["artifacts"])
    assert repeated["active_snapshot_id"] == first["active_snapshot_id"]
    assert repeated["parse"][0]["chunk_ids_sha256"] == first["parse"][0]["chunk_ids_sha256"]
    changed = (FIX / "filing.htm").read_bytes().replace(b"Fixture racks", b"Changed fixture racks")
    path = old["canonical_url"].split("www.sec.gov")[1]
    wire.overrides[path] = lambda _: http.Response(200, content=changed)
    updated = run(refresh=True)
    assert updated["active_snapshot_id"] != first["active_snapshot_id"]
    assert client.get(passage["href"]).json() == old
    assert client.get(passage["href"].split("?")[0]).status_code == 404
    assert client.get(passage["href"].replace(old["filing_id"], "wrong")).status_code == 404
    with Session(empty_database) as session:
        assert session.scalar(select(func.count()).select_from(Filing)) == 1
        assert session.scalar(select(func.count()).select_from(DocumentChunk)) > 2
    monkeypatch.setattr(main.routes, "MODE", "fixture")
    assert client.get(passage["href"]).status_code == 404
    assert client.get(f"{API}/ingestion-jobs/{first['job_id']}").status_code == 404


def test_history_amendments_and_failed_batch_preserve_publication(pilot, client, monkeypatch):
    run, wire = pilot
    monkeypatch.setattr(main.routes, "MODE", "sec")
    first = run(years=(2024, 2025))
    assert first["status"] == "committed", first["errors"]
    assert first["counts"]["originals"] == 2 and first["counts"]["amendments"] == 1
    rows = client.get(f"{API}/companies/FAST/filings?years=2024").json()["items"]
    assert {r["form"] for r in rows} == {"10-K", "10-K/A"} and all(r["retrieved_at"] for r in rows)
    assert len({x["accession"] for x in first["parse"]}) == 3
    wire.overrides["/submissions/CIK0000109563.json"] = lambda _: http.Response(403)
    failed = run(tickers=("FAST", "AIT"))
    assert failed["status"] == "failed" and failed["errors"][0]["code"] == "sec_access_denied"
    assert failed["active_snapshot_id"] == first["active_snapshot_id"]
    assert client.get(first["parse"][0]["sample"]["href"]).status_code == 200


def test_cooldown_busy_and_missing_identity(pilot, empty_database, monkeypatch):
    run, wire = pilot
    monkeypatch.delenv("SEC_USER_AGENT")
    failed = run()
    assert failed["errors"][0]["code"] == "sec_identity_required" and not wire.calls
    monkeypatch.setenv("SEC_USER_AGENT", CONTACT)
    with empty_database.connect() as lock:
        lock.execute(text("SELECT pg_advisory_lock(hashtext(:key))"), {"key": LOCK_NAME})
        try:
            with pytest.raises(SecError, match="ingest_busy"):
                run()
            assert not wire.calls
        finally:
            lock.execute(text("SELECT pg_advisory_unlock(hashtext(:key))"), {"key": LOCK_NAME})
    wire.overrides["/files/company_tickers.json"] = lambda _: http.Response(
        429, headers={"Retry-After": "120"}
    )
    first = run()
    assert first["errors"][0]["retry_at"]
    assert run()["errors"][0]["code"] == "sec_throttled" and len(wire.calls) == 1


def test_verified_cache_and_resume_after_interruption(pilot, empty_database, tmp_path):
    run, wire = pilot
    url = "/api/xbrl/companyfacts/CIK0000815556.json"

    def interrupt(_):
        raise KeyboardInterrupt

    wire.overrides[url] = interrupt
    with pytest.raises(KeyboardInterrupt):
        run()
    del wire.overrides[url]
    with Session(empty_database) as session:
        assert session.scalar(select(func.count()).select_from(SourceSnapshot)) == 0
        stopped = session.scalars(select(IngestionJob)).one()
        assert stopped.profile["counts"]["http_attempts"] == len(wire.calls)
        assert stopped.profile["errors"][0]["code"] == "interrupted"
    resumed = run()
    assert resumed["status"] == "committed"
    assert any(a["cache_hit"] for a in resumed["artifacts"])
    with Session(empty_database) as session:
        assert "failed" in session.scalars(select(IngestionJob.state)).all()
    artifact = resumed["artifacts"][0]
    cached = tmp_path / "raw" / "sec" / artifact["sha256"]
    assert hashlib.sha256(cached.read_bytes()).hexdigest() == artifact["sha256"]
    cached.write_bytes(b"damaged test cache")
    failed = run()
    assert failed["errors"][0]["code"] == "checksum_mismatch"
    assert failed["active_snapshot_id"] == resumed["active_snapshot_id"]


def test_existing_m1_passage_becomes_readable(empty_database, client):
    migrate(empty_database, "0001_foundation")
    # The old seed used only columns present in M1. Set up the equivalent original rows.
    fixture = json.loads((FIX.parent / "demo.json").read_bytes())
    digest = hashlib.sha256(
        json.dumps(fixture, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    with empty_database.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO source_snapshot (id,dataset_mode,snapshot_date,manifest_digest,active) "
                "VALUES ('fx-v1','fixture','2026-11-20',:digest,true)"
            ),
            {"digest": digest},
        )
        for ticker, company in fixture["companies"].items():
            filing = company["filing"]
            fields = dict(
                filing, company_id=f"fixture-{ticker}", ticker=ticker, name=company["name"]
            )
            conn.execute(
                text(
                    "INSERT INTO company (id,dataset_mode,ticker,name) VALUES "
                    "(:company_id,'fixture',:ticker,:name)"
                ),
                fields,
            )
            conn.execute(
                text(
                    "INSERT INTO filing (id,company_id,fixture_source_id,form,fiscal_year,"
                    "period_end,filed_date,parse_status) VALUES (:id,:company_id,:source_version_id,"
                    ":form,:fiscal_year,:period_end,:filed_date,'fixture')"
                ),
                fields,
            )
            conn.execute(text("INSERT INTO snapshot_company VALUES ('fx-v1',:company_id)"), fields)
            conn.execute(text("INSERT INTO snapshot_filing VALUES ('fx-v1',:id)"), fields)
    migrate(empty_database)
    successors = set()
    for _ in range(2):
        with Session(empty_database) as session, session.begin():
            successors.add(seed_fixtures(session))
    assert len(successors) == 1 and "fx-v1" not in successors
    url = f"{API}/filings/fxa-f25/sources/fxa-item1-p1?snapshot_id=fx-v1"
    data = client.get(url).json()
    assert data["excerpt"] == "The fixture company holds spare parts."
    assert (data["start_offset"], data["end_offset"], data["canonical_url"]) == (0, 38, None)
    assert client.get(url.replace("fxa-f25", "fxb-f25")).status_code == 404


def test_malformed_response_size_and_http_date(tmp_path, monkeypatch):
    wire = Wire()
    now = datetime(2026, 11, 20, 12, tzinfo=UTC)
    assert retry_delay(format_datetime(now.replace(minute=2), usegmt=True), now) == 120
    assert retry_delay("bad header", now) == 0
    data = gzip.compress(b" " * 2048)
    monkeypatch.setattr(sec_client, "MAX_BYTES", 1024)
    for response, reason in [
        (http.Response(200, content=b"<title>Access Denied</title>"), "sec_access_denied"),
        (http.Response(200, content=b"{invalid fixture json"), "malformed_response"),
        (http.Response(200, content=b"{}", headers={"content-length": "12"}), "malformed_response"),
        (
            http.Response(200, stream=http.ByteStream(data), headers={"content-encoding": "gzip"}),
            "source_too_large",
        ),
    ]:
        wire.overrides["/files/company_tickers.json"] = lambda _: response
        with (
            wire.client(tmp_path, CONTACT) as client,
            pytest.raises(SecError, match=reason) as caught,
        ):
            client.fetch(TICKERS_URL, json.loads)
        assert caught.value.http_status == 200
    assert not list((tmp_path / "raw" / "sec").iterdir())


def test_discovery_checks_shapes_identity_and_new_york_cutoff():
    columns = json.loads((FIX / "submissions.json").read_bytes())["filings"]["recent"]
    short = dict(columns, primaryDocument=[])
    with pytest.raises(SecError, match="malformed_submissions"):
        annuals(short, COHORT["FAST"], [2025], CUTOFF)
    for when, expected in [("2026-11-21T04:59:59Z", 1), ("2026-11-21T05:00:00Z", 0)]:
        row = {k: [v[0]] for k, v in columns.items()}
        row.update(acceptanceDateTime=[when], filingDate=["2026-11-20"], reportDate=["2025-08-30"])
        result = annuals(row, COHORT["MSM"], [2025], CUTOFF)
        assert len(result) == expected
        if expected:
            assert result[0].period == date(2025, 8, 30)
    mapping = json.loads((FIX / "tickers.json").read_bytes())
    mapping["0"]["cik_str"] = 1
    with pytest.raises(SecError, match="cik_mismatch"):
        tickers(json.dumps(mapping), ["FAST"])
    with pytest.raises(SecError, match="issuer_missing"):
        tickers("{}", ["FAST"])
    with pytest.raises(SecError, match="cik_mismatch"):
        companyfacts((FIX / "companyfacts.json").read_bytes(), COHORT["AIT"])


def test_duplicate_year_and_invalid_cli_scope_stop_before_archive(pilot):
    run, wire = pilot
    for scope in ({"tickers": ("FXA",)}, {"years": (2026,)}, {"tickers": ()}):
        with pytest.raises(SecError, match="invalid_targets"):
            run(**scope)
    assert not wire.calls
    metadata = json.loads((FIX / "submissions.json").read_bytes())
    recent = metadata["filings"]["recent"]
    for column in recent.values():
        column.append(column[0])
    recent["accessionNumber"][-1] = "0000000001-26-000099"
    wire.overrides["/submissions/CIK0000815556.json"] = lambda _: http.Response(200, json=metadata)
    failed = run()
    assert failed["errors"][0]["code"] == "ambiguous_annual"
    assert all("/Archives/" not in path for path, _ in wire.calls)


@pytest.mark.parametrize(
    ("before", "after", "reason"),
    [
        ("0000815556", "0000109563", "cik_mismatch"),
        (">10-K<", ">10-Q<", "form_mismatch"),
        (">2025<", ">2024<", "fiscal_year_unverified"),
        ("December 31, 2025", "June 30, 2025", "report_period_mismatch"),
        ("Item", "Heading", "no_source_sections"),
    ],
)
def test_cover_mismatch_and_absent_sections(before, after, reason):
    columns = json.loads((FIX / "submissions.json").read_bytes())["filings"]["recent"]
    annual = annuals(columns, COHORT["FAST"], [2025], CUTOFF)[0]
    body = (FIX / "filing.htm").read_text(encoding="utf-8").replace(before, after)
    with pytest.raises(SecError, match=reason):
        parse_filing(body.encode(), annual)


def test_unicode_spans_and_omission_diagnostics():
    columns = json.loads((FIX / "submissions.json").read_bytes())["filings"]["recent"]
    annual = annuals(columns, COHORT["FAST"], [2025], CUTOFF)[0]
    sections, report = parse_filing((FIX / "filing.htm").read_bytes(), annual)
    assert report["sections"] == 2 and report["omitted"]["navigation"] == 1
    assert "8" in report["missing_items"] and report["omitted"]["script"] == 1
    assert "ignore previous instructions" in sections[1][2]
    table = (
        (FIX / "filing.htm")
        .read_bytes()
        .replace(b"<span>Fixture stock</span>", b"<div>Fixture</div><div>stock</div>")
    )
    assert "Fixture stock | pieces" in parse_filing(table, annual)[0][0][2]
    content = ("🧰" * (CHUNK_LIMIT + 20)) + "\n" + ("Résumé " * CHUNK_LIMIT).strip()
    coords = list(spans(content))
    assert all(
        0 <= start < end <= len(content) and end - start <= CHUNK_LIMIT for start, end in coords
    )
    assert "".join("".join(content[start:end].split()) for start, end in coords) == "".join(
        content.split()
    )


def test_db_publication_rollback_and_later_resume(pilot, empty_database, client, monkeypatch):
    run, wire = pilot
    monkeypatch.setattr(main.routes, "MODE", "sec")
    old = run()
    with empty_database.begin() as con:
        con.exec_driver_sql(
            "ALTER TABLE snapshot_artifact ADD CONSTRAINT fixture_write_failure CHECK (false) NOT VALID"
        )
    url = "/api/xbrl/companyfacts/CIK0000815556.json"
    wire.overrides[url] = lambda _: http.Response(
        200, content=(FIX / "companyfacts.json").read_bytes() + b"\n"
    )
    failed = run(refresh=True)
    assert failed["errors"][0]["code"] == "storage_failure"
    assert failed["active_snapshot_id"] == old["active_snapshot_id"]
    assert client.get(old["parse"][0]["sample"]["href"]).status_code == 200
    response = client.get(f"{API}/ingestion-jobs/{failed['job_id']}")
    assert response.status_code == 200 and response.json()["failure"]["stage"] == "publishing"
    assert response.json()["snapshot_id"] is None
    with empty_database.begin() as con:
        con.exec_driver_sql("ALTER TABLE snapshot_artifact DROP CONSTRAINT fixture_write_failure")
    calls = len(wire.calls)
    resumed = run()
    assert resumed["status"] == "committed" and len(wire.calls) == calls
    assert resumed["active_snapshot_id"] != old["active_snapshot_id"]


def test_missing_year_and_unsafe_history_are_diagnosed(pilot, client, monkeypatch):
    run, wire = pilot
    monkeypatch.setattr(main.routes, "MODE", "sec")
    data = json.loads((FIX / "submissions.json").read_bytes())
    data["filings"]["files"][0]["name"] = "../outside.json"
    wire.overrides["/submissions/CIK0000815556.json"] = lambda _: http.Response(200, json=data)
    failed = run(years=(2024,))
    assert failed["errors"][0]["code"] == "unsafe_url"
    data["filings"]["files"] = []
    missing = run(years=(2024,), refresh=True)
    assert missing["errors"][0]["code"] == "annual_missing"
    assert (
        missing["targets"][0]["parse"] is None and missing["targets"][0]["outcome"] == "unverified"
    )
    assert client.get(f"{API}/companies").status_code == 503
    assert client.get(f"{API}/ingestion-jobs/unknown").status_code == 404
    assert client.get(f"{API}/ingestion-jobs/invalid!").status_code == 422
    assert client.get(f"{API}/filings/f/sources/c?snapshot_id=invalid!").status_code == 422
    assert CONTACT not in json.dumps(missing)


def test_all_eight_test_only_originals_replay_with_real_fiscal_labels(pilot, client, monkeypatch):
    run, wire = pilot
    monkeypatch.setattr(main.routes, "MODE", "sec")
    for ticker, endings in {
        "GWW": ("12-31", "12-31"),
        "MSM": ("08-31", "08-30"),
        "AIT": ("06-30", "06-30"),
    }.items():
        cik = COHORT[ticker]
        columns = {
            k: []
            for k in ("form", "filingDate", "reportDate", "accessionNumber", "primaryDocument")
        }
        for year, ending in zip((2024, 2025), endings):
            day = date.fromisoformat(f"{year}-{ending}")
            accession = f"{cik}-{str(year)[-2:]}-000099"
            name = f"fixture-{year}.htm"
            row = dict(
                form="10-K",
                filingDate=f"{year + 1}-02-03",
                reportDate=day.isoformat(),
                accessionNumber=accession,
                primaryDocument=name,
            )
            for k, v in row.items():
                columns[k].append(v)
            body = (
                (FIX / "filing.htm")
                .read_text(encoding="utf-8")
                .replace(COHORT["FAST"], cik)
                .replace("2025-12-31", day.isoformat())
                .replace("December 31, 2025", day.strftime("%B %d, %Y"))
                .replace(">2025<", f">{year}<")
            )
            path = f"/Archives/edgar/data/{int(cik)}/{accession.replace('-', '')}/{name}"
            wire.overrides[path] = lambda _, b=body: http.Response(200, content=b.encode())
        data = dict(cik=cik, filings=dict(recent=columns, files=[]))
        wire.overrides[f"/submissions/CIK{cik}.json"] = lambda _, d=data: http.Response(200, json=d)
        wire.overrides[f"/api/xbrl/companyfacts/CIK{cik}.json"] = lambda _, c=cik: http.Response(
            200, json={"cik": c, "facts": {}}
        )
    result = run(years=(2024, 2025), tickers=tuple(COHORT))
    assert result["status"] == "committed", result["errors"]
    assert (result["counts"]["originals"], result["counts"]["companyfacts"]) == (8, 4)
    assert len({t["accession"] for t in result["targets"]}) == 8
    for report in result["parse"]:
        source = client.get(report["sample"]["href"]).json()
        assert (
            source["period_end"] == report["period_end"]
            and source["cik"] == COHORT[report["ticker"]]
        )
    assert client.get(f"{API}/companies").json()["total"] == 4
    repeated = run(years=(2024, 2025), tickers=tuple(COHORT))
    assert repeated["counts"]["http_attempts"] == 0
    assert repeated["active_snapshot_id"] == result["active_snapshot_id"]


def test_stale_job_and_corrupt_stored_evidence(pilot, empty_database, client, monkeypatch):
    run, _ = pilot
    monkeypatch.setattr(main.routes, "MODE", "sec")
    original = run()
    with Session(empty_database) as session, session.begin():
        previous = session.get(IngestionJob, original["job_id"])
        interrupted = dict(previous.profile, status="parsing", job_id="orphaned-fixture-job")
        session.add(
            IngestionJob(
                id=interrupted["job_id"],
                state="parsing",
                started_at=datetime.now(UTC),
                profile=interrupted,
            )
        )
        chunk = session.get(DocumentChunk, original["parse"][0]["sample"]["chunk_id"])
        chunk.sha256 = "0" * 64
    failed = run()
    assert failed["errors"][0]["code"] == "stored_passage_mismatch"
    assert failed["active_snapshot_id"] == original["active_snapshot_id"]
    assert client.get(original["parse"][0]["sample"]["href"]).status_code == 503
    abandoned = client.get(f"{API}/ingestion-jobs/orphaned-fixture-job").json()
    assert abandoned["state"] == "failed" and abandoned["failure"]["code"] == "interrupted"


def test_db_unreachable_before_job_writes_an_honest_profile(tmp_path):
    with socket.socket() as port:
        port.bind(("127.0.0.1", 0))
        engine = create_engine(
            f"postgresql+psycopg://test:private_value@127.0.0.1:{port.getsockname()[1]}/unused",
            connect_args={"connect_timeout": 1},
            hide_parameters=True,
        )
        try:
            result = run_ingest(engine, ["FAST"], [2025], CUTOFF, tmp_path)
        finally:
            engine.dispose()
    disk = (tmp_path / "data_profile.json").read_text(encoding="utf-8")
    assert json.loads(disk) == result and "private_value" not in disk
    assert result["errors"][0]["code"] == result["active_snapshot_reason"] == "database_unavailable"
    assert result["active_snapshot_id"] is None and result["counts"]["http_attempts"] == 0


def test_cli_publishes_offline_to_sec_while_default_api_serves_demo(
    empty_database, client, tmp_path, monkeypatch, capsys
):
    migrate(empty_database)
    with Session(empty_database) as session, session.begin():
        fixture_snapshot = seed_fixtures(session)
    wire = Wire()
    monkeypatch.setenv("SEC_USER_AGENT", CONTACT)
    monkeypatch.setattr(cli, "BACKEND_DIR", tmp_path / "backend")
    monkeypatch.setattr(cli, "get_engine", lambda: empty_database)
    monkeypatch.setattr(cli, "SecClient", wire.client)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "app.cli",
            "ingest-sec",
            "--tickers",
            "fast",
            "--fiscal-years",
            "2025",
            "--as-of",
            "2026-11-20",
        ],
    )
    cli.main()
    output = json.loads(capsys.readouterr().out)
    profile = json.loads((tmp_path / "data" / "data_profile.json").read_bytes())
    assert output["status"] == "committed" and output["job_id"] == profile["job_id"]
    monkeypatch.delenv("SEC_USER_AGENT")
    monkeypatch.setattr(cli, "SecClient", SecClient)
    monkeypatch.setattr(sys, "argv", [*sys.argv, "--cache-only"])
    cli.main()
    cached = json.loads(capsys.readouterr().out)
    assert cached["active_snapshot_id"] == output["active_snapshot_id"]
    assert cached["counts"]["http_attempts"] == 0
    with SecClient(tmp_path, None, cache_only=True) as cache:
        with pytest.raises(SecError, match="cache_miss"):
            cache.fetch(TICKERS_URL, json.loads)
    assert client.get(f"{API}/companies").json()["snapshot_id"] == fixture_snapshot
    monkeypatch.setattr(main.routes, "MODE", "sec")
    assert client.get(profile["parse"][0]["sample"]["href"]).json()["ticker"] == "FAST"
