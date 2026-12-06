# ADR 0001: Use SEC EDGAR as the primary evidence source

- **Status:** Accepted
- **Date:** 2026-12-06

## Context

Nexus needs to measure corporate AI strategy at global scale without paid data
terminals, scraped glassdoor reviews, or unverifiable marketing claims. The
measure must be reproducible by anyone who clones the repository.

Options considered:

1. **SEC EDGAR annual filings** — free, authoritative, timestamped, available
   for US issuers (10-K) and foreign private issuers (20-F).
2. **Earnings-call transcripts** — richer management language, but most sources
   are paywalled or licensed per seat.
3. **Job postings** — direct hiring signal, but no stable, free, global API and
   heavy scraping would breach many sites' terms.
4. **Patent databases** — strong output signal, but bulk data is multi-gigabyte
   and the public APIs require keys or are rate-limited.
5. **News and press releases** — high volume, low signal-to-noise, and company
   self-promotion biases the measure.

## Decision

Use SEC EDGAR annual filings as the primary source. Target **10-K** (US
domestic issuers), **20-F** (foreign private issuers, including Chinese ADRs
and European comparators), and **40-F** (Canadian MJDS issuers such as
Shopify). Restrict to filing years 2022–2026 and the five
most recent matching filings per company.

## Consequences

**Positive**

- Every input is public and citable by accession number.
- The same company-ticker-CIK mapping works for all US-listed issuers.
- Annual reports contain strategy, risk, and governance language in one place.
- The pipeline can be re-run by a reviewer without credentials.

**Negative**

- Filings are lagging indicators: a 10-K describes the prior fiscal year.
- 20-F and 40-F filings follow a different item structure, so section parsing is
  weaker.
- Private companies and non-US-listed firms are out of scope.
- Disclosure quantity is not the same as deployment quality.

## Mitigations

- The score is explicitly framed as **disclosed strategy depth**, not AI
  capability or profitability.
- Section parsing falls back to whole-document counts when Item headers are
  missing.
- 20-F limitations are documented in the data card and model card.
