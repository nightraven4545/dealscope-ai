import json
import re
from dataclasses import dataclass
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

from app.sec.client import SecError, validate_url

COHORT = {"FAST": "0000815556", "GWW": "0000277135", "MSM": "0001003078", "AIT": "0000109563"}
TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
DATA = "https://data.sec.gov"
EASTERN = ZoneInfo("America/New_York")
DEFAULT_CUTOFF = date(2026, 11, 20)


def issuer_cik(value):
    if not re.fullmatch(r"[0-9]{1,10}", str(value)):
        raise SecError("cik_mismatch")
    return str(value).zfill(10)


def tickers(body, wanted):
    mapping = json.loads(body)
    if not isinstance(mapping, dict):
        raise SecError("malformed_response")
    found = {}
    for item in mapping.values():
        ticker = item["ticker"]
        if ticker in wanted:
            if ticker in found or issuer_cik(item["cik_str"]) != COHORT[ticker]:
                raise SecError("cik_mismatch")
            if not isinstance(item["title"], str) or not item["title"].strip():
                raise SecError("malformed_response")
            found[ticker] = item["title"]
    if set(found) != set(wanted):
        raise SecError("issuer_missing")
    return found


def companyfacts(body, cik):
    data = json.loads(body)
    if issuer_cik(data["cik"]) != cik:
        raise SecError("cik_mismatch")
    if not isinstance(data["facts"], dict):
        raise SecError("malformed_response")
    # M2 freezes the original JSON. Financial interpretation belongs to M3.


@dataclass(frozen=True)
class Annual:
    cik: str
    accession: str
    form: str
    year: int
    period: date
    filed: date
    accepted: datetime | None
    url: str

    @property
    def id(self):
        return f"sec-{self.cik}-{self.accession}"


def annuals(columns, cik, years, cutoff):
    required = ("form", "accessionNumber", "reportDate", "filingDate", "primaryDocument")
    if not isinstance(columns, dict) or any(not isinstance(columns.get(k), list) for k in required):
        raise SecError("malformed_submissions")
    count = len(columns["form"])
    if any(not isinstance(v, list) or len(v) != count for v in columns.values()):
        raise SecError("malformed_submissions")
    results = []
    for i, form in enumerate(columns["form"]):
        if form not in {"10-K", "10-K/A"}:
            continue
        filed = date.fromisoformat(columns["filingDate"][i])
        if filed > cutoff:
            continue
        period = date.fromisoformat(columns["reportDate"][i])
        if period.year not in years:
            continue
        if period > filed:
            raise SecError("report_period_mismatch")
        accepted = None
        if "acceptanceDateTime" in columns and columns["acceptanceDateTime"][i]:
            accepted = datetime.fromisoformat(columns["acceptanceDateTime"][i])
            if accepted.tzinfo is None:
                accepted = accepted.replace(tzinfo=EASTERN)
            if accepted.astimezone(EASTERN).date() > cutoff:
                continue
            accepted = accepted.astimezone(UTC)
        accession = columns["accessionNumber"][i]
        name = columns["primaryDocument"][i]
        if not re.fullmatch(r"[0-9]{10}-[0-9]{2}-[0-9]{6}", accession):
            raise SecError("invalid_accession")
        url = validate_url(
            f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/"
            f"{accession.replace('-', '')}/{name}"
        )
        results.append(Annual(cik, accession, form, period.year, period, filed, accepted, url))
    return results


def discover(get, cik, years, cutoff):
    def recent(body):
        data = json.loads(body)
        if issuer_cik(data["cik"]) != cik:
            raise SecError("cik_mismatch")
        filings = data["filings"]
        files = filings["files"]
        if not isinstance(files, list):
            raise SecError("malformed_submissions")
        return annuals(filings["recent"], cik, years, cutoff), files

    (records, files), _ = get("submissions", f"{DATA}/submissions/CIK{cik}.json", recent)
    earliest = min(
        min(
            (r.period for r in records if r.year == year and r.form == "10-K"),
            default=date(year, 1, 1),
        )
        for year in years
    )
    for history in files:
        try:
            if history.get("filingTo") and date.fromisoformat(history["filingTo"]) < earliest:
                continue
            if history.get("filingFrom") and date.fromisoformat(history["filingFrom"]) > cutoff:
                continue
            name = history["name"]
        except (ValueError, TypeError, KeyError, AttributeError) as exc:
            raise SecError("malformed_submissions") from exc
        if not isinstance(name, str) or not re.fullmatch(
            rf"CIK{cik}-submissions-[0-9]{{3,6}}\.json", name
        ):
            raise SecError("unsafe_url")
        extra, _ = get(
            "history",
            f"{DATA}/submissions/{name}",
            lambda body: annuals(json.loads(body), cik, years, cutoff),
        )
        records.extend(extra)
    unique = {}
    for record in records:
        if unique.setdefault(record.accession, record) != record:
            raise SecError("ambiguous_accession")
    selected = []
    for year in years:
        originals = [r for r in unique.values() if r.year == year and r.form == "10-K"]
        if len(originals) != 1:
            failure = SecError("annual_missing" if not originals else "ambiguous_annual")
            failure.fiscal_year = year
            raise failure
        original = originals[0]
        selected.append(original)
        selected.extend(
            sorted(
                (
                    r
                    for r in unique.values()
                    if r.form == "10-K/A"
                    and r.period == original.period
                    and r.filed >= original.filed
                ),
                key=lambda r: (r.filed, r.accession),
            )
        )
    return selected
