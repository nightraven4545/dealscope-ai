import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import httpx2 as http
import pytest
from conftest import migrate
from sqlalchemy import event, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from test_ingestion import CONTACT, CUTOFF, Wire

from app import cli, main
from app.finance import reconcile as publisher
from app.finance.mapping import TABLES, FinanceError
from app.finance.metrics import FORMULAS, derived
from app.finance.reconcile import reconcile_sec
from app.finance.selection import Report, eligible, issuer_period, observations, select_cell
from app.finance.statements import full_year, statement_lines
from app.models import (
    Company,
    FactReconciliation,
    Filing,
    FinancialFact,
    SnapshotCompany,
    SourceSnapshot,
)
from app.sec.ingest import run_ingest

FIX = Path(__file__).resolve().parents[2] / "fixtures" / "finance"
D = date.fromisoformat


def fixture_sources():
    body = (FIX / "annual_cases.json").read_bytes()
    html = (FIX / "annual_statements.xhtml").read_bytes()
    company = Company(id="fixture-FXA", ticker="FXA", dataset_mode="fixture")
    filing = Filing(
        id="fxa-f25",
        company_id=company.id,
        fixture_source_id="fxa-v1",
        form="Fixture annual report",
        fiscal_year=2025,
        period_end=D("2025-12-31"),
        filed_date=D("2026-02-15"),
    )
    report = Report(
        filing,
        None,
        "fixture/annual_statements.xhtml",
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
    return company, report, facts


def test_comparative_revenue_receipt():
    company, report, facts = fixture_sources()
    period = issuer_period(2024, [report])
    result = select_cell(company.id, 2024, "revenue", period, [report], facts)
    matched, quarter = result
    assert period == (D("2024-01-01"), D("2024-12-31"))
    assert matched["disposition"] == "selected"
    fact = next(f for _, f in facts if f.id == matched["fact_id"])
    assert fact.value == Decimal(80)
    assert fact.filing_context["fy"] == 2025
    assert fact.source_locator == "/facts/us-gaap/SalesRevenueNet/units/USD/1"
    assert matched["statement_reference"]["printed_value"] == "80"
    assert matched["statement_reference"]["period_column"] == "2024"
    assert quarter["reason"] == "missing_period"


def test_eligible_forms_amendments_and_inclusive_new_york_cutoff():
    c, report, _ = fixture_sources()
    f = report.filing
    f.form = "10-K"
    f.filed_date = CUTOFF
    f.accepted_at = datetime(2026, 11, 21, 4, 59, 59, tzinfo=UTC)
    assert eligible(f, CUTOFF, {})
    f.accepted_at = datetime(2026, 11, 21, 5, tzinfo=UTC)
    assert not eligible(f, CUTOFF, {})
    f.accepted_at = None
    f.filed_date = D("2026-11-21")
    assert not eligible(f, CUTOFF, {})
    f.filed_date = D("2026-02-10")
    f.fiscal_year = 2026
    assert not eligible(f, CUTOFF, {})
    f.fiscal_year = 2025
    f.form = "10-Q"
    assert not eligible(f, CUTOFF, {})
    f.form = "10-K/A"
    assert not eligible(f, CUTOFF, {})
    parent = Filing(id="parent", company_id=c.id, period_end=f.period_end)
    f.original_filing_id = parent.id
    assert eligible(f, CUTOFF, {parent.id: parent})
    parent.company_id = "other"
    assert not eligible(f, CUTOFF, {parent.id: parent})


def test_only_pinned_filing_observations_and_standard_concepts():
    company, report, _ = fixture_sources()
    data = json.loads((FIX / "annual_cases.json").read_bytes())
    row = data["facts"]["us-gaap"]["SalesRevenueNet"]["units"]["USD"][0]
    data["facts"] = {
        "us-gaap": {
            "ProfitLoss": {"units": {"USD": [row]}},
            "SalesRevenueNet": {
                "units": {
                    "USD": [
                        dict(row, form="10-Q"),
                        dict(row, accn="other"),
                        dict(row, filed="2027-01-01"),
                    ]
                }
            },
        },
        "custom": {"SalesRevenueNet": {"units": {"USD": [row]}}},
    }
    assert observations(data, company, [report], None, "a" * 64) == []
    company.cik = "0000815556"
    with pytest.raises(FinanceError, match="cik_mismatch"):
        observations(dict(data, cik=123), company, [report], "a", "a" * 64)


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"unit": "CAD"}, "incompatible_unit"),
        ({"start_date": D("2025-10-01")}, "missing_period"),
        ({"start_date": None}, "missing_period"),
        ({"end_date": D("2025-12-30")}, "missing_period"),
        ({"value": Decimal("101")}, "unreconciled_source"),
        ({"filing_context": {"whole_entity": False}}, "unreconciled_source"),
    ],
)
def test_reasoned_nulls_for_invalid_observations(change, reason):
    company, report, facts = fixture_sources()
    metric, fact = next((m, f) for m, f in facts if m == "revenue" and f.end_date.year == 2025)
    for field, val in change.items():
        setattr(fact, field, val)
    result = select_cell(
        company.id, 2025, metric, issuer_period(2025, [report]), [report], [(metric, fact)]
    )
    assert result[-1]["disposition"] == "missing"
    assert result[-1]["reason"] == reason
    assert not any(r["disposition"] == "selected" for r in result)


