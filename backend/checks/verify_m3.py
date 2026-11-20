"""Check the local SEC API against the retained cohort. Run with the port 8001 SEC reader up."""

import hashlib
import json
import os
import re
from collections import Counter
from decimal import ROUND_HALF_EVEN, Decimal, localcontext
from functools import cache
from pathlib import Path
from urllib.request import urlopen
from xml.etree import ElementTree

from sqlalchemy import create_engine, text

DATA = Path(__file__).resolve().parents[2] / "data"
PARENT = "sec-90841e8c21c7482948c316285b06aa5d10be20db1e8a948d923ad3beb53d131f"
# Independently transcribed from the FY2025 face statements. Values here are test expectations.
SAMPLES = {
    ("AIT", "revenue"): ("0000109563-25-000080", "4,563,424", "1000"),
    ("AIT", "inventory"): ("0000109563-25-000080", "505,337", "1000"),
    ("FAST", "revenue"): ("0000815556-26-000009", "8,200.5", "1000000"),
    ("FAST", "accounts_receivable"): ("0000815556-26-000009", "1,245.3", "1000000"),
    ("GWW", "net_income"): ("0000277135-26-000011", "1,706", "1000000"),
    ("GWW", "inventory"): ("0000277135-26-000011", "2,394", "1000000"),
    ("MSM", "inventory"): ("0001003078-25-000123", "644,090", "1000"),
    ("MSM", "operating_cash_flow"): ("0001003078-25-000123", "333,717", "1000"),
    ("MSM", "capex"): ("0001003078-25-000123", "(92,840)", "1000"),
}
ROLES = {
    "gross_margin": ["gross_profit", "revenue"],
    "operating_margin": ["operating_income", "revenue"],
    "fcf_proxy": ["operating_cash_flow", "capex"],
    "revenue_yoy": ["revenue_current", "revenue_prior"],
}


@cache
def blob(digest):
    assert re.fullmatch("[a-f0-9]{64}", digest)
    data = (DATA / "raw" / "sec" / digest).read_bytes()
    assert hashlib.sha256(data).hexdigest() == digest
    return data


@cache
def payload(digest):
    return json.loads(blob(digest), parse_float=Decimal)


@cache
def filing_tables(digest):
    return ElementTree.fromstring(blob(digest)).findall(".//{*}table")


def check_fact(fact, receipts):
    doc = payload(fact["artifact_sha256"])
    assert str(doc["cik"]).zfill(10) == fact["cik"]
    assert receipts[fact["companyfacts_url"]] == fact["artifact_sha256"]
    parts = fact["json_pointer"].split("/")
    assert parts[1:6] == ["facts", fact["taxonomy"], fact["tag"], "units", fact["unit"]]
    obs = doc["facts"][fact["taxonomy"]][fact["tag"]]["units"][fact["unit"]][int(parts[6])]
    assert Decimal(obs["val"]) == Decimal(fact["value"])
    assert (obs.get("start"), obs["end"], obs["accn"], obs["form"], obs["filed"]) == (
        fact["start_date"],
        fact["end_date"],
        fact["accession"],
        fact["form"],
        fact["filed_date"],
    )
    ref = fact["statement_reference"]
    assert receipts[fact["canonical_url"]] == ref["filing_sha256"]
    assert fact["accession"].replace("-", "") in fact["canonical_url"].split("/")
    if ref.get("reconciliation_status") != "matched":
        return
    table, row, col = map(
        int,
        re.fullmatch(r"table\[(\d+)\]/tr\[(\d+)\]/column\[(\d+)\]", ref["row_locator"]).groups(),
    )
    cells = filing_tables(ref["filing_sha256"])[table].findall(".//{*}tr")[row].findall("./{*}td")
    assert " ".join("".join(cells[0].itertext()).split()) == ref["line_label"]
    expanded = [c for c in cells for _ in range(int(c.get("colspan", "1")))]
    printed = " ".join("".join(expanded[col].itertext()).split())
    assert printed == ref["printed_value"]
    number = printed.strip("$ ()").replace(",", "")
    signed = Decimal(number) if number not in ("—", "–", "-") else Decimal(0)
    if printed.startswith("(") and ref["sign"] != "outflow":
        signed = -signed
    assert abs(signed * Decimal(ref["printed_scale"]) - Decimal(fact["value"])) <= Decimal(
        ref["rounding_tolerance_usd"]
    )


