# DealScope AI

DealScope helps a diligence analyst trace a peer comparison to its financial inputs and a disclosure to its exact filing passage. The five screens cover dataset health, benchmarks, evidence search, risks and a reviewer-controlled brief.

The retained SEC cohort contains Fastenal, W.W. Grainger, MSC Industrial Direct and Applied Industrial Technologies. It covers eight original FY2024–FY2025 annual filings, one amendment and a FY2023–FY2025 financial panel as of November 20, 2026. Period labels use each issuer’s actual fiscal year-end. A separate fictional dataset supports the entire local walkthrough after dependency setup. [Data sources](DATA_SOURCES.md) · [Metric dictionary](docs/METRIC_DICTIONARY.md)

## Local workbench links

These are loopback URLs for this computer, not public app URLs. On GitHub, `127.0.0.1` points to the computer viewing the README. A URL responds only while its service is running. The native readers use ports `5173/8000` (`fx-v1`) and `5174/8001` (SEC). The Docker fixture uses ports `15176/18006` after the [Compose setup](#start-a-fresh-interactive-fixture) below. This repository has no hosted demo.

| Dataset | Web | API | What to inspect |
|---|---|---|---|
| Original fictional demo | [5173](http://127.0.0.1:5173) | [8000 readiness](http://127.0.0.1:8000/api/v1/ready) | `fx-v1` has a replayable FXA passage. Financial mapping is unavailable on this historical fixture. Start it using the [native restart guide](README_START_HERE.md#restart-the-verified-native-demo-on-this-windows-host). |
| Retained SEC reader | [5174](http://127.0.0.1:5174) | [8001 readiness](http://127.0.0.1:8001/api/v1/ready) | Open MSC FY2025 FCF proxy, inspect the two operands and compare its dated risk excerpts. Start it using the [SEC reader instructions](README_START_HERE.md#m2-on-native-windows). |
| Fresh Docker Compose fixture | [15176](http://127.0.0.1:15176) | [18006 readiness](http://127.0.0.1:18006/api/v1/ready) | Run the Compose setup below, then select FXA under Company. |
| Timed disposable replay | Temporary loopback ports | Temporary database | Use the timed replay below for questions, acceptance, abstention and export. |

A question creates a query and pending findings. Use the disposable fixture for review exercises. On this Windows host, start in the project root with the running PostgreSQL cluster and installed Chrome.

```powershell
$rt = (Resolve-Path .local).Path
$env:PATH = "$rt\venv\Scripts;$rt\postgres\Library\bin;$env:PATH"
$env:PGPASSFILE = "$rt\pgpass"
$env:TEST_DATABASE_URL = 'postgresql+psycopg://dealscope@127.0.0.1:56432/postgres'
$env:TEMP = "$rt\tmp"
$env:TMP = $env:TEMP
$env:npm_config_cache = "$rt\npm-cache"
$env:DEALSCOPE_TIMED_DEMO = '1'
try { npm.cmd --prefix web run test:e2e } finally { Remove-Item Env:DEALSCOPE_TIMED_DEMO }
```

The replay opens Chrome headlessly, verifies all five screens at the narration cues, then closes its servers and removes its database. The walkthrough also works manually in a freshly seeded interactive stack. [90-second demo script](docs/demo-script.md) · [Actual M5 screen captures](PROGRESS.md#m5-acceptance-record--november-20-2026) · [Native restart instructions](README_START_HERE.md#restart-the-verified-native-demo-on-this-windows-host)

## Start a fresh interactive fixture

Compose provides PostgreSQL 16 with pgvector, FastAPI, and Vite. Initial provisioning requires image and locked dependency downloads. With the images prepared, fixture startup, search and review work offline.

**Windows storage check.** On this host Docker Desktop uses `E:\Chatgpt\DockerDesktopWSL\disk\docker_data.vhdx`. Its restart log confirmed the move, WSL mounted the data disk, and Linux Engine 29.9.3 responded on `desktop-linux`. Before pulling images on a new setup, check the **Disk image location** in Docker Desktop under **Settings → Resources → Advanced**. Confirm the VHDX is on the intended volume and the engine and mount are active.

```powershell
$cliBin = Join-Path $env:LOCALAPPDATA 'Programs/DockerDesktop/resources/bin'
if (!(Get-Command docker.exe -ErrorAction SilentlyContinue)) { $env:PATH = "$cliBin;$env:PATH" }
wsl.exe --list --verbose
docker context show
docker --context desktop-linux info --format '{{.OSType}} {{.ServerVersion}}'
docker compose version
$dataDisk = 'E:\Chatgpt\DockerDesktopWSL\disk\docker_data.vhdx'
Get-Volume -FilePath $dataDisk | Select-Object DriveLetter,DriveType,FileSystem
wsl.exe -d docker-desktop -- findmnt /mnt/docker-desktop-disk
```

After disk verification, run the following from the project root in one PowerShell session. The project name gives this run its own named PostgreSQL volume. The two published ports bind to loopback.

```powershell
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$env:DOCKER_CONTEXT = 'desktop-linux'
$project = 'dealscope-m6-' + [guid]::NewGuid().ToString('N')
$env:API_HOST_PORT = '18006'
$env:WEB_HOST_PORT = '15176'
$env:WEB_ORIGIN = 'http://127.0.0.1:15176'
$env:DEALSCOPE_DATA_DIR = "./.local/$project"
$env:DATASET_MODE = 'fixture'
$env:SEC_USER_AGENT = ''
New-Item -ItemType Directory -Force -Path $env:DEALSCOPE_DATA_DIR | Out-Null
docker compose -p $project --profile acceptance config --quiet
docker compose -p $project up --build -d --wait db api web
docker compose -p $project exec -T api python -m app.cli seed-fixtures
docker compose -p $project exec -T api python -m app.cli seed-fixtures
Invoke-RestMethod http://127.0.0.1:18006/api/v1/ready
Invoke-RestMethod http://127.0.0.1:15176/api/v1/companies
```

Open the [disposable workbench](http://127.0.0.1:15176). Select FXA under Company. To complete the separate **container acceptance gate**, run the following in the same session. The browser target checks the running web stack and executes the isolated reviewer harness using PostgreSQL, Python, Node and Chromium.

```powershell
docker compose -p $project exec -T api alembic current --check-heads
docker compose -p $project exec -T api alembic check
docker compose -p $project exec -T api ruff check .
docker compose -p $project exec -T api python -m pytest -q -W error
docker compose -p $project exec -T web npm run typecheck
docker compose -p $project exec -T web npm run build
docker compose -p $project --profile acceptance build browser-check
docker compose -p $project --profile acceptance run --rm browser-check
```

When finished with this disposable project, `docker compose -p $project --profile acceptance down --volumes` removes its containers and named volume. The native readers use different storage and ports.

### Native setup on a fresh checkout

Supply Python 3.12, uv 0.11.28, Node 24, Chrome, and PostgreSQL 16 with pgvector available to the server. Set `DATABASE_URL` to a **fresh demo database** and `TEST_DATABASE_URL` to a local maintenance database whose role can create disposable databases. Credentials belong in the process environment or local password file. The Windows commands below install the locked packages and start the fixture API.

```powershell
uv sync --project backend --frozen --no-install-project
npm.cmd --prefix web ci --no-audit --no-fund
$env:DATASET_MODE = 'fixture'
$env:SYNTHESIS_ENABLED = '0'
$env:WEB_ORIGIN = 'http://127.0.0.1:15176'
Set-Location backend
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe -m app.cli seed-fixtures
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 18006
```

In a second terminal at the root, set `$env:API_PROXY_TARGET='http://127.0.0.1:18006'` and run `npm.cmd --prefix web run dev -- --host 127.0.0.1 --port 15176 --strictPort`. The E-drive acceptance used its existing locked dependency caches for a fresh installation. The GitHub workflow lists the Linux commands. [Offline fixture workflow](.github/workflows/ci.yml)

## Reproduce the SEC evidence

The original reader serves `sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361`. On this host, run the following from the project root with PowerShell 7.3 or later.

```powershell
pwsh -NoProfile -File backend/checks/replay_m6.ps1
```

The runner reads the live database into a new local database, omitting review history. It evaluates the draft workload, replays ingestion twice from verified bytes, exercises an isolated HTTP question server, checks all four risk registers, and verifies the benchmark panel from the retained statements. It checks both reader identities and review counts, removes the disposable database and prints the local JSON output directory. Fresh clones of the project need the separately acquired corpus for this command. The fictional demo uses only the small checked-in records.

For a new SEC acquisition, configure a genuine `SEC_USER_AGENT` locally, then use the documented FAST-first ingestion procedure in a dedicated SEC database. In the backend environment, `python -m app.cli ingest-sec --tickers FAST,GWW,MSM,AIT --fiscal-years 2024,2025 --cache-only` permits an existing job to replay verified files without HTTP. Missing receipts or damaged files fail explicitly. Reconciliation publishes the financial successor. [Acquisition and reconciliation instructions](README_START_HERE.md#m2-on-native-windows) · [SEC preflight](docs/SEC_PREFLIGHT.md)

## Evaluation and limitations

On the 30-case draft workload, keyword retrieval returned 105 references. All 105 replayed, and 15 of the 25 source-backed questions retrieved at least one proposed anchor in the top five. Five numerical checks matched the selected structured facts. Vector and hybrid requests used keyword fallback on this host. Synthesis was disabled. Independent reviewers should start with the reviewer packet before consulting the evaluation report's retrieval results and second-pass suggestions. [Reviewer packet](eval/REVIEW.md) · [Evaluation report](docs/EVALUATION_REPORT.md) · [Machine-readable run](eval/runs/m6-native.json)

Only accepted, revalidated findings can enter an exportable brief. Missing evidence stays visible. Different fiscal year-ends, absent cash PP&E tags and out-of-scope prior years limit some comparisons. A change in disclosure wording describes the two selected excerpts. The local tool provides source material for diligence. [Architecture and ERD](docs/ARCHITECTURE.md) · [API contract](docs/API_CONTRACT.md) · [Acceptance record](PROGRESS.md)

## License

DealScope AI's original application code and project-authored documentation are licensed under Apache License 2.0. Third-party dependencies and optional model files retain their own licenses. Issuers retain their rights in their filing text and trademarks, including excerpts reproduced in evaluation records or screenshots. [Apache License 2.0](LICENSE)