def test_duplicate_alias_rank_face_resolved_and_unresolved_conflicts():
    company, report, _ = fixture_sources()
    data = json.loads((FIX / "annual_cases.json").read_bytes())
    sales = data["facts"]["us-gaap"]["SalesRevenueNet"]["units"]["USD"][0]
    preferred = "RevenueFromContractWithCustomerExcludingAssessedTax"
    data["facts"]["us-gaap"][preferred] = {
        "units": {"USD": [dict(sales), dict(sales), dict(sales, val=200)]}
    }
    line = next(r for r in report.lines if r["year"] == 2025 and r["metric"] == "revenue")
    report.lines.append(dict(line, concept="us-gaap:" + preferred))

    def run():
        facts = observations(data, company, [report], None, "b" * 64)
        checks = select_cell(
            company.id, 2025, "revenue", issuer_period(2025, [report]), [report], facts
        )
        return {f.id: f for _, f in facts}, checks

    facts, checks = run()
    (selected,) = [r for r in checks if r["disposition"] == "selected"]
    assert facts[selected["fact_id"]].tag == preferred
    assert len({r["fact_id"] for r in checks}) == 4
    assert sum(r["reason"] == "equivalent_observation" for r in checks) == 2
    assert (
        next(r for r in checks if r["reason"] == "unreconciled_source")["statement_reference"][
            "difference_usd"
        ]
        == "100"
    )
    for r in report.lines:
        if r["metric"] == "revenue" and r["year"] == 2025:
            r["normalized_usd"] = "90"
    _, checks = run()
    assert checks[-1]["reason"] == "ambiguous_fact"


