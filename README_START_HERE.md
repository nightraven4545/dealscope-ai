# DealScope AI — Codex starter kit

For the current workbench, start with the [M6 README](README.md). The [M6 replay command](README.md#reproduce-the-sec-evidence) isolates question and review writes in a disposable database. The historical M4 smoke below writes questions to both original readers.

**Objective:** Build an independent, evidence-first private-equity diligence workbench as proof of engineering competence for Bain's Associate — Gen AI Full Stack Engineer (Job ID 100086, PEG Innovation Team). This is **not** Bain software and must not be presented as such.

## Open the M5 analyst workbench

On the native E-drive host, open the [fictional workbench](http://127.0.0.1:5173) or the [SEC workbench](http://127.0.0.1:5174). Each web listener proxies the versioned API for one dataset. The original fixture reader on 8000 serves `fx-v1`. The SEC reader on 8001 serves the retained November 20 cohort. Both workbenches can be used offline. Opening an external SEC filing in an ordinary browser requires network access.

| Screen | Reviewer walkthrough |
|---|---|
| Overview | Check the dataset, snapshot date and API readiness. Select a company to see its filing dates, actual period ends, retrieval times, financial coverage and unresolved question count. Expand **Snapshot details** for the complete ID. |
| Benchmarks | Select FY2025. In the SEC workbench, open **MSM FY2025 FCF proxy** to inspect the August 30 period end, formula, cash-flow and PP&E operands, and their filing links. In the finance-seeded fixture, open **FXA FY2025 Gross margin** for both local receipts. The original `fx-v1` reports financial evidence unavailable. |
| Evidence | With FXA selected, ask “What inventory does the fixture company hold?” Choose **Vector** to see the local keyword fallback. Open the pinned passage and verify “The fixture company holds spare parts.” Escape returns focus to the opener. **Accept** adds that finding to the brief. **Reject** records a separate decision. Asking for the unpublished customer spreadsheet yields an unresolved question. Review decisions persist in the selected database. |
| Risks | Select a category to inspect FY2024 and FY2025, actual ends, exact cited lines and missing-source reasons. Comparable wording changes are highlighted. Open an excerpt to inspect the pinned passage. |
| Brief | Follow a finding's citation back to its passage. Reviewer notes autosave in this browser for the current dataset, snapshot and company. **Copy brief** and **Export JSON** each request a fresh, revalidated brief. A blocked or empty brief disables delivery. A numerical export carries the formula, ordered operands and full fact receipts. |

### Replay the offline reviewer tests

From the project root, use the installed Node, Chrome, E-drive Python environment and running native PostgreSQL cluster. The fixture command migrates and finance-seeds a new disposable database, runs the workbench and API on temporary loopback ports, then closes both and drops its database. Only the numerical test requests synthesis from the in-memory test provider. The original browser smokes use the running native demo. The separate SEC check uses read-only requests to 8001 and replays the canonical filing URL in Chrome from its SHA-256-verified retained HTML.

```powershell
$toolsDir = (Resolve-Path '.local').Path
$env:PATH = "$toolsDir\venv\Scripts;$toolsDir\postgres\Library\bin;$env:PATH"
$env:PGPASSFILE = "$toolsDir\pgpass"
$env:TEST_DATABASE_URL = 'postgresql+psycopg://dealscope@127.0.0.1:56432/postgres'
$env:TEMP = "$toolsDir\tmp"
$env:TMP = $env:TEMP
$env:npm_config_cache = "$toolsDir\npm-cache"
$env:M5_SCREENSHOT_DIR = Join-Path (Get-Location).Path '.local\reviewer-screenshots'
npm.cmd --prefix web run typecheck
npm.cmd --prefix web run build
npm.cmd --prefix web run test:ui
npm.cmd --prefix web run test:e2e
npm.cmd --prefix web run test:sec
```

Each browser replay can run independently. Omit `M5_SCREENSHOT_DIR` to skip capture. The fixture gate needs no running web or API listener. The SEC check additionally needs the recorded SEC snapshot and retained filing bytes under `data/raw/sec`. The [M5 acceptance record](PROGRESS.md#m5-acceptance-record--november-20-2026) links the recorded captures.

To restart the SEC web listener, run the following in a separate PowerShell window from the project root after starting the [SEC reader on 8001](#m2-on-native-windows). Ctrl+C stops this web listener.

```powershell
$env:API_PROXY_TARGET = 'http://127.0.0.1:8001'
$env:VITE_API_ORIGIN = ''
npm.cmd --prefix web run dev -- --host 127.0.0.1 --port 5174 --strictPort
```

## Run the M1 fictional demo

On this host the native readers occupy ports 8000 and 5173. Use the [isolated Compose instructions](README.md#start-a-fresh-interactive-fixture) for the verified E-drive disk location and ports 18006 and 15176. The historical M1 commands below use default ports on a fresh machine. The first build downloads dependencies. Once built, the fixture walkthrough works offline.

Start the services from the project root.

```powershell
docker compose config --quiet
docker compose up --build -d --wait
docker compose exec -T api alembic current --check-heads
docker compose exec -T api python -m app.cli seed-fixtures
Invoke-RestMethod http://localhost:8000/api/v1/companies
```

Open [the local company list](http://localhost:5173). The fixture snapshot contains Example Distribution A (FXA) and Example Distribution B (FXB). A migrated database becomes ready before publication. Until the seed runs, the company list shows an unavailable state. Use **Retry** after seeding. Rerunning the seed preserves the published rows and IDs.

```powershell
docker compose exec -T api python -m app.cli seed-fixtures
docker compose exec -T api pytest
docker compose exec -T api ruff check .
docker compose exec -T web npm run typecheck
docker compose exec -T web npm run build
docker compose down
```

The backend tests create and remove their own PostgreSQL databases. The ordinary shutdown above preserves the demo database. While the app is running, the host browser smoke test is `npm.cmd --prefix web run test:ui`. It requires the locked web dependencies and an installed Chrome. Set `CHROME_BIN` to select a different Chromium executable. See [PROGRESS.md](PROGRESS.md) for the checks performed on the development machine.

### Restart the verified native demo on this Windows host

The existing E:-drive workspace also contains an ignored local PostgreSQL cluster, credentials and installed dependencies under `.local`. After a reboot, run the following from the project root in PowerShell. The published fixture persists in this cluster.

```powershell
$toolsDir = (Resolve-Path '.local').Path
$env:PATH = "$toolsDir\postgres\Library\bin;$env:PATH"
$env:PGPASSFILE = "$toolsDir\pgpass"
$env:DATABASE_URL = 'postgresql+psycopg://dealscope@127.0.0.1:56432/dealscope'
$env:TEMP = "$toolsDir\tmp"
$env:TMP = $env:TEMP
pg_ctl -D "$toolsDir\host-pgdata" status
if ($LASTEXITCODE -eq 3) {
    pg_ctl -D "$toolsDir\host-pgdata" -l "$toolsDir\host-postgres.log" -o "-h 127.0.0.1 -p 56432" -w start
}
Set-Location backend
& "$toolsDir\venv\Scripts\alembic.exe" upgrade head
if ($LASTEXITCODE -ne 0) { throw 'Native migration failed' }
$env:DATASET_MODE = 'fixture'
& "$toolsDir\venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

The existing host database already contains `fx-v1`. Restarting its reader requires no seed. The current `seed-fixtures` command activates a finance successor and belongs in a fresh demo or test database.

In a second PowerShell window at the project root, run `npm.cmd --prefix web run dev -- --host 127.0.0.1 --port 5173 --strictPort` with the default API proxy and open [the local workbench](http://127.0.0.1:5173). To stop this foreground walkthrough, press Ctrl+C in each server window. From the first window, run `pg_ctl -D "$toolsDir\host-pgdata" -m fast -w stop` to stop PostgreSQL.

## M2 on native Windows

The fixture API on port 8000 serves FXA and FXB. Open the [original FXA passage](http://127.0.0.1:8000/api/v1/filings/fxa-f25/sources/fxa-item1-p1?snapshot_id=fx-v1) to replay its 38-character excerpt. SEC ingestion runs as a separate CLI process and publishes to the SEC dataset.

Use a PowerShell window for ingestion. From the project root, load the installed E-drive environment and run the offline suite.

```powershell
$toolsDir = (Resolve-Path '.local').Path
$env:PATH = "$toolsDir\venv\Scripts;$toolsDir\postgres\Library\bin;$env:PATH"
$env:PGPASSFILE = "$toolsDir\pgpass"
$env:DATABASE_URL = 'postgresql+psycopg://dealscope@127.0.0.1:56432/dealscope'
$env:TEST_DATABASE_URL = 'postgresql+psycopg://dealscope@127.0.0.1:56432/postgres'
$env:TEMP = "$toolsDir\tmp"
$env:TMP = $env:TEMP
$env:UV_CACHE_DIR = "$toolsDir\uv-cache"
$env:UV_PROJECT_ENVIRONMENT = "$toolsDir\venv"
$env:UV_PYTHON = "$toolsDir\venv\Scripts\python.exe"
$env:UV_PYTHON_DOWNLOADS = 'never'
$env:npm_config_cache = "$toolsDir\npm-cache"
Set-Location -LiteralPath 'backend'
python -m pytest tests/test_ingestion.py -q -W error
```

For a live run, review the [SEC fair-access guidance](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data). Set the identifier in the same PowerShell window that will run the CLI. Enter a real operator or organization and a monitored email address.

```powershell
$env:SEC_USER_AGENT = 'DealScopeAI/0.1 {0} ({1})' -f (Read-Host 'Operator or organization'), (Read-Host 'Monitored email address')
```

To inspect the SEC dataset, use a second PowerShell window with the same native database settings, working directory and Python path. Start its read API on another loopback port. Ctrl+C stops this second server.

```powershell
$env:DATASET_MODE = 'sec'
python -m uvicorn app.main:app --host 127.0.0.1 --port 8001 --no-access-log
```

In the ingestion window, run the FAST gate first. The function checks the expected original and companyfacts counts, source links, reporting periods, artifact hashes and ordered chunk-ID digests across both passes. A failed gate stops the sequence.

```powershell
function Confirm-SecReplay([string]$tickerList, [string]$yearList, [int]$originalCount, [int]$factsCount) {
    $baseline = $null
    foreach ($pass in 1,2) {
        python -m app.cli ingest-sec --tickers $tickerList --fiscal-years $yearList --as-of 2026-11-20
        if ($LASTEXITCODE -ne 0) { throw 'See ../data/data_profile.json for the failed stage' }
        $run = Get-Content -Raw -LiteralPath '..\data\data_profile.json' | ConvertFrom-Json
        $originals = @($run.parse | Where-Object { $_.form -eq '10-K' })
        $accessions = @($originals.accession | Sort-Object -Unique)
        if ($run.status -ne 'committed' -or $accessions.Count -ne $originalCount -or $run.counts.companyfacts -ne $factsCount) {
            throw 'Unexpected published coverage'
        }
        if ($tickerList -eq 'FAST' -and ($originals[0].accession -ne '0000815556-26-000009' -or $originals[0].period_end -ne '2025-12-31')) {
            throw 'FAST discovery disagrees with the preflight'
        }
        $receipts = @($run.artifacts | ForEach-Object { "$($_.url) $($_.sha256)" } | Sort-Object)
        $chunks = @($run.parse | ForEach-Object { "$($_.accession) $($_.chunk_ids_sha256)" } | Sort-Object)
        $signature = (@($run.active_snapshot_id) + $receipts + $chunks) -join '|'
        if ($pass -eq 2 -and ($signature -ne $baseline -or $run.counts.http_attempts -ne 0)) { throw 'Replay differs' }
        $baseline = $signature
        foreach ($filing in $run.parse) {
            $source = Invoke-RestMethod ("http://127.0.0.1:8001" + $filing.sample.href)
            if ($source.chunk_id -ne $filing.sample.chunk_id -or $source.accession -ne $filing.accession -or $source.period_end -ne $filing.period_end -or $source.canonical_url -ne $filing.canonical_url -or -not $source.excerpt) {
                throw 'Source lineage failed to replay'
            }
        }
    }
}
Confirm-SecReplay 'FAST' '2025' 1 1
Confirm-SecReplay 'FAST,GWW,MSM,AIT' '2024,2025' 8 4
```

Each run writes the latest attempt to `data/data_profile.json` at the project root. It includes the job ID, the active SEC snapshot, HTTP outcomes, byte counts, checksums, parser warnings and a pinned source link for each parsed filing. Previous jobs are available at `GET /api/v1/ingestion-jobs/{id}` on the SEC-mode API. Source bytes live under `data/raw/sec/<sha256>`. Repeat the same CLI command to verify and reuse cached bytes. Add `--refresh` to request fresh responses and create a successor snapshot if the evidence changes. A long SEC cooldown includes the earliest retry time in the job failure.

## M3 financial benchmarks on native Windows

Load the E-drive environment through the change to the backend directory in the [native setup](#m2-on-native-windows). The SEC CLI checks the retained files against their published hashes. The date selects the active SEC corpus for that cutoff. An exact manifest ID selects the original evidence for replay.

```powershell
alembic upgrade head
alembic current --check-heads
alembic check
python -m app.cli reconcile --snapshot sec-90841e8c21c7482948c316285b06aa5d10be20db1e8a948d923ad3beb53d131f
python -m app.cli reconcile --snapshot 2026-11-20
python -m pytest tests/test_finance.py -q -W error
```

Use the SEC-mode reader on loopback port 8001 described above. Open the [benchmark panel JSON](http://127.0.0.1:8001/api/v1/benchmarks) or a [single formula with both receipts](http://127.0.0.1:8001/api/v1/benchmarks?tickers=MSM&years=2025&metrics=fcf_proxy). From the same native backend environment, run `python checks/verify_m3.py` to check the four-issuer panel against retained observations and primary statement cells. The [M3 evaluation report](docs/EVALUATION_REPORT.md) lists the measured coverage and reasoned gaps.

For the fictional dataset, `python -m app.cli seed-fixtures` publishes a versioned successor with two years of FXA inputs. Repeating the seed reuses that version. A fixture-mode reader running the M3 code serves `/api/v1/benchmarks?tickers=FXA&years=2024,2025`. The historical passage link with `snapshot_id=fx-v1` continues to resolve. The native M3 acceptance exercised the seed in disposable databases and kept the existing port-8000 demo serving its original fixture.

## M4 native evidence and review

From the [native environment setup](#m2-on-native-windows), use the E-drive Python in the backend directory. Apply `alembic upgrade head` and start the fixture reader on loopback port 8000 and the SEC reader on 8001 with their respective `DATASET_MODE` settings. The existing SEC financial snapshot and its passage links supply the entire M4 corpus offline. The fixture question also works on the original `fx-v1` publication.

```powershell
$base = 'http://127.0.0.1:8000'
$q = @{question='What inventory does the fixture company hold?';tickers=@('FXA');years=@(2025);retrieval_mode='keyword';answer_mode='passages'}
$r = Invoke-RestMethod "$base/api/v1/questions" -Method Post -ContentType 'application/json' -Body ($q | ConvertTo-Json)
$p = Invoke-RestMethod ($base + $r.sources[0].href)
if ($p.excerpt -cne $r.sources[0].excerpt) { throw 'Pinned excerpt differs' }
$p.excerpt
python checks/verify_m4.py
python -m app.cli evaluate --snapshot 2026-11-20 --gold ../eval/gold.draft.jsonl
python -m pytest tests/test_evidence.py -q -W error
```

The native check accepts its own fixture passage, reads it back in the brief, then records a rejection. It also replays the SEC sources for each issuer's risk register and checks the MSC FY2025 FCF operand links. Inspect [Fastenal's risk register](http://127.0.0.1:8001/api/v1/risks?company=FAST) and the [local fixture brief](http://127.0.0.1:8000/api/v1/brief?company=FXA). The question response identifies the ranker that ran and any fallback warning.

**Optional vectors.** Provision CPU PyTorch and Transformers in the E-drive Python environment and a local Hugging Face cache with the tokenizer and safetensors weights for `sentence-transformers/all-MiniLM-L6-v2` revision `c9745ed1d9f207416be6d2e6f8de32d1f16199bf`. Set `EMBEDDING_CACHE_DIR` to that cache in both the CLI and reader environments. The loader uses local files only. A compatible 384-dimensional encoder can be selected with `EMBEDDING_MODEL` and its 40-character commit in `EMBEDDING_REVISION`. The indexer reads the actual pinned excerpts. It emits revision, indexed and missing counts, elapsed seconds and database vector bytes. An unavailable encoder returns exit code 2. For a configured Windows run, record peak working set and model disk usage alongside the CLI output.

```powershell
python -m app.cli index-embeddings --snapshot 2026-11-20
```

**Optional synthesis.** The native demo starts with synthesis disabled. To use an operator-provisioned chat-completions server, supply `SYNTHESIS_ENABLED=1`, `SYNTHESIS_URL`, `SYNTHESIS_MODEL`, `SYNTHESIS_API_KEY` and a positive `SYNTHESIS_MAX_CALLS` in the API process environment. The call budget lasts for the life of that process. Each request with `answer_mode=synthesize` allows one provider call, with a 24,000-byte prompt bound, a 700-token output limit and a 12-second I/O timeout. The server validates the structured response and assembles the answer. A disabled or unavailable provider leaves the ranked passages usable. The fixtures exercise the adapter with an in-memory transport.

**Evaluation.** Use a separate reviewed JSONL file to measure quality. Each reviewed case needs its immutable snapshot ID, reviewer identifier, answer or abstention rationale and, for answerable cases, the accession, section and exact supporting chunk IDs. Comparative cases can add tickers, years and per-chunk accession/section pairs in `other_sources`. Optional `judgments` bind a human label to exact claim text, citation IDs and supporting quotes. Optional `expected_metric`, `expected_value` and `tolerance` enable a numeric agreement check. Use `--mode keyword|vector|hybrid` for a single ranker and `--answer-mode synthesize` to evaluate configured synthesis. Evaluation isolates its temporary findings from the reviewer's brief and persists the run summary and digest. [Evaluation evidence](docs/EVALUATION_REPORT.md)

## Original starter workflow

1. Create an empty private local directory or GitHub repository named `dealscope-ai`.
2. Copy all files from this starter kit into its root. Keep `AGENTS.md`, `PRODUCT_SPEC.md`, `CODEX_PROMPTS.md`, `DATA_SOURCES.md`, and `EVALUATION_PLAN.md` tracked in Git.
3. Launch Codex in that directory (Codex IDE extension or CLI). Start with **Prompt 0** in `CODEX_PROMPTS.md` in **plan mode**, review the plan, then run Prompt 1. Continue one milestone at a time; do not ask Codex to complete the whole platform in one response.
4. Before each new milestone, require Codex to read `AGENTS.md`, `PRODUCT_SPEC.md`, the current milestone section, and `PROGRESS.md`.
5. After every milestone: run tests, inspect files and demo behavior, record factual test results, then commit.
6. Use `git remote add origin <your repo URL>` and push only after secrets/data checks. Codex must not push or deploy without explicit approval.

## What the result must demonstrate

- Controlled EDGAR ingestion, source retention and dataset provenance
- Deterministic financial ratios and correct year-end matching
- Postgres relational modeling, SQL and indexes
- Retrieval from public disclosures with auditable citations
- Clearly bounded LLM analysis and abstention when evidence is missing
- FastAPI REST endpoints, a purposeful React/TypeScript application
- Tests, evaluation, Docker, CI, a usable README and a measured demo

## Pragmatic build order

M0 contracts & plan -> M1 local app/DB -> M2 SEC ingestion -> M3 financial normalization -> M4 retrieval & GenAI -> M5 UI -> M6 evaluation, release. Release a simple but real version before adding PDF export, GraphQL, WebSocket streaming, S3/AWS, or agents.

## Research vs implementation

The problem, real companies, SEC data source and initial scope have been selected. Codex may check official API documentation and library versions during implementation but must not silently broaden the problem or make up investment recommendations. Do not train an LLM or attempt to reproduce private Bain tooling.

## Primary references

- Job mirror: https://www.efinancialcareers.com/jobs-India-New_Delhi-Associate_-_Gen_AI_Full_stack_Engineer.id23702512
- SEC APIs: https://www.sec.gov/search-filings/edgar-application-programming-interfaces
- SEC access rules: https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data
- Codex durable project plans: https://developers.openai.com/blog/run-long-horizon-tasks-with-codex

The companies selected are **illustrative public comparables**, not actual investment targets. A buyout of any of them is not asserted or implied.
