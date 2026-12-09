# Data card — Nexus SEC filing corpus

## Dataset summary

| Item | Value |
| --- | --- |
| Source | U.S. Securities and Exchange Commission, EDGAR |
| Documents | Annual reports: Form 10-K (US issuers), 20-F (foreign private issuers), 40-F (Canadian MJDS issuers) |
| Filing window | Five most recent filings per company; filing dates 2022–2026 |
| Companies | 171 configured; 8 countries; 11 GICS sectors |
| Filings per company | Up to 5 most recent matching filings |
| Unit of analysis | One filing document, aggregated to company-year and company |
| Text representation | HTML stripped to plain text; tables, scripts, and styles removed |
| Raw storage | `data/raw/filings_text/` (git-ignored) |
| Committed index | `reports/filings_manifest.csv` |
| License | MIT covers project code. EDGAR provides public access to issuer filings. |

## Provenance

1. **Ticker → CIK mapping.** `https://www.sec.gov/files/company_tickers.json`.
   The S&P 500 constituent table also supplies CIKs for most US companies.
2. **Filing index.** `https://data.sec.gov/submissions/CIK{cik}.json`. Nexus
   scans the `filings.recent` block and, when a company has fewer than five
   matches there, the paginated `filings.files` indexes. This matters for banks
   and other high-volume filers whose annual report leaves the recent window
   within weeks.
3. **Document text.** `https://www.sec.gov/Archives/edgar/data/{cik}/{accession}/{primary_document}`.
4. **Universe.** The public S&P 500 constituent table on Wikipedia, plus a
   hand-curated set of Chinese ADRs and global comparators.

Every request sends a descriptive `User-Agent` and sleeps between requests, in
line with SEC fair-access guidance. Responses are retried with exponential
backoff on timeouts and 5xx/429 errors.

## Universe construction

The universe is deliberately **stratified, not exhaustive**:

- Information Technology: 58
- Health Care: 20
- Financials: 18
- Consumer Discretionary: 24
- Industrials: 13
- Communication Services: 13
- Consumer Staples: 8
- Energy: 5
- Utilities / Materials / Real Estate: 4 each
- Chinese ADRs: 10 (including Alibaba, Baidu, JD, PDD, NIO, Li Auto, Bilibili)
- Global comparators: 6 (SAP, ASML, TSMC, Shopify, Spotify, Arm)

A fixed list of AI leaders (Microsoft, Amazon, Meta, Nvidia, Tesla, Oracle,
Cisco, Adobe, Salesforce, Accenture, ServiceNow, Palantir, Uber, Dell, Arista,
Cadence, Analog Devices, KLA, Applied Materials, Marvell, ON Semiconductor,
Super Micro) is force-included before the stratified sample. A global AI index
that omits the largest AI spenders would not be credible.

Selection within each remaining sector is a fixed-seed random sample of current
index members, sorted by ticker before sampling. The seed is 42; the script is
`scripts/build_universe.py`.

## Transformations

1. Fetch the primary document as HTML or SGML.
2. Parse with BeautifulSoup (`lxml`).
3. Remove `<script>`, `<style>`, and `<table>` elements. Tables are removed
   because they contain financial statement grids that produce noisy text and
   because the score is about narrative strategy, not line-item values.
4. Collapse whitespace and record character length.
5. Use both an opening title and a subsequent closing title to locate section bodies.
   For MD&A, pair Item 7 with Item 7A or 8 on a 10-K and Item 5 with Item 6 on
   a 20-F. The parser skips quoted cross-references and allows internal spaces in
   heading words. A 40-F contributes whole-document counts only. A missing
   MD&A boundary sets the detection flag to false and its mention count to zero.

The NLP step is deterministic: the same document and keyword list produce the
same counts.

## Coverage and granularity

- One row per filing in `data/processed/nlp_signals.parquet`.
- One row per company in `reports/company_scores.csv`, using the latest filing.
- One row per company with at least two filing years in `reports/company_trajectories.csv`. The change compares mean mention counts in its first and last observed years.

Exact filing and character counts are reported in `reports/validation_summary.md`
and the README after each pipeline run.

## XBRL financial facts

The capital view uses a second SEC source: the XBRL `companyfacts` API at
`https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json`. It supplies the
issuer-reported values behind the revenue, R&D, capex, operating income, net
income and assets columns.

