# Project progress

**November 20, 2026 · M6 passed native and Docker Compose engineering acceptance.** Docker passed 104 backend tests and seven fixture browser tests on the E-drive disk. The native run passed 104 backend tests, eight Chrome regressions and a separate 90.00-second rehearsal. Thirty SEC evaluation labels await independent review. [Measured results](docs/EVALUATION_REPORT.md) · [Reviewer packet](eval/REVIEW.md)

| Milestone | Status | Checks actually run | Blocker or remaining evidence | Next action |
|---|---|---|---|---|
| M0 plan and contracts | Complete | Starter integrity, document links, example JSON, planned PowerShell syntax, endpoint and metric inventory, citation and operand consistency | M0 record below | Approved contracts used in M1 |
| M1 app, database and fixtures | Native acceptance passed · Compose fixture verified at M6 | Native migration, outage and recovery, 18 backend tests and 2 Chrome tests. M6 exercised container health, repeat seed, backend and web checks. | Historical M1 results below | See the [M1 acceptance criteria](PLAN.md) |
| M2 SEC ingestion | Native offline and live acceptance passed | Four committed jobs. Both replays matched snapshot, artifact hashes and chunk IDs with zero SEC requests. Earlier offline suite passed 59 tests including 41 M2 tests. | Native live gates complete | Retain the frozen cohort for the next milestone. |
| M3 financial benchmarks | Complete · native acceptance passed | 77 backend tests, including 18 M3 cases. Nine independent statement checks, 161 observation IDs, two identical final offline replays, native API and fixture smoke. | AIT cash PP&E purchases and FCF proxy are unavailable. All four FY2023 growth rates lack an in-scope prior year. | Use the frozen finance successor for subsequent work |
| M4 retrieval and optional synthesis | Implemented · native keyword and review acceptance passed | 21 M4 tests, 98 total backend tests, migration/drift checks, native fixture and SEC replays, all four risk registers, draft evaluation | Optional encoder and generator unavailable for real-model evaluation. Zero reviewed gold cases. | Hand off the versioned APIs to the separate M5 chat |
| M5 reviewer interface | Native acceptance passed | Five screens, 8 Chrome checks, 98 backend regressions, Ruff, typecheck, production build and 10 labeled captures | The SEC walkthrough ran on the native reader | Replay the isolated fixture in Compose or use the native SEC reader |
| M6 evaluation and release | Native and Compose engineering acceptance passed · Apache 2.0 selected | 104 backend tests in each environment, 8 native and 7 container browser regressions, timed native demo, independent SEC replay, clean local CI equivalent | All 30 labels await human adjudication. Hosted CI has no run. | Record independent case decisions, then score the approved rows |

## M6 acceptance record · November 20, 2026

The evaluator diagnostics, reviewer packet, fixture-only CI definition and timed demo were verified locally before Git initialization. The frozen case set contains 30 drafts and zero human-reviewed labels. [Evaluation and latency tables](docs/EVALUATION_REPORT.md) · [Per-case run evidence](eval/runs/m6-native.json) · [Human approval guide](eval/REVIEW.md)

### Verification actually run

All application checks used the existing E-drive caches, scratch space and native PostgreSQL 16.15 with pgvector 0.8.6. The normal backend entry points and both protected web origins were exercised. Replays and review writes ran in expendable databases.

