# Product specification — DealScope AI (v1)

## 1. Business scenario
An analyst on a private-equity diligence team must understand a potential industrial-distribution asset and its competitive landscape before investment committee. Public filings can answer some questions about growth, cash generation, margins, mix, working-capital exposure and disclosed risks; they cannot reveal confidential customer contracts, retention, detailed market shares, product-by-product profitability or nonpublic diligence information. The product must make this boundary visible.

**Product thesis:** Reduce time spent locating disclosed evidence and reconciling basic operating/financial metrics, while preserving transparent provenance and uncertainty. Do NOT claim reduction in hours until demonstrated in an actual timed user study.

## 2. Named pilot cohort and data boundary
Four public North American industrial-distribution/MRO comparables (NOT actual buyout targets): Fastenal (FAST; CIK 0000815556), W.W. Grainger (GWW; 0000277135), MSC Industrial Direct (MSM; 0001003078), Applied Industrial Technologies (AIT; 0000109563).

- MVP: two annual 10-K filings per company (reporting fiscal years 2024 and 2025) = 8 primary documents. Use official SEC submissions JSON to discover filing accession numbers and canonical filing URLs, not Google results or guessed paths.
- Structured financial panel: FY2023–FY2025 where comparable, based on SEC companyfacts and explicit source-fact metadata.
- Exclude non-US and private company data, paywalled data and web scraping of private investment platforms.
- As-of date for a reproducible v1 snapshot: 2026-11-20. The default UI must show filing date, period end and snapshot date. More recent 2026 filings may be available but are not in v1; add them only as an explicit subsequent milestone.
- Purposefully avoid numerical investment scores or buy/sell recommendations. Findings are analysis prompts, not investment advice.

## 3. Target user and jobs-to-be-done
- Analyst: ask source-backed questions and find exact paragraphs within 10-K.
- Associate: compare revenue, gross margin, operating margin, cash conversion and working-capital drivers across peers and fiscal years.
- Review lead: see an auditable risk register, distinguish source-backed facts from interpretation, export or copy a brief only when references are complete.

## 4. MVP features with acceptance criteria

### F1 — Source ingestion & provenance
`python -m app.cli ingest-sec --tickers FAST,GWW,MSM,AIT --fiscal-years 2024,2025` retrieves official company submissions and original filing HTML and companyfacts, with bounded requests, file hash, retrieval timestamp, accession, filing date, period end, source URL and parsing status. It deduplicates by CIK+accession and content hash, retries transient failures and can resume. It strips irrelevant XBRL scripts/styles while retaining human-readable headings and text. All source snippets point to canonical URLs, section labels and stable stored excerpt offsets. Do not claim browser-deep-link anchors unless confirmed.

### F2 — Structured financial comparisons
Generate a company-by-fiscal-year table with values and provenance for revenue, gross profit (if available), operating income, net income, operating cash flow, capex (if safely mapped), accounts receivable and inventory. Ratios must be deterministic: gross margin = gross profit/revenue; operating margin = operating income/revenue; revenue YoY = (current/prior)-1; FCF proxy = CFO-capex, explicitly labeled. Show missing tags, as-filed vs derived, period end dates, units, cautions for different business mix/fiscal year ends. Each display value has a source detail panel. No market-size or customer-concentration estimates without valid public evidence.

### F3 — Grounded retrieval and diligence Q&A
Chunk filings by heading-aware sections, store keyword search vector and 384-dimensional embedding. Hybrid retrieval = PostgreSQL full-text + pgvector cosine search, fusion via reciprocal rank or clear documented alternative; metadata filters for CIK, fiscal year, filing and section. Baseline mode returns ranked source passages without LLM. Optional LLM mode synthesizes answers from retrieved passages only and returns Pydantic-validated `{answer, claims:[{text,citation_ids}], limitations, confidence_label}`. Every external factual claim must refer to an existing passage ID. Reject unverifiable citation IDs. Missing evidence -> `insufficient_evidence` with suggested diligence question, not fabrication. Do not expose API key to frontend.

### F4 — Risk register and year-over-year disclosure change
Analyst can view a curated taxonomy: customer concentration, supplier concentration, demand cyclicality, pricing pressure, inventory/working capital, cybersecurity, geographic exposure, acquisitions/integration. Retrieve excerpts from 2024/2025 disclosures and mark statuses as `disclosed`, `not_found_in_sources`, `requires_primary_diligence`. Highlight text that has changed without asserting a change in real-world risk solely because wording changed. Reviewer sees source links. Automation must never treat absence of mention as proof of absence of risk.

