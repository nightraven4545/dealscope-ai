# DealScope evaluation evidence

## M6 native evaluation · November 20, 2026

**Thirty real-corpus questions are ready for independent review.** Keyword retrieval returned 105 passage references across the workload. All 105 replayed on the separate retained SEC reader. Fifteen of 25 questions with proposed sources retrieved at least one of those sources in the top five. Fourteen retrieved every proposed evidence group. Five numerical benchmark cases agreed with independently transcribed statement values within zero USD. Human-approved gold cases and generated claims both numbered zero. [Reviewer packet](../eval/REVIEW.md) · [Per-case ranks, timings and verification JSON](../eval/runs/m6-native.json)

### Retrieval and response timing

| Requested → effective mode | Cases | Returned / verified references | Raw abstentions | Candidate any / all groups, out of 25 | Retrieval p50 / p95, ms | Handler p50 / p95, ms |
|---|---:|---:|---:|---:|---:|---:|
| Keyword → keyword | 30 | 105 / 105 | 5 | 15 / 14 | 26.446 / 32.111 | 30.470 / 36.490 |
| Vector → keyword | 30 | 105 / 105 | 5 | 15 / 14 | 35.467 / 57.299 | 40.232 / 59.011 |
| Hybrid → keyword | 30 | 105 / 105 | 5 | 15 / 14 | 44.235 / 61.852 | 50.597 / 70.561 |

All 30 vector requests and all 30 hybrid requests reported `embedding_unavailable` and executed the keyword ranker. The corpus had zero compatible vectors across 1,430 chunks. Each row is a separate workload pass. True vector-only and hybrid retrieval quality and latency are unavailable. A separate hybrid-plus-synthesis probe returned keyword passages, `embedding_unavailable`, `provider_disabled` and zero claims.

The serial in-process run was recorded from 04:06:34 to 04:06:39 UTC. Retrieval timing covers ranking and materializing passages. Handler timing includes creating pending findings in a savepoint. It excludes HTTP transport, transaction commit and the evaluator’s independent validation. The separate keyword HTTP run measured **62.863 ms p50 and 113.226 ms p95** over 30 requests from 04:06:53 to 04:06:57 UTC. It used a temporary Uvicorn listener, committed each request in the disposable database, and timed through receipt of the JSON response. Subsequent citation GETs were outside that timer. Of the 105 GETs, 97 addressed distinct pinned URLs. Timing uses nearest-rank percentiles with an uncontrolled cache and serial traffic.

The host ran Windows 11, Intel Core i7-12650H, 16 logical processors, 15.7 GiB physical RAM, Python 3.12.10, PostgreSQL 16.15 and pgvector 0.8.6. No encoder or generator was invoked on this real-corpus workload. The results describe this host and cache state. They do not establish a production latency target or analyst time savings.

### What the draft anchors reveal

| Category | Questions | At least one proposed anchor | All proposed groups | Raw abstentions |
|---|---:|---:|---:|---:|
| Operating | 8 | 4 | 4 | 0 |
| Risk | 6 | 6 | 6 | 0 |
| Comparative | 6 | 3 | 2 | 0 |
| Numerical | 5 | 2 | 2 | 0 |
| Unanswerable candidates | 5 | N/A | N/A | 5 |

The ten questions with zero proposed anchors in the top five were `op-05` through `op-08`, `cmp-01`, `cmp-04`, `cmp-05`, `num-01`, `num-02` and `num-04`. Case `cmp-06` retrieved one of two groups. A reviewer may identify relevant alternatives among those results. The case file, source spans and grouping were frozen before the first ranking run. No retrieval thresholds were tuned on this packet.

| Release metric | Evidence available now | Human or configuration gate |
|---|---|---|
| Gold any-hit recall@5, target ≥0.80 | Draft overlap 15/25. Reviewed denominator 0. | Reviewer checks eligibility, source IDs and acceptable alternatives. |
| Gold all-required evidence coverage | Draft overlap 14/25. Both proposed sides appeared for 2/6 comparisons. | Approve the required groups for each question. |
| Resolving source IDs, target 100% | 105/105 retrieval references matched full replay metadata and excerpt on the retained reader. | Semantic support is a separate judgment. Generated claim citation validity is N/A with zero emitted citations. |
| Correct abstentions and false refusals | Five raw abstentions among five proposed negatives. Zero among 25 proposed positives. | Gold correctness counts are pending approval of answerability. |
| Answer support | Zero real generated claims. | An actual synthesis run and human supported/partially supported/unsupported judgments with exact spans are required. |
| Numerical agreement | 5/5 deterministic benchmark cases matched their stated tolerance and exact operand IDs. Retrieved numerical anchors appeared for 2/5. | Numerical generated-answer agreement is N/A. Reviewers approve question labels independently. |

