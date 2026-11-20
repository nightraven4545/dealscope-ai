# DealScope AI delivery plan

**Current checkpoint:** M0, documentation only. Work in `E:\Chatgpt\Codex\New folder` for this project. Implement one milestone at a time. Before changes, read the [repository instructions](AGENTS.md), [product scope](PRODUCT_SPEC.md), [progress log](PROGRESS.md) and the applicable milestone brief. At each gate record the changed files, exact commands, actual results, blockers and next action. Stop at that milestone.

The reviewer demo follows a figure from a peer table to its financial operands, follows a disclosure to its exact passage, and opens a brief assembled from accepted evidence. A second question demonstrates what the filings cannot establish. FAST, GWW, MSM and AIT are public comparables. FY2024/FY2025 are the eight primary narrative sources, FY2023–FY2025 the financial panel, and November 20, 2026 the inclusive evidence cutoff in America/New_York.

| Contract | What it settles |
|---|---|
| [Architecture](docs/ARCHITECTURE.md) | Runtime, schema and indexes, source versions, job states, retrieval, retention and failures |
| [API contract](docs/API_CONTRACT.md) | HTTP routes, example payloads, dataset and error semantics, evidence and review flows |
| [Metric dictionary](docs/METRIC_DICTIONARY.md) | Twelve metric IDs, candidate tags, actual periods, revision priority, formulas, nulls and test expectations |
| [SEC preflight](docs/SEC_PREFLIGHT.md) | Verified official sources, access rules, planned FAST replay and measured data profile |
| [Decisions](docs/DECISIONS.md) | Approved defaults, costs, security boundary, unresolved measurements and triggers for extensions |

## M1 — Local foundation and fictional demo

**Finish line:** A reviewer can open the local web app, see exactly two clearly labeled fictional companies returned by the database, and reproduce the tests. This is the first implementation milestone.

**Machine prerequisite.** The planning session found about 212 GiB free on E: and 12 GiB on C:. Docker Compose was unavailable and Windows reported that WSL was uninstalled. Arrange WSL 2 and Docker Desktop as a separate machine setup. Configure Docker's Linux data disk under `E:\Chatgpt\DockerData` and verify the location in Docker Desktop before pulling images. Keep raw data, model weights, browser downloads and dependency caches on E: or in the E:-backed containers. Project setup and initial image/dependency builds may need internet. The seeded walkthrough must run after setup with no SEC, model or paid-provider access. [Docker Desktop Windows setup](https://docs.docker.com/desktop/setup/install/windows-install/)

**Files**

- Root runtime and exclusions: `compose.yaml`, `.env.example`, `.gitignore`, `.dockerignore` and `fixtures/demo.json`. Bind web/API host ports to loopback and keep the DB internal. Mount `./data:/workspace/data` and `./fixtures:/workspace/fixtures:ro` into the API and CI test containers. Configure environment values with safe fixture defaults. Exclude real secrets, raw sources, profiles and caches.
- Backend: `backend/Dockerfile`, `backend/pyproject.toml`, `backend/uv.lock`, `backend/alembic.ini`, `backend/alembic/env.py`, `backend/alembic/versions/0001_foundation.py`, `backend/app/{__init__,main,db,models,cli}.py` and `backend/tests/test_foundation.py`. Pin Python 3.12 and a compatible PostgreSQL/pgvector image, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, pytest and Ruff. Enable pgvector through the migration. API container workdir is `/workspace/backend`.
- Frontend: `web/Dockerfile`, `web/{package.json,package-lock.json,tsconfig.json,vite.config.ts,index.html}` and `web/src/{main.tsx,App.tsx,api.ts}`. Implement a typed client, actual API list and visible loading, empty and error states. Supply a `typecheck` script. Paths in braces denote individual planned files.
- Apply Alembic migrations once at local startup after DB health succeeds. Expose `GET /api/v1/health`, `/ready`, `/companies` and `/companies/{ticker}/filings`. Configure isolated PostgreSQL test storage so pytest cannot alter the reviewer's current snapshot. Use FXA and FXB for fixtures. Include the synthetic passage “The fixture company holds spare parts.” so the M4 retrieval smoke has a known positive case.

The migration command below requires Alembic 1.17.1 or later. Choose and lock a compatible release in M1. Define DB, API readiness and web health checks so Compose's `--wait` verifies startup. [Alembic migration-head check](https://alembic.sqlalchemy.org/en/latest/api/commands.html#alembic.command.current) · [Compose startup options](https://docs.docker.com/reference/cli/docker/compose/up/)

**Run from PowerShell after the runtime prerequisite is satisfied**

```powershell
Set-Location -LiteralPath 'E:\Chatgpt\Codex\New folder'
docker info
docker compose version
docker compose config --quiet
docker compose up --build -d --wait
docker compose exec -T api alembic current --check-heads
docker compose exec -T api python -m app.cli seed-fixtures
docker compose exec -T api python -m app.cli seed-fixtures
docker compose exec -T api pytest
docker compose exec -T api ruff check .
docker compose exec -T web npm run typecheck
docker compose exec -T web npm run build
Invoke-RestMethod http://localhost:8000/api/v1/ready
Invoke-RestMethod http://localhost:8000/api/v1/companies
```

