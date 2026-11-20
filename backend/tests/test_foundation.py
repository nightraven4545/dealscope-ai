import json
import logging
import socket
from datetime import date

import pytest
from conftest import migrate, use_engine
from sqlalchemy import Engine, create_engine, func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import main
from app.cli import seed_fixtures
from app.db import get_session
from app.models import Company, Filing, SnapshotCompany, SnapshotFiling, SourceSnapshot

API = "/api/v1"


def assert_error(response, status: int, code: str) -> dict:
    assert response.status_code == status, response.text
    error = response.json()["error"]
    assert set(error) == {"code", "message", "details", "request_id"}
    assert error["code"] == code
    assert error["request_id"] == response.headers["X-Request-ID"]
    assert error["message"]
    return error


def test_liveness_does_not_request_a_database_session(client):
    def reject_session():
        pytest.fail("Liveness requested a database session")

    main.app.dependency_overrides[get_session] = reject_session
    response = client.get(f"{API}/health")
    assert response.status_code == 200
    assert response.headers["X-Request-ID"]
    assert response.json() == {"status": "ok"}


def test_real_connection_failure_is_structured_and_redacted(client, caplog):
    # Reserve a loopback port without listening so connections reliably fail.
    with socket.socket() as port:
        port.bind(("127.0.0.1", 0))
        engine = create_engine(
            f"postgresql+psycopg://tester:private_value@127.0.0.1:{port.getsockname()[1]}/unused",
            connect_args={"connect_timeout": 1},
        )
        use_engine(engine)
        with caplog.at_level(logging.INFO, logger="dealscope.requests"):
            response = client.get(f"{API}/ready", headers={"Origin": main.WEB_ORIGIN})
            error = assert_error(response, 503, "not_ready")
            assert error["details"] == [{"field": "database", "reason": "unavailable"}]
            assert response.headers["access-control-allow-origin"] == main.WEB_ORIGIN
            assert_error(client.get(f"{API}/companies"), 503, "dataset_unavailable")
            assert client.get(f"{API}/health").status_code == 200
        engine.dispose()
    logs = [
        json.loads(record.getMessage())
        for record in caplog.records
        if record.name == "dealscope.requests"
    ]
    assert any(
        log["request_id"] == error["request_id"] and log["error_code"] == "not_ready"
        for log in logs
    )
    assert "private_value" not in caplog.text + response.text


@pytest.mark.parametrize(
    ("path", "field"),
    [
        ("/companies?limit=0", "limit"),
        ("/companies?limit=101", "limit"),
        ("/companies?offset=-1", "offset"),
        ("/companies?limit=no", "limit"),
        ("/companies?dataset_mode=sec", "query"),
        ("/companies/bad!/filings", "ticker"),
        ("/companies/FXA/filings?years=2025,", "years"),
        ("/companies/FXA/filings?years=99", "years"),
    ],
)
def test_invalid_inputs(client, path, field):
    error = assert_error(client.get(API + path), 422, "invalid_request")
    assert any(detail["field"] == field for detail in error["details"])


def test_unknown_route_and_method(client):
    assert_error(client.get(f"{API}/nonexistent"), 404, "not_found")
    assert_error(client.post(f"{API}/companies"), 405, "method_not_allowed")


def test_read_routes_reject_body_fields_and_large_payloads(client):
    assert_error(
        client.request("GET", f"{API}/companies", json={"dataset_mode": "sec"}),
        422,
        "invalid_request",
    )
    oversized = client.request(
        "GET",
        f"{API}/companies",
        content=iter([b" " * 16384, b"0"]),
        headers={"Content-Type": "application/json"},
    )
    assert_error(oversized, 413, "payload_too_large")


def test_internal_error_contains_only_safe_details_and_cors(client, caplog):
    def broken_dependency():
        raise RuntimeError("sensitive diagnostic contents")

    main.app.dependency_overrides[get_session] = broken_dependency
    response = client.get(f"{API}/companies", headers={"Origin": main.WEB_ORIGIN})
    assert_error(response, 500, "internal_error")
    assert response.headers["access-control-allow-origin"] == main.WEB_ORIGIN
    assert "X-Request-ID" in response.headers["access-control-expose-headers"]
    assert "sensitive diagnostic contents" not in response.text + caplog.text


def test_migration_current_and_unpublished(empty_database, client):
    error = assert_error(client.get(f"{API}/ready"), 503, "not_ready")
    assert error["details"] == [{"field": "schema", "reason": "outdated"}]
    migrate(empty_database)
    with empty_database.connect() as connection:
        assert (
            connection.scalar(text("SELECT extname FROM pg_extension WHERE extname='vector'"))
            == "vector"
        )
    assert client.get(f"{API}/ready").json() == {
        "status": "ready",
        "database": "ok",
        "schema": "current",
        "dataset_mode": "fixture",
        "snapshot_date": "2026-11-20",
        "snapshot_id": None,
    }
    assert_error(client.get(f"{API}/companies"), 503, "dataset_unavailable")


@pytest.fixture
def seeded(empty_database) -> Engine:
    migrate(empty_database)
    with Session(empty_database) as session, session.begin():
        seed_fixtures(session)
    return empty_database