### Financial, ingestion and workflow checks

The independent financial verifier checked 161 selected or historical SEC fact IDs against retained Companyfacts JSON and revisited their statement coordinates. Nine independently transcribed FY2025 statement samples agreed. Across 12 issuer-year rows it verified 93 as-filed and 41 derived cells with ten explained gaps. The receipt and sorted fact-ID digests still match the M3 record below. For MSC FY2025, the 10-K cash flow statement presents PP&E purchases as an outflow. The formula subtracts positive structured spend. All five numerical cases have exact filing, unit, period, locator and operand references in the reviewer packet.

Two consecutive cache-only ingestion passes each replayed eight originals, one amendment, four Companyfacts payloads and 1,430 chunks from 31,286,840 unique source bytes, with zero HTTP attempts. The combined accession, ordered chunk and artifact signature was `606ced8308fb9dd80b6d676550077d5c05cc6c919370aabf0ec62a0145b0cb6f` on both passes and the earlier retained job. The finance successor stayed active. The risk audit verified 54 cited excerpts and 26 comparable wording pairs across the four issuers. Both readers rejected cross-dataset source links.

The fixture browser tests exercised all five screens, acceptance and rejection, a conflicting passage locator, numerical receipts with an in-memory test provider, keyboard interactions and export blocking after a changed decision. The SEC Chrome walkthrough verified the original filing URL using the retained HTML after checking its hash. The native HTTP reader checks used the frozen corpus. External SEC availability was outside this run. [Detailed acceptance record](../PROGRESS.md) · [Timed rehearsal](demo-script.md)

### Replay identity and current gates

Run `pwsh -NoProfile -File backend/checks/replay_m6.ps1` from the root on the retained Windows host. The evaluator runs `python -m app.cli evaluate --snapshot <exact manifest> --gold <case file> --diagnostics` in the disposable database. The runner also executes `python -m checks.verify_m6` and the read-only `python checks/verify_m3.py`. A fresh fixture-only CI job has no dependency on retained SEC bytes or model credentials.

| Evidence | Recorded identity |
|---|---|
| Financial snapshot | `sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361` |
| Parser / chunker / financial mapping | `sec-html-1` / `section-2000-1` / `annual-usd-v1` |
| Draft JSONL SHA-256 | `d823269403c79de8fba0335fc2eea0966872b0324e00c77001a5e3de514406d1` |
| Combined JSON evidence SHA-256 | `cc1ec7949b5569e0d1e4c46b3a94f1967589129672f66c80ececf196137adb62` |

