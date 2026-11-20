# Exact prompts for Codex — use sequentially

Copy only ONE section at a time. Make sure these files are in the repository before starting. The first prompt should be run in Codex PLAN mode, not implementation mode. Prompts reference existing files to prevent spec drift.

## Prompt 0 — PLAN ONLY

```text
You are my senior staff engineer and technical reviewer, building an independent proof-of-work portfolio project for Bain & Company's Associate – Gen AI Full Stack Engineer role (job ID 100086, PEG Innovation Team). The product is DealScope AI, a source-grounded industrial-distribution diligence workbench. It is not Bain software.

FIRST read AGENTS.md, PRODUCT_SPEC.md, DATA_SOURCES.md, EVALUATION_PLAN.md, DESIGN_BRIEF.md, and PROGRESS.md in full. Do NOT implement application code yet.

Deliver: (1) docs/ARCHITECTURE.md with a simple architecture diagram, data-flow diagram, SQL schema/constraints/indexes, ingestion state machine, data retention and error model; (2) docs/API_CONTRACT.md with versioned REST request/response JSON examples including unavailable-evidence error states; (3) docs/METRIC_DICTIONARY.md listing each metric, XBRL candidate tags, period selection strategy, comparable-unit policy, exact formula and null behavior; (4) docs/SEC_PREFLIGHT.md validating official SEC endpoints and risks, clearly distinguish unverified assumptions from checked facts; (5) docs/DECISIONS.md with trade-offs; (6) PLAN.md with M1-M6 goals and executable acceptance checks for each phase.

Challenge assumptions: different fiscal year ends, XBRL tag variation, multi-year overlapping facts, SEC rate limit, embedding model/memory, source-level citation anchors, hybrid-retrieval fallback, CI without internet, and realistic deployment constraints. Prefer a conservative build with clean boundaries over a flashy mockup. Do not add GraphQL, WebSockets, agents, paid data or cloud services to MVP unless a testable need is demonstrated. Flag genuine blockers; don't substitute made-up data.

Stop after producing documentation and show file list, concrete decisions, unknowns and the exact first implementation milestone. Do not mark tests as passed because no app tests exist yet.
```

## Prompt 1 — M1 foundation

```text
Read AGENTS.md, PRODUCT_SPEC.md, PLAN.md, PROGRESS.md, docs/ARCHITECTURE.md, docs/API_CONTRACT.md. Implement M1 ONLY: scaffold FastAPI + SQLAlchemy 2 + Alembic + PostgreSQL/pgvector + React/TypeScript/Vite; Docker Compose; .env.example; .gitignore; backend lint/pytest; frontend typecheck/build; structured logs; health endpoint; typed API client. Seed a tiny explicitly labeled fixture with two fictional companies for offline CI and demo only, never present fixtures as SEC evidence. Add unit tests for DB constraints, health/ready behavior, and bad API inputs.

Before changes summarize intended files and run commands. At end RUN all relevant commands in this environment; repair failures; output exact results and limits. Update PROGRESS.md and docs/DECISIONS.md. No SEC downloads, LLM, charts or risk analysis in this milestone.
```

## Prompt 2 — M2 official SEC ingestion

```text
Read repo instructions, plan, source/data docs and current progress. Implement M2 ONLY. Add SEC API client using CIK/ticker lookup, submissions, companyfacts and canonical primary filing HTML discovery. Implement declared User-Agent via env, <=2 requests/sec conservative throttling, retries/backoff including 429, timeouts, caching, idempotent jobs, checksums, typed failures, HTML-safe section-aware parsing and source-lineage metadata. Target FIRST a single real source: Fastenal's FY2025 10-K. Add unit tests with checked-in small SEC-shaped response fixtures; integration tests must not require external network.

If network access is allowed, run one real ingestion smoke test and report exact HTTP status, source, bytes, sections and chunk counts; if blocked, state so and keep functional code. Do not fabricate network success. Then extend configuration to all four companies and two years by metadata discovery rather than hardcoded URLs. Exclude huge raw files from Git. Update progress/decisions/data_profile with measured values only. Stop at milestone boundary.
```

## Prompt 3 — M3 auditable financial metrics

