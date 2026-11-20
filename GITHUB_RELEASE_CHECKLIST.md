# GitHub readiness and reviewer demo

## Pre-push
- [ ] No `.env`, credentials, personally identifying contact info, proprietary documents or committed raw SEC corpora.
- [ ] Docker Compose local boot verified, `README` copy-paste commands tested on a clean checkout.
- [ ] CI runs without live SEC or paid LLM dependencies; any real-data demo requires explicit configuration.
- [ ] Live-data displays only verified financial facts; demo/fixture mode clearly labeled in UI and README.
- [ ] Each chart number / finding points to SEC filing accession and source.
- [ ] Financial periods and different fiscal year ends visibly labeled.
- [ ] `docs/EVALUATION_REPORT.md` gives actual retrieval and citation results and known limitations.
- [ ] Architecture diagram and schema/ERD included, screenshots genuine, no invented metrics.
- [ ] Risk register does not label a risk absent solely because keyword search returned no hit.
- [ ] Project name/description avoid Bain trademarks and claims of affiliation.

## 90-second demo for recruiter/hiring manager
0:00-0:10 — What diligence bottleneck this solves, and scope of four companies.
0:10-0:25 — Show raw EDGAR source lineage and audited financial comparison.
0:25-0:45 — Ask a real disclosure question; display exact evidence and accession links.
0:45-0:55 — Ask an unanswerable customer-related question; demonstrate abstention.
0:55-1:10 — Show risk register and a reviewer-ready cited brief.
1:10-1:30 — Show architecture, automated tests, evaluation and explicit limitations.

## Suggested GitHub tagline
`Evidence-first PE diligence workbench | SEC EDGAR + Python/FastAPI + PostgreSQL/pgvector + React | Auditable financial benchmarks and source-grounded GenAI`

## Suggested resume bullet AFTER real implementation
`Engineered a source-grounded diligence workbench across 4 industrial-distribution comparables; built reproducible SEC ETL, deterministic XBRL benchmarking, hybrid retrieval and auditable GenAI findings using FastAPI, PostgreSQL/pgvector and React; evaluated retrieval/citation quality against manually reviewed questions.`

Insert numerical scale or precision only after measuring it. Portfolio is a capability demonstration, not an assertion of employment or access to Bain internal technology.
