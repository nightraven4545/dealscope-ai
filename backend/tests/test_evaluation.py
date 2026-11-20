"""M6 checks use fictional records in disposable PostgreSQL databases."""

import json
from collections import Counter
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from test_evidence import CHUNK, QUESTION, QUOTE, passage
from test_evidence import seeded as seeded

from app.evaluate import TARGETS, GoldCase, evaluate, latency
from app.models import Company, DiligenceQuery, EvaluationRun, Finding
from app.routes import published_snapshot
from app.routes.benchmarks import Filters, benchmark_panel

PACKET = Path(__file__).resolve().parents[2] / "eval/gold.draft.jsonl"


def example(snapshot):
    return dict(
        id="fixture-case",
        category="operating",
        status="draft",
        snapshot_id=snapshot.id,
        question=QUESTION,
        ticker="FXA",
        fiscal_year=2025,
        expected_source_accession=None,
        expected_section="Item 1. Business",
        expected_supporting_chunk_ids=[CHUNK],
        answerable=None,
        expected_answer=None,
        spans={
            CHUNK: dict(
                ticker="FXA",
                fiscal_year=2025,
                start=0,
                end=len(QUOTE),
                quote=QUOTE,
                canonical_url=None,
                href=f"/api/v1/filings/fxa-f25/sources/{CHUNK}?snapshot_id={snapshot.id}",
            )
        },
    )


def replay(session, snapshot, path, rows, *, modes=("keyword",), diagnostics=False):
    path.write_text("\n".join(json.dumps(row) for row in rows), encoding="utf8")
    return evaluate(session, snapshot, path, modes, "passages", diagnostics=diagnostics)


def test_packet_distribution_and_no_automatic_approval():
    rows = [GoldCase.model_validate_json(line) for line in PACKET.read_bytes().splitlines()]
    assert len({r.id for r in rows}) == len(rows) == 30
    assert Counter(r.category for r in rows) == TARGETS
    assert len({r.snapshot_id for r in rows}) == 1
    assert all(
        r.status == "draft"
        and r.reviewer is None
        and r.expected_answer is None
        and r.answerable is None
        for r in rows
    )
    assert all(len(r.groups()) >= 2 for r in rows if r.category == "comparative")
    assert all(r.fact_ids and r.expected_unit == "USD" for r in rows if r.category == "numerical")
    assert latency([]) is None and latency(list(range(1, 21))) == {"p50_ms": 10, "p95_ms": 19}


def test_draft_modes_citations_and_no_review_writes(seeded, tmp_path):
    with Session(seeded) as s, s.begin():
        snap = published_snapshot(s)
        case = example(snap)
        out = replay(
            s,
            snap,
            tmp_path / "data",
            [case],
            modes=("keyword", "vector", "hybrid"),
            diagnostics=True,
        )
        assert (out["quality_scope"], out["reviewed"], out["draft"]) == ("no_reviewed_gold", 0, 1)
        for mode in out["modes"]:
            assert out["modes"][mode]["metrics"] is None
            actual = out["diagnostics"][mode]["effective_modes"]
            assert list(actual) == ["keyword"]
            obs = actual["keyword"]
            assert obs["candidate_all_groups"] == obs["citations"] == obs["valid_citations"] == 1
            assert ("embedding_unavailable" in obs["cases"][0]["warnings"]) == (mode != "keyword")
        for table in (DiligenceQuery, Finding):
            assert s.scalar(select(func.count()).select_from(table)) == 0
        assert s.scalar(select(func.count()).select_from(EvaluationRun)) == 1


def test_review_requires_current_source_span_and_human_signoff(seeded, tmp_path):
    with Session(seeded) as s, s.begin():
        snap = published_snapshot(s)
        base = example(snap)
        path = tmp_path / "cases"
        for edits, reason in [
            ({"snapshot_id": "stale"}, "wrong_case_snapshot"),
            (
                {
                    "expected_supporting_chunk_ids": ["absent"],
                    "spans": {"absent": base["spans"][CHUNK]},
                },
                "unresolved_gold_passage",
            ),
            ({"spans": {CHUNK: {**base["spans"][CHUNK], "ticker": "FXB"}}}, "wrong_case_span"),
            (
                {"spans": {CHUNK: {**base["spans"][CHUNK], "end": len(QUOTE) - 1}}},
                "wrong_case_span",
            ),
            ({"expected_section": "Other item"}, "wrong_gold_source"),
            ({"evidence_groups": [[CHUNK], [CHUNK]]}, "invalid_evidence_groups"),
            (
                {
                    "status": "reviewed",
                    "answerable": True,
                    "expected_answer": QUOTE,
                    "reviewer": "fixture reviewer",
                },
                "invalid_reviewed_case",
            ),
        ]:
            with pytest.raises(ValueError, match=reason):
                replay(s, snap, path, [{**base, **edits}], diagnostics=True)
        for rows in ([], [base, base]):
            with pytest.raises(ValueError, match="empty_or_duplicate_cases"):
                replay(s, snap, path, rows)
        approved = {
            **base,
            "status": "reviewed",
            "answerable": True,
            "expected_answer": QUOTE,
            "reviewer": "fixture reviewer",
            "reviewed_on": "2026-11-20",
        }
        out = replay(
            s,
            snap,
            path,
            [
                approved,
                {
                    **base,
                    "id": "awaiting-review",
                    "question": "What does the fictional warehouse stock?",
                },
            ],
        )
        assert (
            out["quality_scope"] == "reviewed_subset"
            and out["modes"]["keyword"]["sample_size"] == 1
        )