**Pass when** a fresh database migrates, readiness reports the schema current, liveness is independent of DB connectivity, and a DB outage produces a structured 503 readiness response. Verify both seed runs yield the same rows and source IDs, duplicate filing constraints hold, invalid inputs return the documented errors, and the UI shows mode `fixture`. Inspect the two companies at `http://localhost:5173`. Record lint, pytest, typecheck and build results individually. Stop after M1.

## M2 — Discover, ingest and replay annual filings

**Files:** `backend/app/sec/{client,discovery,ingest,parser}.py`, `backend/app/routes/sources.py`, `backend/app/routes/ingestion_jobs.py`, `backend/alembic/versions/0002_ingestion.py`, `backend/tests/test_ingestion.py`, small `fixtures/sec/` HTTP and HTML examples, and generated `data/data_profile.json`. Extend the established CLI/models and route registration. Capture bounded source chunks and coordinates here so the M2 source endpoint and M4 search share source identities.

**Run offline first.** Test the declared User-Agent gate, aggregate limiter, responses to 403/429/timeouts, historical submissions arrays, safe archive paths, visible text/table extraction, interruption and old-snapshot availability. Configure a genuine contact locally for live work. Then run the exact FAST discovery and repeat it before requesting the cohort.

```powershell
docker compose exec -T api pytest tests/test_ingestion.py
docker compose exec -T api python -m app.cli ingest-sec --tickers FAST --fiscal-years 2025
docker compose exec -T api python -m app.cli ingest-sec --tickers FAST --fiscal-years 2025
docker compose exec -T api python -m app.cli ingest-sec --tickers 'FAST,GWW,MSM,AIT' --fiscal-years '2024,2025' --as-of 2026-11-20
Get-Content -Raw -LiteralPath '.\data\data_profile.json' | ConvertFrom-Json
```

**Pass when** fixtures exercise the HTTP, parser and DB failure paths, and reruns on the same artifacts preserve accession counts, hashes and chunk IDs. Live gate: discover eight distinct original 10-K accessions, four companyfacts responses, exact reporting periods and replayable excerpts. Diagnostics identify omitted sections and parse failures. A failed live run is recorded as pending live validation. Keep the fixture suite usable independently. `ingest-sec` explicitly targets SEC storage. To inspect the published SEC view, set `DATASET_MODE=sec` in the local Compose environment and recreate the API service.

## M3 — Select financial facts and reconcile benchmarks

**Files:** `backend/app/finance/{mapping,selection,metrics}.py`, `backend/app/routes/benchmarks.py`, `backend/alembic/versions/0003_financial_facts.py`, `backend/tests/test_finance.py` and `fixtures/finance/annual_cases.json`. Extend the CLI with `reconcile`. Verify each enabled mapping against the actual issuer and reporting period. Include raw selected fact IDs or ordered formula operands in each benchmark cell.

```powershell
docker compose exec -T api pytest tests/test_finance.py
docker compose exec -T api python -m app.cli reconcile --snapshot 2026-11-20
Invoke-RestMethod 'http://localhost:8000/api/v1/benchmarks?tickers=FAST,MSM&years=2024,2025'
```

The HTTP smoke assumes the SEC view is configured with a published corpus. The `--snapshot` date selects the active SEC manifest for that cutoff. Log its immutable ID and allow an exact manifest ID for replay. `reconcile` reads the existing M2 source artifacts, enumerates candidate facts, records the statement line, column, tag, period, scale and discrepancies, and atomically publishes or reuses a successor manifest with the mapping and receipt digests. This command requires no SEC refetch. An operational failure preserves the prior snapshot. Record data gaps as reasoned nulls in a successfully checked snapshot. Extend `seed-fixtures` to supply two fiscal years of fictional inputs, a valid ratio, a deliberately missing operand and a complete local source receipt, then rerun it before the M5 fixture walkthrough.

**Pass when** at least 20 meaningful fixture assertions cover the dictionary's cases, real dollar values trace to structured observations and derived values recompute from their operands. Verify a real sample spanning each issuer and both duration and instant facts when available. Include the independently sourced MSC FY2025 FCF proxy expectation of USD 240,877,000. Unexplained differences must remain visible and affected cells must remain null. Each peer displays its own reporting date.

## M4 — Retrieval, grounded answers and reviewer APIs

**Files:** `backend/app/{retrieval,synthesis,review,evaluate}.py`, `backend/app/routes/{questions,risks,brief}.py`, `backend/alembic/versions/0004_evidence.py`, `backend/tests/test_evidence.py` and `eval/gold.draft.jsonl`. Extend the M2 source route and CLI. Keep shared claim acceptance and brief assembly on the backend. The optional embedder is installed explicitly, its model revision is pinned and weights are stored on E:. Make gold evaluation invocable now and complete the reviewed dataset in M6.

