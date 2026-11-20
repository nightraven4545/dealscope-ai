import os
from uuid import uuid4

import httpx2
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session

from alembic import command
from app import main
from app.db import alembic_config, get_session


@pytest.fixture(autouse=True)
def offline_http(monkeypatch):
    def blocked(*args, **kwargs):
        pytest.fail("Offline tests require an in-memory SEC/provider transport")

    monkeypatch.setattr(httpx2.HTTPTransport, "handle_request", blocked)


def use_engine(engine: Engine) -> None:
    def open_session():
        with Session(engine) as session:
            yield session

    main.app.dependency_overrides[get_session] = open_session


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(main.routes, "MODE", "fixture")
    main.app.dependency_overrides[get_session] = lambda: Session()
    try:
        with TestClient(main.app) as test_client:
            yield test_client
    finally:
        main.app.dependency_overrides.clear()


@pytest.fixture
def empty_database(client):
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_URL to a PostgreSQL role with CREATEDB and pgvector.")
    admin = create_engine(url, isolation_level="AUTOCOMMIT")
    name = "dealscope_test_" + uuid4().hex
    engine = create_engine(admin.url.set(database=name))
    try:
        with admin.connect() as connection:
            connection.exec_driver_sql(f'CREATE DATABASE "{name}"')
        try:
            use_engine(engine)
            yield engine
        finally:
            engine.dispose()
            with admin.connect() as connection:
                connection.exec_driver_sql(f'DROP DATABASE "{name}"')
    finally:
        admin.dispose()


def migrate(engine, revision="head"):
    config = alembic_config()
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, revision)
        if revision == "head":
            command.current(config, check_heads=True)