def test_newest_changed_comparative_and_partial_amendment():
    company, original, facts = fixture_sources()
    body = json.loads((FIX / "annual_cases.json").read_bytes())
    row = body["facts"]["us-gaap"]["SalesRevenueNet"]["units"]["USD"][1]

    def amended(identifier, filed, value):
        filing = Filing(
            id=identifier,
            company_id=company.id,
            form="10-K/A",
            fiscal_year=2025,
            accession=identifier,
            period_end=original.filing.period_end,
            filed_date=D(filed),
        )
        prior = next(r for r in original.lines if r["metric"] == "revenue" and r["year"] == 2024)
        lines = (
            [dict(prior, normalized_usd=str(value), printed_value=str(value))]
            if value is not None
            else []
        )
        return Report(filing, None, identifier, identifier, lines)

    change = amended("amend-financial", "2026-03-01", 84)
    governance = amended("amend-board", "2026-04-01", None)
    reports = [original, change, governance]
    rows = body["facts"]["us-gaap"]["SalesRevenueNet"]["units"]["USD"]
    rows.append(dict(row, val=84, form="10-K/A", accn=change.filing.id, filed="2026-03-01"))
    all_facts = observations(body, company, reports, None, "c" * 64)

    def select_metric(metric, year=2024):
        return select_cell(
            company.id, year, metric, issuer_period(year, reports), reports, all_facts
        )

    checks = select_metric("revenue")
    assert (
        next(r for r in checks if r["disposition"] == "selected")["statement_reference"][
            "filing_id"
        ]
        == "amend-financial"
    )
    assert (
        next(r for r in checks if r["reason"] == "changed_comparative")["statement_reference"][
            "filing_id"
        ]
        == original.filing.id
    )
    assert select_metric("inventory")[-1]["statement_reference"]["filing_id"] == original.filing.id
    change.lines[0]["normalized_usd"] = "85"
    assert select_metric("revenue")[-1]["reason"] == "unreconciled_source"
    change.lines[0]["normalized_usd"] = "84"
    original.filing.filed_date = change.filing.filed_date
    original.filing.accepted_at = datetime(2026, 3, 1, 10, tzinfo=UTC)
    change.filing.accepted_at = datetime(2026, 3, 1, 12, tzinfo=UTC)
    assert (
        next(r for r in select_metric("revenue") if r["disposition"] == "selected")[
            "statement_reference"
        ]["filing_id"]
        == change.filing.id
    )
    change.filing.accepted_at = original.filing.accepted_at
    assert select_metric("revenue")[-1]["reason"] == "ambiguous_fact"
    governance.reviewed = False
    assert select_metric("revenue")[-1]["reason"] == "unreconciled_source"


def test_exact_inline_precision_and_fy2023_from_later_column():
    company, report, _ = fixture_sources()
    text = (FIX / "annual_statements.xhtml").read_text().replace("2024", "2023")
    digits = "1000000000000000000000000000000000.125"
    text = text.replace('contextRef="d2023">80<', 'contextRef="d2023">' + digits + "<")
    report.lines = statement_lines(text.encode(), "FXA", (0, 1, 2))
    data = json.loads((FIX / "annual_cases.json").read_bytes())
    row = data["facts"]["us-gaap"]["SalesRevenueNet"]["units"]["USD"][1]
    row.update(start="2023-01-01", end="2023-12-31", val=Decimal(digits), frame="CY2023")
    facts = observations(data, company, [report], None, "f" * 64)
    result = select_cell(
        company.id, 2023, "revenue", issuer_period(2023, [report]), [report], facts
    )
    (selected,) = [r for r in result if r["disposition"] == "selected"]
    assert selected["period_end"] == D("2023-12-31")
    assert selected["statement_reference"]["normalized_usd"] == digits
    assert Decimal(selected["statement_reference"]["difference_usd"]) == 0
    assert next(f for _, f in facts if f.id == selected["fact_id"]).filing_context["fy"] == 2025


def test_foreign_or_segment_context_cannot_verify_consolidated_revenue():
    company, report, facts = fixture_sources()
    html = (FIX / "annual_statements.xhtml").read_bytes()
    html = html.replace(
        b"<x:identifier>FXA</x:identifier>", b"<x:identifier>FXA</x:identifier><x:segment/>", 1
    )
    report.lines = statement_lines(html, "FXA", (0, 1, 2))
    result = select_cell(
        company.id, 2025, "revenue", issuer_period(2025, [report]), [report], facts
    )
    assert result[-1]["disposition"] == "missing"
    assert result[-1]["reason"] in {"missing_period", "unreconciled_source"}
    assert not any(r["disposition"] == "selected" for r in result)


