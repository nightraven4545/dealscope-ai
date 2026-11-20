# DealScope AI architecture

DealScope helps an analyst trace a peer comparison or a disclosure claim back to a filing. The v1 dataset comprises eight primary FY2024/FY2025 annual reports from FAST, GWW, MSM and AIT, with FY2023–FY2025 financial observations where supported. The evidence cutoff is November 20, 2026, inclusive in America/New_York. These are design targets. M0 contains documentation only.

## Runtime and trust boundaries

```mermaid
flowchart LR
    SEC["SEC submissions, filing HTML, companyfacts"] --> CLI["Python ingestion CLI"]
    CLI --> RAW["E: content-addressed raw files"]
    CLI --> DB["PostgreSQL and pgvector"]
    DB <--> API["FastAPI"]
    WEB["React and TypeScript"] <--> API
    API -. "Optional bounded synthesis" .-> MODEL["Configured model endpoint"]
```

Run a single API, web frontend and database with Docker Compose. Run ingestion, evaluation and reconciliation as explicit CLI commands using the API image. Keep database ports internal and bind published web/API ports to loopback. Allow only configured local web origins. The web client receives typed JSON, plain-text excerpts and links. SQLAlchemy binds query parameters and accepts enumerated sort/filter fields.

The application reads the active snapshot for its server-configured `DATASET_MODE=fixture|sec`, default `fixture`. Responses exposing evidence identify both the mode and immutable snapshot ID. The CLI verbs choose their destination explicitly. A failed SEC run never loads fixture rows into a live view. An empty SEC dataset displays its own empty state. Credentials and contact details stay in the process environment. Log event, request/job ID, accession, stage, duration, counts and error code. Redact contact headers, keys, model payloads and private reviewer text.

## Data flow

```mermaid
flowchart TD
    M["Discover accessions and validate cutoff"] --> H["Hash and retain source bytes"]
    H --> S["Normalize visible HTML into sections and passages"]
    H --> F["Enumerate companyfacts candidates"]
    S --> V["Validate sections, offsets and snapshot membership"]
    F --> P["Match statement period, scope, unit and tag"]
    P --> N["Decimal calculations and operand IDs"]
    V --> R["Filtered full-text and optional vector search"]
    R --> C["Retrieved excerpts and validated claims"]
    N --> B["Benchmark and source detail"]
    C --> A["Analyst review and cited brief"]
```

Each source download has two times: when SEC filed the document and when DealScope obtained the bytes. Only eligible filings can contribute facts or text. Archive changed bytes and pin the exact file hashes and parser versions used for each published snapshot. Later re-fetches cannot establish what a mutable SEC JSON response contained at an earlier instant. The cutoff controls filing eligibility. The manifest makes a particular build replayable.

## Relational model

```mermaid
erDiagram
    COMPANY ||--o{ FILING : files
    SOURCE_SNAPSHOT ||--o{ SNAPSHOT_FILING : includes
    FILING ||--o{ SNAPSHOT_FILING : appears_in
    SOURCE_SNAPSHOT ||--o{ SNAPSHOT_ARTIFACT : pins
    SOURCE_ARTIFACT ||--o{ SNAPSHOT_ARTIFACT : supplies
    FILING ||--o{ FILING_SECTION : contains
    SOURCE_ARTIFACT ||--o{ FILING_SECTION : parsed_from
    FILING_SECTION ||--o{ DOCUMENT_CHUNK : contains
    FILING ||--o{ FINANCIAL_FACT : reports
    SOURCE_ARTIFACT ||--o{ FINANCIAL_FACT : supplies
    FINANCIAL_FACT ||--o{ FACT_RECONCILIATION : checked_by
    SOURCE_SNAPSHOT ||--o{ FACT_RECONCILIATION : pins
    SOURCE_SNAPSHOT ||--o{ DILIGENCE_QUERY : scopes
    DILIGENCE_QUERY ||--o{ FINDING : produces
    FINDING ||--o{ FINDING_CITATION : supports
    DOCUMENT_CHUNK ||--o{ FINDING_CITATION : locates
    SOURCE_SNAPSHOT o|--o{ INGESTION_JOB : referenced_by
    SOURCE_SNAPSHOT ||--o{ EVALUATION_RUN : measures
```

Logical schema below. Implement each group in its owning milestone using Alembic. Use opaque IDs for public resources, `date` for reporting and filing dates, `timestamptz` for instants, PostgreSQL `numeric` for values and foreign keys for references. Use `ON DELETE RESTRICT` on published evidence and review references.

