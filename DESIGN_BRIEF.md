# Interface brief — institutional-grade diligence workbench

Reference feel: professional research terminal / investment analyst's evidence workspace, not a consumer chatbot, social feed or AI landing page.

Desktop primary layout: compact left navigation; narrow top context bar with chosen company, source snapshot, last ingest, data status; dense content pane; optional right evidence drawer with exact paragraph, section, filing date and Open SEC filing link. Use restrained graphite/slate/ink + one muted blue/teal accent; white/off-white analytical surfaces; typography strong hierarchy, compact rows, monospaced figures, generous group spacing. Accessible colors and meaningful error/loading/empty states.

Screens and key visible artifacts:
- **Overview:** 4 listed comparables, financial coverage/freshness badges, number of filings and review questions (real counts only).
- **Benchmarks:** a sortable financial table and at most two relevant time-series charts; each figure opens a sourced cell detail and period end date.
- **Evidence:** a focused natural-language query input, filter chips, retrieved source list, claim-by-claim citations, a persistent sources panel. Show `insufficient evidence` as a first-class answer.
- **Risks:** sortable evidence register with disclosed/unknown/requires-diligence tags and year-on-year textual comparison.
- **Brief:** editable review-oriented structured note: confirmed findings, unanswered questions, source log and limitations. No invented deal thesis or buy recommendation.

UI acceptance tests: no sample statistics masquerading as real data; no broken link affordances; no arbitrary color-coded 'risk score'; keyboard usable; viewport around 1366x768 has no overflow/overlap. Include an independently runnable offline fixture walkthrough.