def test_printed_precision_sign_and_instant_vs_duration():
    company, r, facts = fixture_sources()
    html = (FIX / "annual_statements.xhtml").read_text()

    html = re.sub(
        r'<ix:nonFraction name="us-gaap:SalesRevenueNet"[^>]*>100</ix:nonFraction>', "100", html
    )
    r.lines = statement_lines(html.encode(), "FXA", (0, 1, 2))
    sales = next(f for m, f in facts if m == "revenue" and f.end_date.year == 2025)

    def check(metric):
        return select_cell(company.id, 2025, metric, issuer_period(2025, [r]), [r], facts)

    sales.value = Decimal("100.5")
    receipt = next(t for t in check("revenue") if t["disposition"] == "selected")[
        "statement_reference"
    ]
    assert receipt["rounding_tolerance_usd"] == "0.5"
    sales.value = Decimal("100.50001")
    assert check("revenue")[-1]["reason"] == "unreconciled_source"
    capex = next(f for m, f in facts if m == "capex" and f.end_date.year == 2025)
    capex.value = Decimal("-8")
    assert check("capex")[-1]["reason"] == "unreconciled_source"
    inv = next(f for m, f in facts if m == "inventory" and f.end_date.year == 2025)
    inv.start_date = D("2025-01-01")
    assert check("inventory")[-1]["reason"] == "missing_period"


def compute(metric, x, y, *, start="2025-01-01", prior_start="2025-01-01", prior_end="2025-12-31"):

    facts = {}
    cells = {}
    for (role, name, delta), v, s, e in zip(
        FORMULAS[metric], (x, y), (start, prior_start), ("2025-12-31", prior_end), strict=True
    ):
        facts[role] = dict(
            value=v, unit="USD", ticker="FXA", start_date=D(s), end_date=D(e), accession=None
        )
        cells[(2025 + delta, name)] = dict(operands=[{"fact_id": role}], selection_notes=[])
    return derived(metric, 2025, cells, facts)


def test_decimal_math_and_operand_periods():
    assert compute("gross_margin", "0", "100")["value"] == "0.00"
    assert compute("gross_margin", "8", "0")["missing_reason"] == "zero_denominator"
    assert compute("gross_margin", "1", "32")["value"] == "3.12"
    assert compute("gross_margin", "3", "32")["value"] == "9.38"
    assert compute("operating_margin", "-15", "100")["value"] == "-15.00"
    assert compute("fcf_proxy", "0", "8")["value"] == "-8"
    assert (
        compute(
            "fcf_proxy",
            "1000000000000000000000000000000000.25",
            "1000000000000000000000000000000000.24",
        )["value"]
        == "0.01"
    )
    assert (
        compute("operating_margin", "1", "10", prior_start="2025-02-01")["missing_reason"]
        == "incompatible_period"
    )
    assert (
        compute("revenue_yoy", "100", "80", prior_start="2024-01-01", prior_end="2024-12-30")[
            "missing_reason"
        ]
        == "incompatible_period"
    )
    # A 53-week year immediately preceding a 52-week year is comparable on its reported basis.

    assert full_year(D("2022-08-28"), D("2023-09-02"))
    assert full_year(D("2023-09-03"), D("2024-08-31"))
    assert not full_year(D("2024-06-01"), D("2024-08-31"))


def test_published_empty_and_unreconciled_snapshot(empty_database, client, monkeypatch):
    migrate(empty_database)
    monkeypatch.setattr(main.routes, "MODE", "sec")
    with Session(empty_database) as s, s.begin():
        s.add(
            SourceSnapshot(
                id="test-empty",
                dataset_mode="sec",
                snapshot_date=CUTOFF,
                manifest_digest="e" * 64,
                active=True,
            )
        )
    response = client.get("/api/v1/benchmarks")
    assert response.status_code == 200
    assert response.json()["rows"] == [] and response.json()["facts"] == {}
    with Session(empty_database) as s, s.begin():
        s.add(
            Company(
                id="test-sec",
                dataset_mode="sec",
                ticker="FAST",
                name="Test issuer",
                cik="0000815556",
            )
        )
        s.flush()
        s.add(SnapshotCompany(snapshot_id="test-empty", company_id="test-sec"))
    response = client.get("/api/v1/benchmarks")
    assert response.status_code == 503 and response.json()["error"]["code"] == "dataset_unavailable"


