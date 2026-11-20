"""Explicit browser gate: npm run test:e2e with the native test environment loaded."""

import os
import socket
import subprocess
import threading
import time
from pathlib import Path

import uvicorn
from conftest import migrate
from sqlalchemy.orm import Session
from test_evidence import enable_stub, passage, proposed

from app.cli import seed_fixtures
from app.main import app


def test_reviewer_browser(request, monkeypatch):
    # empty_database supplies this app's DB dependency and drops only its own UUID database.
    assert os.getenv("TEST_DATABASE_URL"), "Set TEST_DATABASE_URL for the reviewer gate"
    empty_database = request.getfixturevalue("empty_database")
    migrate(empty_database)
    timed_demo = os.getenv("DEALSCOPE_TIMED_DEMO") == "1"
    with Session(empty_database) as session, session.begin():
        snapshot = seed_fixtures(session)
        quote = "The fixture filing presents gross margin."
        if not timed_demo:
            chunk = passage(session, "fxa-f25", "8", "financial", quote)

    def numeric_reply(evidence):
        assert chunk in evidence["passages"]
        option = next(
            m for m in evidence["metrics"] if m["metric_evidence"]["metric"] == "gross_margin"
        )
        return proposed(option["text"], chunk, quote, option["metric_evidence"])

    if timed_demo:
        monkeypatch.setenv("SYNTHESIS_ENABLED", "0")
    else:
        enable_stub(monkeypatch, numeric_reply)
    monkeypatch.delenv("EMBEDDING_CACHE_DIR", raising=False)
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(app, log_level="warning", access_log=False))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        try:
            deadline = time.monotonic() + 10
            while not server.started:
                if not thread.is_alive() or time.monotonic() >= deadline:
                    raise RuntimeError("Isolated reviewer API failed to start")
                time.sleep(0.02)
            subprocess.run(
                [
                    "node",
                    "--test",
                    "--test-name-pattern=" + ("^Demo " if timed_demo else "^Fixture"),
                    "tests/reviewer.spec.ts",
                ],
                cwd=Path(__file__).resolve().parents[2] / "web",
                env={
                    **os.environ,
                    "REVIEWER_FIXTURE_API": f"http://127.0.0.1:{listener.getsockname()[1]}",
                    "REVIEWER_SNAPSHOT": snapshot,
                },
                check=True,
                timeout=180,
            )
        finally:
            server.should_exit = True
            thread.join(timeout=10)
            assert not thread.is_alive()
