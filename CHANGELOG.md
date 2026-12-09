# Changelog

All notable changes to Nexus are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [0.5.1] - 2026-12-09

### Fixed

- Landscape crashed below the fold because the US–China strip plot passed
  seaborn's `points` argument to Plotly Express. The chart now renders.
- Momentum's mover tables clipped columns inside the two-column layout. They
  now use five compact columns and a combined filing-year range.
- The right-hand momentum table was labelled "Largest decreases" even though
  99% of companies rose; it is now "Laggards" with the live count of declining
  companies.
- The Methodology coverage table mixed integers with a comma-formatted string,
  triggering an Arrow serialization warning. All values are cast to strings.

## [0.5.0] - 2026-12-09

### Added

- A nine-page research cockpit built on native `st.navigation`, grouped into
  **Decide**, **Analyze** and **Evidence & method**, with deep-linkable URLs.
- **Leaderboard** with search, country and sector filters, an eligibility
  toggle, global rank, sector-relative capital rank, SEC links and CSV export.
- **Company 360** with a filing-by-filing disclosure trend, a
  score-decomposition waterfall, sector-peer comparison, source excerpts, an
  SEC link and a downloadable Markdown brief. Supports `?ticker=` deep links.
- **Scenario lab** with four relative weight sliders, normalized weights, rank
  correlation, biggest risers and fallers, and a rank-change scatter.
- A **Landscape** heatmap and a rebuilt **Momentum** view, including a
  momentum-versus-level scatter and fastest-mover table.
- Capital view gap labels and a richer quadrant explorer.
- `dashboard/insights.py` for pure cockpit analytics and `dashboard/ui.py` for
  the shared visual system, plus 11 dashboard tests (`57` tests total).
- CSV downloads for the leaderboard and scenario results, and Markdown company
  briefs with source citations.

### Changed

- Version bumped to `0.5.0` in the package, project metadata and citation file.
- README, architecture notes and screenshots describe the nine-page cockpit.
- `.streamlit/config.toml` disables Streamlit usage statistics.

### Fixed

- Plotly legends use the top-level `showlegend` property instead of an invalid
  nested key.
- Removed the duplicate sidebar brand and truncated metric labels.
- The leaderboard table fits the content column at desktop widths.

## [0.4.0] - 2026-12-08

### Added

- SEC XBRL `companyfacts` ingestion for revenue, R&D, capex, operating income,
  net income and assets, with annual-period filtering, restatement deduplication
  and reporting-currency selection (`168` issuers, `1,858` company-years).
- A sector-relative capital rank, disclosure-minus-capital gap and four strategy
  quadrants. Across `149` eligible companies with usable facts, the AI score and
  capital rank are essentially uncorrelated (Spearman rho `-0.01`, p `0.96`).
- A seventh cockpit view, **Capital vs. rhetoric**, with quadrant and sector
  filters, a company table and an explicit proxy caveat.
- A sixth PDF page linking AI disclosure to R&D and capex intensity.
- Capital checks in `reports/validation_summary.md` and `summary.json`.
- ADR 0004 recording the decision to keep capital outside the score and label
  R&D and capex as total-company proxies.
- Ten new tests covering XBRL parsing, currency selection, ratio caps and the
  capital view (`46` tests total).

### Fixed

- Impossible CIKs from the universe CSV are now preserved as `None` instead of
  becoming `NaN`, and the financial build resolves missing CIKs through the SEC
  ticker map.

## [0.3.0] - 2026-12-08

- Added a labelled passage pilot with an issuer holdout, keyword and source-order baselines, uncertainty estimates and source-linked error analysis.
- Added saved excerpts across filings and citations in the exported peer brief.
- Added a counterbalanced analyst trial with source packets and a citation-quality rubric.

## [0.2.0] - 2026-12-07

### Added

- Peer research workspace with up to five companies, sector and country filters, historical disclosure density and CSV/Markdown exports.
- Portable filing evidence with exact excerpts, offsets, source links and SHA-256 hashes.
- Document-length adjustment using AI mentions per 10,000 extracted word tokens.
- Explicit MD&A detection, filing-year coverage, sector sizes and per-company rank bounds across the existing weight scenarios.
- Bundle/input consistency checks and shared sensitivity definitions.

### Corrected

- Model-card description of word boundaries and overlapping phrase counts.
- The baseline v0.1 score and executive brief continue to describe the same disclosure measurement.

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