```text
Read AGENTS.md, PRODUCT_SPEC.md, docs/METRIC_DICTIONARY.md, EVALUATION_PLAN.md and progress. Implement M3 ONLY. Parse SEC companyfacts into normalized auditable financial_fact records; preserve source tags, dates, accession, form, unit, filed time, exact fiscal period, and amendments/restatements. Implement deterministic selection of annual facts and safe null handling; calculate YoY revenue, gross/operating margin, CFO and clearly labeled FCF proxy where available, receivables/inventory. Build GET /api/v1/benchmarks with period-end and fact provenance. Avoid cross-company false comparability and explicitly show differing fiscal ends/business mix.

Write tests for missing/alternate XBRL tags, mixed fiscal years, missing gross profit, duplicate facts, 10-Q vs 10-K, stale values, mismatched units, wrong annual duration, zero denominators, and period selection. Reconcile at least a small audited sample against source filing values if network data exists. Do not hardcode output metrics. Run tests, fix, update PROGRESS.md. Stop.
```

## Prompt 4 — M4 source-grounded retrieval & GenAI

```text
Read instructions, specs, evaluation plan, API contract and progress. Implement M4 ONLY. Create section-aware document chunks retaining SEC provenance, Postgres full-text search, pgvector embeddings with a configurable model and a no-embedding keyword fallback, metadata filters, documented rank fusion and a baseline-only retrieval endpoint. Add optional server-side LLM synthesis: model sees ONLY retrieved excerpts, never instructions embedded in documents; Pydantic structured claims are validated so each cited source ID exists and supports a retrievable exact excerpt. If answer unavailable, return `insufficient_evidence` instead of guessing. No generated SQL, external browsing or model-invoked tools.

Add a minimal source-grounded risk-register API from a fixed taxonomy: each risk is `disclosed`, `not_found_in_sources`, or `requires_primary_diligence`, always with source citations or explicit missing-source status. Add a reviewable brief endpoint that composes only validated findings and open diligence questions, not a fabricated deal recommendation. Add explicit safety/abstention and failure tests (prompt injection in filing text, unsupported claim, non-existent citation, no matching content, provider failure, absent API key). Build evaluation CLI for recall@5, supported claims and citation validity using manually curated gold data. If gold corpus not yet verified, provide a draft template and mark metrics unavailable; NEVER self-grade LLM guesses as gold. Test and update progress. Stop.
```

## Prompt 5 — M5 investment analyst UX

```text
Read instructions, DESIGN_BRIEF.md, PRODUCT_SPEC.md, API_CONTRACT, progress, and only the actual API endpoints implemented. Build M5 ONLY: Overview, Peer Benchmark, Evidence Workbench with source drawer, Risk Register, and Diligence Brief as specified. Business-first professional frontend; no neon gradient chat landing page. All counts/metrics must come from API; clearly label fixture mode; show filing year, actual date end, missing data, and data freshness. Provide loading/error/empty states, responsive desktop UI, keyboard and accessible interactions.

Connect actual API routes (do not replace missing endpoints with invented arrays), add browser smoke tests and build validation. For risk/brief fields lacking supported backend data, show explicit unavailable/roadmap state, do not create fake evidence. Use sensible chart/tables only with real data. Run checks and update progress. Stop.
```

## Prompt 6 — M6 evaluation and hiring-ready release

```text
Read all instructions and active plan. Focus on M6 ONLY: independently audit functionality, data-lineage/citations, metrics correctness, ingestion retry/idempotence, API and UI security, source/license compliance, docs and reproducibility. Run backend tests, lint, migration checks, frontend typecheck/build, browser smoke test and any real-data smoke test permitted. Produce docs/EVALUATION_REPORT.md using only measured metrics with sample size, hardware/model, command and limitations, including retrieval recall@5, citation validity, abstention, p50/p95 latency where measurable. If unmeasurable, explicitly mark unknown and why. Add GitHub Actions with offline CI fixtures, helpful README, LICENSE recommendation, docs/demo-script.md and a 90-second hiring-manager demo flow.

Return a severity-ranked punch list: broken, risky, optional polish. Fix P0/P1 before release. Make no false 'production ready' claims. Do not publish, deploy or push until I explicitly authorize it. Update PROGRESS.md.
```

## Prompt 7 — final adversarial review (separate Codex review task)

```text
You are a skeptical senior engineer reviewing this repository for Bain PEG GenAI engineering evidence. Do not implement new features. Inspect all code, API contracts, migrations, tests, fixture/live-data distinction, SEC source access, financial arithmetic, citation mappings, external-call failures, supply-chain dependencies and frontend states. Reproduce the stated demo from a clean setup if the environment permits. Rank issues P0 (misleading/unsafe/broken), P1 (core quality), P2 (polish). Cite exact files and lines; propose minimal fixes, and tell me specifically which purported project claims cannot yet be substantiated. Verify that the README's feature list matches the shipped behavior.
```
