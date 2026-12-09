# Validation protocol

The score has no external ground truth. "AI strategy depth" is not reported by
any regulator, and no public dataset labels companies on it. Validation
therefore tests **robustness**, **construct alignment**, and **traceability**
rather than predictive accuracy.

## 1. Reproducibility

**Question:** Does the same input produce the same output?

**Procedure:** Run the pipeline twice from a clean `reports/` directory without
re-downloading filings.

```powershell
$env:PYTHONPATH = "src"
python scripts/build_features.py --config configs/base.yaml
python scripts/train_model.py --config configs/base.yaml
```

**Pass criterion:** `reports/company_scores.csv` is byte-identical across runs
(modulo timestamp columns, of which there are none).

## 2. Weight sensitivity

**Question:** Is the ranking an artifact of the chosen weights?

**Procedure:** Recompute the score under five weightings and compare rankings
with Spearman's rank correlation:

| Alternative | Change |
| --- | --- |
| Equal weights | All active signals 0.25 |
| Disclosure heavy | Disclosure 0.55, rest renormalized |
| Investment heavy | Investment 0.40, rest renormalized |
| MD&A heavy | MD&A 0.30, rest renormalized |
| Governance heavy | Governance 0.25, rest renormalized |

**Pass criterion:** ρ ≥ 0.80 for every alternative. Below that, the ranking is
weight-driven and should not be presented as a stable ordering.

The implementation is `scripts/validate.py`; output is
`reports/validation_summary.md`.

## 3. Construct checks

**Question:** Does the score move with the signals it claims to measure?

**Procedure:** Compute Spearman correlations between the composite and:

- total AI mentions,
- investment-pattern mentions,
- governance-pattern mentions,
- Item 7 mentions vs total mentions.

**Pass criterion:** Positive and material (ρ > 0.5) for total and investment
mentions. A near-zero correlation would mean the weights or normalization are
suppressing the intended signal.

**Known artefact:** governance mentions are rare and zero-inflated, so their
correlation will be weaker. That is expected and reported, not hidden.

## 4. Manual audit

**Question:** Do high scores reflect genuine AI strategy language, or keyword
stuffing and boilerplate?

**Procedure:**

1. Take the top 10 and bottom 10 companies from the scorecard.
2. For each, open the latest filing text in `data/raw/filings_text/`.
3. Search for the top three keywords and read two context windows per company.
4. Label each company: **substantive**, **mixed**, or **boilerplate**.
5. Record disagreements between label and rank.

**Pass criterion:** At least 7 of the top 10 are substantive or mixed with a
clear strategic narrative. Any top-10 company labelled boilerplate is a false
positive that must be discussed in the case study.

**Current audit status:** top-10 and bottom-10 lists are generated
automatically; the written audit is maintained in `docs/CASE_STUDY.md`.

## 5. Coverage audit

**Question:** Is the corpus complete enough to support the claims?

**Procedure:** Compare the manifest against the configured universe:

- companies configured vs companies with at least one filing,
- filings expected vs filings downloaded,
- forms represented (10-K vs 20-F vs 40-F),
- years represented,
- companies below the minimum-mention threshold.

**Pass criterion:** At least 90% of configured companies have one or more
filings, and every filing year 2022–2026 appears in the corpus. Missing
companies are listed, not silently dropped.

## 6. Form asymmetry check

**Question:** Does the 20-F / 40-F section structure unfairly penalize foreign
issuers?

**Procedure:** Compare the share of filings with a detected Item 7 section for
10-K vs 20-F/40-F filings, and compare median MD&A emphasis between the groups.

A detected heading can refer to the wrong section. The report separately counts filings with AI mentions in the detected span. An undetected section contributes zero MD&A mentions to the composite.

## 7. Capital linkage check

**Question:** Does disclosed AI strategy track the capacity to fund it?

**Procedure:** Parse annual XBRL facts from the SEC `companyfacts` API for
revenue, R&D and capex. Build within-sector intensity percentiles, average the
available percentiles into a capital rank, and compute Spearman correlations
between the AI score and that rank globally and by sector. Report coverage,
quadrant counts and the companies at each extreme of the disclosure-minus-capital
gap.

