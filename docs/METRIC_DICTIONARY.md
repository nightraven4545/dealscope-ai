# DealScope AI financial metric dictionary

This is the M3 selection and calculation contract. The panel has one cell per company, issuer fiscal year and metric in a pinned dataset. Its fixed disclosure cutoff is **November 20, 2026 inclusive in America/New_York**. Its financial coverage is FY2023–FY2025. A filing or calculation appearing in this document is a design reference. Actual coverage and reconciliation results belong in the evaluation report.

## Source and period policy

1. Pin the submissions metadata, Companyfacts JSON and primary HTML by source URL, retrieval time and SHA-256. Use the eight FY2024/FY2025 original annual reports for the four pilot companies. A 10-K/A linked to one of those reports may supply a replacement financial fact when the amendment itself reports that fact. Record its accession and hash separately. A governance-only amendment changes no financial value. Exclude fiscal 2026 reports even if their comparatives fall inside the panel. A FY2025 report filed during calendar 2026 is eligible.
2. Derive the issuer's fiscal-year label, actual end and, for durations, actual start from the annual statement heading and reporting context. Comparative columns in the approved filings may supply FY2023. Balance sheets often show two years, so the FY2024 filing may be needed for the FY2023 balance. Dates on the selected fact must match the target period exactly. A quarterly, year-to-date or transition period cannot stand in for a full fiscal year. Companyfacts `fy`/`fp` describe the filing context and `frame` approximates a calendar period. None alone identifies the year of a comparative fact. [SEC EDGAR API guide](https://www.sec.gov/search-filings/edgar-application-programming-interfaces)
3. Match CIK, eligible accession and form to submissions. Exclude records filed after the cutoff. Check the acceptance timestamp when available against the exclusive next local midnight. Preserve the SEC filing date separately. Match the whole reporting entity, exact USD unit, expected period type, metric definition and an allowed standard tag. Verify the concept against the reported statement line, its column, scale and sign. Companyfacts covers standard-taxonomy facts that apply to the whole filing entity. An extension-only line or a segment subtotal can leave a visible gap. [SEC EDGAR API guide](https://www.sec.gov/search-filings/edgar-application-programming-interfaces)
4. Select the most recently filed **eligible presentation of that fact** within the pinned sources. Resolve same filing dates by the actual acceptance timestamp when available. Equal-valued duplicate rows collapse for selection and keep their raw locators. For equal-valued approved aliases in the same filing, use their listed order. If two equally eligible candidates disagree and the face statement cannot resolve them, return null. An unresolved newer relevant disclosure also leaves the cell under review. Keep earlier candidates and flag a changed comparative with both accessions. A different value alone does not establish a formal restatement.
5. Keep the selected fact in reported USD at its full precision. Read JSON decimals without binary floating-point conversion. Apply a scale such as “in thousands” to the **printed filing column** when reconciling it to Companyfacts base USD. Retain the printed scale and sign convention. Compare using at most half the printed rounding increment, e.g. USD 500 for whole thousands. An exact iXBRL value in matching base units should agree exactly. Preserve real reported zeroes and signed losses or negative cash flow.

Record the actual start, end and period length in source details. The UI displays the period end alongside each company fiscal year. FAST and GWW close in December, AIT in June, and MSM operates on a 52/53-week calendar. MSM's filed FY2023, FY2024 and FY2025 ends are September 2, 2023, August 31, 2024 and August 30, 2025 respectively. All three lasted 52 weeks. Flag a 52/53-week comparison and keep its reported growth unadjusted. Differences in year-end and business mix limit cross-company interpretation. [MSC FY2025 10-K, Note 1](https://www.sec.gov/Archives/edgar/data/1003078/000100307825000123/msm-20250830.htm) · [AIT FY2025 10-K](https://www.sec.gov/Archives/edgar/data/109563/000010956325000080/ait-20250630.htm)

## As-filed metrics

Every listed concept is a **candidate**, subject to the eligibility rules above. All are in the `us-gaap` namespace and all values are USD. Duration means the full issuer fiscal year. Instant means the closing balance on the exact period end.

| Metric ID and display label | Period | Candidate tags | Selection rule |
| --- | --- | --- | --- |
| `revenue` · Net sales / revenue | Duration | `RevenueFromContractWithCustomerExcludingAssessedTax`, `SalesRevenueNet`, `Revenues` | Match consolidated net sales. Approve an alias only when its line and scope reconcile to total sales for that issuer and period. |
| `gross_profit` · Gross profit | Duration | `GrossProfit` | Use the disclosed consolidated subtotal. Leave the cell empty if a matching subtotal cannot be sourced. |
| `operating_income` · Operating income | Duration | `OperatingIncomeLoss` | Preserve operating losses. Use the consolidated operating result. |
| `net_income` · Net income attributable to parent | Duration | `NetIncomeLoss` | Excludes the share attributable to noncontrolling interests. `ProfitLoss` includes that share and is ineligible. |
| `operating_cash_flow` · Cash from operating activities | Duration | `NetCashProvidedByUsedInOperatingActivities` | Use total consolidated operating cash flow, with its sign. |
| `capex` · Cash purchases of PP&E | Duration | `PaymentsToAcquirePropertyPlantAndEquipment` | Use cash paid as a positive spend. Confirm statement outflow and the tag's sign convention. Unexpected signs require review. Exclude acquisitions, asset sale proceeds, noncash additions and total investing cash flow. |
| `accounts_receivable` · Current accounts receivable, net | Instant | `AccountsReceivableNetCurrent` | Require current receivables net of allowances. Gross receivables and cash-flow changes have different meanings. |
| `inventory` · Inventory, net | Instant | `InventoryNet` | Require the consolidated closing inventory balance. Components and changes in working capital are ineligible. |

The parent-income scope matters in this cohort. MSC reports both consolidated income and income attributable to MSC in its FY2025 income statement. Treating their tags as synonyms changes the answer. [MSC FY2025 10-K, consolidated statements of income](https://www.sec.gov/Archives/edgar/data/1003078/000100307825000123/msm-20250830.htm) · [FASB taxonomy implementation guide, Figure 5.2](https://www.fasb.org/othercompincome_1)

## Derived metrics

Use deterministic Python arithmetic on selected source values. Keep exact decimal inputs, perform subtraction before scaling, and round a division only for its output representation. For a recurring quotient, calculate with at least 34 significant decimal digits and round the API percentage once to two decimal places, round-half-even. API numbers use decimal strings. Percentage values use percentage-point scale, e.g. `"21.25"` means 21.25%. Keep base USD for dollar values and abbreviate for display only.

| Metric ID and label | Formula | Operand requirements |
| --- | --- | --- |
| `gross_margin` · Gross margin (%) | `100 × gross_profit / revenue` | Same company, exact duration, currency and consolidated scope. |
| `operating_margin` · Operating margin (%) | `100 × operating_income / revenue` | Same company, exact duration, currency and consolidated scope. |
| `revenue_yoy` · Revenue growth, YoY (%) | `100 × (revenue_current − revenue_prior) / revenue_prior` | Same company, successive complete issuer fiscal years with contiguous dates and comparable sales definitions. FY2023 has no in-scope FY2022 operand. |
| `fcf_proxy` · FCF proxy (CFO less cash PP&E purchases) | `operating_cash_flow − capex` | Same company, exact duration, currency and accounting scope. Negative results are valid. |

Use the same dataset snapshot and consistent reporting basis for all operands. Distinct accessions can supply comparative inputs if reported definitions and revision history support that comparison. If a change in presentation makes values incompatible, suppress the derived result and identify the operands. A zero numerator with a nonzero denominator yields zero. A zero denominator yields a null. Operating cash flow and the FCF proxy cover the MVP cash-generation use case. An additional cash-conversion ratio would require an agreed denominator and compatible income scope.

## Lineage and missing cells

- An observed cell records the selected fact ID, company, dataset mode, issuer FY, period type and dates, namespace and tag, unit, raw value, accession, form, filed date, canonical filing URL, Companyfacts URL, source hash and pointer to the selected JSON observation. Keep the statement line/column, sign and printed scale used in reconciliation. A local fixture carries an explicit fixture locator and `dataset_mode=fixture`. Live evidence carries `dataset_mode=sec`.
- A derived cell records the metric/formula and ordered operand roles with their selected fact IDs. The drawer resolves every operand to its own source and period. The two revenue growth inputs must be inspectable separately. Record the dictionary version with the result so it can be reproduced after a mapping change.
- A missing cell returns `value: null` and a nonempty `missing_reason`. Use `missing_source` for unavailable required source material, `missing_tag` for unsupported or absent concepts, `missing_period` for an absent eligible fiscal period, `incompatible_unit` for disallowed units, `ambiguous_fact` for unresolved candidate conflicts and `unreconciled_source` for a failed statement match. Derived reasons are `missing_operand`, `incompatible_period` or `zero_denominator`. Include the affected operand and its underlying reason when present. A consistently retrievable null is a successful API result. Service unavailability is an API error.
- Show coverage gaps and provenance in exports. A source drawer links to the canonical filing with its local statement label and year. Use a browser anchor only if it resolves in that exact filing revision. Numerical claims can use validated fact receipts. Any passage quoted alongside them has its own exact excerpt citation.

## M3 reconciliation checks

The following are acceptance cases. Fixture expectations are artificial and must remain labeled. Verified filing observations are independent reference targets for the future live reconciliation.

| Check | Expected result |
| --- | --- |
| FY2023 value appears in a FY2025 filing with a FY2025 filing focus | Assigned to FY2023 from its actual dates. A later FY2026 comparative is excluded. |
| Two eligible annual filings repeat an amount, then an approved financial amendment changes it | Equal candidates deduplicate for selection. The amendment wins only for the lines it reports. Both presentations remain inspectable. A later governance-only amendment cannot erase the financials. |
| Candidate arrives after the cutoff, has a different CIK, or belongs to a 10-Q | Ineligible in each case. A pre-cutoff FY2025 10-K filed in calendar 2026 is eligible. |
| FY2025 inventory and a cash-flow inventory change end on the same date | Only the instant balance is eligible. A quarterly duration with the annual closing date cannot supply annual sales. |
| Segment revenue, an unapproved extension, CAD sales or a parent/consolidated income mismatch | Exclude each incompatible candidate. Test an approved alias separately and retain its tag in lineage. |
| Gross profit missing, genuine zero cash flow, negative operating income, zero revenue | Missing gross margin, valid zero cash flow, signed operating income, null percentage for the zero denominator. |
| Duplicate tags conflict within a filing, or only a negative PP&E payment is available with unverified sign | Return null for the unresolved metric. Repeated imports preserve candidate IDs and results. |
| Fixture sales of 80 then 100, gross profit of 25 and operating income of 15 on current-year sales of 100 | Revenue YoY `"25.00"`, gross margin `"25.00"`, operating margin `"15.00"`. Mismatched source dates suppress a margin. |
| FY2023 YoY, a 52/53-week sequence and two issuers ending in different months | FY2023 YoY is null. A 52/53-week comparison discloses the week change. Both peer end dates remain visible. |
| MSC FY2025 cash flow statement, printed in thousands of USD | Operating cash flow 333,717 and PP&E outflow 92,840 imply a derived FCF proxy of USD 240,877,000. Select and verify both structured facts before publishing this cell. [MSC FY2025 10-K, consolidated statements of cash flows](https://www.sec.gov/Archives/edgar/data/1003078/000100307825000123/msm-20250830.htm) |

Count at least 20 independently asserted fixture outcomes across these cases. Check the exact USD arithmetic, rendered percentage rounding, raw locators, and complete operand-to-source resolution. Record the actual number of reconciled real cells, denominator and unresolved discrepancies when the corpus is available.
