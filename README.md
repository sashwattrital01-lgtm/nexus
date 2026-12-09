<div align="center">

# Nexus

### Global AI Strategy & Competitive Intelligence

**A filing-based comparison of AI disclosure at 170 public companies, linked to SEC financial facts and traceable to the underlying reports.**

[![CI](https://github.com/sashwattrital01-lgtm/nexus/actions/workflows/ci.yml/badge.svg)](https://github.com/sashwattrital01-lgtm/nexus/actions/workflows/ci.yml)
[![Version](https://img.shields.io/badge/version-0.5.0-0F766E.svg)](CHANGELOG.md)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-0F766E.svg)](https://www.python.org/)
[![Data](https://img.shields.io/badge/data-SEC%20EDGAR-0F766E.svg)](docs/DATA_CARD.md)
[![Streamlit](https://img.shields.io/badge/app-Streamlit-0F766E.svg)](src/nexus/dashboard/app.py)
[![License: MIT](https://img.shields.io/badge/license-MIT-0F766E.svg)](LICENSE)

[Case study](docs/CASE_STUDY.md) · [Executive brief](reports/Nexus_Executive_Brief.pdf) · [Data card](docs/DATA_CARD.md) · [Model card](docs/MODEL_CARD.md) · [Validation](docs/VALIDATION_PROTOCOL.md)

</div>

> Which competitors deserve a closer read before a strategy review? Nexus ranks their latest annual filings by AI language, adds SEC financial facts, and lets an analyst inspect the filing behind each score.

![Nexus cockpit](docs/assets/v05-overview.png)

*The v0.5 cockpit, rendered from committed pipeline artifacts. Every number is reproducible.*

## At a glance

| Dimension | Nexus | Context |
|---|---:|---|
| Companies scored | **170 of 171** | 8 countries, 11 sectors. Vylor had no eligible annual filing. |
| Filings | **828** | 10-K / 20-F / 40-F, filed 2022–2026 |
| Text processed | **382,152,469** | Characters after HTML stripping |
| Active signals | **4** | Disclosure, investment, MD&A, governance |
| Scoring | **0–100** | Min-max normalized weighted composite |
| Top company | **META** | Meta Platforms, score 71.41 |
| Median score | **27.17** | Sample-relative |
| Weight sensitivity | **0.990** | Minimum Spearman ρ across 5 alternative weightings |
| Capital linkage | **149 of 160** | Eligible companies with usable SEC XBRL revenue and R&D or capex facts |
| Score vs. capital | **−0.01** | Spearman ρ between AI score and sector-relative capital rank |
| Cockpit | **9 pages** | Decide, analyze and evidence workspaces with CSV and Markdown exports |
| Tests | **57** | Config, ingestion, XBRL, NLP, capital, scoring, dashboard and release-artifact checks |
| Data cost | **$0** | Public SEC EDGAR; no API key |

**Scope:** 170 scored companies · 828 annual filings · 5 filing years · 9-page cockpit · 6-page PDF. The score measures **what the company disclosed**; the capital view adds **what it spent on total R&D and capex**. Neither is an AI-specific budget. Capability and financial impact still require separate evidence.

---

## The problem

"AI strategy" is now a board-level claim and an investor narrative. But the
evidence is scattered across annual reports that run 100–400 pages each. A
strategy team cannot read 171 companies by hand, and news sentiment rewards
press releases rather than commitments.

The useful questions are:

- **Who actually describes an AI strategy** — in the business section, not just
  the risk factors?
- **Who is accelerating?** Is AI disclosure rising year over year?
- **How does a company compare** with its sector and country peers?
- **Can a claim be checked?** Every score should trace to a public accession
  number.

Nexus answers those questions with a five-stage pipeline:

1. **Ingest** annual filings from SEC EDGAR (10-K for US issuers, 20-F for
   foreign private issuers, 40-F for Canadian MJDS issuers).
2. **Extract** AI, investment, and governance language, with section-level
   counts for Business, Risk Factors, and MD&A.
3. **Score** each company on four normalized signals and rank it globally and
   within its sector.
4. **Link capital** — join SEC XBRL revenue, R&D and capex facts to each score
   and place companies in a disclosure-versus-capital quadrant.
5. **Explain** the result in a nine-page cockpit, a six-page PDF, and a
   validation report.

---

## A flagship cockpit

v0.5 rebuilds the dashboard as a nine-page research cockpit with a shared
visual system. Pages are grouped by the question they answer:

- **Decide** — Overview, Leaderboard, Company 360.
- **Analyze** — Landscape, Momentum, Capital vs. rhetoric.
- **Evidence & method** — Peer research, Scenario lab, Methodology.

**Leaderboard** searches and filters all 170 companies, keeps the SEC filing
link in every row, and exports the filtered scorecard to CSV. **Company 360**
is the deep dive: a filing-by-filing disclosure trend, a score-decomposition
waterfall, sector peers, source excerpts, an SEC link and a downloadable
Markdown brief. It accepts a `?ticker=` URL, so a memo can point straight at
the evidence.

![Leaderboard](docs/assets/v05-leaderboard.png)

*The global leaderboard: search, country and sector filters, capital rank and the SEC link behind every score.*

![Company 360](docs/assets/v05-company-360.png)

*Company 360: disclosure trend, score decomposition, peer context and source excerpts for one issuer.*

The **Scenario lab** reweights the four active signals with four sliders, then
reports the resulting rank correlation, the biggest risers and fallers, and a
rank-change scatter. It is an analytical sandbox; the published scorecard does
not change.

![Scenario lab](docs/assets/v05-scenario.png)

*The scenario lab: relative signal weights, normalized shares and rank movement across the sample.*

---

## Research workspace

Start with **Peer research** to select up to five competitors, filter by sector and country, and inspect their annual filings. The default comparison includes Microsoft, Alphabet and Alibaba.

- Compare AI mentions per 10,000 extracted words alongside the baseline score.
- Inspect the full filing history, reporting dates, MD&A detection and sector sample size.
- Read short source excerpts with accession numbers, exact text offsets and document hashes.
- Inspect company ranks under all six weight scenarios, including the baseline.
- Download a comparison CSV and a research brief with source links and review questions.

![Peer research workspace](docs/assets/v05-research.png)

The workspace runs from a committed research bundle. It checks the bundle against the current scorecard, signals, universe and configuration before displaying results. The length-adjusted metric provides another view of disclosure. Semantic accuracy still requires evaluation.

## Evidence benchmark

The first available excerpt supported an operational, investment or governance claim for **8 of 17 held-out issuers** using a text model, versus **5 of 17** in filing order and **6 of 17** using keyword density. The paired interval included zero improvement. The pilot used a single AI reviewer for 139 excerpts and evaluates triage within the existing preview. [Reproducible results](reports/passage_benchmark.md)

In Peer research, save individual excerpts from multiple filings and export them in a Markdown brief with SEC links and character offsets. Use the analyst trial to measure whether the workflow saves time and preserves citation quality. [Analyst trial protocol](docs/ANALYST_TRIAL.md)

## What the data shows

Meta leads at **71.41**, followed by SAP (**67.84**) and Microsoft (**63.26**). Meta's latest filing contains 19 matches for investment language. SAP's contains 53 AI mentions in the detected operating review. The two filings reach high scores through different signals. [Scorecard](reports/company_scores.csv)

AMD records the largest increase in AI mentions per 100,000 characters (**5.2 → 53.1, +47.9**), ahead of Adobe (+40.4) and ServiceNow (+38.1). Among Chinese issuers, Alibaba gains most (**2.3 → 25.7, +23.5**), followed by Baidu (+10.5). Open the filings side by side to see how the cloud, model and product narratives changed. [Disclosure trajectories](reports/company_trajectories.csv)

All five alternative weightings produced rank correlations of at least **0.990** when rounded to three decimals. The score also correlates strongly with raw AI mentions (ρ = **0.984**). Filing length, risk language and section detection therefore matter when interpreting a rank. [Validation results](reports/validation_summary.md)

## Capital vs. rhetoric

Disclosure is not spending. Nexus now joins each score to annual revenue, R&D and capex from the SEC XBRL `companyfacts` API, then ranks capital intensity **within sector**. Across the **149 eligible companies with usable facts**, the AI score and capital rank are essentially uncorrelated (Spearman ρ = **−0.01**, p = 0.96). Disclosure and capital are different axes.

| Quadrant | Companies | Median AI score | Median R&D / revenue | Median capex / revenue |
|---|---:|---:|---:|---:|
| Funded leaders | 40 | 38.3 | 18.0% | 4.9% |
| Disclosure-led | 35 | 37.3 | 9.4% | 1.0% |
| Capital-led, quiet | 40 | 21.8 | 8.0% | 5.9% |
| Lagging | 34 | 21.5 | 2.7% | 2.6% |

The quadrants illustrate the point. **Funded leaders** such as Meta, SAP and Microsoft combine above-median disclosure with above-median capital intensity. **Disclosure-led** companies such as Alibaba, Palantir and Adobe score high while sitting below the capital median. **Capital-led, quiet** companies such as Amazon, Keysight and TSMC deploy measurable inputs with less AI narrative. GoDaddy has the largest positive gap: top-decile disclosure, bottom-decile capital rank. Sempra is the mirror image.

**The caveat is the method.** No issuer tags AI-specific R&D or AI capex. These are **total company** figures, used as capacity proxies. Ratios are computed inside one reporting currency and never converted. Companies with no usable XBRL fact are excluded, not scored zero. Within-sector correlations are stronger in Communication Services (0.41) and Industrials (0.34) and slightly negative in Financials (−0.14). [Capital table](reports/capital_view.csv) · [Validation](reports/validation_summary.md) · [Data card](docs/DATA_CARD.md)

![Capital vs. rhetoric cockpit view](docs/assets/v05-capital.png)

*The capital view: 149 linked companies, the near-zero rank correlation, four quadrants, and the company-level ratios behind them.*

---

## How the score works

The composite is deliberately simple and inspectable:

```
score = 100 × (0.444 × disclosure
             + 0.278 × investment
             + 0.167 × MD&A
             + 0.111 × governance)
```

| Signal | Raw input | Configured weight | Effective weight |
|---|---|---:|---:|
| Disclosure depth | `log1p(total AI keyword mentions)` | 0.40 | 0.444 |
| Investment intensity | AI investment/spend pattern matches | 0.25 | 0.278 |
| MD&A emphasis | AI mentions in Item 7 | 0.15 | 0.167 |
| Governance mention | AI ethics/governance pattern matches | 0.10 | 0.111 |
| Patent output | AI patent count | 0.10 | **excluded** |

The configured weights sum to 1.0 only when patent data is present. At v0.1.0
there is no patent feed, so the patent weight is removed and the remaining
weights are renormalized. A placeholder 0.5 would have quietly compressed every
score; excluding it is the honest choice. See
[ADR 0003](docs/adr/0003-exclude-placeholder-signals.md).

**What the score is not:** a measure of AI capability, revenue impact, model
quality, or stock returns. It is a measure of what a company tells regulators,
normalized against its peers. The capital rank is a **separate** view built from
total R&D and capex; it is not part of the score and not an AI budget. The
dashboard says both things in every view.

---

## The data

| Source | Coverage | Use |
|---|---|---|
| [SEC EDGAR company tickers](https://www.sec.gov/files/company_tickers.json) | ~10,000 issuers | Ticker → CIK mapping |
| [SEC submissions API](https://data.sec.gov/submissions/) | Per company | Filing index and accession numbers |
| [SEC Archives](https://www.sec.gov/edgar) | Per filing | 10-K / 20-F / 40-F primary documents |
| [SEC XBRL company facts](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) | 168 of 171 issuers | Revenue, R&D, capex, operating income, net income, assets |
| [S&P 500 constituent list](https://en.wikipedia.org/wiki/List_of_S%26P_500_companies) | 503 companies | Stratified universe + CIKs |

The universe is **stratified, not exhaustive**: a fixed-seed sample across 11
sectors, force-included AI leaders (Microsoft, Amazon, Meta, Nvidia, Tesla,
Oracle, and others), 10 Chinese ADRs, and 6 global comparators (SAP, ASML, TSMC,
Shopify, Spotify, Arm). A global AI index without the largest AI spenders would
not be credible.

EDGAR provides public access to the source filings. The repository includes filing identifiers, dates, forms, text lengths and derived counts. Raw issuer text stays in the local cache.
No paywalled, scraped-behind-login, or licensed data is used. See the
[data card](docs/DATA_CARD.md) for biases, including survivorship bias from
current index membership and weaker section parsing on 20-F filings.

---

## Validation

The score has no external ground truth, so validation tests robustness rather
than accuracy:

- **Weight sensitivity** — rerun under five alternative weightings and compare
  rankings with Spearman's ρ.
- **Construct checks** — does the score correlate with the raw mention counts it
  claims to aggregate?
- **Capital checks** — does the score track disclosed R&D or capex intensity?
  The near-zero correlation is reported, not hidden.
- **Manual audit** — read the top and bottom companies for keyword stuffing.
- **Coverage audit** — configured vs scored companies, forms, years, and
  ineligible firms.
- **Reproducibility** — identical outputs on repeat runs.

The validation script produces the quantitative tables. The case study records the separate review of filing passages. [Validation tables](reports/validation_summary.md) · [Case study](docs/CASE_STUDY.md)

---

## Quickstart

```powershell
# From the cloned Nexus repository
$env:PYTHONPATH = "src"

# Install
python -m pip install -e ".[dev]"

# Reproduce the scorecard and brief offline from committed filing-level signals
python scripts/train_model.py --config configs/base.yaml
python scripts/validate.py --config configs/base.yaml
python scripts/evaluate_passages.py
python scripts/make_report.py --config configs/base.yaml
python scripts/summarize.py

# Rebuild the capital view from SEC XBRL (reuses cached company facts)
python scripts/build_financials.py --workers 6
python scripts/build_capital.py

# Cockpit
python -m streamlit run src/nexus/dashboard/app.py
```

To repeat extraction from source, set `SEC_USER_AGENT` to your organization and contact email. Run `python scripts/download_data.py --workers 8`, then `python scripts/build_features.py` before the scoring commands above. Then run `python scripts/build_research.py` to refresh evidence and sensitivity data. Use the committed universe to reproduce this release. EDGAR may add later filings.

### Docker

```bash
docker build -t nexus .
docker run -p 8501:8501 nexus
```

The image ships the committed scorecard and reports; it does not re-download
filings at startup.

---

## Repository structure

```text
nexus/
├── configs/               base.yaml, universe.csv
├── data/
│   ├── raw/               filing text (git-ignored) + manifest
│   └── processed/         nlp_signals.parquet
├── docs/                  data card, model card, validation, business case, ADRs
├── reports/               scorecard, capital panel, validation, PDF, manifest
├── scripts/               universe, download, features, XBRL, capital, train, validate, report
├── src/nexus/
│   ├── data/              SEC ingestion + XBRL company facts
│   ├── nlp/               section + keyword extraction
│   ├── scoring/           composite index + capital view
│   ├── reporting/         PDF builder
│   └── dashboard/         Streamlit cockpit, shared UI and analytics
├── tests/                 57 tests
├── Dockerfile
├── Makefile
└── run.ps1
```

---

## Cockpit views

The app uses native `st.navigation` with deep-linkable URLs and a shared visual
system. Every view is built from committed pipeline artifacts.

| Group | Page | What it answers |
|---|---|---|
| Decide | **Overview** | Headline coverage, leaders, distribution and the capital linkage. |
| Decide | **Leaderboard** | The full 170-company scorecard, with filters, ranks and CSV export. |
| Decide | **Company 360** | Why one company scores where it does: trend, waterfall, peers and evidence. |
| Analyze | **Landscape** | Sector and country heatmap, averages and sample-thinness checks. |
| Analyze | **Momentum** | Largest increases and decreases in length-adjusted AI disclosure. |
| Analyze | **Capital vs. rhetoric** | SEC XBRL R&D and capex against the score, with quadrants and gap labels. |
| Evidence & method | **Peer research** | Up to five competitors, filing history, excerpts and a downloadable brief. |
| Evidence & method | **Scenario lab** | Reweight the four signals and inspect rank movement. |
| Evidence & method | **Methodology** | Formula, weights, data sources, validation and explicit limits. |

---

## What would make the project stronger

1. **Independently validate passage labels.** Have two reviewers label a fresh issuer holdout using the pilot rubric. Report reviewer agreement and examine errors by filing form.
2. **Run the analyst trial.** Recruit participants for the two source-linked briefing tasks. Compare paired time and citation quality and publish the anonymized findings.
3. **Deepen the capital view.** Test segment revenue, operating cash flow and PP&E notes as alternative denominators; separate maintenance capex from expansion capex where the filing permits; and manually spot-check every ratio above 100%. XBRL tags vary by issuer and fiscal calendar. [SEC API documentation](https://www.sec.gov/search-filings/edgar-application-programming-interfaces)
4. **Expand only after those checks.** Add semantic passage classification and a hosted demo with corpus freshness monitoring. Evaluate new methods against the keyword baseline on the held-out companies.

## Longer-term extensions

- **Patents.** Integrate USPTO PatentsView counts to restore the fifth signal.
- **Hiring.** Add a public ATS feed for a subset of companies and validate it
  against the disclosure measure.
- **Embeddings.** Use sentence embeddings as a recall check on the keyword
  dictionary, not as a replacement without labels.
- **Time series.** Extend trajectories into a company-year panel with
  fixed-effects controls for filing length and sector.
- **Non-English filings.** Add Chinese and European annual reports with a
  language-specific dictionary.

---

## Documentation

- [Case study](docs/CASE_STUDY.md) — the narrative, including what failed.
- [Data card](docs/DATA_CARD.md) — provenance, transformations, biases.
- [Model card](docs/MODEL_CARD.md) — formula, weights, intended use.
- [Validation protocol](docs/VALIDATION_PROTOCOL.md) — tests and pass criteria.
- [Business case](docs/BUSINESS_CASE.md) — users, value, pricing hypotheses.
- [Architecture](docs/ARCHITECTURE.md) — stages, modules, extension points.
- [ADRs](docs/adr/) — four decisions and their trade-offs.

---

## Citation and license

The MIT license covers the project code. EDGAR hosts the issuer filings. If you use this project,
see [CITATION.cff](CITATION.cff).

**Not investment advice.** Nexus is a research instrument and a portfolio
project. Scores reflect disclosed language, not company performance.
