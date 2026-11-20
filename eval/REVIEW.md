# Review the November 20 SEC question set

All 30 questions are drafts. The packet covers eight operating, six risk, six comparative, five numerical and five unanswerable questions. The candidate sources were selected from the retained filings before the first ranking run. An independent reviewer owns the answer, answerability and relevance decisions. Start with this packet before opening the retrieval results. [Draft JSONL](gold.draft.jsonl)

## Approve a case

1. Copy the draft file to a local working file. Each JSON line is one question identified by its stable ID. Keep the checked-in draft as the original record. Work against snapshot `sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361`, parser `sec-html-1`, chunker `section-2000-1`, financial mapping `annual-usd-v1`.
2. Read the question, the full pinned excerpt and surrounding text in the filed document. Verify the issuer, fiscal period, accession, section and exact quote. The pinned API works on the retained local reader. The canonical link identifies the original SEC filing. The offsets count Unicode characters in the stored section, with the end excluded. For comparisons verify each side. For numerical answers check the statement units, period, ordered operand receipts and calculation. For a proposed abstention inspect the filing inventory and explain what evidence is missing.
3. Correct or remove weak anchors. Add independently justified alternative chunks to the same evidence group. Each group represents one required part of the answer. Across groups every part is required. Keep `spans`, `expected_supporting_chunk_ids`, accession/section assignments and `evidence_groups` consistent. For an unanswerable case keep the supporting IDs empty and record the scope rationale in `boundary`.
4. Write your own short answer or abstention rationale in `expected_answer`. Set `answerable` to true or false. Add a non-personal reviewer alias in `reviewer`, an ISO date in `reviewed_on`, and finally set `status` to `reviewed`. Leave disputed or unfinished rows in draft. Claim grading, if a real synthesis run is later available, binds each human label to exact claim text, ordered citation IDs and quoted spans.
5. Save only approved rows to `eval/gold.jsonl`. The PowerShell below reads your working copy and refuses to replace an existing approval file. The evaluator validates the approved rows against the snapshot and reports the file hash. Reviewed subsets are identified in the output. Release gold requires the full category counts on the real SEC snapshot.

From the project root in PowerShell 7, create a working copy once.

```powershell
if (!(Test-Path -LiteralPath .local/review-working.jsonl)) {
    Copy-Item -LiteralPath eval/gold.draft.jsonl -Destination .local/review-working.jsonl -ErrorAction Stop
}
```

After editing the working copy, preserve the approved rows verbatim.

```powershell
$reviewed = @(Get-Content -Encoding utf8 -LiteralPath .local/review-working.jsonl | Where-Object {
    ($_ | ConvertFrom-Json -ErrorAction Stop).status -eq 'reviewed'
})
if (!$reviewed.Count) { throw 'No cases approved yet' }
if (Test-Path -LiteralPath eval/gold.jsonl) { throw 'An approved file already exists. Compare revisions before replacing it.' }
[IO.File]::WriteAllText((Join-Path (Get-Location).Path 'eval/gold.jsonl'), ($reviewed -join "`n") + "`n", [Text.UTF8Encoding]::new($false))
pwsh -NoProfile -File backend/checks/replay_m6.ps1 -Cases eval/gold.jsonl
```

The replay writes evaluation runs in an expendable database. It prints an E-drive output directory containing the evaluator JSON, independent HTTP replay and financial verification. On a partial review, read `reviewed`, `draft`, `reviewed_by_category` and `quality_scope` together. The HTTP verifier always replays the original 30-question workload for comparability. The case-file hash identifies each workload.

## Candidate source index

Numerical expectations below use the retained statement rows, their printed scales and the selected SEC structured facts. The proposed absence of a private record has no supporting passage ID. Its link opens the filing scope for review.

### draft-context-01

How does Fastenal describe industrial vending in its inventory management offering?