| Relation | Essential columns, constraints and indexes |
|---|---|
| `company`, `filing` | Company ID, dataset mode, ticker, name and ten-digit CIK. Unique (mode,ticker) and unique non-null SEC CIK. Fixture companies have no SEC CIK. Filing carries company FK, accession, form, fiscal label, report end, filed date, acceptance timestamp when available, canonical URL and optional original filing FK for amendments. Unique (company,accession), index (company,report_end,form). Use a separate fixture source namespace. |
| `source_snapshot` | Mode, cutoff date, manifest digest, publication time, active flag, parser/chunker/mapping versions and expected/available coverage. Unique (mode,manifest digest), partial unique index on mode where active. Compute the digest from sorted evidence identifiers, configuration and source versions, excluding job timestamps. Freeze published content. |
| `source_artifact`, `snapshot_artifact`, `snapshot_filing` | Artifact holds kind, origin URL, retrieval time, bytes, SHA-256, cache path and content type. Deduplicate matching URL/hash observations and address the file by hash. Join tables pin exact artifacts and filing versions, with composite PKs. Each filing membership pins its HTML artifact, parser/chunker versions and primary/amendment role. Restrict all membership to one dataset. |
| `filing_section`, `document_chunk` | Section belongs to a filing and exact HTML artifact, with stable section key, parser version, text/hash and ordinal. Unique (filing,artifact,parser version,section key). Chunk belongs to that section, with chunker version, start/end offsets, search vector, nullable `vector(384)` and embedding model revision. Unique (section,chunker version,start,end). Check nonnegative start and end greater than start. GIN index on the text-search vector, B-tree on the section FK. |
| `financial_fact` | Filing FK, companyfacts artifact FK, JSON pointer, taxonomy/tag, unit, start (nullable for instants), end, value, form, accession, filed date, SEC fiscal labels/frame when present. Unique (artifact,pointer). Coalesce identical economic observations during selection while retaining every source pointer. Index (filing,tag,unit,end). Require end on all facts and start ≤ end for duration facts. |
| `fact_reconciliation` | One check per (snapshot, metric, candidate fact), with FK to the same filing's pinned HTML artifact. Store fiscal year, statement name, row and column, printed value/scale/sign, normalized USD, allowed rounding increment, result and reason. Capture the exact statement slice or row locator. Store a selection disposition (selected, superseded, rejected, conflict) and allow at most one selected candidate per snapshot, company, issuer FY and as-filed metric using a partial unique index. |
| `ingestion_job` | Requested tickers/years, cutoff, stage, start/end, counts, per-target checkpoints, error code/retryable flag and optional resulting snapshot FK. Store the small fixed cohort's checkpoint map as JSONB. A completed retry can refer to an existing identical snapshot. |
| `diligence_query` | Snapshot FK, question, normalized filters, requested/effective modes, ordered retrieved chunk IDs, bounded provider metadata, outcome and limitations. Persist the actual retrieval result used by synthesis. Index (snapshot,created_at). |
| `finding`, `finding_citation` | Query FK, single claim, company scope, review status, decision timestamp and any structured numerical operand IDs. Citation links finding and chunk, with exact supporting span relative to section text. Unique (finding,chunk,span start,span end). Verify membership in that query's retrieved set. Require at least one resolving citation at validation and acceptance. |
| `evaluation_run` | Snapshot FK, gold-set hash, parser/model revisions, retrieval configuration, environment, counts, timing and output report digest. Distinguish a skipped configuration from a measured zero. |

Apply cross-table invariants in the publishing/review transaction and test them against PostgreSQL. Joins must agree on company, dataset mode and pinned artifact version. Financial selections use the dictionary's deterministic rules. Compute benchmark ratios from selected facts on demand. Return selected fact IDs, rejected-candidate reason where relevant, prior revisions and formula operand roles. The analyst should be able to reconstruct every non-null cell from the response and archived evidence. [Metric dictionary](METRIC_DICTIONARY.md)

## Publication, retries and retention

