# Architecture

Nexus is a four-stage batch pipeline plus a read-only cockpit. Every stage is a
script that writes a file the next stage reads; no stage hides state in memory.

```text
SEC EDGAR
   │  company_tickers.json, submissions/CIK*.json, Archives documents
   ▼
[1] ingest        scripts/download_data.py
   │  data/raw/filings_text/*.txt
   │  data/raw/filings_manifest.{json,parquet}
   │  reports/filings_manifest.csv
   ▼
[2] extract       scripts/build_features.py
   │  data/processed/nlp_signals.parquet
   ▼
[3] score         scripts/train_model.py
   │  reports/company_scores.{csv,parquet}
   │  reports/company_trajectories.csv
   ▼
[4] validate      scripts/validate.py
   │  reports/validation_report.json
   │  reports/validation_summary.md
   ▼
[5] report        scripts/make_report.py
   │  reports/Nexus_Executive_Brief.pdf
   ▼
[6] cockpit       src/nexus/dashboard/app.py (Streamlit)
```

## Module map

| Path | Responsibility |
| --- | --- |
| `src/nexus/config.py` | Load YAML, resolve paths, hydrate the universe from CSV |
| `src/nexus/data/sec_edgar.py` | Ticker→CIK, submissions parsing, retrying downloads, HTML→text |
| `src/nexus/nlp/extract.py` | Section splitting, keyword counts, investment/governance patterns |
| `src/nexus/scoring/composite.py` | Normalization, weight handling, percentiles, scorecard |
| `src/nexus/reporting/pdf.py` | Five-page matplotlib brief |
| `src/nexus/dashboard/app.py` | Five-view Streamlit cockpit |
| `scripts/build_universe.py` | Rebuild `configs/universe.csv` from public sources |
| `scripts/download_data.py` | CLI for stage 1 (supports `--workers`) |
| `scripts/build_features.py` | CLI for stage 2 |
| `scripts/train_model.py` | CLI for stage 3 + trajectories |
| `scripts/validate.py` | CLI for stage 4 |
| `scripts/make_report.py` | CLI for stage 5 |
| `scripts/summarize.py` | Headline JSON from committed artifacts |

## Design rules

1. **Files are the interface.** A reviewer can inspect any intermediate output
   without running Python.
2. **No hidden network calls in scoring.** Stages 2–5 are offline and
   deterministic given their inputs.
3. **Fail soft per company.** One unreachable filing does not kill the run; the
   failure is printed and the company is skipped.
4. **No placeholder values in the score.** A missing signal has its weight
   removed and the rest renormalized (ADR 0003).
5. **Sample-relative output.** Scores are min-max scaled and percentiles are
   computed within the run; the README states this explicitly.

## Extension points

- **Patents.** Implement `patent_df` with `ticker` and `ai_patent_count`, pass it
  to `run_scoring`, and the patent weight returns automatically.
- **New forms.** Add `S-1`, `10-K/A`, or `8-K` to `sec.forms` in the config;
  section parsing will degrade gracefully to whole-document counts.
- **New languages.** The keyword dictionary is a list of strings; non-English
  terms can be added, but the validation protocol must be repeated.
- **New signals.** Add a normalized column in `composite.py`, a weight in
  `configs/base.yaml`, and a row in the model card. No other stage changes.

## Performance

Ingestion caches the extracted text locally. Feature extraction scans the full corpus. Scoring and validation can run offline from the small committed filing-level signal table.

## Reproducibility boundary

SEC documents can be amended or removed. The committed manifest records the
accession number, filing date, form, and text length for every document used, so
a reviewer can detect drift. The commit hash plus the manifest identifies the
exact corpus version behind a published scorecard.


## Research workspace

`scripts/build_research.py` joins the cached corpus to the filing-level signals and calls the shared scoring sensitivity definitions. It writes one portable bundle under `reports/` only after the build completes. `src/nexus/research.py` validates inputs, builds the comparison table and exports a source-linked brief. `src/nexus/dashboard/research.py` renders the peer workflow without network calls.

The Docker image includes the small committed signal table so the same fingerprint check works in a fresh container.