def test_comparative_groups_accept_alternatives_and_require_both(seeded, tmp_path):
    with Session(seeded) as s, s.begin():
        snap = published_snapshot(s)
        alt = passage(s, "fxa-f25", "alt", "alt", "Unrelated widgets.")
        other = passage(s, "fxa-f25", "extra", "extra", "Spare parts are shipped.")
        case = {
            **example(snap),
            "category": None,
            "status": "reviewed",
            "reviewer": "test only",
            "expected_answer": "A fictional comparison",
            "answerable": True,
            "question": "spare parts",
            "other_sources": {i: [None, "Item 1A. Risk Factors"] for i in (alt, other)},
            "expected_supporting_chunk_ids": [CHUNK, alt, other],
            "evidence_groups": [[CHUNK, alt], [other]],
        }
        path = tmp_path / "cases"
        result = replay(s, snap, path, [case])["modes"]["keyword"]
        assert result["all_required_at_5"] == result["recall_at_5"] == 1
        case["evidence_groups"] = [[CHUNK, other], [alt]]
        result = replay(s, snap, path, [case])["modes"]["keyword"]
        assert result["all_required_at_5"] == 0 and result["recall_at_5"] == 1
        assert result["misses"] == [case["id"]]


def test_decimal_receipts_tolerance_and_zero_denominators(seeded, tmp_path):
    with Session(seeded) as s, s.begin():
        snap = published_snapshot(s)
        cell = (
            benchmark_panel(s, snap, Filters(tickers="FXA", years="2025", metrics="gross_margin"))
            .rows[0]
            .cells[0]
        )
        case = {
            **example(snap),
            "category": "numerical",
            "expected_metric": "gross_margin",
            "fact_ids": [o.fact_id for o in cell.operands],
            "expected_unit": "percent",
            "expected_value": "25.01",
            "tolerance": "0.01",
        }
        path = tmp_path / "cases"
        for tol, match in [("0.01", True), ("0", False)]:
            out = replay(s, snap, path, [{**case, "tolerance": tol}], diagnostics=True)
            assert out["financial_checks"][0]["matches"] is match
        with pytest.raises(ValueError, match="wrong_metric_receipts"):
            replay(
                s,
                snap,
                path,
                [{**case, "fact_ids": list(reversed(case["fact_ids"]))}],
                diagnostics=True,
            )
        negative = {
            **example(snap),
            "category": "unanswerable",
            "status": "reviewed",
            "question": "unpublished customer spreadsheet",
            "expected_supporting_chunk_ids": [],
            "spans": {},
            "answerable": False,
            "reviewer": "test only",
            "reviewed_on": "2026-11-20",
            "expected_answer": "Private record",
            "boundary": "Private record",
        }
        m = replay(s, snap, path, [negative])["modes"]["keyword"]
        assert m["counts"]["correct_abstentions"] == 1 and m["counts"]["false_refusals"] == 0
        assert m["citation_validity"] is m["recall_at_5"] is m["all_required_at_5"] is None


def test_query_text_never_becomes_an_operation(seeded, client):
    with Session(seeded) as s:
        before = s.scalar(select(func.count()).select_from(Company))
    response = client.post(
        "/api/v1/questions",
        json={
            "question": "SELECT inventory FROM company",
            "tickers": ["FXA"],
            "retrieval_mode": "keyword",
        },
    )
    assert response.status_code == 200 and response.json()["claims"] == []
    with Session(seeded) as s:
        assert s.scalar(select(func.count()).select_from(Company)) == before
        assert (
            s.scalar(select(DiligenceQuery)).request["question"] == "SELECT inventory FROM company"
        )
