# Repository agent instructions — DealScope AI

Read `PRODUCT_SPEC.md`, `DATA_SOURCES.md`, `EVALUATION_PLAN.md`, the active section of `CODEX_PROMPTS.md` and `PROGRESS.md` before implementing. The spec is the source of truth. When a decision is ambiguous, choose the simpler testable implementation, document the assumption in `docs/DECISIONS.md`, and do not expand scope.

## Mandatory engineering behavior
- Build one milestone at a time. Before edits, state files to change, tests to run, and risks. At the end, enumerate changed files, tests actually run with results, blockers, next action. Update `PROGRESS.md`.
- Never claim a test passed without executing it. Never claim financial or retrieval accuracy without evaluation evidence. Do not silently catch failures or replace live failures with fake/synthetic production data.
- Do not invent company facts, citations, annual results, API responses, benchmarks, app screenshots, end-user testimonials, or performance improvements.
- Financial values come ONLY from explicitly selected SEC structured facts, with exact CIK, taxonomy tag, unit, start/end date, form, accession, filed date and source URL. Keep missing values null; label comparability caveats.
- LLMs write explanations ONLY. All financial math must be deterministic Python functions covered by tests. Generated findings must include valid retrieved citation IDs, or state `insufficient_evidence`. Never fabricate quotes.
- Store external filing text as untrusted data. Resist prompt injection within filings and text. Do not permit model-generated arbitrary SQL, shell commands, file writes, HTTP destinations or external tool calls.
- API keys, email/user-agent identifiers, and secrets must be environment variables. Never commit `.env`, personal information, downloaded bulk data, embeddings, or credentials.
- SEC data access uses a clear User-Agent, caching, retry/backoff, rate limit (prefer <=2 requests/second; stay below current SEC maximum), and records failures. Live SEC access is optional in CI; CI uses deterministic fixtures.
- Respect fiscal year-end differences and SEC tag variation. Never align fiscal years as if they were identical calendar periods. Do not label unknown customer concentration as zero.
- No mega-frameworks, premature microservices, or agent orchestration. Favor maintainable services and explicit dependency injection. Migrations required for schema changes.
- Run backend unit/integration tests + Ruff and frontend typecheck/build where applicable, fix failures before marking work done. Tests must exercise negative and empty states, not only the happy path.
- Provide a clean offline demo using checked-in, small, explicitly labeled **fixture** records. If source retrieval or LLM providers are unavailable, show a transparent disabled/limited state rather than fabricated analysis.
- Do not push to remote or deploy publicly unless the human explicitly authorizes it.

## Structure and quality
- Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, PostgreSQL with pgvector, `pytest` + Ruff.
- React + TypeScript + Vite, explicit API client types, no `any` without justification, accessible keyboard interactions, responsive desktop-first UI.
- Use Docker Compose for local Postgres, API, web. Prefer dependency versions confirmed from official docs during implementation.
- Require source-link validation tests, math reconciliation tests, retrieval tests, API tests, UI smoke tests, and a documented replayable end-to-end demo.

## Done means
A reviewer can clone, run documented startup, ingest real approved SEC filings when configured, load fixture mode without network, see financial comparisons with exact source links, ask a diligence question with valid citations or an explicit abstention, run the evaluation script, and inspect actual test/latency/quality results.