| Command or check | Actual result |
|---|---|
| `python -m pytest tests/test_evaluation.py tests/test_finance.py::test_sec_reconcile_cli_replay_and_failed_publication tests/test_ingestion.py::test_cli_publishes_offline_to_sec_while_default_api_serves_demo -q -W error --tb=short` | Eight focused checks passed in 10.35 s. The earlier regression run failed when ingestion reactivated a source-only parent after successful reconciliation. |
| In the working backend, `python -m pytest -q -W error` | **104 passed in 36.08 s**. M5 baseline was 98. The six new evaluator tests cover draft isolation, source and human review checks, comparative alternatives, decimal tolerances, empty denominators, effective rankers and literal question input. Existing ingestion and finance tests now cover cache-only replay and preservation of financial publication. SEC and provider HTTP tests use in-memory transports. The test fixture rejects live HTTP transport. |
| `ruff check backend`, `ruff format --check` on the ten changed Python files, `uv lock --check --offline --project backend` | Ruff passed. Ten files were already formatted. The offline lock resolved 34 packages. |
| Fresh E-drive source copy with no SEC corpus. `uv sync --frozen --offline --no-install-project`, `npm ci --offline --no-audit --no-fund`, `alembic upgrade head`, `alembic current --check-heads`, `alembic check`, `ruff check .`, `python -m pytest -q -W error`, `python -m app.cli seed-fixtures` twice | Migration reached `0004_evidence` and reported no drift. **104 passed in 45.36 s**. Both seeds returned `fixture-96375a6bc0f00515d098e26984657bee3931b73877ede02f04bd8b40e0db22b9`. The first harness attempt selected Windows’ base Python without pytest. The rerun used the fresh environment executable. |
| Same clean copy, `npm run typecheck`, `npm run build`, `npm run test:ui`, `npm run test:e2e` | Typecheck and the 23-module production build passed. Two Chrome smokes passed in 7.34 s. Five isolated reviewer tests passed in 16.82 s. API and Vite used temporary ports. The harness removed its database. This is the local CI-equivalent run. |
| In the working web directory, `npm run typecheck`, `npm run build`, `npm run test:ui`, `npm run test:e2e`, `npm run test:sec` | Typecheck passed. Vite built 23 modules in 2.27 s. **Eight Chrome regressions passed**, split into 2 fixture smokes in 3.47 s, 5 disposable reviewer tests in 6.44 s and 1 read-only SEC walkthrough in 4.04 s. The new conflicting-offset test initially failed on the old drawer and passed after the fix. |
| `DEALSCOPE_TIMED_DEMO=1` with `npm --prefix web run test:e2e` | One additional, separately paced Chrome rehearsal passed. **90.00 s** from ready Overview to the closing cue. Setup, five screens, export and teardown took 93.76 s in pytest. Synthesis was disabled. [Script](docs/demo-script.md) |
| `pwsh -NoProfile -File backend/checks/replay_m6.ps1` | End-to-end replay exited 0. The runner used a read-only source dump, restored a temporary database without reviewer rows, ran the CLI and HTTP verifier, checked protected state, and removed its database. The checked-in evidence preserves the resulting JSON. |
| In that clone, `python -m app.cli evaluate --snapshot sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361 --gold <project>/eval/gold.draft.jsonl --diagnostics` | 30 cases, 8 operating / 6 risk / 6 comparative / 5 numerical / 5 unanswerable candidates. Thirty keyword requests, thirty vector requests falling back to keyword and thirty hybrid requests falling back to keyword. The keyword pass found a proposed anchor in 15/25 questions and every required group in 14/25. Each pass produced five raw abstentions. The reviewed-quality fields were unavailable. |
| `python -m checks.verify_m6` | Two consecutive cache-only ingestion passes reproduced the recorded accession, artifact and chunk signature and preserved the financial successor, with zero HTTP attempts. Read-only risk replay matched 54 citations and 26 wording pairs. All 105 returned keyword references matched the protected SEC reader, across 97 distinct URLs. The 30-question HTTP run measured 62.863/113.226 ms at p50/p95. A hybrid synthesis request returned keyword passages and both availability warnings. Each dataset rejected the other dataset’s source. |
| `python checks/verify_m3.py`, with read-only PostgreSQL and port 8001 | Verified 161 fact pointers, nine independent statement samples, 93 as-filed and 41 derived cells. The 10 missing cells kept their reasons. The receipt and fact-ID digests matched M3. All five M6 numerical benchmark expectations matched exact ordered facts and zero-USD tolerance. |
| Local Windows `git -c core.autocrlf=true checkout-index --all` in an expendable scratch index | Reproduced a changed draft hash before adding line-ending attributes. With the attributes, the draft JSONL, combined evidence JSON and representative financial fixture checked out byte-identical. The project root remained outside Git. |
| Standalone `docker-compose.exe version`, `ls --format json`, installed `docker context show`, `docker info`, `docker compose version`, `wsl.exe --list --verbose`, isolated `compose --profile acceptance config --quiet` | Initial probes found no engine. The final host probe reached `desktop-linux`, Linux Engine **29.9.3**, with Docker Desktop running on WSL 2. Compose **v2.39.4** and the installed **v5.7.0** parsed the configuration. The rendered project used loopback 18006/15176, a project-specific PostgreSQL volume, scratch data and the test-only browser target. |
| Docker storage inspection | The default Docker data VHDX existed at `%LOCALAPPDATA%\Docker\wsl\disk\docker_data.vhdx` on fixed NTFS volume C:. Its parent directories showed no reparse redirection. The designated `E:\Chatgpt\DockerData` was absent. No image pull, build, container acceptance, host install, reboot or relocation was performed. [Exact resume procedure](README.md#start-a-fresh-interactive-fixture) |

### Final local handoff · November 20, 2026

All four reader ports and PostgreSQL port 56432 initially refused connections. PostgreSQL 16.15 completed automatic crash recovery on the existing E-drive cluster and reported schema `0004_evidence`. The restored APIs and web proxies each returned HTTP 200 for readiness and companies before and after database cleanup. Both web roots also returned 200.

| Reader (API / web) | Active snapshot | Queries / findings / evaluation runs | Reviewer-decision MD5 |
|---|---|---|---|
| Fixture · 8000 / 5173 | `fx-v1` | 8 / 7 / 0 | `fca866930f93c5f1313c48812880b7eb` |
| SEC · 8001 / 5174 | `sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361` | 16 / 51 / 2 | `92fbd406d89e1aa3210c54e9baae6237` |

The read-only SQL reproduced both complete rows in `.local/tmp/m6-acceptance/readers.before.txt` before and after cleanup. The database name `dealscope_m6_887a5c3570dc465eaf5b347ed1ac9e78` matched the single line in `database.txt` and the catalog on the restored cluster. It had zero connections. An ordinary `dropdb` removed that database alone. A second catalog lookup returned zero matches.

| Handoff check | Result |
|---|---|
| Native handoff documentation | The saved `doccheck.py` checks covered 68 relative links, three workflow shell blocks and 30 reviewer entries. Including `README_START_HERE.md` and same-document fragments, all 78 local link occurrences across seven documents resolved, including 21 heading fragments. All 41 distinct documented URLs on the four protected readers returned HTTP 200 (59 link occurrences). |
| Evidence integrity | SHA-256 of `eval/gold.draft.jsonl` and `eval/runs/m6-native.json` matched both published hashes in the evaluation report. The combined JSON's evaluation, finance and retained-replay sections each matched the corresponding saved native output. |
| Native handoff file inventory | At the native handoff the inventory matched ten additions and 19 modifications against the saved pre-M6 tree, with zero deletions. The baseline copy omitted ten pre-existing screenshots already listed in its M5 record. The native closeout edited only `PROGRESS.md`. |
| Docker before relocation | During the native handoff, the WSL 2 distribution was stopped and Windows reported the C-drive data VHDX detached. The dockerized run below followed the operator's relocation and Desktop restart. |

### Docker Compose acceptance · November 20, 2026

Docker Desktop recorded the move to `E:\Chatgpt\DockerDesktopWSL\disk\docker_data.vhdx` and restarted its Linux engine. Windows resolved the VHDX to fixed NTFS volume E:, WSL mounted the data disk at `/mnt/docker-desktop-disk`, and the old C-drive file was absent. Engine 29.9.3 and Compose v5.7.0 served the isolated fixture on loopback ports 18006 and 15176. The project used its own PostgreSQL volume and E-drive scratch directory. The command logs are in `.local/tmp/m6-acceptance/dealscope-m6-d633b61a838f4db3afa014418771abbc/`.

| Check actually run | Observed result |
|---|---|
| Render Compose config, then `up --build -d --wait db api web` | All three services became healthy. Before seeding, readiness reported the current schema and a null snapshot. Companies returned 503 `dataset_unavailable`. |
| `exec -T api python -m app.cli seed-fixtures` twice | Both commits published `fixture-96375a6bc0f00515d098e26984657bee3931b73877ede02f04bd8b40e0db22b9`. The first host assertion expected plain text. Reading the CLI's JSON event and checking the published snapshot corrected that assertion. Both ports returned HTTP 200 for readiness and companies, with FXA and FXB. The web root returned 200. |
| API container · Alembic head and drift checks, Ruff, `python -m pytest -q -W error` | `0004_evidence (head)`, no new upgrade operations, Ruff clean, **104 passed in 24.89 s**. |
| Web and browser containers · `npm run typecheck`, `npm run build`, build and run `browser-check` | TypeScript passed. Vite built 23 modules. Chromium passed **2 smoke tests in 1.89 s** and **5 fixture reviewer tests in 6.12 s**. The Python harness for those five passed in 7.07 s. |
| `down --volumes`, project label queries, protected-reader replay | Zero project containers, networks and volumes remained. Ports 18006 and 15176 were free. Before startup and after teardown, eight GETs across the four native endpoints returned the expected snapshots. The complete fixture and SEC database rows matched the saved fingerprints above on both reads. |
| Final handoff checks | All 79 local links across seven documents resolved, including 22 heading fragments. All 23 PowerShell examples in the five edited documents parsed. Both published evidence hashes and the 29-path M6 file inventory matched. |

This Compose closeout changed `README.md`, `README_START_HERE.md`, `docs/DECISIONS.md`, `docs/EVALUATION_REPORT.md` and `PROGRESS.md`.

### Second source review and Apache 2.0 · November 20, 2026

The evaluation report records a second pass through all 30 draft cases. All 31 proposed spans across 25 candidate answerable questions matched the retained text. The report identifies passages that need more context and distinguishes alternatives found by inspecting retrieval results. An independent reviewer still owns the answer, evidence groups and disposition for each case. [Case review](docs/EVALUATION_REPORT.md#second-review-of-the-30-m6-cases) · [Independent reviewer guide](eval/REVIEW.md)

The owner adopted Apache License 2.0 for the original application code and project-authored documentation. This pass added the root license and updated the backend manifest, web manifest and web lockfile, README, decision record, evaluation report and this log. [License](LICENSE)

| Check actually run | Result |
|---|---|
| Source and receipt review | All 31 proposed spans resolved to 22 distinct retained passages. The six comparative cases each cited two filings. All five numerical expectations matched their ordered operand receipts. The five proposed abstentions each had a scope rationale. The 30 labels remain draft. |
| License and packages | The 11,358-byte root license matched the Apache Software Foundation text, SHA-256 `cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30`. The Python and npm manifests and npm lockfile root agreed on `Apache-2.0`. The offline uv lock check passed with 34 packages, and all existing dependency records were preserved. |
| Native regression | `python -m pytest -q -W error` passed **104 tests in 40.81 s** using disposable test databases. Ruff and the web typecheck passed. Vite built 23 modules. |
| Final documentation and evidence | All 30 case rows linked to the matching questions in the original packet. All 116 local links across seven documents resolved, including 54 heading fragments. All 48 distinct protected-reader URLs returned HTTP 200. The frozen draft and run JSON matched both published SHA-256 digests. |
| M6 inventory and protected state | The cumulative file list below matched 11 additions and 22 modifications against the pre-M6 baseline, with zero deletions. Both protected database fingerprints matched the original receipt after the disposable tests. |

**Next local work, in priority order**

1. Have an independent reviewer adjudicate the cases, starting with the questions flagged in the second pass. Save approved rows separately and score that file in a disposable database. Report its case count and category coverage.
2. Rehearse the README's Compose startup from a fresh source-only copy. The existing Compose acceptance used this workspace. The earlier clean-copy rehearsal used the native stack.
3. Once labels are approved, build a compatible index with a pinned local encoder in a disposable database. Evaluate keyword, vector and hybrid retrieval on the same approved cases, verifying the effective ranker before comparing results.

### Changed files

- Evaluator, CLI and replay behavior — `backend/app/evaluate.py`, `backend/app/cli.py`, `backend/app/sec/client.py`, `backend/app/sec/ingest.py`.
- Native verification — `backend/checks/verify_m6.py`, `backend/checks/replay_m6.ps1`.
- Backend and browser harness tests — `backend/tests/test_evaluation.py`, `backend/tests/test_finance.py`, `backend/tests/test_ingestion.py`, `backend/tests/conftest.py`, `backend/tests/reviewer_browser.py`, `web/tests/reviewer.spec.ts`.
- Reader UI — `web/src/components/EvidenceDrawer.tsx`, `web/src/api.ts`.
- Build, CI and byte reproducibility — `.github/workflows/ci.yml`, `compose.yaml`, `web/Dockerfile`, `web/Dockerfile.browser`, `.dockerignore`, `.gitattributes`.
- Project licensing and package metadata — `LICENSE`, `backend/pyproject.toml`, `web/package.json`, `web/package-lock.json`.
- Data and release handoff — `eval/gold.draft.jsonl`, `eval/REVIEW.md`, `eval/runs/m6-native.json`, `README.md`, `README_START_HERE.md`, `docs/EVALUATION_REPORT.md`, `docs/demo-script.md`, `docs/DECISIONS.md`, `PROGRESS.md`.

The Ponytail review retained the existing question handler, source resolver, financial selector, PostgreSQL test fixtures and Playwright driver. The evaluator and operational diagnostics share one measurement path. The CLI uses the existing SEC client for cache-only replay. No schema migration or new application dependency was needed.

### Severity-ranked punch list and owner input

| Priority | Finding and disposition | Next action |
|---|---|---|
| P0 | No unresolved P0 was found in the exercised workflows. | Keep future tests that write review state on a disposable database. |
| P1 · fixed | Byte-identical ingestion could remove the financial successor from the active view. The source drawer could display altered locator metadata when IDs and text still matched. Windows text conversion could change evidence hashes on checkout. | The backend, browser and checkout regressions above verified all three fixes. |
| P1 · evaluation gate | Gold recall, gold abstention correctness and semantic claim support remain unsubstantiated. Ten questions retrieved none of their proposed anchors in the top five, and one further comparison retrieved a single side. | An independent human reviews each case and records the answer, references, alias, date and disposition. Keep unfinished rows in draft. Evaluate the approved set. |
| P1 · container gate closed | The isolated E-backed fixture passed the migration, backend, frontend and browser checks. Both native fingerprints matched after teardown. | Docker setup is complete on this host. |
| P2 · remaining evidence | Hosted Actions has no run. True vector/hybrid and synthesis quality remain unmeasured. | Hosted CI requires separate repository authorization. Measuring vector/hybrid requires a compatible encoder and index. Measuring synthesis support requires a configured provider and independent claim grading. |

Work stopped at M6. The owner subsequently authorized publishing the source to the public GitHub repository `nightraven4545/dealscope-ai`, with credit to `nightraven4545` and `DogInfantry`. The initial commit requests that hosted CI be skipped. Deployment and Prompt 7 remain outside the handoff.

## M5 acceptance record · November 20, 2026

The fixture and SEC APIs remained ready on 8000 and 8001 before and after acceptance. The original fixture still served `fx-v1` and the exact 38-character FXA passage. The SEC reader served `sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361`. The web proxy on 5173 returned the original fixture, and a second loopback-only web listener on 5174 returned the expected SEC snapshot. All browser review writes used the isolated database. [Native replay](README_START_HERE.md#replay-the-offline-reviewer-tests)

| Check actually run | Final result |
|---|---|
| In `web`, `npm.cmd run typecheck` and `npm.cmd run build` | Both exited 0. Vite transformed 23 modules and wrote the production bundle. |
| In `web`, `npm.cmd run test:ui` | Both original Chrome smokes passed in 3.79 s against the demo and intercepted failure/empty responses. The overview fit both 1366 px and 375 px widths. |
| In `web`, `npm.cmd run test:e2e` | Five Chrome tests passed in 9.03 s. The enclosing PostgreSQL setup, migration, finance seed, server lifecycle and teardown passed in 11.00 s. The tests covered keyboard entry, drawer focus, Escape and focus restoration, service errors, loading, retry, empty results and a mismatched snapshot. The captures checked horizontal overflow at 1366×768. |
| In `web`, `npm.cmd run test:sec` | One read-only Chrome walkthrough passed in 6.83 s. The MSC FY2025 FCF proxy displayed USD 240,877,000 for the period ending August 30, 2025. The first operand opened accession `0001003078-25-000123` at its canonical URL. Chrome rendered the retained document after SHA-256 verification and located its consolidated cash flow statement. Both supplier-concentration excerpts replayed from the SEC reader, with exact quotes preserved through highlighting. |
| In `backend`, `python -m pytest -q -W error` | 98 passed in 56.13 s on native PostgreSQL with pgvector. |
| From root, `.local/venv/Scripts/ruff.exe check backend` and `ruff format --check backend/tests/reviewer_browser.py` | All checks passed. The new Python harness passed formatting. |
| From root, `.local/docker-compose.exe config --quiet` | Compose configuration parsed, exit 0. Container acceptance remains deferred. |

**Reviewer evidence.** The inventory search requested vector and reported effective keyword retrieval plus the embedding warning. The question result and accepted brief opened the same pinned excerpt, “The fixture company holds spare parts.” A second passage was rejected. The unpublished spreadsheet question produced an abstention and appeared under unresolved questions. Browser notes survived reload and switching back from FXB. Copy included the revalidated source log and the separately labeled note. With the brief open, a second session rejected its last accepted finding. The next export fetched the updated brief, displayed the block and issued zero downloads.

**Numerical evidence.** The isolated fixture included a test-only gross-margin passage and an in-memory provider response. The backend validated the claim and assembled FXA FY2025 gross margin of 25.00 percent. The downloaded JSON preserved the formula, the ordered gross-profit and revenue fact IDs, and both full receipts. The test compared the exported receipt objects with the fresh API response and checked each reconciliation status and source locator. Native synthesis remains disabled. Review and browser checks do not measure model quality.

**Screenshots.** Each link opens an actual 1366×768 Chrome capture.

| Screen | Fictional finance-seeded fixture | Retained SEC cohort |
|---|---|---|
| Overview | [Company and filing coverage](docs/screenshots/m5/fixture-overview.png) | [MSC coverage](docs/screenshots/m5/sec-overview.png) |
| Benchmarks | [Gross margin and operands](docs/screenshots/m5/fixture-benchmark-receipt.png) | [MSC FCF and canonical receipt](docs/screenshots/m5/sec-benchmark-receipt.png) |
| Evidence | [Keyword fallback and accepted passage](docs/screenshots/m5/fixture-evidence.png) · [Pinned source drawer](docs/screenshots/m5/fixture-pinned-passage.png) | |
| Risks | [Missing source and disclosure gaps](docs/screenshots/m5/fixture-risk-gaps.png) | [Two-year wording comparison](docs/screenshots/m5/sec-risk-wording.png) |
| Brief | [Accepted finding, unresolved question and notes](docs/screenshots/m5/fixture-brief.png) · [Numerical export with test-only provider](docs/screenshots/m5/fixture-numeric-brief-test-provider.png) | |

**Changed files**

- Screens and shared UI — `web/src/screens/{Overview,Benchmarks,Evidence,Risks,Brief}.tsx`, `web/src/components/EvidenceDrawer.tsx`, `web/src/{App.tsx,api.ts,style.css}`, `web/index.html`.
- Routing and verification — `web/vite.config.ts`, `compose.yaml`, `web/package.json`, `web/playwright.config.ts`, `web/tests/reviewer.spec.ts`, `backend/tests/reviewer_browser.py`.
- Handoff — `README_START_HERE.md`, `docs/DECISIONS.md`, `PROGRESS.md` and the ten PNGs linked above. This workspace has no Git repository or commit ID.

The Ponytail pass reused the existing Playwright driver, Node runner and M4 provider-test helpers. Native dialogs supply modal focus containment and Escape handling. The browser checks prompted fixes to select accessible names, focus restoration and one assertion that also matched a hidden screen.

**Blockers and next action.** Native M5 acceptance is complete. The original fixture has no financial mapping. The API exposes neither a cohort-wide review-question count nor an active-snapshot last-ingest timestamp. Those fields display unavailable. Production synthesis is disabled, vector requests fall back to keyword on this host, and Docker acceptance stays deferred. Next action is local reviewer replay. M6 evaluation and release work await separate authorization.

## M4 acceptance record · November 20, 2026

Migration `0004_evidence` indexed the retained passages from `sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361`, cutoff November 20, 2026. The run used the E-drive Python 3.12.10 environment, native PostgreSQL/pgvector, stored filings and M3 financial receipts. The fixture reader continued serving `fx-v1`. Both readers finished ready.

**First slice.** Before implementing the optional modes, the fixture inventory question returned “The fixture company holds spare parts.” The pinned URL replayed all 38 characters. A FAST FY2025 vending search replayed the original SEC passage and accession. An early search for an unpublished customer spreadsheet returned a generic customer mention. The corrected search abstained with zero sources and a management follow-up. A separate off-topic question sharing the word “fixture” also abstained. [Pinned fixture passage](http://127.0.0.1:8000/api/v1/filings/fxa-f25/sources/fxa-item1-p1?snapshot_id=fx-v1) · [First FAST passage](http://127.0.0.1:8001/api/v1/filings/sec-0000815556-0000815556-26-000009/sources/641fc4a8859f8afb0cb381e7ace33cb2dac3becdf00780326b13b016a5758d25?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361)

| Check actually run | Result |
|---|---|
| Native `alembic upgrade head`, `alembic current --check-heads`, `alembic check` | Head `0004_evidence`. No new upgrade operations detected. A disposable-database test also downgraded to M3, upgraded, checked drift and replayed the original source and keyword match. |
| `python -m pytest tests/test_evidence.py -q -W error` and `python -m pytest -q -W error` | **21 M4 tests passed in 26.65 s. All 98 backend tests passed in 66.12 s**, including the 77-test baseline. Initial tests caught a cosine operator call error and a disclosure test comparing unlike form labels. Both were corrected and rerun. |
| `ruff check .` and `ruff format --check` on the 16 affected Python files | Ruff passed. All 16 files passed formatting. |
| `python checks/verify_m4.py` and native HTTP requests | Replayed fixture and SEC question passages. Accepted, exported and rejected the smoke's own fixture finding. Checked all eight categories for each SEC issuer, replayed 54 citations and found 26 comparable wording pairs. Confirmed an abstention and both MSC FCF operand IDs. A synthesis request preserved passages and reported `provider_disabled`. |
| `python checks/verify_m3.py` | Verified 161 fact pointers, nine independent samples, 93 as-filed cells and 41 derived cells. Receipt digest `835090833962866a09ee02c2d1bff5980ccf7dc162c9bd5cd7be874f47680d30` matched M3. |
| `python -m app.cli index-embeddings --snapshot 2026-11-20` | Exit 2, `embedding_unavailable`. Zero indexed, 1,430 missing, zero vector bytes. The final availability probe took 0.193 s. No encoder was loaded. The PostgreSQL tests exercised actual cosine and reciprocal rank fusion queries with a stub encoder. |
| `python -m app.cli evaluate --snapshot 2026-11-20 --gold ../eval/gold.draft.jsonl` | Three draft cases, zero reviewed. All three requested modes recorded `no_reviewed_gold` with null metrics. [Evaluation report](docs/EVALUATION_REPORT.md) |
| Web `npm.cmd run typecheck`, `npm.cmd run build`, `npm.cmd run test:ui`; standalone Compose `config --quiet` | TypeScript passed. Vite built 17 modules. Both existing Chrome tests passed against the fictional demo. Compose configuration validated locally. |

The Ponytail review reused the pinned M2 source query for ranking and replay, the M3 benchmark calculation for numerical validation, and one claim schema for question, review and brief responses. Unsupported numbers, fabricated or wrong-scope citations, injected instructions, malformed provider output, provider timeout, stale vectors, empty retrieval and broken export references all have executable negative cases. Human support judgments remain separate from mechanical validation.

**Changed files**

- Schema and entry points — `backend/alembic/versions/0004_evidence.py`, `backend/app/models.py`, `backend/app/main.py`, `backend/app/cli.py`.
- Evidence services — `backend/app/retrieval.py`, `backend/app/embeddings.py`, `backend/app/synthesis.py`, `backend/app/evaluate.py`.
- Routes — `backend/app/routes/__init__.py`, `sources.py`, `benchmarks.py`, `questions.py`, `risks.py` and `brief.py` in the same directory.
- Verification and configuration — `backend/tests/test_evidence.py`, `backend/checks/verify_m4.py`, `eval/gold.draft.jsonl`, `.env.example`, `compose.yaml`.
- Handoff — `README_START_HERE.md`, `docs/DECISIONS.md`, `docs/EVALUATION_REPORT.md`, `PROGRESS.md`.

**Remaining evidence and next action.** The local Python environment lacks PyTorch and Transformers and has no configured model cache. Real encoder resource use, real-model vector/hybrid quality and live generator behavior remain unmeasured. Meaningful quality reporting requires independently reviewed gold. Docker acceptance is deferred. M5 interface work belongs to a separate chat. [Native replay instructions](README_START_HERE.md#m4-native-evidence-and-review)

## M3 acceptance record · November 20, 2026

The backend publishes an immutable financial successor from the retained M2 cohort, returns the 12-metric panel at `GET /api/v1/benchmarks`, and seeds a separate fictional financial dataset. The [evaluation report](docs/EVALUATION_REPORT.md) contains issuer coverage, the nine checked statement lines, MSC's operand locators, the gaps and the replay digests. [Native replay instructions](README_START_HERE.md#m3-financial-benchmarks-on-native-windows)

| Check actually run | Result |
|---|---|
| Native `alembic upgrade head`, `alembic current --check-heads`, `alembic check` | The E-drive database reached `0003_financial_facts`. The final check reported no schema drift. |
| Backend `python -m pytest tests/test_finance.py -q -W error`, then `python -m pytest -q -W error` | **18 finance cases passed in 3.72 s. All 77 backend tests passed in 20.03 s.** The cases exercise more than 20 distinct fixture outcomes, including a real CLI double seed in a disposable database, annual comparisons, amendment timing, alias conflicts, rounding, period/unit mismatches, corruption, rollback, filters and empty datasets. |
| Backend `ruff check .` and `ruff format --check` on the 16 affected Python files | Ruff passed. All 16 files passed the formatting check. |
| `python -m app.cli reconcile --snapshot` with the M2 cohort ID and then `2026-11-20` | Both final runs reused `sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361`. The receipt and sorted fact-ID digests matched before and after. The socket audit recorded zero external attempts. |
| `python checks/verify_m3.py` against the local SEC reader | All 161 returned observation pointers resolved to retained Companyfacts. All 93 published as-filed cells matched the statements and all 41 derived values recomputed. The two selected MSC FY2025 operands gave USD 240,877,000. The AIT FY2023 inventory receipt resolved to the separate FY2024 amendment. |
| Native fixture source GET, web `npm.cmd run typecheck`, `npm.cmd run build`, `npm.cmd run test:ui` | Port 8000 returned the original 38-character FXA excerpt pinned to `fx-v1`. TypeScript and the 17-module Vite build passed. Both Chrome smoke tests passed. |
| Local handoff checks | All 26 local document links and heading anchors resolved. The written manifest and receipt digests, both MSC fact IDs and their JSON Pointers matched the local reader. Port 8000 reported ready on `fx-v1`. |

The first candidate finance manifest was `sec-f3071a6a080bd26e33e6b002da049cb91b670233d6609e92584b2f9548f660cb`. During review, exact decimal scaling removed trailing fractional zeroes from 38 receipt amounts and their differences. A read-only comparison confirmed identical observation IDs, selected values and dispositions. This representation change produced the final receipt digest and successor. Both snapshots remain in native PostgreSQL. The Ponytail review also consolidated cached-byte verification with M2 and used the existing SEC publication lock.

**Changed files**

- Migration and backend wiring — `backend/alembic/versions/0003_financial_facts.py`, `backend/app/{models,cli,main}.py`, `backend/app/sec/client.py`, `backend/app/routes/benchmarks.py`.
- Finance — `backend/app/finance/{__init__,mapping,statements,selection,metrics,reconcile}.py`.
- Fixture and verification — `fixtures/finance/{annual_cases.json,annual_statements.xhtml}`, `backend/tests/{test_finance,test_foundation,test_ingestion}.py`, `backend/checks/verify_m3.py`.
- Handoff — `README_START_HERE.md`, `docs/DECISIONS.md`, `docs/EVALUATION_REPORT.md`, `PROGRESS.md`.

**Blockers and next action.** The M3 native gates are complete. The local benchmark reader is available for review on port 8001. M4 awaits separate direction. The operator's Docker gate remains deferred.

## M3 implementation checklist · November 20, 2026

The native database confirmed the active November 20 cohort for AIT, FAST, GWW and MSM. All 18 retained files matched their PostgreSQL receipts by byte count and SHA-256. The cohort includes eight original 10-Ks, the separate AIT amendment and four Companyfacts payloads. The earlier 1,430-chunk replay and 59-test result are recorded under [M2 native acceptance](#native-live-sec-acceptance). This planning turn changed only this log. Application tests and financial reconciliation are pending.

1. **First slice.** Add Alembic revision `0003_financial_facts` after `0002_ingestion` and the `financial_fact` and `fact_reconciliation` models. In a disposable database, select one fictional FY2024 revenue comparative from a FY2025 statement. Assert its exact annual dates, Decimal value, JSON Pointer and matched statement cell. Reject a quarter ending on the same date. Enforce unique artifact/pointer and at most one selected fact per snapshot, issuer, fiscal year and metric.
2. **Select the eight as-filed metrics.** Parse pinned Companyfacts amounts directly as decimals. Match CIK, approved accession/form, filed date and New York cutoff, whole-entity scope, USD, allowed tag and exact issuer duration or instant. Use the FY2024/FY2025 statements' comparative columns for FY2023. Rank eligible presentations by filing date and acceptance time. Retain duplicate locators and both accessions for changed comparatives. An amendment can replace only a line it reports. An unresolved newer disclosure yields a reasoned null.
3. **Reconcile and publish.** For every published observation, retain the Companyfacts URL/hash/pointer and the canonical filing URL, accession, filed/accepted dates and HTML hash. Record statement, row, period column, printed amount, scale, sign, difference and disposition. Require exact agreement for exact iXBRL and allow at most half a printed rounding increment otherwise. Resolve `reconcile --snapshot` by cutoff or immutable ID. Atomically publish or reuse a successor keyed by the frozen source manifest, mapping version and ordered receipt digest. A failed run preserves the prior publication.
4. **Expose benchmarks.** Return one row per requested issuer/FY from `GET /api/v1/benchmarks`, with closing dates, 52/53-week and business-mix cautions. Compute gross margin, operating margin, revenue YoY and FCF proxy from compatible selected inputs. Return decimal strings, formula IDs, ordered operand roles and fact IDs, a facts map, selection notes and null reasons. Calculate percentages at 34+ significant digits and round once to two places, half-even. FY2023 YoY lacks an in-scope prior year. Seed two fictional years twice in a disposable database and verify a valid ratio, a missing operand and a complete local receipt. Preserve the pinned `fx-v1` passage on port 8000.

**Files for implementation.** Add `backend/alembic/versions/0003_financial_facts.py`, `backend/app/finance/{mapping,selection,metrics,reconcile}.py`, `backend/app/routes/benchmarks.py`, `backend/tests/test_finance.py` and `fixtures/finance/annual_cases.json`. Extend `backend/app/{models,cli,main}.py`. Adapt seed-version expectations in `backend/tests/{test_foundation,test_ingestion}.py` while retaining historical fixture checks. Record decisions in `docs/DECISIONS.md` and actual results here.

**Native acceptance commands for implementation.** Use the [native PowerShell setup](README_START_HERE.md#m2-on-native-windows) through its change to the backend directory. It supplies the E-drive virtual environment, password-file path, temp directory and `TEST_DATABASE_URL` for disposable databases.

```powershell
python -m pytest tests/test_finance.py -q -W error
python -m pytest -q -W error
ruff check .
alembic upgrade head
alembic current --check-heads
alembic check
$cohort = 'sec-90841e8c21c7482948c316285b06aa5d10be20db1e8a948d923ad3beb53d131f'
python -m app.cli reconcile --snapshot $cohort
python -m app.cli reconcile --snapshot 2026-11-20
```

In a second native backend shell, set `$env:DATASET_MODE = 'sec'` and run `python -m uvicorn app.main:app --host 127.0.0.1 --port 8001 --no-access-log`. Run the smoke checks from the first shell.

```powershell
Invoke-RestMethod 'http://127.0.0.1:8001/api/v1/benchmarks?tickers=FAST,GWW,MSM,AIT&years=2023,2024,2025'
Invoke-RestMethod 'http://127.0.0.1:8000/api/v1/filings/fxa-f25/sources/fxa-item1-p1?snapshot_id=fx-v1'
```

**Completion evidence.** Record at least 20 independently asserted fixture outcomes across the [dictionary cases](docs/METRIC_DICTIONARY.md#m3-reconciliation-checks), migration/constraint results, API filter errors (422), reasoned gaps (200), unavailability (503), rollback and a zero-SEC-request replay with identical successor, receipts and fact IDs. Report matched as-filed cells out of 96 and reproducible derived cells out of 48, with gaps and discrepancies by issuer. Independently check retained duration and instant statement lines for each issuer where available. For MSM FY2025, select CFO and cash PP&E purchases separately and compare their difference with the dictionary target of USD 240,877,000. Use that target only in the acceptance check. An unexplained difference leaves the affected cell null. Record the native test results and Ponytail review before marking M3 complete. Docker acceptance remains deferred.

## M2 acceptance record · November 20, 2026

The operator authorized M2 on the existing Windows runtime and deferred the M1 Docker container gate. The native acceptance results below cover the live SEC corpus and the earlier offline suite. This checkout has no Git metadata or commit ID.

### Native live SEC acceptance

All four CLI invocations committed on the native E-drive installation. PostgreSQL 16.15, pgvector 0.8.6 and migration `0002_ingestion` were healthy before ingestion. We rechecked the SEC's declared User-Agent guidance and 10-request-per-second maximum. DealScope paced attempts at least 500 ms apart. The ingestion PowerShell process took the authorized contact through masked input and set `SEC_USER_AGENT` for that process. [SEC fair-access guidance](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data)

With the native database settings loaded, the separate SEC reader ran `python -m uvicorn app.main:app --host 127.0.0.1 --port 8001 --no-access-log` from `backend` with `DATASET_MODE=sec`. The CLI ran the following commands twice each, advancing after verification of each pass.

| Batch | Command executed from `backend` |
|---|---|
| FAST FY2025 | `python -m app.cli ingest-sec --tickers FAST --fiscal-years 2025 --as-of 2026-11-20` |
| Four issuers, FY2024 and FY2025 | `python -m app.cli ingest-sec --tickers FAST,GWW,MSM,AIT --fiscal-years 2024,2025 --as-of 2026-11-20` |

| Pass | Committed job ID | SEC HTTP attempts | Cached / total receipts | Unique source bytes | Chunks |
|---|---|---:|---:|---:|---:|
| FAST acquisition | `a1c97c3cd37e432db1da29608b0d01a2` | 4 | 0 / 4 | 5,669,151 | 175 |
| FAST replay | `93f619f5a4ba4713bcddbe4d73ec2f99` | 0 | 4 / 4 | 5,669,151 | 175 |
| Cohort acquisition | `f0460017a9c74b14be9c658ab9a6fd25` | 14 | 4 / 18 | 31,286,840 | 1,430 |
| Cohort replay | `f428197cdbdd4450949c8fd23604f252` | 0 | 18 / 18 | 31,286,840 | 1,430 |

All 18 live requests across the two acquisitions returned HTTP 200. On each replay, the snapshot ID, every URL and SHA-256 pair, each filing's ordered chunk-ID digest and its pinned sample ID matched the acquisition. The checks rehashed every retained file, recomputed the ordered digest from PostgreSQL chunk IDs, and compared each pinned API excerpt with the stored section slice and chunk SHA-256. The read-only verifier initially exited at an import of `httpx`. Using the installed `httpx2` verified the same FAST job before its replay.

**FAST FY2025.** Both passes published `sec-add09ff71634f5999b96630c733788369570fc11e1d507ef66aa8b1535e4dfef`. Submissions identified original accession `0000815556-26-000009` for December 31, 2025, filed February 5, 2026. The retained HTML was 1,988,759 bytes with SHA-256 `a7d4f6c9bd380b8fab63fc4cb1e9b5ab20b5ff5b1fb2c07958a87ba2847a9fd0`. The parser retained 23 sections, 44,019 words and 175 chunks. The ordered chunk-ID digest was `36f071035d0c812e930e0edd1c8888457edb82e22557a8356e93d9c8a17553db`. [Canonical Fastenal filing](https://www.sec.gov/Archives/edgar/data/815556/000081555626000009/fast-20251231.htm)

The pinned Item 1 passage opens with “Note – Information in this section is as of year end unless otherwise noted.” All 1,901 characters at offsets `[0, 1901)` matched the stored section. The excerpt SHA-256 was `e88aa16951c0774a22b1090731af3d1cd8461649b5c4deca353f3fa6b973f5f5`. The following source path also returned the original FAST snapshot after the cohort became active. It resolves when the SEC read API is running.

```text
/api/v1/filings/sec-0000815556-0000815556-26-000009/sources/6b93f2623f8ae78401e64e53c84781419b807f38c60b0b2ba5028fb3af1bdc5b?snapshot_id=sec-add09ff71634f5999b96630c733788369570fc11e1d507ef66aa8b1535e4dfef
```

**Cohort.** Both passes published `sec-90841e8c21c7482948c316285b06aa5d10be20db1e8a948d923ad3beb53d131f`. The 18 receipts cover one ticker mapping, four submissions payloads, four companyfacts payloads verified against their issuer CIKs, and nine filing documents. The eight distinct originals are listed below.

| Issuer | Fiscal year | Period end | Filed | Original 10-K accession | Chunks |
|---|---:|---|---|---|---:|
| AIT | 2024 | 2024-06-30 | 2024-08-16 | [0000109563-24-000078](https://www.sec.gov/Archives/edgar/data/109563/000010956324000078/ait-20240630.htm) | 161 |
| AIT | 2025 | 2025-06-30 | 2025-08-15 | [0000109563-25-000080](https://www.sec.gov/Archives/edgar/data/109563/000010956325000080/ait-20250630.htm) | 173 |
| FAST | 2024 | 2024-12-31 | 2025-02-06 | [0000815556-25-000065](https://www.sec.gov/Archives/edgar/data/815556/000081555625000065/fast-20241231.htm) | 198 |
| FAST | 2025 | 2025-12-31 | 2026-02-05 | [0000815556-26-000009](https://www.sec.gov/Archives/edgar/data/815556/000081555626000009/fast-20251231.htm) | 175 |
| GWW | 2024 | 2024-12-31 | 2025-02-20 | [0000277135-25-000010](https://www.sec.gov/Archives/edgar/data/277135/000027713525000010/gww-20241231.htm) | 144 |
| GWW | 2025 | 2025-12-31 | 2026-02-19 | [0000277135-26-000011](https://www.sec.gov/Archives/edgar/data/277135/000027713526000011/gww-20251231.htm) | 146 |
| MSM | 2024 | 2024-08-31 | 2024-10-24 | [0001003078-24-000107](https://www.sec.gov/Archives/edgar/data/1003078/000100307824000107/msm-20240831.htm) | 186 |
| MSM | 2025 | 2025-08-30 | 2025-10-23 | [0001003078-25-000123](https://www.sec.gov/Archives/edgar/data/1003078/000100307825000123/msm-20250830.htm) | 173 |

AIT also filed a FY2024 10-K/A on September 10, 2024. Amendment `0000109563-24-000092` links back to original `0000109563-24-000078`. The amendment contributed 3 sections and 74 chunks. Each original had 23 retained sections and zero items flagged missing or empty. The amendment had 20 items flagged missing. The final profile lists those items and the per-document counts. [AIT amendment](https://www.sec.gov/Archives/edgar/data/109563/000010956324000092/ait-20240630.htm)

**Final checks and local outputs.** The SEC reader returned all four issuers. PostgreSQL retained both SEC snapshots, with the cohort active, 18 artifact receipts and six total jobs, including the two earlier configuration failures. After closing the temporary reader on 8001, the fixture health, readiness, company list and pinned FXA source on 8000 all returned HTTP 200 from their expected endpoints. The fixture snapshot was `fx-v1` and the 38-character fixture passage matched its pre-run value.

The hand-edited file for this run was `PROGRESS.md`. The CLI updated native PostgreSQL, wrote retained bytes under `data/raw/sec/` and wrote the final replay to `data/data_profile.json` with SHA-256 `C8559FB56DDA4FCEC47E1DCBE6B4D71B549E119F9DB6FFF054E87AD661118835`. The earlier offline acceptance recorded 59 backend tests, including 41 M2 tests. This run exercised the native live gates. Docker acceptance is pending and M3 has not started.

### Earlier contact preflight

The database and fixture checks below ran from the project root before and after the contact check, using the E-drive `psql` and `PGPASSFILE` in the [native runbook](README_START_HERE.md#m2-on-native-windows).

```powershell
$sql = @'
SELECT current_setting('server_version') AS pg, (SELECT extversion FROM pg_extension WHERE extname='vector') AS vector, (SELECT version_num FROM alembic_version) AS migration,
       (SELECT id FROM source_snapshot WHERE active AND dataset_mode='fixture') AS active_fixture, (SELECT id FROM source_snapshot WHERE active AND dataset_mode='sec') AS active_sec,
       (SELECT count(*) FROM source_snapshot WHERE dataset_mode='sec') AS sec_snapshots, (SELECT count(*) FROM source_artifact) AS receipts, (SELECT count(*) FROM ingestion_job) AS jobs;
'@
psql -X -w -v ON_ERROR_STOP=1 -h 127.0.0.1 -p 56432 -U dealscope -d dealscope -P 'null=(none)' -c $sql
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$api = 'http://127.0.0.1:8000/api/v1'
foreach ($route in @('health','ready','companies','filings/fxa-f25/sources/fxa-item1-p1?snapshot_id=fx-v1')) {
    $reply = Invoke-WebRequest -UseBasicParsing -Uri "$api/$route" -TimeoutSec 5
    '{0} {1} {2}' -f $route, [int]$reply.StatusCode, $reply.Content
}
(Get-FileHash -Algorithm SHA256 -LiteralPath 'data\data_profile.json').Hash
```

After the initial health checks, we rechecked the SEC fair-access guidance. It asks clients to declare their User-Agent and lists a maximum of 10 requests per second. DealScope spaces attempts at least 500 ms apart. [SEC fair-access guidance](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data)

Native Windows PowerShell ran this presence check from `backend` with the E-drive environment loaded. It printed `{"inherited":false,"present_after_user_fallback":false}` and exited **2** before launching ingestion.

```powershell
$inherited = -not [string]::IsNullOrWhiteSpace($env:SEC_USER_AGENT)
if (-not $inherited) {
    $env:SEC_USER_AGENT = [Environment]::GetEnvironmentVariable('SEC_USER_AGENT', 'User')
}
$present = -not [string]::IsNullOrWhiteSpace($env:SEC_USER_AGENT)
[pscustomobject]@{inherited=$inherited;present_after_user_fallback=$present} | ConvertTo-Json -Compress
if (-not $present) { exit 2 }
```

| Evidence | Observed before and after the gate |
|---|---|
| Database | PostgreSQL 16.15, pgvector 0.8.6, migration `0002_ingestion`, active fixture `fx-v1`, active SEC snapshot `null`, zero SEC snapshots, zero artifact receipts and two existing ingestion jobs. |
| Demo on port 8000 | All four GETs returned HTTP 200. Readiness reported `fixture`, the company list contained FXA and FXB, and the pinned FXA excerpt at offsets 0–38 was exactly “The fixture company holds spare parts.” |
| Saved attempt | `data/data_profile.json` had SHA-256 `18F465B104F8E7B748334BC9C2B97E3D81F67B7BA0BB5BA9329CC9B1BE75D09C` on both reads. `Get-Content -Raw -LiteralPath 'data\data_profile.json'` followed by `ConvertFrom-Json` identified the earlier job `afa0a999e9d54e12897e6e33194e2132`, which failed at `configuration` with `sec_identity_required` and zero HTTP attempts. |

This earlier preflight created zero jobs and issued zero SEC data requests. The subsequent live run used the operator-authorized contact and passed both gates.

### Earlier native acceptance checks

| Check actually run | Observed result |
|---|---|
| Native `psql -X -w -h 127.0.0.1 -p 56432 -U dealscope -d dealscope` for server, vector and migration versions, then `Invoke-WebRequest` for `/api/v1/health`, `/ready` and `/companies` under the same API prefix | Before edits, PostgreSQL 16.15 and vector 0.8.6 reported `0001_foundation`. All three HTTP requests returned 200. The fixture API served FXA and FXB from `fx-v1`. Native loopback access required running these checks outside the socket-restricted sandbox. |
| Backend `python -m pytest tests/test_ingestion.py -q -W error` | The first run, before implementation, failed collection on the missing M2 model. The final run passed **41 tests in 7.73 s**. All SEC HTTP traffic used an in-memory transport. Tests used E-drive temporary caches and isolated PostgreSQL databases. |
| Backend `python -m pytest -q -W error` | **59 passed in 14.39 s**, including the original 18 foundation tests. The successful offline CLI path published into a disposable SEC dataset while its default API kept serving the fictional snapshot. |
| Backend `uv lock --offline`, `uv lock --check --offline`, `ruff check .` | Promoted the already locked HTTP client to a runtime dependency. The offline lock check exited 0 with 34 resolved packages. Ruff initially reported import issues, which were corrected. Final Ruff result was “All checks passed!” |
| Native `alembic upgrade head`, `alembic current --check-heads`, `alembic check` | The installed database reached `0002_ingestion (head)`. Alembic reported “No new upgrade operations detected.” The head and drift checks also passed at final verification. |
| Native `python -m app.cli seed-fixtures` twice and SQL comparison of `id, manifest_digest, published_at` on the active fixture before and after the upgrade | Both calls returned `fx-v1`. The three compared values matched exactly. The native database contained two fixture companies, one materialized section and one chunk. |
| Restart the verified native fixture Uvicorn listener on `127.0.0.1:8000`, then `GET /api/v1/filings/fxa-f25/sources/fxa-item1-p1?snapshot_id=fx-v1` | HTTP 200 with source version `fxa-v1`, null SEC URL, offsets 0–38, and the exact fixture text “The fixture company holds spare parts.” The companies endpoint returned FXA and FXB. |
| Web `npm.cmd run typecheck`, `npm.cmd run build`, `npm.cmd run test:ui` | TypeScript exited 0. Vite built 17 modules. **2 Chrome tests passed**, covering the live fictional company list and isolated loading, error, retry and empty states. |
| Native `python -m app.cli ingest-sec --tickers FAST --fiscal-years 2025`, followed by `Get-Content -Raw -LiteralPath '..\data\data_profile.json' \| ConvertFrom-Json` from the backend | The initial and final configuration checks each exited 1 with `sec_identity_required` before HTTP. The final job was `afa0a999e9d54e12897e6e33194e2132`. The profile records zero HTTP attempts, no artifact receipts, a null HTTP status, null FAST period/parse results and a null active SEC snapshot. |
| Start an isolated native Uvicorn instance with `DATASET_MODE=sec` on an OS-assigned loopback port and GET the job, companies and readiness endpoints | `GET /api/v1/ingestion-jobs/afa0a999e9d54e12897e6e33194e2132` returned 200 with state `failed` and the configuration error. Companies returned 503 `dataset_unavailable`. SEC readiness returned 200 with a null snapshot. The main fixture API concurrently returned `fx-v1`. The temporary server was closed. A final SQL query returned zero SEC artifacts and zero SEC snapshots. |

Static handoff checks parsed 10 PowerShell blocks with the PowerShell language parser, resolved 18 local document links, and parsed the four SEC-shaped JSON fixture files with `ConvertFrom-Json`. `ruff format --check` reported all 14 selected backend files formatted. The latest generated native profile matched the job ID, null parse result and zero HTTP attempts recorded above.

The eight-target offline test discovered eight distinct test original accessions, retained four test companyfacts payloads, and tracked an amendment separately. It checked exact fiscal ends, replayed source links and repeated the batch with zero HTTP attempts. Other cases covered mismatched metadata, the New York cutoff, unknown targets, denial and throttling, exhausted timeouts, a persisted cooldown, decoded size limits, hidden markup, readable table rows, Unicode offsets, cached file corruption, concurrent and interrupted jobs, database outages and failed publication. A changed fixture document produced a successor snapshot, and its previous pinned link still resolved. These results describe the test corpus.

The Ponytail review consolidated replay around stored job receipts and staged one filing at a time. The final suite also checked persisted excerpt integrity, abandoned-job recovery, and snapshot rollback after an actual PostgreSQL constraint rejected publication in a disposable database.

**Changed files**

- Backend entry points and schema — `backend/app/{cli,main,models}.py`, `backend/alembic/versions/0002_ingestion.py`, `backend/pyproject.toml`, `backend/uv.lock`.
- Acquisition and read API — `backend/app/sec/{__init__,client,discovery,ingest,parser}.py`, `backend/app/routes/{__init__,ingestion_jobs,sources}.py`.
- Tests and fixture data — `backend/tests/{conftest,test_foundation,test_ingestion}.py`, `fixtures/sec/{README.md,tickers.json,submissions.json,history.json,companyfacts.json,filing.htm}`.
- Configuration and handoff — `.dockerignore`, `.env.example`, `compose.yaml`, `README_START_HERE.md`, `docs/DECISIONS.md`, `docs/SEC_PREFLIGHT.md`, `PROGRESS.md`. The generated local attempt profile is `data/data_profile.json`, under the existing ignored data directory.

**Handoff.** Use the verified cohort snapshot above for a future M3 run when authorized. Docker acceptance remains deferred. [Native FAST-first replay](README_START_HERE.md#m2-on-native-windows)

## M1 acceptance record · November 20, 2026

The local demo serves [the company list](http://localhost:5173) using PostgreSQL 16.15 with pgvector 0.8.6, Python 3.12.10, Node 24.16.0 and installed Chrome. All project dependencies, the data cluster, npm and uv caches, runtime downloads and temporary browser profiles used for the host checks were placed on E:. Checkout has no Git repository or commit ID. See [startup and restart instructions](README_START_HERE.md) and [implementation decisions](docs/DECISIONS.md).

| Check actually run | Observed result |
|---|---|
| `docker info`, `docker compose version`, `wsl.exe --status` | Docker command unavailable. WSL reported uninstalled, exit 50. Neither the Docker Desktop settings file nor the designated E: data directory existed. No image pulls or builds were attempted. |
| `.local\docker-compose.exe version` and `.local\docker-compose.exe config --quiet` | Checksum-verified standalone Compose v2.39.4 validated the configuration, exit 0. `config --services` listed db, api, web. |
| Native `alembic upgrade head`, `alembic current --check-heads`, PostgreSQL extension query and `alembic check` | A fresh database reached `0001_foundation (head)`, installed vector 0.8.6 and reported “No new upgrade operations detected.” |
| Live `GET /api/v1/ready` and `GET /api/v1/companies` before seed | Readiness returned 200 with current schema and null snapshot ID. The list returned 503 with code `dataset_unavailable` and a request ID. |
| `python -m app.cli seed-fixtures` twice, with ordered SQL queries after each run | Both runs published `fx-v1`. Two rows, names, filing IDs, source IDs, manifest digest and publication time matched. FXA had `fxa-f25` / `fxa-v1`. FXB had `fxb-f25` / `fxb-v1`. The API names and tickers matched the SQL rows. |
| `pg_ctl -D "$toolsDir\host-pgdata" -m fast -w stop`, live health/readiness GETs, restart and readiness GET | The stopped database left liveness at 200. Readiness returned 503 `not_ready` with a matching error/header request ID. Restart restored readiness and the original `fx-v1` snapshot. |
| From backend, `python -m pytest -q -W error` | **18 passed** with the native admin connection set. Tests created fresh disposable databases. A repeat with `WEB_ORIGIN=http://localhost:5199` also passed all 18. Cases include unpublished/empty/wrong-mode data, rejected duplicate filing, malformed requests and redacted errors. |
| From backend, `ruff check .` and `uv lock --check --offline` | Both exited 0. Ruff reported “All checks passed!” |
| From web, `npm.cmd ci --no-audit --no-fund`, `npm.cmd run typecheck`, `npm.cmd run build` | Locked install completed, TypeScript exited 0, and the production build transformed 17 modules and wrote the bundle. |
| From web, `npm.cmd run test:ui` | Two Chrome tests passed. The first compares the real API with the rendered fixture label, snapshot date and both company rows. The second intercepts test traffic to verify loading, a structured 503, keyboard retry and a published empty list. |

**Host reproduction.** From the project root, set `$toolsDir = (Resolve-Path '.local').Path`, `$env:PGPASSFILE = "$toolsDir\pgpass"`, `$env:TEMP = "$toolsDir\tmp"`, and `$env:TMP = $env:TEMP`. Use `$toolsDir\venv\Scripts` at the front of the process PATH for the Python commands above. The application URL is `postgresql+psycopg://dealscope@127.0.0.1:56432/dealscope` in `DATABASE_URL`. Set `TEST_DATABASE_URL` to `postgresql+psycopg://dealscope@127.0.0.1:56432/postgres` for the full suite. Set `npm_config_cache` and `UV_CACHE_DIR` to `$toolsDir\npm-cache` and `$toolsDir\uv-cache` respectively. The native cluster runs on loopback and reads its generated password through the ignored password file.

**Files changed**

- Runtime and fixture — `compose.yaml`, `.env.example`, `.gitignore`, `.dockerignore`, `fixtures/demo.json`.
- Backend — `backend/Dockerfile`, `backend/pyproject.toml`, `backend/uv.lock`, `backend/alembic.ini`, `backend/alembic/env.py`, `backend/alembic/versions/0001_foundation.py`, `backend/app/{__init__,db,models,cli,main}.py`, `backend/tests/test_foundation.py`.
- Web — `web/Dockerfile`, `web/package.json`, `web/package-lock.json`, `web/tsconfig.json`, `web/vite.config.ts`, `web/index.html`, `web/src/{main.tsx,App.tsx,api.ts,style.css}`, `web/tests/browser-smoke.mjs`.
- Handoff — `README_START_HERE.md`, `docs/DECISIONS.md`, `PROGRESS.md`.

**Remaining gate.** Docker Desktop's Linux disk location, the image builds, container mounts/network/health checks, `docker compose up --build -d --wait`, and the acceptance commands inside the containers remain unverified. After machine setup, confirm the actual E: disk location, stop the native listeners on 8000/5173 and replay M1. Work stopped before M2.

## M0 record

- Workspace: `E:\Chatgpt\Codex\New folder`. Copied all nine starter Markdown files to the root. The eight files other than this log match their ZIP entries byte-for-byte by SHA-256. No Git repository was initialized and there is no commit hash for M0.
- Added [ARCHITECTURE.md](docs/ARCHITECTURE.md), [API_CONTRACT.md](docs/API_CONTRACT.md), [METRIC_DICTIONARY.md](docs/METRIC_DICTIONARY.md), [SEC_PREFLIGHT.md](docs/SEC_PREFLIGHT.md), [DECISIONS.md](docs/DECISIONS.md) and [PLAN.md](PLAN.md).
- Ran `rg --files --hidden` to inspect the inventory and `Get-FileHash -Algorithm SHA256` on the starter files and ZIP-entry streams. Reviewed three Mermaid diagram definitions and the six sequential milestone gates. Diagrams were not rendered. The checks below passed: 14 JSON examples, 8 PowerShell blocks parsed without execution, and 19 local links resolved across the six deliverables.
- Additional document checks verified 11 planned route entries, 12 metric IDs, the fixture excerpt length, snapshot-pinned hrefs, claim-to-source and operand references, and the MSC example arithmetic. These are specification checks. No migrations, backend or frontend tests, live ingestion, model calls or performance benchmarks were run.
- The accepted financial policy shows the latest supported presentation and preserves earlier evidence. Synthesis defaults off and the offline demo needs no hosted model. Runtime access, reconciliation coverage, corpus size and retrieval quality remain open measurements.
- The [SEC preflight](docs/SEC_PREFLIGHT.md) records which official pages were reviewed and the limitation encountered reading the FAST JSON endpoints with the research browser.

### Repeat the document checks from the project root

```powershell
$docs = Get-Item -LiteralPath 'PLAN.md','docs/ARCHITECTURE.md','docs/API_CONTRACT.md','docs/METRIC_DICTIONARY.md','docs/SEC_PREFLIGHT.md','docs/DECISIONS.md'
if ($docs.Count -ne 6) { throw 'Expected six M0 documents' }
$json = $links = $scripts = 0
foreach ($d in $docs) {
    $s = Get-Content -LiteralPath $d.FullName -Raw -Encoding UTF8
    foreach ($m in [regex]::Matches($s, '(?ms)^```json\r?\n(.*?)^```')) { $null = ConvertFrom-Json $m.Groups[1].Value -ErrorAction Stop; $json++ }
    foreach ($m in [regex]::Matches($s, '(?ms)^```powershell\r?\n(.*?)^```')) {
        $e = $t = $null
        $null = [System.Management.Automation.Language.Parser]::ParseInput($m.Groups[1].Value,[ref]$t,[ref]$e)
        if ($e.Count) { throw $e[0] }; $scripts++
    }
    foreach ($m in [regex]::Matches($s, '\[[^\]\r\n]+\]\(([^)\r\n]+)\)')) {
        $target = $m.Groups[1].Value
        if ($target -match '^(https?://|#)') { continue }
        if (!(Test-Path -LiteralPath (Join-Path $d.DirectoryName $target) -PathType Leaf)) { throw $target }; $links++
    }
}
"$json JSON examples, $scripts parsed PowerShell blocks, $links resolving local links"
```

Future milestone entries record the date, commit ID when available, exact validation commands and outputs, limitations and the next action.