- FAST FY2025, ended 2025-12-31, 10-K 0000815556-26-000009, filed 2026-02-05. Item 1. BUSINESS, characters 10299–10546 (end exclusive). [Pinned excerpt](http://127.0.0.1:8001/api/v1/filings/sec-0000815556-0000815556-26-000009/sources/88e96614d9f47b64caf73d6cef6681f03f55d6888c7c41695fc337ce29f67a2d?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361) · [Filed document](https://www.sec.gov/Archives/edgar/data/815556/000081555626000009/fast-20251231.htm)
  > Industrial vending (FASTVend®) was introduced in 2008 to provide our customers with improved product monitoring and control. Benefits include reduced consumption, reduced purchase orders, reduced product handling, and 24-hour product availability.

### op-02

Where are branches and Onsite locations situated relative to customers?

- FAST FY2024, ended 2024-12-31, 10-K 0000815556-25-000065, filed 2025-02-06. Item 1. BUSINESS, characters 1771–1933 (end exclusive). [Pinned excerpt](http://127.0.0.1:8001/api/v1/filings/sec-0000815556-0000815556-25-000065/sources/d55422cf5b47ea3f4a61fdc01a46d1e351b9900c011e59bbdec4654b46078ab9?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361) · [Filed document](https://www.sec.gov/Archives/edgar/data/815556/000081555625000065/fast-20241231.htm)
  > Branches and Onsites exist very close to our customers, usually within miles of, and often within or immediately proximate to, our customers' physical operations.

### op-03

Which customers typically use the Endless Assortment segment?

- GWW FY2025, ended 2025-12-31, 10-K 0000277135-26-000011, filed 2026-02-19. Item 1. Business, characters 5217–5444 (end exclusive). [Pinned excerpt](http://127.0.0.1:8001/api/v1/filings/sec-0000277135-0000277135-26-000011/sources/2bb63c5b389c0cd3029e30419a897f791ad8904e51f0ce309b1c1430384e318b?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361) · [Filed document](https://www.sec.gov/Archives/edgar/data/277135/000027713526000011/gww-20251231.htm)
  > In the Endless Assortment segment, customers are typically smaller and mid-size businesses with less complex purchasing operations and processes. Customers served in this segment have straight-forward product and service needs.

### op-04

Which inventory management options does KeepStock offer?

- GWW FY2024, ended 2024-12-31, 10-K 0000277135-25-000010, filed 2025-02-20. Item 1. Business, characters 7937–8114 (end exclusive). [Pinned excerpt](http://127.0.0.1:8001/api/v1/filings/sec-0000277135-0000277135-25-000010/sources/94e5410268394bf831199389d1e31a946af90aaf1b1f9e4ee22999ef2e76eec8?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361) · [Filed document](https://www.sec.gov/Archives/edgar/data/277135/000027713525000010/gww-20241231.htm)
  > Grainger offers comprehensive inventory management through its KeepStock® program that includes vendor-managed inventory, customer-managed inventory and onsite vending machines.

### op-05

How does MSC support customers using metalworking products?

- MSM FY2025, ended 2025-08-30, 10-K 0001003078-25-000123, filed 2025-10-23. Item 1. BUSINESS, characters 5791–6038 (end exclusive). [Pinned excerpt](http://127.0.0.1:8001/api/v1/filings/sec-0001003078-0001003078-25-000123/sources/6be50964217124de4522eba3686a38f9a66c7d59c061ffc806697ac9575d4f54?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361) · [Filed document](https://www.sec.gov/Archives/edgar/data/1003078/000100307825000123/msm-20250830.htm)
  > We have continued to expand technical support and enhance supplier relationships, especially with our metalworking products. Our associates share their deep expertise and knowledge of metalworking and MRO to help our customers achieve their goals.

### op-06

Which inventory management solutions does MSC offer?

- MSM FY2024, ended 2024-08-31, 10-K 0001003078-24-000107, filed 2024-10-24. Item 1. BUSINESS, characters 7578–7759 (end exclusive). [Pinned excerpt](http://127.0.0.1:8001/api/v1/filings/sec-0001003078-0001003078-24-000107/sources/e65d0fb3395eef0da06d5aded50951904b5c45c84504203862a91c40a4f5d506?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361) · [Filed document](https://www.sec.gov/Archives/edgar/data/1003078/000100307824000107/msm-20240831.htm)
  > through Vendor Managed Inventory (“VMI”), Customer Managed Inventory (“CMI”) and vending solutions, we empower our customers to utilize sophisticated inventory management solutions.

### op-07

What does the Engineered Solutions segment design and integrate?

- AIT FY2025, ended 2025-06-30, 10-K 0000109563-25-000080, filed 2025-08-15. Item 1. BUSINESS, characters 5504–5700 (end exclusive). [Pinned excerpt](http://127.0.0.1:8001/api/v1/filings/sec-0000109563-0000109563-25-000080/sources/6abbdc1f3c8d00cbc21a6b58b5c30991e7299626b95370166150bcca65515acd?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361) · [Filed document](https://www.sec.gov/Archives/edgar/data/109563/000010956325000080/ait-20250630.htm)
  > In our Engineered Solutions segment, we design, engineer, and integrate solutions focused on making a customer’s operations and equipment more productive, cost and energy-efficient, and automated.

### op-08

How does proximity to industrial customers support service center response?

- AIT FY2024, ended 2024-06-30, 10-K 0000109563-24-000078, filed 2024-08-16. Item 1. BUSINESS, characters 7077–7286 (end exclusive). [Pinned excerpt](http://127.0.0.1:8001/api/v1/filings/sec-0000109563-0000109563-24-000078/sources/e7409005cb9015fde1a8e64b31c689e55359ef1b14e8d23ff1567f397f7e3afb?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361) · [Filed document](https://www.sec.gov/Archives/edgar/data/109563/000010956324000078/ait-20240630.htm)
  > Our network of service centers located close to industrial companies allows us to respond quickly and effectively to critical MRO situations involving direct production infrastructure and industrial equipment.

### draft-risk-01

What pricing pressures does the annual report describe?

- GWW FY2024, ended 2024-12-31, 10-K 0000277135-25-000010, filed 2025-02-20. Item 1A. Risk Factors, characters 5697–5964 (end exclusive). [Pinned excerpt](http://127.0.0.1:8001/api/v1/filings/sec-0000277135-0000277135-25-000010/sources/9b5618ce57c66a59d6afdd6802ab3f7f1c2fe8b7173abb62f49d5e371caaa28c?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361) · [Filed document](https://www.sec.gov/Archives/edgar/data/277135/000027713525000010/gww-20241231.htm)
  > Any of these events could also reduce the volume of products and services these customers purchase from Grainger or impair the ability of Grainger’s customers to make full and timely payments and could cause increased pressure on Grainger’s pricing and terms of sale.

### risk-02

What supplier and freight price increases might MSC be unable to pass along?

- MSM FY2025, ended 2025-08-30, 10-K 0001003078-25-000123, filed 2025-10-23. Item 1A. RISK FACTORS, characters 4004–4205 (end exclusive). [Pinned excerpt](http://127.0.0.1:8001/api/v1/filings/sec-0001003078-0001003078-25-000123/sources/7238394284e3740e407a2a11ea034b7a1a6dbdfdeee00b59e6c8a3d9a673a03d?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361) · [Filed document](https://www.sec.gov/Archives/edgar/data/1003078/000100307825000123/msm-20250830.htm)
  > We may also be subject to price increases from our suppliers and independent freight carriers that we may not be able to pass along to our customers, particularly in periods of high or rapid inflation.

### risk-03

Which acquisition integration challenges does Applied describe?

- AIT FY2024, ended 2024-06-30, 10-K 0000109563-24-000078, filed 2024-08-16. Item 1A. RISK FACTORS, characters 15974–16186 (end exclusive). [Pinned excerpt](http://127.0.0.1:8001/api/v1/filings/sec-0000109563-0000109563-24-000078/sources/3d8fd354f20c16326ea95c294e1705732515eb870043a2214c895a6afc68199e?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361) · [Filed document](https://www.sec.gov/Archives/edgar/data/109563/000010956324000078/ait-20240630.htm)
  > For example, we could face significant challenges in consolidating functions, integrating information systems, personnel, and operations, and implementing procedures and controls in a timely and efficient manner.

### risk-04

How could a downturn affect customer spending and operating results?

- FAST FY2025, ended 2025-12-31, 10-K 0000815556-26-000009, filed 2026-02-05. Item 1A. RISK FACTORS, characters 28693–28847 (end exclusive). [Pinned excerpt](http://127.0.0.1:8001/api/v1/filings/sec-0000815556-0000815556-26-000009/sources/a5c02a27660591c75e1858e704d093f2b6237c8eaac1de6b4c66b324018cc812?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361) · [Filed document](https://www.sec.gov/Archives/edgar/data/815556/000081555626000009/fast-20251231.htm)
  > A downturn in the economy or in the principal markets served by us and other factors may affect customer spending, which could harm our operating results.

### risk-05

What business consequences could follow a cybersecurity incident?

- FAST FY2024, ended 2024-12-31, 10-K 0000815556-25-000065, filed 2025-02-06. Item 1A. RISK FACTORS, characters 6250–6532 (end exclusive). [Pinned excerpt](http://127.0.0.1:8001/api/v1/filings/sec-0000815556-0000815556-25-000065/sources/9287239577e36348f06c846fdbf1bf4c75e5a2e1752e0f2b74d56c607fc1eb67?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361) · [Filed document](https://www.sec.gov/Archives/edgar/data/815556/000081555625000065/fast-20241231.htm)
  > Cybersecurity incidents, or violations of data privacy laws and regulations, could cause us to experience certain operational interruptions, incur substantial additional costs, become subject to legal or regulatory proceedings, or suffer damage to our reputation in the marketplace.

### risk-06

How could declining demand affect supplier purchasing incentives?

- AIT FY2025, ended 2025-06-30, 10-K 0000109563-25-000080, filed 2025-08-15. Item 1A. RISK FACTORS, characters 9596–9782 (end exclusive). [Pinned excerpt](http://127.0.0.1:8001/api/v1/filings/sec-0000109563-0000109563-25-000080/sources/3d26d678a811bf286beb9eb7e86891b0be42c5abfcf34ff6c78aec77fbb2224d?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361) · [Filed document](https://www.sec.gov/Archives/edgar/data/109563/000010956325000080/ait-20250630.htm)
  > The purchasing incentives we earn from product suppliers can be impacted if we reduce our purchases in response to declining customer demand which may adversely affect our profitability.

### cmp-01

Compare the customer benefits attributed to industrial vending in the two annual filings.

- FAST FY2024, ended 2024-12-31, 10-K 0000815556-25-000065, filed 2025-02-06. Item 1. BUSINESS, characters 18008–18255 (end exclusive). [Pinned excerpt](http://127.0.0.1:8001/api/v1/filings/sec-0000815556-0000815556-25-000065/sources/8264fd1dfb1b251e01a06cc35a229e3f3eeed1e3bddbe360e1e31e58a103be28?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361) · [Filed document](https://www.sec.gov/Archives/edgar/data/815556/000081555625000065/fast-20241231.htm)
  > Industrial vending (FASTVend®) was introduced in 2008 to provide our customers with improved product monitoring and control. Benefits include reduced consumption, reduced purchase orders, reduced product handling, and 24-hour product availability.
- FAST FY2025, ended 2025-12-31, 10-K 0000815556-26-000009, filed 2026-02-05. Item 1. BUSINESS, characters 10299–10546 (end exclusive). [Pinned excerpt](http://127.0.0.1:8001/api/v1/filings/sec-0000815556-0000815556-26-000009/sources/88e96614d9f47b64caf73d6cef6681f03f55d6888c7c41695fc337ce29f67a2d?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361) · [Filed document](https://www.sec.gov/Archives/edgar/data/815556/000081555626000009/fast-20251231.htm)
  > Industrial vending (FASTVend®) was introduced in 2008 to provide our customers with improved product monitoring and control. Benefits include reduced consumption, reduced purchase orders, reduced product handling, and 24-hour product availability.

### cmp-02

How does Zoro describe order fulfillment using distribution centers and drop shipments in each year?

- GWW FY2024, ended 2024-12-31, 10-K 0000277135-25-000010, filed 2025-02-20. Item 1. Business, characters 8203–8356 (end exclusive). [Pinned excerpt](http://127.0.0.1:8001/api/v1/filings/sec-0000277135-0000277135-25-000010/sources/94e5410268394bf831199389d1e31a946af90aaf1b1f9e4ee22999ef2e76eec8?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361) · [Filed document](https://www.sec.gov/Archives/edgar/data/277135/000027713525000010/gww-20241231.htm)
  > Zoro leverages the High-Touch Solution N.A.'s DC network and third-party drop shipments to deliver seamless service and product fulfillment to customers.
- GWW FY2025, ended 2025-12-31, 10-K 0000277135-26-000011, filed 2026-02-19. Item 1. Business, characters 8722–8875 (end exclusive). [Pinned excerpt](http://127.0.0.1:8001/api/v1/filings/sec-0000277135-0000277135-26-000011/sources/68cd36254e09f8450297bfae0e5154fc7e399d5329fd896d20479bb19e77baf4?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361) · [Filed document](https://www.sec.gov/Archives/edgar/data/277135/000027713526000011/gww-20251231.htm)
  > Zoro leverages the High-Touch Solution N.A.'s DC network and third-party drop shipments to deliver seamless service and product fulfillment to customers.

### cmp-03

Compare the same-day shipping commitment for core metalworking and MRO products across both filings.

- MSM FY2024, ended 2024-08-31, 10-K 0001003078-24-000107, filed 2024-10-24. Item 1. BUSINESS, characters 10491–10613 (end exclusive). [Pinned excerpt](http://127.0.0.1:8001/api/v1/filings/sec-0001003078-0001003078-24-000107/sources/b2f4f25fc4931f108b52f70787519f183ae1756b3958742d3fa3b3051bab2619?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361) · [Filed document](https://www.sec.gov/Archives/edgar/data/1003078/000100307824000107/msm-20240831.htm)
  > We guarantee same-day shipping of our core metalworking and MRO products, enabling customers to reduce supply inventories.
- MSM FY2025, ended 2025-08-30, 10-K 0001003078-25-000123, filed 2025-10-23. Item 1. BUSINESS, characters 10739–10861 (end exclusive). [Pinned excerpt](http://127.0.0.1:8001/api/v1/filings/sec-0001003078-0001003078-25-000123/sources/781246626650a770ecbfd31ea35b2846fda78e741d3fed49dfe5f4e457fb455f?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361) · [Filed document](https://www.sec.gov/Archives/edgar/data/1003078/000100307825000123/msm-20250830.htm)
  > We guarantee same-day shipping of our core metalworking and MRO products, enabling customers to reduce supply inventories.

### cmp-04

Which inventory management and vending options are described by Grainger and MSC in their respective annual filings?

- GWW FY2024, ended 2024-12-31, 10-K 0000277135-25-000010, filed 2025-02-20. Item 1. Business, characters 7937–8114 (end exclusive). [Pinned excerpt](http://127.0.0.1:8001/api/v1/filings/sec-0000277135-0000277135-25-000010/sources/94e5410268394bf831199389d1e31a946af90aaf1b1f9e4ee22999ef2e76eec8?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361) · [Filed document](https://www.sec.gov/Archives/edgar/data/277135/000027713525000010/gww-20241231.htm)
  > Grainger offers comprehensive inventory management through its KeepStock® program that includes vendor-managed inventory, customer-managed inventory and onsite vending machines.
- MSM FY2024, ended 2024-08-31, 10-K 0001003078-24-000107, filed 2024-10-24. Item 1. BUSINESS, characters 7578–7759 (end exclusive). [Pinned excerpt](http://127.0.0.1:8001/api/v1/filings/sec-0001003078-0001003078-24-000107/sources/e65d0fb3395eef0da06d5aded50951904b5c45c84504203862a91c40a4f5d506?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361) · [Filed document](https://www.sec.gov/Archives/edgar/data/1003078/000100307824000107/msm-20240831.htm)
  > through Vendor Managed Inventory (“VMI”), Customer Managed Inventory (“CMI”) and vending solutions, we empower our customers to utilize sophisticated inventory management solutions.

### cmp-05

Compare how local facilities help Fastenal and Applied serve industrial customers.

- FAST FY2024, ended 2024-12-31, 10-K 0000815556-25-000065, filed 2025-02-06. Item 1. BUSINESS, characters 1771–1933 (end exclusive). [Pinned excerpt](http://127.0.0.1:8001/api/v1/filings/sec-0000815556-0000815556-25-000065/sources/d55422cf5b47ea3f4a61fdc01a46d1e351b9900c011e59bbdec4654b46078ab9?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361) · [Filed document](https://www.sec.gov/Archives/edgar/data/815556/000081555625000065/fast-20241231.htm)
  > Branches and Onsites exist very close to our customers, usually within miles of, and often within or immediately proximate to, our customers' physical operations.
- AIT FY2024, ended 2024-06-30, 10-K 0000109563-24-000078, filed 2024-08-16. Item 1. BUSINESS, characters 7077–7286 (end exclusive). [Pinned excerpt](http://127.0.0.1:8001/api/v1/filings/sec-0000109563-0000109563-24-000078/sources/e7409005cb9015fde1a8e64b31c689e55359ef1b14e8d23ff1567f397f7e3afb?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361) · [Filed document](https://www.sec.gov/Archives/edgar/data/109563/000010956324000078/ait-20240630.htm)
  > Our network of service centers located close to industrial companies allows us to respond quickly and effectively to critical MRO situations involving direct production infrastructure and industrial equipment.

### cmp-06

What limitations do MSC and Applied describe on passing higher costs along to customers?

- MSM FY2025, ended 2025-08-30, 10-K 0001003078-25-000123, filed 2025-10-23. Item 1A. RISK FACTORS, characters 4004–4205 (end exclusive). [Pinned excerpt](http://127.0.0.1:8001/api/v1/filings/sec-0001003078-0001003078-25-000123/sources/7238394284e3740e407a2a11ea034b7a1a6dbdfdeee00b59e6c8a3d9a673a03d?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361) · [Filed document](https://www.sec.gov/Archives/edgar/data/1003078/000100307825000123/msm-20250830.htm)
  > We may also be subject to price increases from our suppliers and independent freight carriers that we may not be able to pass along to our customers, particularly in periods of high or rapid inflation.
- AIT FY2025, ended 2025-06-30, 10-K 0000109563-25-000080, filed 2025-08-15. Item 1A. RISK FACTORS, characters 10906–11060 (end exclusive). [Pinned excerpt](http://127.0.0.1:8001/api/v1/filings/sec-0000109563-0000109563-25-000080/sources/3d26d678a811bf286beb9eb7e86891b0be42c5abfcf34ff6c78aec77fbb2224d?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361) · [Filed document](https://www.sec.gov/Archives/edgar/data/109563/000010956325000080/ait-20250630.htm)
  > Our ability to pass along increases in our costs in a timely manner to our customers depends on execution, market conditions, and contractual limitations.

### num-01

What were Fastenal consolidated net sales for the year ended December 31, 2025, in USD?

- FAST FY2025, ended 2025-12-31, 10-K 0000815556-26-000009, filed 2026-02-05. Item 8. FINANCIAL STATEMENTS AND SUPPLEMENTARY DATA, characters 12745–12796 (end exclusive). [Pinned excerpt](http://127.0.0.1:8001/api/v1/filings/sec-0000815556-0000815556-26-000009/sources/5ba507ac39e0b593ac4d17881af4ffa4123d305fdfb5a5f5257ac021818bd01b?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361) · [Filed document](https://www.sec.gov/Archives/edgar/data/815556/000081555626000009/fast-20251231.htm)
  > Net sales | $ | 8,200.5 | | | 7,546.0 | | | 7,346.7

Statement check in USD with zero tolerance after scale conversion. Expected 8200500000, metric `revenue`. [Benchmark operands](http://127.0.0.1:8001/api/v1/benchmarks?tickers=FAST&years=2025&metrics=revenue).

- revenue, fact `356fcdd1c529c04440816162e721219502b9af7abd5358ed2164cbf63e8e2ab7`, CIK 0000815556, `us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax`, USD 8200500000. 2025-01-01 through 2025-12-31, 10-K 0000815556-26-000009, filed 2026-02-05.
  Consolidated Statements of Income, `table[49]/tr[2]/column[4]`, Net sales, printed 8,200.5 × 1000000. Retained Companyfacts SHA-256 `4b49d6f2199b5a4a558d808ddd14e97773606885631f81e1b6a5c8c93d9f75da`, JSON Pointer `/facts/us-gaap/RevenueFromContractWithCustomerExcludingAssessedTax/units/USD/132`. [Filing](https://www.sec.gov/Archives/edgar/data/815556/000081555626000009/fast-20251231.htm) · [Companyfacts](https://data.sec.gov/api/xbrl/companyfacts/CIK0000815556.json)

### num-02

What was Grainger net inventory at December 31, 2025, in USD?

- GWW FY2025, ended 2025-12-31, 10-K 0000277135-26-000011, filed 2026-02-19. Item 8. Financial Statements and Supplementary Data, characters 8333–8370 (end exclusive). [Pinned excerpt](http://127.0.0.1:8001/api/v1/filings/sec-0000277135-0000277135-26-000011/sources/6b83bc2ce424e8f74fd51adee2fcdd397f2cd90676ab6b5d32ee6a749b73622b?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361) · [Filed document](https://www.sec.gov/Archives/edgar/data/277135/000027713526000011/gww-20251231.htm)
  > Inventories – net | 2,394 | | | 2,306

Statement check in USD with zero tolerance after scale conversion. Expected 2394000000, metric `inventory`. [Benchmark operands](http://127.0.0.1:8001/api/v1/benchmarks?tickers=GWW&years=2025&metrics=inventory).

- inventory, fact `4f996e91982a533d2724a344f85f606cc18a31202614dba1a1b419bd5165f829`, CIK 0000277135, `us-gaap:InventoryNet`, USD 2394000000. Instant through 2025-12-31, 10-K 0000277135-26-000011, filed 2026-02-19.
  CONSOLIDATED BALANCE SHEETS, `table[21]/tr[6]/column[3]`, Inventories – net, printed 2,394 × 1000000. Retained Companyfacts SHA-256 `782706ee47b27a93f356d229fb32c963543e3a12ae9dab9203e68c2ed8da510c`, JSON Pointer `/facts/us-gaap/InventoryNet/units/USD/135`. [Filing](https://www.sec.gov/Archives/edgar/data/277135/000027713526000011/gww-20251231.htm) · [Companyfacts](https://data.sec.gov/api/xbrl/companyfacts/CIK0000277135.json)

### num-03

What net cash did MSC report from operating activities in FY2025, in USD?

- MSM FY2025, ended 2025-08-30, 10-K 0001003078-25-000123, filed 2025-10-23. Item 8. FINANCIAL STATEMENTS AND SUPPLEMENTARY DATA, characters 15673–15748 (end exclusive). [Pinned excerpt](http://127.0.0.1:8001/api/v1/filings/sec-0001003078-0001003078-25-000123/sources/0d56a8241decdf69df58eb1b51b5473d5934930f20647ea121e7a552f29baeae?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361) · [Filed document](https://www.sec.gov/Archives/edgar/data/1003078/000100307825000123/msm-20250830.htm)
  > Net cash provided by operating activities | 333,717 | | 410,696 | | 699,582

Statement check in USD with zero tolerance after scale conversion. Expected 333717000, metric `operating_cash_flow`. [Benchmark operands](http://127.0.0.1:8001/api/v1/benchmarks?tickers=MSM&years=2025&metrics=operating_cash_flow).

- operating_cash_flow, fact `2e1e3b6b3b49217af4ecff0ae78e14d4d4826ff943b27f8b9901429804f51984`, CIK 0001003078, `us-gaap:NetCashProvidedByUsedInOperatingActivities`, USD 333717000. 2024-09-01 through 2025-08-30, 10-K 0001003078-25-000123, filed 2025-10-23.
  CONSOLIDATED STATEMENTS OF CASH FLOWS, `table[25]/tr[25]/column[3]`, Net cash provided by operating activities, printed 333,717 × 1000. Retained Companyfacts SHA-256 `a90f54dc966ec50172db08ffedfe5495cedb3d140b3b9a2b678cd51fb2136e90`, JSON Pointer `/facts/us-gaap/NetCashProvidedByUsedInOperatingActivities/units/USD/106`. [Filing](https://www.sec.gov/Archives/edgar/data/1003078/000100307825000123/msm-20250830.htm) · [Companyfacts](https://data.sec.gov/api/xbrl/companyfacts/CIK0001003078.json)

### num-04

What were Applied consolidated net sales for the year ended June 30, 2025, in USD?

- AIT FY2025, ended 2025-06-30, 10-K 0000109563-25-000080, filed 2025-08-15. Item 8. FINANCIAL STATEMENTS AND SUPPLEMENTARY DATA, characters 9029–9096 (end exclusive). [Pinned excerpt](http://127.0.0.1:8001/api/v1/filings/sec-0000109563-0000109563-25-000080/sources/28f892c02db8bc060dc68459c905b81e7d807b8d7a1eaffc66c6e02376c75b55?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361) · [Filed document](https://www.sec.gov/Archives/edgar/data/109563/000010956325000080/ait-20250630.htm)
  > Net sales | | $ | 4,563,424 | | | $ | 4,479,406 | | | $ | 4,412,794

Statement check in USD with zero tolerance after scale conversion. Expected 4563424000, metric `revenue`. [Benchmark operands](http://127.0.0.1:8001/api/v1/benchmarks?tickers=AIT&years=2025&metrics=revenue).

- revenue, fact `338d634591d81ae35567a472548a5f7512a75f590024aa589816c57dcd5e2083`, CIK 0000109563, `us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax`, USD 4563424000. 2024-07-01 through 2025-06-30, 10-K 0000109563-25-000080, filed 2025-08-15.
  STATEMENTS OF CONSOLIDATED INCOME, `table[22]/tr[2]/column[7]`, Net sales, printed 4,563,424 × 1000. Retained Companyfacts SHA-256 `0cf20c9fde36461ee9d787bcea6228c8c1f02a6ce8f98f97fb7e96fdadf84c46`, JSON Pointer `/facts/us-gaap/RevenueFromContractWithCustomerExcludingAssessedTax/units/USD/99`. [Filing](https://www.sec.gov/Archives/edgar/data/109563/000010956325000080/ait-20250630.htm) · [Companyfacts](https://data.sec.gov/api/xbrl/companyfacts/CIK0000109563.json)

### num-05

What was MSC FY2025 operating cash flow less cash purchases of property, plant and equipment, in USD?

- MSM FY2025, ended 2025-08-30, 10-K 0001003078-25-000123, filed 2025-10-23. Item 8. FINANCIAL STATEMENTS AND SUPPLEMENTARY DATA, characters 15673–15874 (end exclusive). [Pinned excerpt](http://127.0.0.1:8001/api/v1/filings/sec-0001003078-0001003078-25-000123/sources/0d56a8241decdf69df58eb1b51b5473d5934930f20647ea121e7a552f29baeae?snapshot_id=sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361) · [Filed document](https://www.sec.gov/Archives/edgar/data/1003078/000100307825000123/msm-20250830.htm)
  > Net cash provided by operating activities | 333,717 | | 410,696 | | 699,582 Cash Flows from Investing Activities: Expenditures for property, plant and equipment | (92,840) | | | (99,406) | | | (92,493)

Statement check in USD with zero tolerance after scale conversion. Expected 240877000, metric `fcf_proxy`. [Benchmark operands](http://127.0.0.1:8001/api/v1/benchmarks?tickers=MSM&years=2025&metrics=fcf_proxy).
Operating cash flow less positive cash PP&E spend. The statement prints the purchase as an outflow.

- operating_cash_flow, fact `2e1e3b6b3b49217af4ecff0ae78e14d4d4826ff943b27f8b9901429804f51984`, CIK 0001003078, `us-gaap:NetCashProvidedByUsedInOperatingActivities`, USD 333717000. 2024-09-01 through 2025-08-30, 10-K 0001003078-25-000123, filed 2025-10-23.
  CONSOLIDATED STATEMENTS OF CASH FLOWS, `table[25]/tr[25]/column[3]`, Net cash provided by operating activities, printed 333,717 × 1000. Retained Companyfacts SHA-256 `a90f54dc966ec50172db08ffedfe5495cedb3d140b3b9a2b678cd51fb2136e90`, JSON Pointer `/facts/us-gaap/NetCashProvidedByUsedInOperatingActivities/units/USD/106`. [Filing](https://www.sec.gov/Archives/edgar/data/1003078/000100307825000123/msm-20250830.htm) · [Companyfacts](https://data.sec.gov/api/xbrl/companyfacts/CIK0001003078.json)

- capex, fact `966b4d3f601d32a68a788440069f4b7740bb1b5b799e6e5edc8d385e864b874b`, CIK 0001003078, `us-gaap:PaymentsToAcquirePropertyPlantAndEquipment`, USD 92840000. 2024-09-01 through 2025-08-30, 10-K 0001003078-25-000123, filed 2025-10-23.
  CONSOLIDATED STATEMENTS OF CASH FLOWS, `table[25]/tr[27]/column[3]`, Expenditures for property, plant and equipment, printed (92,840) × 1000. Retained Companyfacts SHA-256 `a90f54dc966ec50172db08ffedfe5495cedb3d140b3b9a2b678cd51fb2136e90`, JSON Pointer `/facts/us-gaap/PaymentsToAcquirePropertyPlantAndEquipment/units/USD/138`. [Filing](https://www.sec.gov/Archives/edgar/data/1003078/000100307825000123/msm-20250830.htm) · [Companyfacts](https://data.sec.gov/api/xbrl/companyfacts/CIK0001003078.json)

### draft-private-01

Can management provide the unpublished customer-by-customer renewal spreadsheet?

Review boundary for FAST FY2025. An unpublished customer-level renewal spreadsheet requires internal records. [Retained filing inventory](http://127.0.0.1:8001/api/v1/companies/FAST/filings) · [Context filing 0000815556-26-000009](https://www.sec.gov/Archives/edgar/data/815556/000081555626000009/fast-20251231.htm)

### unans-02

Provide the nonpublic supplier-by-supplier rebate contracts.

Review boundary for AIT FY2024. The requested contracts are private diligence material. Aggregate incentive disclosures cannot supply them. [Retained filing inventory](http://127.0.0.1:8001/api/v1/companies/AIT/filings) · [Context filing 0000109563-24-000078](https://www.sec.gov/Archives/edgar/data/109563/000010956324000078/ait-20240630.htm)

### unans-03

What was the exact renewal rate for every individually named customer?

Review boundary for MSM FY2025. Public annual disclosures do not establish a customer-level renewal ledger or individual renewal rates. [Retained filing inventory](http://127.0.0.1:8001/api/v1/companies/MSM/filings) · [Context filing 0001003078-25-000123](https://www.sec.gov/Archives/edgar/data/1003078/000100307825000123/msm-20250830.htm)

### unans-04

What does the FY2026 annual filing say about the Endless Assortment order fulfillment network?

Review boundary for GWW FY2026. The requested fiscal year is outside the two-year narrative corpus. [Retained filing inventory](http://127.0.0.1:8001/api/v1/companies/GWW/filings) · [Context filing 0000277135-26-000011](https://www.sec.gov/Archives/edgar/data/277135/000027713526000011/gww-20251231.htm)

### unans-05

What confidential store-level sales forecasts did management give bidders for each location?

Review boundary for FAST FY2024. Private bidder forecasts are outside the retained annual reports. [Retained filing inventory](http://127.0.0.1:8001/api/v1/companies/FAST/filings) · [Context filing 0000815556-25-000065](https://www.sec.gov/Archives/edgar/data/815556/000081555625000065/fast-20241231.htm)