**Pass criterion:** There is no pass/fail threshold. The check is descriptive:
a high correlation would suggest the score partly measures firm size or
investment capacity; a near-zero correlation supports the interpretation that
disclosure and capital are separate constructs. Either result must be reported.

**Current result:** 149 of 160 eligible companies linked; global ρ = −0.01
(p = 0.96); quadrant counts 40 / 35 / 40 / 34. Within-sector correlations range
from −0.14 (Financials) to 0.41 (Communication Services).

**Known artefact:** R&D and capex are total-company figures and no issuer tags
AI-specific spending. The check cannot distinguish AI investment from other
capital allocation.

## 8. Stability to universe changes

**Question:** How much do percentiles move when the sample changes?

**Procedure:** Drop 10% of companies at random (fixed seed), recompute scores,
and correlate the overlapping companies' scores with the full-sample scores.

**Expected result:** High correlation for raw scores; percentiles will move
because they are sample-relative. This is why the README reports both the score
and its percentile.

## Reporting

Every run writes:

- `reports/validation_report.json` — machine-readable results.
- `reports/validation_summary.md` — human-readable tables.
- `reports/company_scores.csv` — final scorecard.
- `reports/company_trajectories.csv` — first-to-last filing-year change.

Results quoted in the README and case study must come from these files. No
number is typed by hand.

## Passage triage pilot

The triage task is to put the most useful excerpt first in a filing preview. An eligible excerpt supports an attributable statement about an issuing company's AI operations, commitments or controls.

| Label | Evidence required |
| --- | --- |
| O · Operational use | A named product, workflow or function where the issuer describes a concrete use or a specific launch. |
| I · Investment or commitment | An AI-related transaction, defined resource allocation or specific stated commitment. |
| G · Governance action | An identifiable oversight body, policy or control with an AI remit. |
| R · Risk or general context | Risk factors, market or regulatory commentary, broad capabilities and unspecified intentions. |
| U · Unclear or incidental | Fragments where attribution or the claim cannot be determined, including passing references in biographies. |

Assign the most specific supported label using only the excerpt. A passage in a risk section can qualify if it also states a concrete action. A named capability list alone needs an attributable function to qualify. If several concrete actions appear, annotate the clearest one and record the reason. The first-pass labels were applied by one AI reviewer before scoring. The committed CSV stores hashes, source offsets and a rationale per excerpt. Independent labels and agreement are pending.

The snapshot is the research bundle from commit `6a900fc`. The sampler selects one filing per issuer from filings with two or more preview excerpts, using a fixed SHA-256 ordering for each issuer and accession. It samples 38 10-K and 10 20-F issuers and reserves the first 13 and 4 respectively for test. The 40-F stratum had no qualifying excerpts. The sample spans five filing years and nine sectors. It reflects the available preview excerpts and uses quota sampling.

The text model uses TF-IDF word unigrams and bigrams, class-balanced logistic regression and fixed settings. Fitting uses only development issuers. The two baselines rank by position in the filing and dictionary matches per 100 characters. All methods resolve ties by source position for the first-hit metric. Average precision pools test excerpts to measure their score order. The main outcome is the proportion of issuers whose first result supports an eligible claim. The report also gives the result among issuers with eligible evidence and a paired issuer bootstrap interval for the difference from source order. [Average precision definition](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.average_precision_score.html)

```powershell
$env:PYTHONPATH = "src"
python scripts/evaluate_passages.py
python scripts/evaluate_passages.py --sample unlabelled-passages.csv
```

The CLI writes `reports/passage_benchmark.md` and `reports/passage_benchmark.json`. Use `--bundle` with the frozen snapshot when replaying the labels after a corpus refresh. Before promoting automated ordering, repeat the study with two independent reviewers on a fresh set of unseen issuers and report agreement and performance by filing form. [Pilot results](../reports/passage_benchmark.md) · [Analyst trial](ANALYST_TRIAL.md)
