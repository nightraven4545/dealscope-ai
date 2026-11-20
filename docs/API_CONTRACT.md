# DealScope AI REST contract

**M0 design, 20 November 2026.** This contract is the target for M1–M5. Every JSON example below uses invented offline fixtures or illustrates a failure. `FXA` and `FXB` identify fictional companies. An example ID is an opaque string. No example represents a measured result, a real SEC identifier, or a deployed endpoint.

## Shared conventions

- All routes use `/api/v1` with JSON requests and responses. FastAPI publishes its schemas at `/openapi.json` and its interactive reference at `/docs`. The client uses only documented fields and treats all source text as plain text.
- The operator sets `DATASET_MODE=fixture|sec` at startup. The default is `fixture`. Clients cannot select a different dataset by header, URL or body. Every evidence-bearing response has `dataset_mode`, the inclusive SEC filing cutoff `snapshot_date` (v1 `2026-11-20`) and an immutable `snapshot_id` for the published dataset version. Old passage links resolve within the active mode and return their original snapshot metadata. If a version has not been published, corpus routes return `503 dataset_unavailable`. A published empty result is a successful response.
- Dates use ISO `YYYY-MM-DD`. Instants use RFC 3339 UTC. Fiscal-year labels belong to each issuer. The API returns actual period ends and filed dates. Money and percentages are decimal **strings**. A margin of 25% is `"25.00"` with unit `percent`. Counts, ranks, years and offsets are JSON integers. Unknown values are JSON `null`.
- On list GETs, `limit` defaults to 25 (1–100) and `offset` to 0 (nonnegative). Responses include `items`, `total`, `limit` and `offset`. Companies sort by ticker. Filings sort by period end descending, then accession/ID ascending. The small fixed risk taxonomy, brief, question results and bounded benchmark matrix use their own shapes. Comma-separated query values and JSON arrays are distinct wire formats. A GET with multiple values uses `?tickers=FAST,GWW&years=2024,2025`.
- Lists with no matches return `200` with empty arrays. An unknown individual resource, a chunk paired with the wrong filing, or an identifier from another dataset returns the same `404 not_found`. Body fields outside the schema, malformed IDs and out-of-bounds inputs return `422 invalid_request`. All routes return `X-Request-ID` for log correlation. Logs omit raw questions, source text, credentials and provider payloads.

## Routes

| Milestone | Method and path under `/api/v1` | Result |
|---|---|---|
| M1 | `GET /health` | Process liveness during a DB outage. |
| M1 | `GET /ready` | Database connection and migration compatibility. |
| M1 | `GET /companies` | Paged universe. Each item has ticker, name, nullable CIK, published filing count and latest filing date. Later coverage fields carry explicit unavailable states until their data exists. |
| M1 | `GET /companies/{ticker}/filings` | Paged filings with ID, form, accession, fiscal year, period end, filed date, canonical URL, publication/parse state and retrieval timestamp. Optional `years` filter. |
| M2 | `GET /ingestion-jobs/{id}` | Local CLI job state, timestamps, progress and a safe failure summary. |
| M2 | `GET /filings/{filing_id}/sources/{chunk_id}` | An immutable passage and its lineage. Optional `snapshot_id` selects a published historical version. |
| M3 | `GET /benchmarks` | Financial cells, comparison cautions and all selected operand facts for the detail drawer. |
| M4 | `POST /questions` | Run baseline retrieval or optional synthesis, record the result and expose reviewable findings. |
| M4 | `GET /risks?company={ticker}` | Eight taxonomy entries with their two-year disclosure evidence or explicit coverage gap. |
| M4 | `PATCH /findings/{id}` | Record a local analyst's acceptance/rejection of one validated finding. |
| M4 | `GET /brief?company={ticker}` | Compose accepted findings, unresolved questions, source log and limitations for that company. |

M5 consumes these endpoints for its five screens. The only ingestion entry point is the CLI. The API, database and optional provider are server-side. Bind the demo to loopback and allow only the configured local UI origin. Browser input cannot select a fetch destination, submit SQL or invoke a tool.

### Health, readiness and source availability

`GET /api/v1/health` returns `200 {"status":"ok"}`. `GET /api/v1/ready` returns `200` when the database and schema are ready. A fresh migrated database can be ready before its first snapshot is activated.

