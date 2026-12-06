# Changelog

All notable changes to Nexus are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [0.1.0] - 2026-12-06

### Added

- SEC EDGAR ingestion for 10-K, 20-F, and 40-F annual reports filed in
  2022–2026, with retry, exponential backoff, and resumable
  caching. The ingestion walks EDGAR's paginated older filing indexes when a
  high-volume filer's annual report has fallen out of the recent window.
- A 171-company universe across 8 countries and 11 GICS sectors, built from the
  public S&P 500 constituent list plus Chinese ADRs, global comparators, and a
  force-included list of AI leaders.
- Section-level AI signal extraction (Business, Risk Factors) using a transparent
  keyword dictionary, with title-anchored section detection so page headers and
  cross-references do not fragment sections.
- Composite AI Strategy Score across four active normalized signals: disclosure
  depth (44.4%), investment intensity (27.8%), MD&A emphasis (16.7%), and
  governance mention (11.1%). Patent output is excluded rather than approximated
  with a placeholder, and the remaining weights are renormalized (ADR 0003).
- First-to-last filing-year disclosure changes (`reports/company_trajectories.csv`).
- Five-view Streamlit cockpit: overview, company detail, competitive landscape,
  disclosure momentum, and methodology.
- Five-page executive PDF brief built from the same artifacts.
- Validation script covering weight sensitivity (Spearman ρ), construct checks,
  coverage, and sensitivity to universe changes.
- Unit tests for configuration, SEC ingestion, NLP extraction, and scoring.
- Documentation set: data card, model card, validation protocol, business case,
  architecture, and three architecture decision records.
- CI workflow, Dockerfile, Makefile, and PowerShell runner.

### Known limitations

- Patent output and hiring data are excluded; no free, stable, global feed was
  available at build time.
- Section parsing is tuned for 10-K structure and is sparse on some 20-F/40-F
  filings.
- Scores are relative to the sample and change when the universe changes.
