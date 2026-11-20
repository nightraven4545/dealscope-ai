# SEC acquisition preflight

DealScope's first live result must be one repeatable FAST FY2025 filing with working evidence links. The full narrative corpus is eight original annual reports, FY2024 and FY2025 for FAST, GWW, MSM and AIT. The financial panel may use FY2023 comparatives disclosed in eligible annual sources. The snapshot cutoff is November 20, 2026, inclusive in `America/New_York`. A reporting period ending before that date does not make a later filing eligible.

## Evidence as of November 20, 2026

| Check | Result and implication |
| --- | --- |
| Official API documentation | Read. The SEC publishes keyless submissions and XBRL APIs at `data.sec.gov`. An issuer’s recent filing arrays can point to additional submissions history. Companyfacts covers standard-taxonomy, entity-wide facts. A missing tag can reflect a custom disclosure or a difference in scope. [SEC API documentation](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) |
| Automated access rules | Read. The SEC requests an identifying User-Agent and publishes a maximum of 10 requests per second. This project sets a stricter aggregate ceiling of two per second. Recheck the SEC policy before the first live run. [SEC fair access guidance](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data) |
| FAST, CIK `0000815556` | The SEC HTML identifies a 10-K for the year ended December 31, 2025. Expected smoke-test accession is `0000815556-26-000009`. This is a cross-check for discovery. [Fastenal annual report](https://www.sec.gov/Archives/edgar/data/815556/000081555626000009/fast-20251231.htm) |
| MSM, CIK `0001003078` | The FY2025 filing shows an August 30, 2025 year end and an August 31, 2024 comparative. Its tables also include quarterly data. A calendar-year join or a search for a year label alone would mix periods. [MSC Industrial Direct annual report](https://www.sec.gov/Archives/edgar/data/1003078/000100307825000123/msm-20250830.htm) |
| GWW, CIK `0000277135`, and AIT, CIK `0000109563` | The starter supplies these FY2025 examples. Their metadata, comparatives, accession discovery and parsability remain M2 checks. [Grainger annual report](https://www.sec.gov/Archives/edgar/data/277135/000027713526000011/gww-20251231.htm) · [Applied Industrial Technologies annual report](https://www.sec.gov/Archives/edgar/data/109563/000010956325000080/ait-20250630.htm) |
| Runtime access | The planning web reader could not open the FAST submissions or companyfacts JSON. Its failure supplied no reliable SEC HTTP status. Runtime reachability with a declared User-Agent, all FY2024 discoveries, actual byte volumes, parser coverage and tag availability remain unverified. No application ingestion, downloads into the project cache or data profiling took place in M0. |

## Acquisition and lineage

1. Resolve the requested ticker against the official mapping and match its CIK to the pilot allowlist. Use ten-digit CIKs for API calls. Reject unknown tickers, a CIK mismatch or a missing contact header before fetching filing content. [SEC ticker mapping](https://www.sec.gov/files/company_tickers.json)
2. Read `/submissions/CIK{cik10}.json` from `data.sec.gov`. Zip the parallel `filings.recent` fields by index and reject differing lengths. If a requested year is absent, consult `filings.files[]`, fetch the relevant named historical submissions files and read their top-level parallel arrays. Test coverage across the recent/history boundary. Use the issuer's report date, filing fiscal-year evidence and form to identify the annual filing. Preserve the filed date and acceptance instant where supplied. An unresolved or ambiguous fiscal year stays unavailable. [FAST submissions endpoint](https://data.sec.gov/submissions/CIK0000815556.json)
3. Reconstruct the original HTML URL from the discovered accession and `primaryDocument` at `https://www.sec.gov/Archives/edgar/data/{integer_cik}/{accession_without_dashes}/{primaryDocument}`. Verify the cover-page form and reporting period. Track qualifying 10-K/A accessions and their relationship to the original separately. A part-III-only amendment cannot replace the original financial statements. FY2026 annual reports stay outside the eight-document corpus even if filed before the cutoff.
4. Fetch one `/api/xbrl/companyfacts/CIK{cik10}.json` artifact per company. Preserve its bytes and hash because the endpoint changes as filings arrive. Screen facts by their own accession, form, filing date, actual period, unit and tag. Reconcile the selected fact's accession against filing metadata. A later download filtered by filing dates is a reconstruction of public evidence by cutoff. Only a retained artifact hash certifies the payload used. See [metric selection rules](METRIC_DICTIONARY.md) and the [FAST companyfacts endpoint](https://data.sec.gov/api/xbrl/companyfacts/CIK0000815556.json).
5. Stream permitted payloads to a temporary file on E:, enforce a decoded byte limit, then atomically install validated body bytes in `data/raw/sec/` by SHA-256. Record URL, retrieval time (UTC), HTTP status, decoded payload size, hash and any upstream cache validators. Reuse the pinned content for a replay. New bytes at a known URL produce a new version and preserve the active reference until the new batch commits. A cache hit records the original fetch identity.
6. Parse HTML without fetching linked resources. Retain visible headings, paragraphs and readable table labels, rows and units. Exclude scripts, styles, hidden inline XBRL and duplicate navigation. Persist parser version, stable section text, excerpt start and end offsets. Resolve a citation by verifying that slicing the retained text reproduces its excerpt and that the associated accession has a canonical filing URL. The evidence drawer provides the precise selection. The external SEC link opens the document, with no assumed paragraph anchor.

## Network and failure policy

Only the backend CLI can initiate these calls. Build HTTPS URLs from fixed templates for `data.sec.gov` (submissions, history and companyfacts) and `www.sec.gov` (ticker mapping and the identified archive path). Validate the CIK, accession and SEC-returned basename before constructing paths. Refuse embedded credentials, traversal, encoded separators, arbitrary hosts, ports, schemes and query URLs. Disable automatic redirects and stop on a redirect. Display filings as escaped text and treat any instruction inside them as source material.

One local ingest process holds a PostgreSQL advisory lock across network activity. A second invocation exits as busy before sending a request. Pace every attempt, including retries and historical queries, at least 500 ms apart across both hosts, with no initial burst. Other tools sharing the network also consume the operator's SEC allowance. `SEC_USER_AGENT` must identify the project/operator and a monitored contact. Keep it in local configuration and redact it from logs and profiles.

| Condition | Action |
| --- | --- |
| Timeout or HTTP 408, 429, 500, 502, 503, 504 | Use a 5-second connect and 30-second read timeout. Limit each URL to three attempts per run. Apply exponential backoff with jitter and honor a valid longer `Retry-After` (seconds or HTTP date). If the server requests over 60 seconds, checkpoint immediately, release the lock, report a retryable failure and persist the earliest permitted retry time. An early rerun respects that time. |
| HTTP 401/403 or access-denial page | Stop the live run and record access denial. Preserve the last committed snapshot. Correct access or the declared identity before a later operator run. |
| Missing archive object or requested annual report | Record the missing issuer, year, resource and reason. Preserve previously verified material. Check metadata/history before accepting a source gap. |
| Redirect, malformed or oversized response, failed checksum, CIK or parser mismatch | Fail the target with a typed diagnostic and retain the last valid state. Validate the expected JSON shape or actual filing document, including when HTTP returns 200. |
| Interrupted run or repeated request | Record target checkpoints under the job, release the process lock on disconnect, verify cached hashes and resume incomplete work on rerun. Use the database transaction to expose only a fully validated requested batch. |

Jobs advance from `queued` through `fetching` and `parsing` to `committed`. A failing stage records `failed`, stage, reason and retry eligibility. A successful FAST-only batch is visibly a one-company snapshot. A failed eight-filing batch leaves the preceding published snapshot readable with its original date and coverage. Live failures leave the API in its configured mode. The read-side `dataset_mode` is `fixture` or `sec`. The ingest command always writes to the SEC namespace.

## M2 live smoke and replay

The operator authorized the native Windows runtime for M2 on November 20, 2026. The [native startup and FAST-first replay](../README_START_HERE.md#m2-on-native-windows) use the existing E-drive installation. The [acceptance record](../PROGRESS.md) identifies the actual run outcome. The container gate remains pending.

These PowerShell commands target the planned Compose project. Run after M1 is healthy, M2's offline HTTP/parser tests pass and the local Compose configuration supplies a valid `SEC_USER_AGENT` to the API service. Recreate that service after updating its environment. Source control must exclude the configured contact, raw data and generated profile.

```powershell
Set-Location -LiteralPath 'E:\Chatgpt\Codex\New folder'
docker compose version
docker info
docker compose exec -T api python -m app.cli ingest-sec --tickers FAST --fiscal-years 2025
Get-Content -Raw -LiteralPath '.\data\data_profile.json' | ConvertFrom-Json
```

Require the discovered FAST accession and period end above, a verified file hash, an exact section excerpt and a canonical SEC link. Rerun the identical command. Compare artifact hashes, accession counts and excerpt IDs against the first profile. Stop on any new duplicate or changed content with unresolved provenance. After FAST passes, run the cohort and repeat the same checks.

```powershell
docker compose exec -T api python -m app.cli ingest-sec --tickers 'FAST,GWW,MSM,AIT' --fiscal-years '2024,2025' --as-of 2026-11-20
Get-Content -Raw -LiteralPath '.\data\data_profile.json' | ConvertFrom-Json
```

The cohort gate requires eight distinct original 10-K accessions across the eight issuer/year pairs, valid archive links, four retained companyfacts payloads and reporting of uncovered sections or metrics. An access failure can still exercise error handling with recorded fixtures. Record live validation as pending with its actual failure reason.

## Profile and disk

Write a measured run profile to `/workspace/data/data_profile.json`, exposed on the host as `data/data_profile.json`. The profile identifies the attempt and the active snapshot separately, especially after failure. Keep each committed manifest and its referenced hashes for replay.

| Fields | Definition |
| --- | --- |
| `job_id`, `dataset_mode`, `as_of`, `run_started_at`, `run_finished_at`, `status`, `active_snapshot_id` | Run identity, scope, timing, publish outcome and which snapshot is actually served. |
| `requested_targets`, `targets` | Requested ticker/year pairs and per-target CIK, original or amendment form, accession, filed date, period end, last completed stage and outcome. |
| `artifacts` | Role, URL, retrieval time, HTTP status or missing-response reason, decoded source bytes, SHA-256, cache hit and attempt count per artifact. Sum storage by unique content hash. |
| `parse` | Parser version, retained section count, normalized word count, generated chunk count, types and quantities of omitted content, unrecognized headings and parse warnings per filing. Record pending fields as null with a reason. A measured count of zero remains zero. |
| `errors` | Target, source role, stage, typed failure, safe diagnostic, attempts and retry eligibility. Omit contact headers, provider keys and response bodies. |

At planning time the workspace was empty before starter materialization. Drive inspection returned approximately 212 GiB free on E: and 12 GiB free on C:. The Docker and Compose executables were unavailable, and the Windows WSL launcher reported that WSL was uninstalled. The first machine prerequisite is an available Linux container engine with Compose and E:-backed data storage. Point Docker Desktop's WSL data root at E: before pulling images. The repository location alone does not set the VM disk location. Keep repository files, SEC payloads and optional model/dependency caches on E:. The first image or dependency installation can require network access. Once set up, fixture mode runs independently of SEC, model downloads and provider credentials. [Docker Desktop installation options](https://docs.docker.com/desktop/setup/install/windows-install/) · [Docker's WSL storage guidance](https://docs.docker.com/desktop/features/wsl/)
