# Verified public data sources and acquisition policy

## Primary: SEC EDGAR (free)
- Company filings metadata: `https://data.sec.gov/submissions/CIK##########.json`
- Standardized XBRL metrics: `https://data.sec.gov/api/xbrl/companyfacts/CIK##########.json`
- Ticker -> CIK lookup: `https://www.sec.gov/files/company_tickers.json`
- Filing full HTML: discover from submissions metadata and its `primaryDocument`/`accessionNumber`, then request `https://www.sec.gov/Archives/edgar/data/{int(CIK)}/{accession_without_dashes}/{primaryDocument}`.
- SEC public APIs do **not** require keys, but use a declared User-Agent, cache and compliant rate limits. SEC states max 10 requests/s; configure **2 requests/s** as a conservative default. SEC data API is server-to-server; do not call it directly from browser (CORS restriction).
- The EDGAR filing itself is authoritative; XBRL should be reconciled against filing when numbers appear confusing or tags inconsistent.

## Pilot cohort (CIKs confirmed via SEC filing pages)
| Company | Ticker | CIK 10-digit | FY 2025 official 10-K sample |
|---|---|---|---|
| Fastenal | FAST | 0000815556 | https://www.sec.gov/Archives/edgar/data/815556/000081555626000009/fast-20251231.htm |
| W.W. Grainger | GWW | 0000277135 | https://www.sec.gov/Archives/edgar/data/277135/000027713526000011/gww-20251231.htm |
| MSC Industrial Direct | MSM | 0001003078 | https://www.sec.gov/Archives/edgar/data/1003078/000100307825000123/msm-20250830.htm |
| Applied Industrial Technologies | AIT | 0000109563 | https://www.sec.gov/Archives/edgar/data/109563/000010956325000080/ait-20250630.htm |

**Warning:** FAST/GWW end FY in December; MSM/AIT use different fiscal calendars. Compare like-for-like fiscal periods with visible period-end labels, never quietly present as calendar-year matched.

For the MVP, discover 2024 annual 10-K URLs through metadata, not by guessing. Financial facts 2023–2025 may be exposed with different tag names and filing accessions. Store all candidate facts; choose normalized display facts through documented mapping and a deterministic selection policy (period, form, filed date, frame, unit, comparable entity scope). Disallow duplicate form facts, accidental quarterly-to-annual aggregation and restated values without provenance.

## Retrieval data volume — sizing budget, not a measured dataset size
8 annual reports (4 companies x 2 filing years), plus 4 companyfacts JSON responses. Depending on document sizes and parsing choices, anticipate **tens of MB raw**, a few thousand chunks and a small PostgreSQL DB. Do a preflight `data_profile.json` after ingestion reporting actual bytes, words, chunks, omitted content and errors. Start with only FAST's 2025 10-K; then expand to the eight filings.

## Explicit exclusions
- Do not use Crunchbase, PitchBook, Capital IQ, Tracxn or Bain internal materials without separate licenses.
- No third-party scraped financial datasets when SEC originals are available.
- Do not fill missing customer counts, recurring revenue, client concentration, market share or TAM with LLM guesses. An investor needs proprietary diligence for those.
- Keep original filing URLs and citations; do not commit bulky raw SEC corpora into Git by default. Add a reproducible fetch script and small offline fixtures.

## Public sources
- https://www.sec.gov/search-filings/edgar-application-programming-interfaces
- https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data
- https://www.sec.gov/about/webmaster-frequently-asked-questions