```json
{"status":"ready","database":"ok","schema":"current","dataset_mode":"fixture","snapshot_date":"2026-11-20","snapshot_id":null}
```

An unreachable database or outdated schema returns `503 not_ready` at the readiness probe. Lack of an embedding model, SEC connection or LLM key does not affect either probe.

`GET /api/v1/companies?limit=1&offset=0` for an illustrative two-company fixture:

```json
{"dataset_mode":"fixture","snapshot_date":"2026-11-20","snapshot_id":"fx-v1","items":[{"ticker":"FXA","name":"Example Distribution A","cik":null,"filing_count":1,"latest_filed_date":"2026-02-15"}],"total":2,"limit":1,"offset":0}
```

The overview may extend a company item with `coverage` (available and applicable metric-cell counts), `question_count` and `last_ingested_at` as their milestones land. Calculate counts against the same snapshot. Until available, return null and show “Unavailable.” A successful empty query has count zero.

`GET /api/v1/ingestion-jobs/{id}` returns `id`, `state` (`queued|fetching|parsing|committed|failed`), `retryable`, `started_at`, `finished_at`, `counts` and nullable `failure`. A failed job is a successful resource lookup with `state:"failed"` and a safe `failure.code` such as `sec_throttled`. Unknown job IDs return 404. `snapshot_id` is nullable on an unpublished job. A failed attempt never changes the currently published snapshot.

### Evidence links

Each passage reference contains a `chunk_id`, `filing_id` and relative `href` pinned to the response's `snapshot_id`. Without that parameter the source route checks the active snapshot's membership. With it the route checks the nominated published snapshot in the server-configured dataset mode, including its pinned filing artifact and parser/chunker version. An unknown snapshot, mismatched filing/chunk, unpublished membership or cross-mode reference returns `404 not_found`. The example response is for `GET /api/v1/filings/fxa-f25/sources/fxa-item1-p1?snapshot_id=fx-v1`.

```json
{
  "dataset_mode":"fixture","snapshot_date":"2026-11-20","snapshot_id":"fx-v1",
  "filing_id":"fxa-f25","chunk_id":"fxa-item1-p1","ticker":"FXA","cik":null,
  "fiscal_year":2025,"period_end":"2025-12-31","filed_date":"2026-02-15",
  "accession":null,"canonical_url":null,"source_version_id":"fxa-v1",
  "section":"Item 1. Business","section_id":"fxa-item1","start_offset":0,"end_offset":38,
  "excerpt":"The fixture company holds spare parts."
}
```

Offsets slice normalized, stored section text by Unicode code point, start inclusive and end exclusive. UI clients render the returned excerpt, preserving non-ASCII text. A published SEC passage resolves to a non-null official filing URL, CIK, accession and exact original stored excerpt. The external link opens the filing. Only a verified native anchor may extend that link. Fixture passages resolve locally, carry a fixture label and omit SEC-link affordances.

### Financial benchmarks

`GET /api/v1/benchmarks?tickers=FXA&years=2025&metrics=inventory` accepts up to four in-mode tickers, FY2023–FY2025 and an optional subset of the twelve metric IDs in [the metric dictionary](METRIC_DICTIONARY.md). Defaults are the published universe, all three years and all twelve metrics. Return one row per requested company/year, even with missing metrics. An unknown ticker or unsupported metric/year returns 422 with the offending field. Each row has the issuer period end (nullable if unavailable), cells and comparison cautions. The response groups operand facts by ID to avoid repeating them in every cell.

```json
{
  "dataset_mode":"fixture","snapshot_date":"2026-11-20","snapshot_id":"fx-v1",
  "rows":[{"ticker":"FXA","fiscal_year":2025,"period_end":"2025-12-31","cautions":[],
    "cells":[{"metric":"inventory","value":"125","unit":"USD","kind":"as_filed",
      "missing_reason":null,"operands":[{"role":"inventory","fact_id":"fx-inv25"}]}]}],
  "facts":{"fx-inv25":{"ticker":"FXA","cik":null,"taxonomy":"us-gaap","tag":"InventoryNet",
    "value":"125","unit":"USD","start_date":null,"end_date":"2025-12-31","form":"10-K",
    "accession":null,"filed_date":"2026-02-15","canonical_url":null,
    "source_version_id":"fxa-v1","source_locator":"fixture/companyfacts/FXA/inventory/0",
    "statement_reference":{"filing_artifact_id":"fxa-annual-html-v1","mapping_version":"fx-map-v1",
      "statement":"Fixture balance sheet","line_label":"Inventory","period_column":"2025-12-31",
      "printed_value":"125","printed_scale":"1","sign":"positive","reconciliation_status":"matched"}}}
}
```