| Item | Value |
| --- | --- |
| Source | SEC XBRL `companyfacts` API |
| Issuers with revenue | 168 of 171 |
| Company-years parsed | 1,858 |
| Issuers with R&D | 102 |
| Issuers with capex | 152 |
| Issuers with both | 97 |
| Reporting currencies | USD 155, CNY 9, EUR 3, TWD 1 |
| Committed panel | `reports/company_financials_panel.csv` |
| Latest-fact snapshot | `reports/company_financials.csv` |

Selection rules:

1. Keep only facts from annual forms (`10-K`, `20-F`, `40-F`) and their
   amendments.
2. Keep flow facts whose period is roughly one year (350-380 days); point-in-time
   facts such as assets use the fiscal-year-end instant.
3. Deduplicate restatements by keeping the most recently filed value for the
   same concept and period.
4. Choose the reporting currency used by the latest annual revenue fact. Never
   convert between currencies.
5. Try a documented ordered list of US-GAAP and IFRS tags per concept and keep
   the tag with the most recent annual fact.
6. Treat a ratio above 200% as missing rather than winsorizing it.

**Proxy limitation.** No issuer tags an AI-specific R&D or AI capex line. The
capital view uses **total company** R&D and capex, which describe capacity to
fund a strategy, not spending on AI. Banks, insurers and utilities frequently
lack one or both tags. Companies without a usable fact are excluded from the
capital view, not scored zero.

## Known biases and limitations

- **Survivorship bias.** The S&P 500 list reflects current membership. Companies
  removed from the index are absent, which flatters the sample's average health.
- **Selection bias.** The 171-company universe is not a random sample of the
  global economy; it over-represents large US listed firms.
- **Disclosure bias.** Companies with legal teams that write longer risk factors
  score higher on raw mention counts. Log-scaling reduces but does not remove
  this.
- **Form asymmetry.** 20-F and 40-F filings use a different item structure, so
  section-level signals are sparser for Chinese ADRs, Canadian issuers, and
  global comparators.
- **Language bias.** Only English filings are processed.
- **Vintage bias.** The latest filing describes the prior fiscal year (fiscal
  2025 for December year-end companies); annual reports are a lagging indicator
  by construction.
- **No restatement handling in the text corpus.** Amended annual reports
  (`10-K/A`, `20-F/A`) are not selected because only base forms are configured.
  The XBRL panel **does** deduplicate restatements by keeping the latest filed
  value for a period.
- **Financial tag heterogeneity.** XBRL concepts differ by issuer, industry and
  taxonomy year. A missing concept can reflect tagging practice rather than an
  absence of the underlying activity.
- **Total-company proxies.** R&D and capex intensities describe the whole firm,
  not an AI program. They should not be read as AI budgets.
- **Currency boundary.** Ratios are computed within one reporting currency and
  never converted, so cross-currency intensity comparisons rely on ratios, not
  on dollar levels.

## Privacy and ethics

- All documents are public regulatory filings. No personal data is collected
  beyond the names of executives and directors that appear in the filings, and
  those names are not extracted into the dataset.
- No paywalled, scraped-behind-login, or licensed data is used.
- The dataset contains no API keys, credentials, or user identifiers.
- The score is an opinion about disclosure, not an allegation about a company's
  conduct.

## Reproduction

```powershell
$env:PYTHONPATH = "src"
python scripts/download_data.py --config configs/base.yaml
python scripts/build_features.py --config configs/base.yaml
python scripts/train_model.py --config configs/base.yaml
python scripts/build_financials.py --workers 6
python scripts/build_capital.py
```

Raw text is git-ignored to keep the repository small. Re-running the download
recreates it from SEC; cached files are skipped.


## Portable research evidence

`reports/research_bundle.json` carries the filing-level signals, extracted word counts, disclosure density, section detection flags and source excerpts used by the peer research workspace. It covers the same 828 annual filings as the manifest. Each source text has a SHA-256 hash and each excerpt has zero-based character offsets with an exclusive end offset.

Excerpts are limited to three short windows per filing. The original source link opens the SEC accession index. Rebuilding evidence requires the locally cached extracted text. A fresh clone can use the committed bundle immediately. The bundle is replaced atomically after a complete successful build, and a fingerprint check prevents stale inputs being combined in the dashboard.