def test_migration_fixture_repeat_api_and_constraints(empty_database, client):
    migrate(empty_database, "0002_ingestion")
    migrate(empty_database)
    url = "/api/v1/benchmarks"
    assert client.get(url).status_code == 503
    for _ in range(2):
        output = subprocess.check_output(
            [sys.executable, "-m", "app.cli", "seed-fixtures"],
            cwd=FIX.parents[1] / "backend",
            env={
                **os.environ,
                "DATABASE_URL": empty_database.url.render_as_string(hide_password=False),
                "FIXTURE_PATH": str(FIX.parent / "demo.json"),
            },
        )
        seed = json.loads(output)
        assert seed["event"] == "fixture_seed_committed"
        sid = seed["snapshot_id"]
        data = client.get(url).json()
        assert data["snapshot_id"] == sid and sid != "fx-v1"
        assert len(data["rows"]) == 6
        rows = {(r["ticker"], r["fiscal_year"]): r for r in data["rows"]}
        row = rows[("FXA", 2025)]
        assert (
            row["period_end"] == "2025-12-31" and rows[("FXB", 2025)]["period_end"] == "2025-06-30"
        )
        cells = {c["metric"]: c for c in row["cells"]}
        assert len(cells) == 12
        assert (
            cells["gross_margin"]["value"] == "25.00"
            and cells["operating_margin"]["value"] == "15.00"
        )
        assert cells["revenue_yoy"]["value"] == "25.00"
        assert cells["operating_cash_flow"]["value"] == "0" and cells["fcf_proxy"]["value"] == "-8"
        assert cells["accounts_receivable"]["value"] is None
        assert (
            next(c for c in rows[("FXA", 2023)]["cells"] if c["metric"] == "revenue_yoy")[
                "missing_reason"
            ]
            == "missing_operand"
        )
        assert (
            next(c for c in rows[("FXA", 2024)]["cells"] if c["metric"] == "gross_margin")[
                "operands"
            ][0]["missing_reason"]
            == "missing_tag"
        )
        growth = cells["revenue_yoy"]
        assert [o["role"] for o in growth["operands"]] == ["revenue_current", "revenue_prior"]
        inputs = [data["facts"][o["fact_id"]] for o in growth["operands"]]
        assert [f["end_date"] for f in inputs] == ["2025-12-31", "2024-12-31"]
        assert all(
            f["cik"] is None
            and f["canonical_url"] is None
            and f["source_locator"].startswith("fixture/")
            for f in inputs
        )
        assert inputs[0]["statement_reference"]["mapping_version"] == data["mapping_version"]
    assert client.get(url + "?tickers=FXA&metrics=gross_margin&years=2025").json()["rows"][0][
        "cells"
    ] == [cells["gross_margin"]]
    for key, val in [
        ("tickers", "FAST"),
        ("metrics", "market_cap"),
        ("years", "2026"),
        ("tickers", "FXA,FXA"),
        ("metrics", ""),
    ]:
        response = client.get(url, params={key: val})
        assert (
            response.status_code == 422 and response.json()["error"]["details"][0]["field"] == key
        )
    assert (
        client.get("/api/v1/filings/fxa-f25/sources/fxa-item1-p1?snapshot_id=fx-v1").status_code
        == 200
    )
    with Session(empty_database) as session:
        original = session.scalars(
            select(FactReconciliation).where(FactReconciliation.disposition == "selected")
        ).first()
        duplicate = {
            c.name: getattr(original, c.name)
            for c in FactReconciliation.__table__.columns
            if c.name != "id"
        }
        duplicate.update(fact_id=None, disposition="missing", reason="missing_tag")
        session.add(FactReconciliation(**duplicate))
        with pytest.raises(IntegrityError, match="uq_review_cell"):
            session.flush()


