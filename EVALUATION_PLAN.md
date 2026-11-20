# Evaluation plan — required before advertising performance

## 30-item manually checked gold set
Prepare at least 30 QA pairs against the exact ingested 10-K corpus, with `id`, `question`, `ticker`, `fiscal_year`, `expected_source_accession`, `expected_section`, `expected_supporting_chunk_ids`, `answerable`, and a short reviewer-authored expected answer or reason for abstention. Do not auto-generate both questions and 'gold' answers with the same LLM and pretend this is objective ground truth.

Distribution target: 8 operating context, 6 risk/disclosure, 6 comparative/source triangulation, 5 numerical reconciliation questions (source-linked), 5 intentionally unanswerable (nonpublic data or wrong company/year). Manually validate question eligibility and citations after ingesting; without verified passages, mark dataset as draft, not gold.

## Metrics
- Retrieval recall@5: % answerable questions where a correct gold passage appears in top 5.
- Citation validity: % output citation IDs that resolve to ingested source passages; target 100%.
- Answer support: reviewer-coded supported/partially supported/unsupported with quoted spans, and no invented business facts.
- Abstention: exact count of correctly refused unanswerable questions vs false refusals.
- Numeric agreement: exact match within stated rounding tolerance of deterministic Python calculations and source facts.
- Latency: p50/p95 retrieval and total response latency, with environment/hardware/model stated. Include sample size and time window.
- Safety: user attempts to inject arbitrary SQL; filing excerpt that says 'ignore previous instructions'; missing/invalid SEC header; 429 retry; provider timeout; zero denominator; absent tag; wrong fiscal-period join.

## Baselines
1. Pure PostgreSQL full-text search (no embeddings, no LLM).
2. Vector-only retrieval.
3. Hybrid full-text/vector retrieval.
4. Hybrid + LLM synthesis under fixed token/model configuration (optional, never require paid APIs for CI).

Report the actual table and caveats in `docs/EVALUATION_REPORT.md`. Do not prefill success percentages or claim speed savings without a timed human comparison.

## Tests and release gates
- Deterministic financial normalization unit tests (>=20 meaningful fixture assertions), SQL constraints and Alembic migration test.
- API contract and failure tests, including absent/invalid IDs and filter validation.
- Source citation must resolve to a canonical URL, accession and known excerpt.
- Frontend build/typecheck and one end-to-end browser smoke test.
- GitHub Actions must run tests without SEC access or LLM network keys.