```powershell
docker compose exec -T api pytest tests/test_evidence.py
$q = @{question='What inventory does the fixture company hold?'; tickers=@('FXA'); years=@(2025); answer_mode='passages'; retrieval_mode='keyword'; top_k=5} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/v1/questions -ContentType 'application/json' -Body $q
```

Run the question smoke with the seeded fixture view active. For a configured vector run on the SEC snapshot, run `docker compose exec -T api python -m app.cli index-embeddings --snapshot 2026-11-20`. Report the pinned model revision, indexed/missing chunks, peak process memory, disk usage and elapsed time. If the model is unavailable, run keyword mode and identify skipped modes.

**Pass when** filtering precedes ranking, exact excerpts replay after a reparse, cross-filing source URLs fail, and citations outside the retrieved set cannot enter a claim. Test empty retrieval, wrong scope, unsupported numerical claims, injected filing instructions, disabled provider and provider timeout. Exercise the three question outcomes, verify both fiscal-year passages in a disclosure comparison and reject brief export of unsourced claims. Run model-adapter tests with a stub. Verify the real vector path before reporting hybrid retrieval as demonstrated.

## M5 — Five-screen analyst workbench

**Files:** `web/src/screens/{Overview,Benchmarks,Evidence,Risks,Brief}.tsx`, `web/src/components/EvidenceDrawer.tsx`, `web/tests/reviewer.spec.ts`, `web/playwright.config.ts` and the existing typed client. Follow the [design brief](DESIGN_BRIEF.md). Use the live versioned routes for counts, readiness, coverage and all source details. Group user-authored notes separately and name their browser-local persistence.

```powershell
docker compose exec -T web npm run typecheck
docker compose exec -T web npm run build
docker compose run --rm web npm run test:e2e
```

M5 supplies the browser and OS dependencies in the E:-backed test environment. Run end-to-end tests against the isolated fixture stack. Browser tests started inside Compose use service hostnames for browser traffic, with the Vite API proxy enabled. Seed/boot the test services before running the suite.

**Pass when** the offline browser reproduces benchmark → source operands → labeled local fact receipt and question → excerpt → review → brief, including a separate unanswerable question. In the SEC walkthrough, open the canonical filing from a real cell. Verify that a numerical brief export includes its formula, operands and receipts. Check keyboard focus and drawer dismissal, actual period ends, fixture labels, empty/error/loading states and no overflow at 1366×768. A risk without retrieved evidence is labeled unknown or requires diligence. Capture genuine screenshots with their dataset mode.

## M6 — Measured evaluation and release evidence

**Files:** `eval/gold.jsonl`, the M4 `backend/app/evaluate.py` and CLI, `backend/tests/test_evaluation.py`, `docs/EVALUATION_REPORT.md`, `docs/demo-script.md`, `README.md` and `.github/workflows/ci.yml`. Mount `./eval` at `/workspace/eval`. Include the commands and a 90-second reviewer walkthrough. Add a license recommendation for the user's decision. Capture a demo link only when the recording exists.

```powershell
docker compose exec -T api alembic current --check-heads
docker compose exec -T api ruff check .
docker compose exec -T api pytest
docker compose exec -T web npm run typecheck
docker compose exec -T web npm run build
docker compose run --rm web npm run test:e2e
docker compose exec -T api python -m app.cli evaluate --snapshot 2026-11-20 --gold /workspace/eval/gold.jsonl
```

**Gold gate.** A human checks at least 30 items against the immutable real corpus. Target 8 operating, 6 risk, 6 comparative, 5 numerical reconciliation and 5 unanswerable. Keep ID, question, ticker(s), FY, expected accession/section/chunk IDs, answerability, expected answer or abstention reason, and the required evidence groups for comparative questions. Record gold hash, reviewer status, snapshot ID and parser/chunker revision. A stale or draft set cannot produce a gold score. [Evaluation plan](EVALUATION_PLAN.md)

**Report gate.** Compare keyword, vector and hybrid; measure optional synthesis separately when configured. Target question-level any-hit recall@5 ≥0.80 on answerable items and 100% resolving citation IDs. Also report all-required-evidence coverage, human-coded claim support with supporting spans, exact abstention and false-refusal counts, decimal agreement with tolerance, and retrieval/total latency p50 and p95 with sample size, hardware, model, cache state and timing window. Zero emitted citations yields N/A for validity. Publish counts and limitations even if targets are missed. Record serious unresolved failures in a severity-ranked punch list.

**Release gate.** A clean fixture walkthrough starts after dependency setup and runs with external data/provider calls disabled. CI runs migrations against PostgreSQL/pgvector, backend checks, frontend checks and a browser smoke on fixture data. Include security cases for cross-dataset IDs, scoped citations, untrusted text, configuration redaction and SEC access failures. Keep test credentials and artificial data distinguishable. A public push or deployment requires separate authorization.