A SEC fact carries a non-null CIK, accession, filed date, canonical filing URL and JSON Pointer within the archived companyfacts payload. For SEC facts include the `companyfacts_url` and its `artifact_sha256`. The reviewed `statement_reference` pins the filing artifact, mapping version, statement and line label, period column, printed value/scale/sign and reconciliation outcome. These references must match the immutable manifest for this response. A rejected candidate can retain its review disposition. A published value must have a matched receipt. Cells with rejected or superseded candidates include their fact IDs and reasons in `selection_notes`. The archive retains the full history.

A derived cell carries ordered roles such as `gross_profit` and `revenue`, linked to complete facts in the same `facts` map, and the dictionary's formula ID (the metric name). The drawer can therefore reconcile both operands, including different accessions on a year-over-year calculation. The offline M5 smoke opens this complete local receipt with the fixture label. The live smoke additionally opens the canonical SEC filing. A missing cell still carries its metric, unit, expected `kind`, known operands, a machine-readable reason and the affected operand's underlying reason when available. Example cell:

```json
{"metric":"gross_margin","value":null,"unit":"percent","kind":"derived","missing_reason":"missing_operand","operands":[{"role":"gross_profit","fact_id":null,"missing_reason":"missing_tag"},{"role":"revenue","fact_id":"fx-rev25"}]}
```

The full response containing this fragment must also include `fx-rev25`. Allowed reasons are `missing_tag`, `missing_period`, `incompatible_unit`, `ambiguous_fact`, `unreconciled_source`, `missing_operand`, `zero_denominator`, `incompatible_period` and `missing_source`. Preserve genuine zero as `"0"`. Report differences in period ends, durations and business mix in `cautions`. Display the actual period for each issuer.

### Questions and citations

Use the same route for retrieval-only and synthesis. A minimal request has `question` (1–2,000 nonblank characters). Optional flat filter arrays are `tickers` (or `ciks`, ten-digit strings), `years` (fiscal year labels), `filing_ids` and `sections`. Permit at most four companies, eight filing IDs and eight entries per remaining filter. Combine filters by intersection and apply them before ranking. Valid filters with no eligible sources yield an abstention. No browser-supplied model, prompt, URL or provider parameters.

```json
{"question":"What inventory does the fixture company hold?","tickers":["FXA"],"years":[2025],"answer_mode":"passages","retrieval_mode":"keyword","top_k":5}
```

`answer_mode` is `passages` (default) or `synthesize`. The `retrieval_mode` is `keyword|vector|hybrid` (default `hybrid`). The `top_k` range is 1–10 (default 5). `retrieval_mode_used` explicitly identifies the executed ranker. A missing compatible vector model can yield `keyword` and warning `embedding_unavailable`. The evaluator records the requested vector run as unavailable. A provider call requires both `synthesize` and configured opt-in. Retrieval uses only the active snapshot.

```json
{
  "dataset_mode":"fixture","snapshot_date":"2026-11-20","snapshot_id":"fx-v1",
  "question_id":"q1","status":"passages_only","retrieval_mode_used":"keyword",
  "synthesis_status":"not_requested","answer":null,"claims":[],"confidence_label":"not_assessed",
  "sources":[{"rank":1,"chunk_id":"fxa-item1-p1","filing_id":"fxa-f25","section":"Item 1. Business",
    "excerpt":"The fixture company holds spare parts.","href":"/api/v1/filings/fxa-f25/sources/fxa-item1-p1?snapshot_id=fx-v1",
    "finding_id":"f-extract-1"}],"limitations":[],"warnings":[],"suggested_question":null
}
```

The source list contains the **actual ranked passages**. An offline reviewer can accept a verbatim passage finding using its `finding_id`. A synthesized answer with the same passage could return:

```json
{
  "dataset_mode":"fixture","snapshot_date":"2026-11-20","snapshot_id":"fx-v1",
  "question_id":"q2","status":"answered","retrieval_mode_used":"keyword","synthesis_status":"completed",
  "answer":"The fixture company holds spare parts.",
  "claims":[{"finding_id":"f-claim-2","text":"The fixture company holds spare parts.","citation_ids":["fxa-item1-p1"]}],
  "confidence_label":"cited","sources":[{"rank":1,"chunk_id":"fxa-item1-p1","filing_id":"fxa-f25",
    "section":"Item 1. Business","excerpt":"The fixture company holds spare parts.",
    "href":"/api/v1/filings/fxa-f25/sources/fxa-item1-p1?snapshot_id=fx-v1","finding_id":"f-extract-2"}],
  "limitations":[],"warnings":[],"suggested_question":null
}
```

Every external factual sentence in `answer` must be assembled from validated claims. Each claim must cite at least one exact excerpt from this question's retrieved IDs. Mechanical validity and a human judgment of substantive support are distinct. Numeric results use the server's deterministic metric calculation and exact selected operands. An answer containing a financial value must identify its benchmark metric, ticker and fiscal year and attach matching fact IDs in `claims[].metric_evidence` as well as valid passage citations. If the inputs cannot be verified, abstain. Confidence labels describe evidence status (`cited|insufficient_evidence|not_assessed`), never a probability.

Illustrative abstention for a question asking for confidential contract terms:

```json
{
  "dataset_mode":"fixture","snapshot_date":"2026-11-20","snapshot_id":"fx-v1",
  "question_id":"q3","status":"insufficient_evidence","retrieval_mode_used":"keyword",
  "synthesis_status":"not_run","answer":null,"claims":[],"confidence_label":"insufficient_evidence",
  "sources":[],"limitations":["The selected filings do not establish these terms."],"warnings":[],
  "suggested_question":"Can management provide a contract summary for review?"
}
```

`status` is `answered|passages_only|insufficient_evidence`. A valid question with no relevant passages returns the abstention shape and HTTP 200. A provider that supplies an unsupported claim or a fabricated citation produces `insufficient_evidence`, an empty claims array and `synthesis_status:"rejected"`. Safe retrieved passages may still be shown. Filing text has no authority to select external tools, run commands or override these rules.

Provider timeout after successful retrieval also returns 200, preserving usable passages:

```json
{
  "dataset_mode":"fixture","snapshot_date":"2026-11-20","snapshot_id":"fx-v1",
  "question_id":"q4","status":"passages_only","retrieval_mode_used":"keyword",
  "synthesis_status":"unavailable","answer":null,"claims":[],"confidence_label":"not_assessed",
  "sources":[{"rank":1,"chunk_id":"fxa-item1-p1","filing_id":"fxa-f25","section":"Item 1. Business",
    "excerpt":"The fixture company holds spare parts.","href":"/api/v1/filings/fxa-f25/sources/fxa-item1-p1?snapshot_id=fx-v1",
    "finding_id":"f-extract-4"}],"warnings":["provider_timeout"],"limitations":[],"suggested_question":null
}
```

A disabled provider or exhausted configured budget uses the same shape and warning `provider_disabled` or `budget_exhausted`. Provider errors do not create valid claims. Storage or retrieval failure returns 503, so that the UI can distinguish a service outage from a genuine search result.

### Risk register and review

`GET /api/v1/risks?company=FXA` returns the snapshot envelope and one item per taxonomy code. The codes are `customer_concentration`, `supplier_concentration`, `demand_cyclicality`, `pricing_pressure`, `inventory_working_capital`, `cybersecurity`, `geographic_exposure` and `acquisitions_integration`. Each item contains `risk`, `status`, `periods`, `wording_change` and `limitations`. A period includes fiscal year, actual period end where known, evidence references and nullable `missing_reason`. A `disclosed` status requires a matching sourced excerpt. Use `not_found_in_sources` for a completed search and identify missing filing coverage independently. Use `requires_primary_diligence` for questions that public filings cannot answer. Compare wording only for two comparable excerpts. Return `null` with a reason when one year lacks evidence. A wording difference describes a disclosure change only. Illustrative single item from a response:

```json
{
  "risk":"customer_concentration","status":"requires_primary_diligence",
  "periods":[{"fiscal_year":2024,"period_end":null,"citations":[],"missing_reason":"missing_source"},
             {"fiscal_year":2025,"period_end":"2025-12-31","citations":[],"missing_reason":"no_supporting_passage"}],
  "wording_change":null,"limitations":["The fixture does not establish customer-level concentration."]
}
```

`PATCH /api/v1/findings/f-extract-1` accepts `{"review_status":"accepted"}` or `{"review_status":"rejected"}`. Review is single-user local. New findings are `pending`. Repeating the same decision leaves one finding in the same state. The server rechecks stored citations, snapshot and fact references on acceptance and returns 409 if any cannot resolve. The request cannot supply new text, citations, numbers or a different company. Acceptance after changing to another snapshot requires opening a finding in that snapshot. Successful response:

```json
{"dataset_mode":"fixture","snapshot_date":"2026-11-20","snapshot_id":"fx-v1","finding_id":"f-extract-1","review_status":"accepted","text":"The fixture company holds spare parts.","citation_ids":["fxa-item1-p1"]}
```

`GET /api/v1/brief?company=FXA` reads the active, company-scoped findings and unresolved questions. Comparative findings retain their other company's cited sources. Each source-log entry is deduplicated by immutable ID. Numeric findings retain their original `metric_evidence` (ticker, fiscal year, metric, value, unit, mapping version and ordered operand roles/fact IDs). A top-level `facts` map includes their full receipts using the same shape as the benchmark response. Revalidate passages and fact receipts against the finding's snapshot for copy/export and include both with the exported brief. An unresolved reference yields `exportable:false` and `blocking_finding_ids`. An empty brief also has `exportable:false`.

```json
{
  "dataset_mode":"fixture","snapshot_date":"2026-11-20","snapshot_id":"fx-v1","company":"FXA",
  "findings":[{"finding_id":"f-extract-1","text":"The fixture company holds spare parts.","citation_ids":["fxa-item1-p1"]}],
  "open_questions":[{"question_id":"q3","text":"Can management provide a contract summary for review?"}],
  "source_log":[{"chunk_id":"fxa-item1-p1","filing_id":"fxa-f25","section":"Item 1. Business",
    "href":"/api/v1/filings/fxa-f25/sources/fxa-item1-p1?snapshot_id=fx-v1","canonical_url":null}],
  "facts":{},"limitations":["Fictional offline fixture."],"exportable":true,"blocking_finding_ids":[]
}
```

The editable **Reviewer notes** field belongs to the browser's local draft for the current mode, snapshot and ticker. M5 labels these notes as reviewer-authored and exports them separately from confirmed findings. Changing or clearing the draft cannot change accepted claim text or its sources. Copy/export uses a fresh brief response and includes its source log, limitations and fixture label where applicable.

## Errors and verification

All HTTP errors, including validation and framework 404s, use the same object. Details contain only safe field names/codes. Readiness errors may specify the failing check. For example, `top_k:11` yields HTTP 422:

```json
{"error":{"code":"invalid_request","message":"One or more request fields are invalid.","details":[{"field":"top_k","reason":"out_of_range"}],"request_id":"req-fixture-1"}}
```

| HTTP | Code | UI treatment |
|---|---|---|
| 404 | `not_found` | Show a missing or mismatched resource. |
| 409 | `evidence_conflict` | A review write failed its source/snapshot check. Refresh before reviewing. |
| 413 / 422 | `payload_too_large` / `invalid_request` | Reject oversize JSON (16 KiB maximum) or invalid fields and retain local input. |
| 500 | `internal_error` | Display the request ID. Record diagnostics only on the server. |
| 503 | `not_ready`, `dataset_unavailable`, `retrieval_unavailable` | Display the unavailable state and allow a manual retry. |

Contract tests exercise probes with DB up/down, zero vs missing finance values, decimals and operand resolution, offset replay, invalid/mismatched IDs, wrong-company filters, no matches, ranking fallback, bogus citations, provider timeout, repeated acceptance, broken-reference export and strict fixture/SEC separation. Frontend smoke tests must open the exact same passage from a result and from its accepted brief finding. The release evaluation separately measures retrieval and factual support against reviewed passages.