### F5 — Review-ready UI
Screens: (1) universe & data health, (2) peer benchmark, (3) evidence Q&A with passage side panel, (4) risk register, (5) concise diligence brief assembled from accepted findings. Desktop-first analytical interface with neutral color palette, dense readable data, section tabs, tables, disclosure date labels, source badges, empty/error/loading states. Use a consistent graphical language. No generic neon gradients, chatbot landing page or random KPIs.

## 5. Architecture
Frontend React + TypeScript + Vite. API FastAPI + Pydantic + structured logging. DB PostgreSQL and pgvector using SQLAlchemy 2 + Alembic. Local run with docker-compose; SEC HTTP client is backend-only. Async ingestion can initially be CLI/worker process; do not add Celery/Redis without a proven need. pgvector 384 dims if using `sentence-transformers/all-MiniLM-L6-v2`; allow deterministic keyword-only fallback. Optional OpenAI-compatible LLM via env, not mandatory for offline demo. Embedder must be configurable. The LLM provider code should not make an actual request in unit tests.

Data model minimum: `company`, `filing`, `filing_section`, `document_chunk`, `financial_fact`, `diligence_query`, `finding`, `finding_citation`, `ingestion_job`, `evaluation_run`. Include useful unique constraints, FK constraints, indexes and migrations. Create an ERD in `docs/ARCHITECTURE.md`.

REST API contract examples:
- `GET /health` checks API and DB readiness appropriately
- `GET /companies`
- `GET /companies/{ticker}/filings`
- `GET /benchmarks?tickers=FAST,GWW,MSM,AIT&years=2023,2024,2025`
- `POST /questions` with query and source filters; returns answers, claims, source excerpts or insufficient evidence
- `GET /filings/{filing_id}/sources/{chunk_id}`
- `GET /risks?company=FAST`
- `GET /ingestion-jobs/{id}`
Use versioned `/api/v1` for public app endpoints, OpenAPI-generated docs, request/response tests, pagination on large lists, safe validation, and a basic internal demo auth boundary if a public deployment is eventually authorized. Do not implement arbitrary SQL generation, user-entered URL ingestion, GraphQL or WebSockets in MVP.

## 6. Security and reliability
- Explicit SEC origin allowlist in ingestion and no unrestricted outbound arbitrary URLs.
- HTML treated as untrusted; sanitize before UI; never render source as executable HTML.
- No LLM-invoked tools or executable instructions from filings. Consider instruction-like malicious snippets an evaluation case.
- Network retries, per-request timeouts, checksum logging, idempotent DB writes, CORS allowlist, bounded input size, sensitive configuration in env, read-only DB user for optional deployed reporting.
- Local Docker Compose startup, migrations, offline fixture demo, structured errors, a repeatable data refresh procedure.

## 7. Success evidence
- 8 distinct real 10-K sources ingested with auditable metadata (if network is enabled).
- 4 company financial histories with transparent missing cells; no fabricated values.
- At least 30 human-reviewed, sourced gold questions (including 5 unanswerable) in eval dataset; target >=0.8 recall@5 for retrieval and 100% existence of cited source IDs. Show actual measured outcomes, even if the target is missed.
- Unit tests for numeric period selection, amended filing priority, units, missing metrics, zero denominator, and timestamp cutoffs.
- 1-2 user flows validated in browser with screenshots; CI executes tests/lint/build.
- README with positioning, limitations, run instructions, architecture and small demo GIF/video link only if actually captured.

## 8. Non-goals and truthful disclaimers
No confidential Bain workflows, deal data, scraped expert interviews, nonpublic market-share data, due-diligence recommendations, fund underwriting, fabricated customer-concentration estimates, live trades, automatic investment decisions, fully autonomous agents, generic web crawling, large paid LLM bills or over-engineered cloud deployment. Statistical comparison cannot imply operational causality without further evidence.

## 9. Release sequence
M0: Design contracts and plan, no application code.
M1: Scaffold, migration, fixture-backed read API and Compose, tests.
M2: SEC client and real filing ingestion, parser, provenance and tests.
M3: Financial normalization, fact selection, peer benchmarking tests and API.
M4: Hybrid search; optional LLM with strict claim-to-source validation, baseline mode, tests.
M5: UI and reviewer workflow including risk and brief; desktop browser validation.
M6: Evaluation dashboard/scripts, docs, performance/security checks, CI, release assets.

### Stretch only after M6
Read-only GraphQL endpoint for benchmark queries if it provides a genuine aggregation advantage; WebSocket or SSE ingestion progress if long jobs demand it; Azure/AWS deployment with secrets and measured costs; additional 2026 filings; more domains, 10-Q ingestion, richer risk diffing. Each stretch must have a user need and acceptance tests.