| Job state | Durable result |
|---|---|
| `queued` | Save the request and validate configuration. A PostgreSQL advisory lock permits one active SEC ingester per installation. |
| `fetching` | Discover eligible filings and fetch each allowed artifact through the shared rate limiter. Write a temporary file, verify content and length, hash it, then atomically rename it into the E: cache. Record per-target completion or failure. |
| `parsing` | Process cached files. Commit a filing and its completed source records in one transaction. Previously staged files can be reused after interruption. |
| `committed` | All targets requested in this job passed validation. In one transaction publish or reuse the immutable manifest, switch the active pointer for this mode and finish the job. A one-company run exposes one-company coverage. |
| `failed` | Persist the stage, typed reason, retryability and last successful checkpoint. Keep the previous published snapshot active. On restart, mark an abandoned nonterminal job interrupted after acquiring the lock and resume by request and hashes. |

The API reads only published memberships. M2 records the financial mapping as unset. M3 reconciliation builds a successor manifest from those exact saved bytes, with the dictionary version and a hash of its ordered reconciliation receipts (excluding surrogate IDs and timestamps). Stage checks and derived inputs transactionally before activating the new version. Repeating the same check reuses the same manifest. A mapping or reconciliation change leaves the previous snapshot available for historical review. The M3 fixture seed follows the same versioning rule. A parser upgrade builds new sections and chunks alongside earlier versions.

Saved passage hrefs include `?snapshot_id=<published-id>`. Validate mode, snapshot membership, filing and chunk together. A bare source request uses the active snapshot. Retain raw files, manifests, sections, facts, query evidence and gold versions used by a published snapshot, accepted finding or evaluation. Raw files, DB volumes, models and embeddings live outside Git. No automatic deletion in this small pilot. Any future cleanup must first identify unreferenced files and recoverability.

## Retrieval and review

1. Chunk by SEC item heading and paragraph, preserving text/table-row meaning. Keep exact normalized section text. Define offsets as Unicode code points with an inclusive start and exclusive end. Compute a stable chunk ID from filing, HTML hash, section identity/text hash, parser/chunker versions and offsets. Verify the slice at write and read time. Keep table-of-contents entries and hidden XBRL out of passages.
2. Scope candidates to mode, snapshot, filing, company, fiscal year and section before ranking. The keyword baseline uses PostgreSQL English full-text search. Optional local embeddings use a pinned revision of `all-MiniLM-L6-v2`. Bound input to its tokenizer limit, cover the full source passage with windows when necessary and record the pooling rule and revision. Exclude stale or incompatible vectors. Keep model files on E:. [Model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2)
3. For hybrid retrieval take up to 20 results per channel. Fuse using the sum of `1 / (60 + rank)` for each channel that returned a passage, with ranks starting at 1. Break ties by chunk ID. Use exact cosine matching at pilot scale. Return five by default. Report actual mode and any fallback. Evaluation uses strict per-mode runs so a skipped vector test never counts as vector performance. [pgvector search](https://github.com/pgvector/pgvector)
4. Passage search works without synthesis. If explicitly enabled, the configured server-side provider receives a bounded question and scoped evidence. For financial questions Python supplies verified values and operands. Require an exact supporting excerpt for a narrative claim, retrieved-set membership and valid structured references for numerical material. Reject invalid output. Preserve passages and explain a provider outage. An abstention names the missing evidence or a question for primary diligence.
5. Display claim-level references and allow explicit review. Citation validation establishes source identity and excerpt integrity. Human review establishes whether the source actually supports the claim. The brief export uses accepted findings, validated references and separately labeled open questions and reviewer notes. For a numerical finding, recheck and include selected fact receipts, formula and operands in the exported source log. Local draft notes are keyed by mode, snapshot and company. Disclosure-wording comparisons preserve both source versions.

## Failure handling

| Failure | Observable behavior |
|---|---|
| SEC identity absent, blocked request, exhausted retry, checksum or parser failure | Fail the job with a typed reason. Show achieved coverage from the previous published snapshot. Keep replayable diagnostics free of secrets. |
| Missing or conflicting fact, incompatible periods, zero denominator | Return a null cell with `missing_reason`, candidate or operand details and period labels. Other cells can still be usable. |
| No matching evidence, provider unavailable or rejected citation | Expose the appropriate question outcome, limitation and available passages. Claims that fail validation cannot be accepted or exported. |
| Bad filters, missing resource or database unavailable | Use the versioned API error contract, return a request ID, and distinguish liveness from readiness. |
| Model/text asks for a tool, arbitrary URL, SQL or file write | User and filing content are data. The model has no such capabilities. Reject output outside the schema. |

See the [API contract](API_CONTRACT.md), [SEC preflight](SEC_PREFLIGHT.md), [design decisions](DECISIONS.md) and [milestone gates](../PLAN.md) for acceptance checks.
