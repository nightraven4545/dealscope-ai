"""Replay the M4 native acceptance flow. Writes local questions and reviews its own fixture finding."""

import json
from urllib.request import Request, urlopen

SEC = "sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361"
API = "/api/v1"
QUOTE = "The fixture company holds spare parts."


def api(port, path, body=None, method=None):
    assert path.startswith(API + "/") and port in {8000, 8001}
    request = Request(
        f"http://127.0.0.1:{port}{path}",
        data=json.dumps(body).encode() if body else None,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    with urlopen(request, timeout=15) as response:
        assert response.status == 200 and response.headers["X-Request-ID"]
        return json.load(response)


def replay(port, ref):
    p = api(port, ref["href"])
    assert all(
        p[key] == ref[key]
        for key in (
            "chunk_id",
            "filing_id",
            "snapshot_id",
            "excerpt",
            "period_end",
            "filed_date",
            "start_offset",
            "end_offset",
            "canonical_url",
            "accession",
        )
    )
    return p


def main():
    fixture, sec = [api(port, API + "/ready") for port in (8000, 8001)]
    assert (
        fixture["dataset_mode"] == "fixture"
        and sec["snapshot_id"] == SEC
        and sec["dataset_mode"] == "sec"
    )
    assert (
        api(8000, API + "/filings/fxa-f25/sources/fxa-item1-p1?snapshot_id=fx-v1")["excerpt"]
        == QUOTE
    )
    q = dict(
        question="What inventory does the fixture company hold?",
        tickers=["FXA"],
        years=[2025],
        answer_mode="passages",
        retrieval_mode="keyword",
    )
    result = api(8000, API + "/questions", q)
    (src,) = result["sources"]
    assert result["retrieval_mode_used"] == "keyword" and result["status"] == "passages_only"
    assert replay(8000, src)["excerpt"] == QUOTE
    fid = src["finding_id"]
    review = API + "/findings/" + fid
    try:
        assert api(8000, review, {"review_status": "accepted"}, "PATCH")["text"] == QUOTE
        b = api(8000, API + "/brief?company=FXA")
        assert b["exportable"] and fid in {f["finding_id"] for f in b["findings"]}
        assert (
            replay(8000, next(s for s in b["source_log"] if s["chunk_id"] == src["chunk_id"]))[
                "excerpt"
            ]
            == QUOTE
        )
    finally:
        api(8000, review, {"review_status": "rejected"}, "PATCH")
    assert fid not in {f["finding_id"] for f in api(8000, API + "/brief?company=FXA")["findings"]}
    q.update(tickers=["FAST"], question="vending machines", sections=["1"])
    modes = {}
    for mode in ("keyword", "vector", "hybrid"):
        result = api(8001, API + "/questions", {**q, "retrieval_mode": mode})
        assert result["snapshot_id"] == SEC and result["status"] == "passages_only"
        modes[mode] = [result["retrieval_mode_used"], result["warnings"]]
        if mode != result["retrieval_mode_used"]:
            assert modes[mode] == ["keyword", ["embedding_unavailable"]]
        for ref in result["sources"]:
            p = replay(8001, ref)
            assert (
                p["ticker"] == "FAST"
                and p["fiscal_year"] == 2025
                and p["accession"] == "0000815556-26-000009"
            )
        if mode == "keyword":
            first = result["sources"][0]["href"]
    refusal = api(
        8001,
        API + "/questions",
        {**q, "question": "Provide the unpublished customer renewal spreadsheet."},
    )
    assert (
        refusal["status"] == "insufficient_evidence"
        and not refusal["sources"]
        and refusal["suggested_question"]
    )
    receipt = api(8001, API + "/benchmarks?tickers=MSM&years=2025&metrics=fcf_proxy")
    (cell,) = receipt["rows"][0]["cells"]
    assert receipt["snapshot_id"] == SEC and cell["value"] == "240877000"
    assert all(o["fact_id"] in receipt["facts"] for o in cell["operands"])
    refs = pairs = 0
    for ticker in ("FAST", "GWW", "MSM", "AIT"):
        register = api(8001, API + "/risks?company=" + ticker)
        assert register["snapshot_id"] == SEC and len({r["risk"] for r in register["items"]}) == 8
        for risk in register["items"]:
            assert [p["fiscal_year"] for p in risk["periods"]] == [2024, 2025]
            pairs += risk["wording_change"] is not None
            for period in risk["periods"]:
                for ref in period["citations"]:
                    p = replay(8001, ref)
                    assert p["ticker"] == ticker and p["fiscal_year"] == period["fiscal_year"]
                    assert (
                        p["excerpt"][
                            ref["quote_start"] - p["start_offset"] : ref["quote_end"]
                            - p["start_offset"]
                        ]
                        == ref["quote"]
                    )
                    refs += 1
    print(
        json.dumps(
            dict(
                fixture_quote=QUOTE,
                fixture_href=src["href"],
                sec_href=first,
                requested_and_effective_modes=modes,
                abstention=refusal["status"],
                risk_citations_replayed=refs,
                comparable_pairs=pairs,
                msm_fcf_operands=cell["operands"],
                fixture_review="accepted, exported and rejected",
            )
        )
    )


if __name__ == "__main__":
    main()
