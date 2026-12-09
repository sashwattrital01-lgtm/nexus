# Architecture

Nexus is a batch pipeline plus a read-only cockpit. Every stage is a script
that writes a file the next stage reads; no stage hides state in memory.

```text
SEC EDGAR
   -> company_tickers.json, submissions/CIK*.json, Archives documents
   -> XBRL companyfacts/CIK*.json
   |
[1] ingest        scripts/download_data.py
   -> data/raw/filings_text/*.txt
   -> data/raw/filings_manifest.{json,parquet}
   -> reports/filings_manifest.csv
   |
[2] extract       scripts/build_features.py
   -> data/processed/nlp_signals.parquet
   |
[3] score         scripts/train_model.py
   -> reports/company_scores.{csv,parquet}
   -> reports/company_trajectories.csv
   |
[4] financials    scripts/build_financials.py
   -> reports/company_financials_panel.csv
   -> reports/company_financials.csv
   -> reports/financials_coverage.json
   |
[5] capital join  scripts/build_capital.py
   -> reports/capital_view.csv
   -> reports/capital_summary.json
   |
[6] validate      scripts/validate.py
   -> reports/validation_report.json
   -> reports/validation_summary.md
   |
[7] report        scripts/make_report.py
   -> reports/Nexus_Executive_Brief.pdf
   |
[8] cockpit       src/nexus/dashboard/app.py (Streamlit)
```

## Module map

| Path | Responsibility |
| --- | --- |
| `src/nexus/config.py` | Load YAML, resolve paths, hydrate the universe from CSV |
| `src/nexus/data/sec_edgar.py` | Ticker->CIK, submissions parsing, retrying downloads, HTML->text |
| `src/nexus/data/xbrl.py` | Annual XBRL facts, restatement handling, currency selection, intensities |
| `src/nexus/nlp/extract.py` | Section splitting, keyword counts, investment/governance patterns |
| `src/nexus/scoring/composite.py` | Normalization, weight handling, percentiles, scorecard |
| `src/nexus/scoring/capital.py` | Sector-relative capital rank, quadrants, gap, summary |
| `src/nexus/reporting/pdf.py` | Six-page matplotlib brief |
| `src/nexus/dashboard/app.py` | Nine-page Streamlit cockpit and `st.navigation` wiring |
| `src/nexus/dashboard/ui.py` | Shared CSS, palette, headers, hero and chart styling |
| `src/nexus/dashboard/insights.py` | Pure analytics: contributions, scenarios, filtering, peer frames, briefs |
| `src/nexus/dashboard/research.py` | Peer research workspace and evidence exports |
| `scripts/build_universe.py` | Rebuild `configs/universe.csv` from public sources |
| `scripts/download_data.py` | CLI for stage 1 (supports `--workers`) |
| `scripts/build_features.py` | CLI for stage 2 |
| `scripts/train_model.py` | CLI for stage 3 + trajectories |
| `scripts/build_financials.py` | CLI for stage 4 (XBRL download and panel build) |
| `scripts/build_capital.py` | CLI for stage 5 (capital view and summary) |
| `scripts/validate.py` | CLI for stage 6 |
| `scripts/make_report.py` | CLI for stage 7 |
| `scripts/summarize.py` | Headline JSON from committed artifacts |

## Design rules

1. **Files are the interface.** A reviewer can inspect any intermediate output
   without running Python.
2. **No hidden network calls in scoring.** The text pipeline and validation run
   offline from committed inputs. XBRL retrieval is a separate stage with its
   own cached raw directory and coverage report.
3. **Fail soft per company.** One unreachable filing or XBRL endpoint does not
   kill the run; the failure is printed and the company is skipped.
4. **No placeholder values in the score.** A missing signal has its weight
   removed and the rest renormalized (ADR 0003). A missing financial fact
   excludes the company from the capital view; it is not scored as zero.
5. **Sample-relative output.** Scores are min-max scaled and percentiles are
   computed within the run; the README states this explicitly.
6. **Proxies are labelled.** R&D and capex are total-company figures and never
   described as AI-specific spend.
7. **One currency per ratio.** Intensities are computed inside the issuer's
   reporting currency and never converted across currencies.

## Extension points

- **Patents.** Implement `patent_df` with `ticker` and `ai_patent_count`, pass it
  to `run_scoring`, and the patent weight returns automatically.
- **New forms.** Add `S-1`, `10-K/A`, or `8-K` to `sec.forms` in the config;
  section parsing will degrade gracefully to whole-document counts.
- **New languages.** The keyword dictionary is a list of strings; non-English
  terms can be added, but the validation protocol must be repeated.
- **New signals.** Add a normalized column in `composite.py`, a weight in
  `configs/base.yaml`, and a row in the model card. No other stage changes.
- **New financial concepts.** Add the concept and tag fallbacks in
  `src/nexus/data/xbrl.py`, then extend the capital summary and tests.

## Performance

Ingestion caches the extracted text locally. Feature extraction scans the full
corpus. Scoring, capital, and validation can run offline from committed tables.

## Reproducibility boundary

SEC documents can be amended or removed. The committed manifest records the
accession number, filing date, form, and text length for every document used, so
a reviewer can detect drift. The XBRL panel records the filed date and form for
every annual fact used. The commit hash plus those tables identifies the exact
corpus and financial vintage behind a published scorecard.

## Cockpit

The Streamlit app is a read-only consumer of committed artifacts. It loads the
scorecard, trajectories, signals, capital view, summary and research bundle
once, then wires nine pages through `st.navigation`:

| Group | Page | URL | Question |
| --- | --- | --- | --- |
| Decide | Overview | `/` | Headline coverage, leaders, distribution and capital linkage |
| Decide | Leaderboard | `/leaderboard` | Full scorecard with filters, ranks and CSV export |
| Decide | Company 360 | `/company?ticker=` | Trend, score decomposition, peers and evidence |
| Analyze | Landscape | `/landscape` | Sector-by-country heatmap and sample thinness |
| Analyze | Momentum | `/momentum` | Largest changes in length-adjusted disclosure |
| Analyze | Capital vs. rhetoric | `/capital` | XBRL capital proxies against the AI score |
| Evidence & method | Peer research | `/research` | Multi-company evidence workspace and brief |
| Evidence & method | Scenario lab | `/scenario` | Rank movement under alternative weights |
| Evidence & method | Methodology | `/methodology` | Formula, validation and limits |

`insights.py` holds the calculations without Streamlit imports, so the
dashboard tests can exercise them directly. `ui.py` holds the CSS and Plotly
styling shared by every page. Company briefs and CSV downloads are rendered from
the same frames that drive the screen; no second query path exists.

## Research workspace

`scripts/build_research.py` joins the cached corpus to the filing-level signals
and calls the shared scoring sensitivity definitions. It writes one portable
bundle under `reports/` only after the build completes. `src/nexus/research.py`
validates inputs, builds the comparison table and exports a source-linked brief.
`src/nexus/dashboard/research.py` renders the peer workflow without network
calls.

The Docker image includes the small committed signal table so the same
fingerprint check works in a fresh container.