def test_seed_repeat_preserves_rows_and_sources(seeded, client):
    def published_ids(session):
        return (
            session.execute(select(Company.id, Company.ticker).order_by(Company.id)).all(),
            session.execute(select(Filing.id, Filing.fixture_source_id).order_by(Filing.id)).all(),
            session.execute(
                select(
                    SourceSnapshot.id, SourceSnapshot.manifest_digest, SourceSnapshot.published_at
                )
            ).all(),
            session.scalar(select(func.count()).select_from(SnapshotCompany)),
            session.scalar(select(func.count()).select_from(SnapshotFiling)),
        )

    with Session(seeded) as session, session.begin():
        before = published_ids(session)
        snapshot_id = seed_fixtures(session)
        assert published_ids(session) == before
    assert len(before[0]) == len(before[1]) == 2
    assert all(source_id for _, source_id in before[1])
    assert {row.id for row in before[2]} == {"fx-v1", snapshot_id}
    assert before[3:] == (4, 4)
    assert client.get(f"{API}/ready").json()["snapshot_id"] == snapshot_id


def test_company_and_filing_pages(seeded, client):
    first = client.get(f"{API}/companies?limit=1").json()
    assert first == {
        "dataset_mode": "fixture",
        "snapshot_date": "2026-11-20",
        "snapshot_id": client.get(f"{API}/ready").json()["snapshot_id"],
        "total": 2,
        "offset": 0,
        "limit": 1,
        "items": [
            {
                "ticker": "FXA",
                "name": "Example Distribution A",
                "cik": None,
                "filing_count": 1,
                "latest_filed_date": "2026-02-15",
            }
        ],
    }
    second = client.get(f"{API}/companies?limit=1&offset=1").json()
    assert [company["ticker"] for company in second["items"]] == ["FXB"]
    assert second["items"][0]["latest_filed_date"] == "2025-08-15"
    end = client.get(f"{API}/companies?offset=2").json()
    assert end["items"] == [] and end["total"] == 2
    filings = client.get(f"{API}/companies/FXA/filings?years=2024,2025").json()
    assert filings["total"] == 1
    assert filings["items"] == [
        {
            "id": "fxa-f25",
            "form": "Fixture annual report",
            "accession": None,
            "fiscal_year": 2025,
            "period_end": "2025-12-31",
            "filed_date": "2026-02-15",
            "canonical_url": None,
            "publication_status": "published",
            "parse_status": "fixture",
            "retrieved_at": None,
        }
    ]
    empty = client.get(f"{API}/companies/FXA/filings?years=2024")
    assert empty.status_code == 200 and empty.json()["items"] == [] and empty.json()["total"] == 0
    assert_error(client.get(f"{API}/companies/UNKNOWN/filings"), 404, "not_found")


def test_mode_and_membership_scope(seeded, client, monkeypatch):
    with Session(seeded) as session, session.begin():
        # A staged company and filing must never leak into the published fixture.
        session.add(Company(id="unpublished", dataset_mode="fixture", ticker="OTHER", name="Other"))
        filing = session.get(Filing, "fxa-f25")
        session.add(
            Filing(
                id="staged",
                company_id=filing.company_id,
                form=filing.form,
                fiscal_year=2026,
                period_end=date(2026, 1, 1),
                filed_date=date(2026, 3, 1),
                parse_status="fixture",
                fixture_source_id="staged-source",
            )
        )
    response = client.get(f"{API}/companies", headers={"X-Dataset-Mode": "sec"}).json()
    assert response["dataset_mode"] == "fixture" and response["total"] == 2
    assert response["items"][0]["filing_count"] == 1
    assert client.get(f"{API}/companies/FXA/filings").json()["total"] == 1
    assert_error(client.get(f"{API}/companies/OTHER/filings"), 404, "not_found")
    monkeypatch.setattr(main.routes, "MODE", "sec")
    assert_error(client.get(f"{API}/companies"), 503, "dataset_unavailable")
    with Session(seeded) as session, session.begin():
        session.add(
            SourceSnapshot(
                id="empty-sec",
                dataset_mode="sec",
                snapshot_date=main.CUTOFF,
                manifest_digest="0" * 64,
                active=True,
            )
        )
    empty = client.get(f"{API}/companies")
    assert empty.status_code == 200 and empty.json()["dataset_mode"] == "sec"
    assert empty.json()["items"] == [] and empty.json()["total"] == 0
    assert_error(client.get(f"{API}/companies/FXA/filings"), 404, "not_found")


def test_duplicate_fixture_filing_constraint(seeded):
    with Session(seeded) as session, pytest.raises(IntegrityError) as caught:
        filing = session.get(Filing, "fxa-f25")
        session.add(
            Filing(
                id="another-id",
                company_id=filing.company_id,
                form=filing.form,
                fixture_source_id=filing.fixture_source_id,
                fiscal_year=filing.fiscal_year,
                period_end=filing.period_end,
                filed_date=filing.filed_date,
                parse_status=filing.parse_status,
            )
        )
        session.flush()
    assert caught.value.orig.diag.constraint_name == "uq_filing_fixture_source"