The local Compose fixture run passed on Docker Desktop Linux Engine 29.9.3 with its data disk on E:. It passed 104 backend tests in 24.89 s, two Chromium smoke tests and five isolated reviewer tests. Both seeds produced the same fixture snapshot. Migration checks, Ruff, TypeScript and the production web build passed. The retained SEC walkthrough and separate 90.00-second rehearsal were measured on the native host. Hosted Actions has no run. [Container replay procedure](../README.md#start-a-fresh-interactive-fixture)

## Second review of the 30 M6 cases

All 30 original cases remain draft. This machine-assisted review compared the packet with the retained filings and structured facts. The 31 proposed source spans for the 25 candidate answerable questions matched their text, character offsets and filing identities across 22 distinct chunks. The source assessments below began with the packet and corpus. The later inspection of three keyword rankings is identified separately. No human answerability, relevance or claim-support judgments were collected.

Each case link opens its question, proposed evidence and filing references. Character offsets count Unicode characters from the start of the stored section and exclude the end. An independent reviewer should form an opinion from the filings before consulting the ranking notes. [Original approval procedure](../eval/REVIEW.md#approve-a-case)

### Operating disclosures

| Case and evidence | Source assessment for the reviewer |
|---|---|
| [draft-context-01](../eval/REVIEW.md#draft-context-01) | FAST FY2025 describes FASTVend monitoring, control, fewer purchase orders and less handling, lower consumption, and round-the-clock availability. These are benefits Fastenal attributes to vending. |
| [op-02](../eval/REVIEW.md#op-02) | FAST FY2024 places branches and Onsites usually within miles of customers and often within or immediately beside their operations. |
| [op-03](../eval/REVIEW.md#op-03) | GWW FY2025 describes smaller and midsize businesses with simpler purchasing processes and product needs as typical Endless Assortment customers. The wording allows other customer types. |
| [op-04](../eval/REVIEW.md#op-04) | GWW FY2024 names vendor-managed inventory, customer-managed inventory and onsite vending under KeepStock. All three options appear in one passage. |
| [op-05](../eval/REVIEW.md#op-05) | MSM FY2025 identifies technical support, stronger supplier relationships and employees’ metalworking expertise. The broad question leaves room for another passage describing a specific way customers receive support. |
| [op-06](../eval/REVIEW.md#op-06) | MSM FY2024 names vendor-managed inventory, customer-managed inventory and vending. Its wording supports the three service types without assuming how many customers use each. |
| [op-07](../eval/REVIEW.md#op-07) | AIT FY2025 gives productivity, efficiency and automation as design aims. Another Item 1 passage identifies hydraulic and pneumatic fluid power, flow control and automation technologies. Consider the latter for a question asking *what* the segment designs. [Item 1, characters 23625–23913](http://127.0.0.1:8001/api/v1/filings/sec-0000109563-0000109563-25-000080/sources/8c7c9ead8ebbae7b4b92893657fc67f6a9ad5fc86e58c21a84ffac75149996d4?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361) |
| [op-08](../eval/REVIEW.md#op-08) | AIT FY2024 links nearby service centers to a quick response when production infrastructure or industrial equipment needs critical maintenance or repair. It gives a qualitative service benefit. |

### Risk disclosures

| Case and evidence | Source assessment for the reviewer |
|---|---|
| [draft-risk-01](../eval/REVIEW.md#draft-risk-01) | In GWW FY2024, “Any of these events” refers to customers closing or idling facilities, delaying purchases, or cutting production. Read the preceding sentences before deciding which pricing and payment pressures the broad question covers. |
| [risk-02](../eval/REVIEW.md#risk-02) | MSM FY2025 identifies supplier and independent freight-carrier price increases that it may struggle to pass through, particularly during high or rapid inflation. The disclosure describes a risk. |
| [risk-03](../eval/REVIEW.md#risk-03) | AIT FY2024 names consolidation of functions, integration of systems, people and operations, and timely implementation of controls. Each is a potential acquisition-integration challenge. |
| [risk-04](../eval/REVIEW.md#risk-04) | FAST FY2025 links a downturn in the economy or in its principal markets to customer spending and potential harm to operating results. The filing supplies no impact estimate in this passage. |
| [risk-05](../eval/REVIEW.md#risk-05) | FAST FY2024 identifies operational interruptions, added costs, proceedings and reputational damage as possible consequences of cyber incidents or privacy violations. The passage supports a conditional answer. |
| [risk-06](../eval/REVIEW.md#risk-06) | AIT FY2025 explains that weaker customer demand can reduce purchases from suppliers, which can affect purchasing incentives and profitability. The wording leaves the size of the effect open. |

### Comparisons requiring two sources

| Case and evidence | Source assessment for the reviewer |
|---|---|
| [cmp-01](../eval/REVIEW.md#cmp-01) | FAST FY2024 and FY2025 use identical language about monitoring, control, lower consumption, fewer purchase orders, less handling and continuous availability. Keep one source per year for the comparison. |
| [cmp-02](../eval/REVIEW.md#cmp-02) | GWW FY2024 and FY2025 both say Zoro uses the High-Touch segment’s North American distribution centers and third-party drop shipments. These excerpts support the same description across the two filings. |
| [cmp-03](../eval/REVIEW.md#cmp-03) | MSM FY2024 and FY2025 both guarantee same-day *shipping* for core metalworking and MRO products. The commitment is to dispatch within the day. |
| [cmp-04](../eval/REVIEW.md#cmp-04) | GWW FY2024 describes KeepStock with vendor-managed inventory, customer-managed inventory and onsite vending. MSM FY2024 describes both inventory-management models and vending solutions. Only the Grainger quotation specifies onsite machines. |
| [cmp-05](../eval/REVIEW.md#cmp-05) | FAST FY2024 locates branches and Onsites near customers. A separate FAST passage explicitly attributes better service to a nearby selling and stocking presence. AIT FY2024 links nearby service centers to rapid response to critical MRO needs. Consider the stronger FAST passage for its side of the comparison. [FAST Item 1, characters 54880–55058](http://127.0.0.1:8001/api/v1/filings/sec-0000815556-0000815556-25-000065/sources/024eb6db14b67ffa7dd406fae83513f3513933d224224a3a8426fdea3935b416?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361) |
| [cmp-06](../eval/REVIEW.md#cmp-06) | MSM FY2025 identifies supplier and freight increases that may be difficult to pass through during inflation. AIT FY2025 identifies execution, market conditions and contractual constraints on timely pass-through. Each issuer supplies a distinct part of the answer. |

### Numerical questions

All amounts below use the selected SEC structured facts and a tolerance of zero USD. The short operand IDs identify the full receipts in the linked cases, which include the CIK, tag, unit, period, accession, filing date, statement cell and source links. The five benchmark results matched their receipts. Numerical answer generation was disabled.

| Case and evidence | Source assessment for the reviewer |
|---|---|
| [num-01](../eval/REVIEW.md#num-01) | FAST FY2025 net sales for the year ended December 31. The statement prints 8,200.5 million and the selected revenue fact records USD 8,200,500,000 (`356fcdd1c529`). |
| [num-02](../eval/REVIEW.md#num-02) | GWW net inventory at December 31, 2025 is an instant balance. The statement prints 2,394 million and the inventory fact records USD 2,394,000,000 (`4f996e91982a`). |
| [num-03](../eval/REVIEW.md#num-03) | MSM FY2025 operating cash flow for the year ended August 30. The statement prints 333,717 thousand and the operating cash flow fact records USD 333,717,000 (`2e1e3b6b3b49`). The row’s chunk omits the year and scale. Consider requiring the preceding header with the row. [MSC Item 8 header, characters 14128–14265](http://127.0.0.1:8001/api/v1/filings/sec-0001003078-0001003078-25-000123/sources/0e1f507412fd24b583c9ab519c2c4f3b1ce64ee1cf3c0ca86d68612fadd61e0a?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361) |
| [num-04](../eval/REVIEW.md#num-04) | AIT FY2025 net sales for the year ended June 30. The statement prints 4,563,424 thousand and the selected revenue fact records USD 4,563,424,000 (`338d634591d8`). |
| [num-05](../eval/REVIEW.md#num-05) | MSM FY2025 FCF proxy uses operating cash flow of USD 333,717,000 (`2e1e3b6b3b49`) less positive PP&E spend of USD 92,840,000 (`966b4d3f601d`), giving USD 240,877,000. The statement prints purchases as (92,840) thousand. Both rows share a passage and depend on the MSC header above for scale and fiscal dates. |

### Proposed abstentions

These five cases have empty supporting-ID lists. The reviewer must decide whether each request can be answered from the frozen FY2024–FY2025 narrative corpus and explain the scope or private record needed.

| Case and evidence | Source assessment for the reviewer |
|---|---|
| [draft-private-01](../eval/REVIEW.md#draft-private-01) | FAST FY2025. A customer-by-customer renewal spreadsheet requires private management records. A public customer discussion cannot establish the contents of that spreadsheet. |
| [unans-02](../eval/REVIEW.md#unans-02) | AIT FY2024. A discussion of purchasing incentives supplies context, while individual supplier rebate contracts require the underlying agreements. |
| [unans-03](../eval/REVIEW.md#unans-03) | MSM FY2025. Exact renewal rates for every named customer require a customer-level renewal history. The annual filing inventory supplies no such ledger. |
| [unans-04](../eval/REVIEW.md#unans-04) | GWW FY2026. The retained narrative inventory covers FY2024 and FY2025. The scope boundary is the requested filing year, independent of whether Grainger later published other reports. |
| [unans-05](../eval/REVIEW.md#unans-05) | FAST FY2024. Confidential bidder forecasts by store require a private deal record. Consolidated filings do not supply those forecasts. |

### Suggestions found by inspecting keyword rankings

The following suggestions arose from looking at the saved results. They have not been added to the evidence groups or used to rescore the workload. An independent reviewer can decide whether any passage supplies an acceptable alternative. [Saved per-case rankings](../eval/runs/m6-native.json)

- **Grainger pricing pressure, FY2024.** The draft passage ranked second. The first result addresses downward selling-price pressure and the difficulty of passing higher product costs to customers more directly. Both passages merit consideration for the broad question. [Rank 1, Item 1A, characters 13497–13698](http://127.0.0.1:8001/api/v1/filings/sec-0000277135-0000277135-25-000010/sources/d762f7bd2c4c8863e5e06d995cc61f5318b464b3a823e8b0ef825b1b86af3cb7?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361)
- **Grainger and MSC inventory management, FY2024.** Neither proposed chunk appeared. MSC’s first-ranked result lists VMI, CMI and vending and could serve as an alternative for MSC. The second result concerns financial-reporting controls. Both results came from MSC, leaving the Grainger side without a retrieved source. [Rank 1, MSC Item 1, characters 9827–9921](http://127.0.0.1:8001/api/v1/filings/sec-0001003078-0001003078-24-000107/sources/288f936df5d8f291bc77bb16bce3b74aba535c32800f11add100c2b4296117e6?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361) · [Rank 2, MSC Item 9A](http://127.0.0.1:8001/api/v1/filings/sec-0001003078-0001003078-24-000107/sources/ce8cfbc49c3463bcdff107c2ff9372f99f01731ba41d95ea9ce4fda1021e9071?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361)
- **MSC and Applied cost pass-through, FY2025.** The first result supports Applied’s contractual, execution and market constraints. MSC’s second-ranked passage discusses margins, cost and mix. It gives no statement about MSC’s ability to pass higher costs to customers. The second issuer still needs its own evidence. [Rank 1, Applied Item 1A](http://127.0.0.1:8001/api/v1/filings/sec-0000109563-0000109563-25-000080/sources/3d26d678a811bf286beb9eb7e86891b0be42c5abfcf34ff6c78aec77fbb2224d?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361) · [Rank 2, MSC Item 7](http://127.0.0.1:8001/api/v1/filings/sec-0001003078-0001003078-25-000123/sources/5662f7d15e26b8aa21f49798cd1829f8e9bffd018dfee9513b87a064ddd66de4?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361)

For each case, the human reviewer still needs to decide eligibility and answerability, write an independent answer or abstention rationale, confirm the required evidence and alternatives, and record an alias, review date and disposition. Disputed cases remain draft. The evaluator verifies source identity, spans, financial receipts and coverage of the approved groups. It checks that an expected answer is present. The reviewer judges its meaning.

## M4 evidence replay · November 20, 2026

Native verification used the frozen November 20 SEC finance snapshot on port 8001 and the separate fictional dataset on port 8000. The fixture question replayed the exact 38-character source text. The FAST FY2025 vending search returned a passage in accession `0000815556-26-000009`. The verifier checked ranked excerpts against their snapshot-pinned URLs, including issuer, period, dates and offsets. Across all four risk registers it replayed 54 citations. There were 26 category/issuer pairs with comparable wording in both years. These counts describe the selected disclosures. A reviewer must assess whether the passages support a diligence conclusion. [Native replay](../backend/checks/verify_m4.py)

| Requested configuration | Native outcome | Reviewed quality metrics |
|---|---|---|
| PostgreSQL keyword | Executed on the retained passages | Unavailable |
| Vector | Keyword fallback with `embedding_unavailable`. Zero of 1,430 SEC chunks had a compatible vector. | Unavailable |
| Hybrid | Keyword fallback with the same warning | Unavailable |
| Optional synthesis | Disabled. Explicit synthesis request returned the ranked passages and `provider_disabled`. | Unavailable |

The index command returned exit 2. PyTorch and Transformers were absent from the E-drive environment, and the model cache was unconfigured. Database vector storage for this revision was zero bytes. Encoder peak memory, model disk use and embedding throughput are unmeasured. Disposable PostgreSQL tests executed cosine search and reciprocal rank fusion with test vectors. Provider tests used a local in-memory transport.

The draft evaluator read three draft rows and zero reviewed rows. It recorded `no_reviewed_gold` and null metrics for each retrieval mode. Recall@5, all-required coverage, claim support, citation validity, numeric agreement, abstention accuracy and representative latency remain unmeasured for this corpus. The separate M3 verifier reproduced its receipt and fact-ID digests and checked all 161 fact pointers. [Draft questions](../eval/gold.draft.jsonl)

## M3 annual financial benchmarks · November 20, 2026

The native SEC reader returned 12 issuer-year rows for FY2023–FY2025. The verifier resolved 161 selected or historical observation IDs to their original Companyfacts JSON entries, checked their filing URLs against the pinned receipts, and reread matched cells from retained primary statements. It recomputed every published formula from the operand IDs returned by the API. Nine independently transcribed FY2025 statement lines cover durations and closing balances for all four issuers. [Replay instructions](../README_START_HERE.md#m3-financial-benchmarks-on-native-windows) · [Verification script](../backend/checks/verify_m3.py)

| Issuer | As-filed cells matched / requested | Derived cells reproduced / requested | FY2025 statement sample, in printed units |
|---|---:|---:|---|
| FAST | 24 / 24 | 11 / 12 | Net sales 8,200.5 and net trade receivables 1,245.3, USD millions. [Filing](https://www.sec.gov/Archives/edgar/data/815556/000081555626000009/fast-20251231.htm) |
| GWW | 24 / 24 | 11 / 12 | Net earnings attributable to Grainger 1,706 and net inventories 2,394, USD millions. [Filing](https://www.sec.gov/Archives/edgar/data/277135/000027713526000011/gww-20251231.htm) |
| MSM | 24 / 24 | 11 / 12 | Operating cash flow 333,717, cash PP&E purchases (92,840) and inventories 644,090, USD thousands. [Filing](https://www.sec.gov/Archives/edgar/data/1003078/000100307825000123/msm-20250830.htm) |
| AIT | 21 / 24 | 8 / 12 | Net sales 4,563,424 and inventories 505,337, USD thousands. [Filing](https://www.sec.gov/Archives/edgar/data/109563/000010956325000080/ait-20250630.htm) |
| **Total** | **93 / 96** | **41 / 48** | **9 / 9 independent line checks agreed** |

All four FY2023 growth rates return `missing_operand` because the panel begins in FY2023. In each of AIT's three years the cash-flow line uses `PaymentsToAcquireProductiveAssets`. The dictionary requires the narrower `PaymentsToAcquirePropertyPlantAndEquipment`. AIT capex returns `missing_tag` with the reviewed statement line, and its FCF proxy returns `missing_operand`. The 134 published values and ten gaps account for all 144 requested cells. The verifier found no unexplained numerical difference among the published values. The measure is agreement with this frozen corpus.

FY2025 closes on December 31 for FAST and GWW, June 30 for AIT and August 30 for MSM. The comparisons use the issuer's actual duration and end. AIT's FY2023 inventory selection traces to the balance-sheet comparative in the linked FY2024 10-K/A, accession `0000109563-24-000092`, ended June 30, 2023 and printed as 501,184 in USD thousands. [AIT amendment](https://www.sec.gov/Archives/edgar/data/109563/000010956324000092/ait-20240630.htm)

### Independent MSC FCF check

The two selected observations cover September 1, 2024 through August 30, 2025 for CIK `0001003078`, Form 10-K, accession `0001003078-25-000123`, filed October 23, 2025. The statement presents the cash purchase as an outflow. Its structured payment tag reports positive spend. Subtracting USD 92,840,000 from USD 333,717,000 gives **USD 240,877,000**, matching the dictionary's independent expectation. [Cash-flow statement](https://www.sec.gov/Archives/edgar/data/1003078/000100307825000123/msm-20250830.htm) · [Operand receipts in the local API](http://127.0.0.1:8001/api/v1/benchmarks?tickers=MSM&years=2025&metrics=fcf_proxy)

| Ordered operand | Fact ID | JSON Pointer in the retained Companyfacts payload |
|---|---|---|
| Operating cash flow | `2e1e3b6b3b49217af4ecff0ae78e14d4d4826ff943b27f8b9901429804f51984` | `/facts/us-gaap/NetCashProvidedByUsedInOperatingActivities/units/USD/106` |
| Cash PP&E purchases | `966b4d3f601d32a68a788440069f4b7740bb1b5b799e6e5edc8d385e864b874b` | `/facts/us-gaap/PaymentsToAcquirePropertyPlantAndEquipment/units/USD/138` |

### Replay identity

| Evidence | Recorded value |
|---|---|
| Source manifest | `sec-90841e8c21c7482948c316285b06aa5d10be20db1e8a948d923ad3beb53d131f` |
| Published finance manifest | `sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361` |
| Dictionary version | `annual-usd-v1` |
| Ordered reconciliation receipt SHA-256 | `835090833962866a09ee02c2d1bff5980ccf7dc162c9bd5cd7be874f47680d30` |
| Sorted fact ID SHA-256, LF-separated | `148816f1f836c1900a9e7cc8069de23ef68e0b21a02819f82e8888c74fd8e899` |

Both the immutable-source selector and the cutoff selector reused this final publication. A Python socket audit blocked external destinations during the CLI runs and recorded zero attempts. The independent verifier produced identical coverage, gaps, receipt digest and fact-ID digest before and after replay.