def test_sec_reconcile_cli_replay_and_failed_publication(
    empty_database, client, tmp_path, monkeypatch, capsys
):

    migrate(empty_database)
    wire = Wire()
    monkeypatch.setenv("SEC_USER_AGENT", CONTACT)
    source = json.loads((FIX / "annual_cases.json").read_bytes())
    source["cik"] = 815556
    accession = "0000000001-26-000001"
    for concept in source["facts"]["us-gaap"].values():
        for raw in concept["units"]["USD"]:
            raw.update(accn=accession, form="10-K", filed="2026-02-10")
    html = (
        (FIX / "annual_statements.xhtml")
        .read_bytes()
        .replace(b">FXA<", b">0000815556<")
        .replace(
            b"<body>",
            b"<body><p>Form 10-K</p><p>For the fiscal year ended December 31, 2025</p><div>Item 8. Financial statements</div>",
        )
    )
    html_hash = hashlib.sha256(html).hexdigest()
    monkeypatch.setitem(TABLES, html_hash, (0, 1, 2))
    wire.overrides["/api/xbrl/companyfacts/CIK0000815556.json"] = lambda _: http.Response(
        200, json=source
    )
    wire.overrides["/Archives/edgar/data/815556/000000000126000001/fixture-annual.htm"] = lambda _: (
        http.Response(200, content=html, headers={"Content-Type": "text/html"})
    )
    root = tmp_path / "data"
    batch = run_ingest(empty_database, ["FAST"], [2025], CUTOFF, root, client_factory=wire.client)
    assert batch["status"] == "committed"
    base = batch["active_snapshot_id"]
    original_calls = len(wire.calls)
    monkeypatch.delenv("SEC_USER_AGENT")
    monkeypatch.setattr(cli, "get_engine", lambda: empty_database)
    monkeypatch.setattr(cli, "BACKEND_DIR", tmp_path / "backend")

    def run(arg):
        monkeypatch.setattr(sys, "argv", ["app.cli", "reconcile", "--snapshot", arg])
        cli.main()
        return json.loads(capsys.readouterr().out)

    first = run(base)
    assert (
        first["source_snapshot_id"] == base and first["snapshot_id"] != base and not first["reused"]
    )
    second = run("2026-11-20")
    assert (
        second["snapshot_id"] == first["snapshot_id"]
        and second["receipt_digest"] == first["receipt_digest"]
        and second["reused"]
    )
    assert len(wire.calls) == original_calls
    monkeypatch.setattr(main.routes, "MODE", "sec")
    with monkeypatch.context() as replay_env:
        replay_env.setenv("SEC_USER_AGENT", CONTACT)
        replay = run_ingest(
            empty_database, ["FAST"], [2025], CUTOFF, root, client_factory=wire.client
        )
    assert replay["status"] == "committed" and replay["counts"]["http_attempts"] == 0
    assert replay["active_snapshot_id"] == first["snapshot_id"]
    result = client.get("/api/v1/benchmarks?tickers=FAST&years=2025&metrics=revenue_yoy").json()
    assert result["rows"][0]["cells"][0]["value"] == "25.00"
    fact = next(iter(result["facts"].values()))
    assert fact["accession"] == accession and fact["canonical_url"].endswith("fixture-annual.htm")
    assert fact["statement_reference"]["filing_sha256"] == html_hash and fact["cik"] == "0000815556"
    assert client.get(batch["parse"][0]["sample"]["href"]).status_code == 200

    def interrupt(conn, cursor, statement, params, context, many):
        if statement.startswith("INSERT INTO fact_reconciliation"):
            raise RuntimeError("test publication interruption")

    with monkeypatch.context() as m:
        m.setattr(publisher, "VERSION", "changed-test-mapping")
        event.listen(empty_database, "before_cursor_execute", interrupt)
        try:
            with (
                pytest.raises(RuntimeError, match="interruption"),
                Session(empty_database) as session,
                session.begin(),
            ):
                reconcile_sec(session, base, root / "raw" / "sec")
        finally:
            event.remove(empty_database, "before_cursor_execute", interrupt)
    cached = root / "raw" / "sec" / html_hash
    cached.write_bytes(b"damaged test-only document")
    with pytest.raises(SystemExit):
        run(base)
    assert json.loads(capsys.readouterr().out)["code"] == "checksum_mismatch"
    assert client.get("/api/v1/benchmarks").json()["snapshot_id"] == first["snapshot_id"]
    with Session(empty_database) as session:
        assert session.scalar(select(func.count()).select_from(SourceSnapshot)) == 2
        assert (
            session.scalar(select(func.count()).select_from(FinancialFact))
            == first["reviewed_observations"]
        )
        assert (
            session.scalar(
                select(func.count()).select_from(SourceSnapshot).where(SourceSnapshot.active)
            )
            == 1
        )