def main():
    with urlopen("http://127.0.0.1:8001/api/v1/benchmarks", timeout=10) as response:
        data = json.load(response)
    assert data["dataset_mode"] == "sec" and data["snapshot_date"] == "2026-11-20"
    with create_engine(os.environ["DATABASE_URL"]).connect() as connection:
        connection.exec_driver_sql("SET TRANSACTION READ ONLY")
        coverage = connection.execute(
            text("SELECT coverage FROM source_snapshot WHERE id=:id"), {"id": data["snapshot_id"]}
        ).scalar_one()
        assert coverage["source_snapshot_id"] == PARENT
        receipts = dict(
            connection.execute(
                text(
                    "SELECT a.url, a.sha256 FROM source_artifact a JOIN snapshot_artifact m ON m.artifact_id=a.id "
                    "WHERE m.snapshot_id=:parent"
                ),
                {"parent": PARENT},
            ).all()
        )
        assert len(receipts) == 18
    facts = data["facts"]
    for fact in facts.values():
        check_fact(fact, receipts)
    counts, gaps, sample = {}, [], set()
    expected_rows = {(t, y) for t in ("FAST", "GWW", "MSM", "AIT") for y in (2023, 2024, 2025)}
    assert {(r["ticker"], r["fiscal_year"]) for r in data["rows"]} == expected_rows and len(
        data["rows"]
    ) == 12
    for row in data["rows"]:
        ticker, year = row["ticker"], row["fiscal_year"]
        counter = counts.setdefault(ticker, Counter())
        assert len({c["metric"] for c in row["cells"]}) == len(row["cells"]) == 12
        for cell in row["cells"]:
            name = cell["metric"]
            ops = cell["operands"]
            if cell["value"] is None:
                assert cell["missing_reason"] and (
                    cell["missing_reason"] != "missing_operand"
                    or any(o.get("missing_reason") for o in ops)
                )
                gaps.append((ticker, year, name, cell["missing_reason"]))
                continue
            fs = [facts[o["fact_id"]] for o in ops]
            assert all(
                f["ticker"] == ticker
                and f["statement_reference"]["reconciliation_status"] == "matched"
                for f in fs
            )
            assert fs[0]["end_date"] == row["period_end"] and fs[0]["fiscal_year"] == year
            values = [Decimal(f["value"]) for f in fs]
            if cell["kind"] == "as_filed":
                assert len(fs) == 1 and fs[0]["unit"] == cell["unit"] == "USD"
                assert values[0] == Decimal(cell["value"])
                key = (ticker, name)
                if year == 2025 and key in SAMPLES:
                    ref = fs[0]["statement_reference"]
                    assert (
                        fs[0]["accession"],
                        ref["printed_value"],
                        ref["printed_scale"],
                    ) == SAMPLES[key]
                    sample.add(key)
            else:
                assert [o["role"] for o in ops] == ROLES[name]
                a, b = values
                with localcontext() as ctx:
                    ctx.prec = 50
                    if name == "fcf_proxy":
                        expect = a - b
                    else:
                        expect = ((a - b if name == "revenue_yoy" else a) * 100 / b).quantize(
                            Decimal(".01"), rounding=ROUND_HALF_EVEN
                        )
                assert Decimal(cell["value"]) == expect
                if (ticker, year, name) == ("MSM", 2025, "fcf_proxy"):
                    assert expect == 240_877_000
            counter[cell["kind"]] += 1
    assert sample == set(SAMPLES)
    assert ("MSM", 2025, "fcf_proxy") not in [g[:3] for g in gaps]
    print(
        json.dumps(
            dict(
                snapshot_id=data["snapshot_id"],
                receipt_digest=coverage["receipt_digest"],
                fact_ids_sha256=hashlib.sha256("\n".join(sorted(facts)).encode()).hexdigest(),
                fact_ids_checked=len(facts),
                samples=len(sample),
                matched=dict(counts),
                gaps=gaps,
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
