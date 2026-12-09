# Model card — Nexus AI Strategy Score v0.5.1

## Model overview

Nexus is a **transparent composite index**, not a trained machine-learning
model. There is no labelled ground truth for "AI strategy depth", so the score
is a weighted combination of observable disclosure signals, normalized across
the sample.

| Item | Value |
| --- | --- |
| Version | 0.5.1 |
| Type | Min-max normalized weighted composite |
| Output | 0–100 score per company, plus global and sector percentiles |
| Input | Latest annual filing per company (10-K, 20-F, or 40-F) |
| Active signals | 4 (patent output excluded until real data exists) |
| Unit | Company |
| Update cadence | Annual, or when the universe changes |

## Score definition

For company *i*, each active signal *s* is min-max normalized across the
sample:

```
x'_is = (x_is - min(x_s)) / (max(x_s) - min(x_s))
```

If a signal is constant across the sample, it is set to 0.5 to avoid division
by zero. The composite is:

```
score_i = 100 × Σ_s w_s × x'_is
```

### Signals and effective weights

| Signal | Raw input | Configured weight | Effective weight |
| --- | --- | --- | --- |
| Disclosure depth | `log1p(total AI keyword mentions)` | 0.40 | 0.444 |
| Investment intensity | AI investment/spend pattern matches | 0.25 | 0.278 |
| MD&A emphasis | AI mentions in Item 7 | 0.15 | 0.167 |
| Governance mention | AI ethics/governance pattern matches | 0.10 | 0.111 |
| Patent output | AI patent count | 0.10 | excluded (no feed) |

When a patent table is supplied, the patent weight is restored and all five
weights renormalize to sum to 1.0.

### AI keyword dictionary

`artificial intelligence`, `machine learning`, `deep learning`,
`neural network`, `large language model`, `llm`, `generative ai`,
`computer vision`, `natural language processing`, `reinforcement learning`,
`ai strategy`, `ai ethics`, `ai governance`, `foundation model`.

Matching is case-insensitive and uses word boundaries with simple plural endings. Overlapping keyword spans are merged, so “generative AI” contributes one mention. Distinct phrases such as “artificial intelligence” and “machine learning” count separately. The complete dictionary is in `configs/base.yaml`.

### Investment and governance patterns

- Investment: `invest* in* ai`, `ai* investment`, `spend* on* ai`, `ai* spend`,
  `ai* budget`, `ai* initiative`.
- Governance: `ai* governance`, `ai* ethics`, `ai* committee`, `responsible ai`,
  `ai* oversight`.

## Research diagnostics in v0.2

The baseline formula is accompanied by a document-length diagnostic. For each filing, count word tokens with the regular expression `\b\w+\b`, including numeric tokens, and compute

```
AI mentions per 10,000 words = 10,000 × total AI mentions / extracted word tokens
```

This denominator uses the same extracted narrative text as the keyword pipeline. Removed HTML tables remain outside the denominator. Sector density percentiles use the latest filing for every scored company in that sector. Filters select companies for display while the comparison universe remains the full scorecard. Sector sizes and filing dates are displayed with the results.

Rank bounds take the minimum and maximum rank across the baseline and five alternative weightings documented in the validation protocol. Ties use the minimum occupied rank. These six scenarios provide a sensitivity diagnostic with no statistical confidence level. A high global rank correlation can still accompany a material change for one company.

The evidence bundle contains up to three exact excerpts around the first, middle and last keyword match locations. Overlapping excerpt windows are omitted. The excerpts are automatic samples and have no semantic label. Each filing includes its accession, SEC index link, SHA-256 of extracted text and character offsets. Missing section boundaries remain visible.

The dashboard verifies the bundle fingerprint against the scorecard, manifest, NLP signal table, universe and configuration. To rebuild, run `python scripts/build_research.py` with the cached source filings available.

## Intended use

- Compare **disclosed AI strategy depth** across large listed companies.
- Compare first and last observed filing years for changes in AI disclosure within a company.
- Benchmark a company against its sector and country peers.
- Teach or demonstrate a reproducible NLP-to-score pipeline.

## Out-of-scope use

- Investment advice, stock selection, or credit decisions.
- Ranking AI capability, model quality, or research output.
- Regulatory compliance assessment.
- Evaluating private companies, startups, or non-English filings.
- Any decision with legal, employment, or financial consequences.

## Evaluation

There is no external label of "true AI strategy". Validation therefore focuses
on internal consistency and robustness:

- **Weight sensitivity:** Spearman rank correlation between the baseline score
  and five alternative weightings. Reported in `reports/validation_summary.md`.
- **Construct checks:** correlation between the score and raw mention counts,
  investment mentions, and governance mentions.
- **Manual review:** top 10 and bottom 10 companies are inspected for obvious
  false positives or omissions.
- **Reproducibility:** two runs on the same corpus produce identical scores.

Exact correlation values are generated by `scripts/validate.py` and are not
hard-coded in this document.

## Capital view (v0.4)

The capital view is a **descriptive join**, not part of the score. It asks
whether disclosed AI strategy tracks the capacity to fund it. For each company
with usable XBRL facts, Nexus computes:

```
rnd_intensity   = R&D / revenue
capex_intensity = capex / revenue
```

Each ratio is converted to a **within-sector percentile** (higher intensity =
higher percentile). The capital rank is the mean of the available percentiles;
a company with neither fact is excluded. The disclosure-minus-capital gap is the
AI score percentile minus the capital rank, so a positive gap means relatively
more disclosure than capital intensity.

Companies are placed in four quadrants at the sample medians:

| Quadrant | Definition |
| --- | --- |
| Funded leaders | Above-median AI score and above-median capital rank |
| Disclosure-led | Above-median AI score and below-median capital rank |
| Capital-led, quiet | Below-median AI score and above-median capital rank |
| Lagging | Below-median AI score and below-median capital rank |

Validation reports the Spearman correlation between the AI score and capital
rank globally and within each sector. In the v0.4 release the global
correlation is essentially zero (ρ = −0.01, p = 0.96), and the quadrant counts
are 40 / 35 / 40 / 34. A near-zero result is expected: disclosure and capital
are different constructs.

**Do not interpret the capital rank as an AI budget, an efficiency measure or a
quality judgment.** R&D and capex are total-company figures. The view uses them
as capacity proxies and excludes companies without facts rather than imputing.

## Limitations

1. **Disclosure ≠ deployment.** A company can describe AI ambitions without
   shipping products.
2. **Boilerplate inflation.** Risk-factor language about AI regulation counts
   the same as a described AI product.
3. **Length effects.** Log-scaling reduces but does not eliminate the advantage
   of long filings.
4. **20-F / 40-F asymmetry.** Item headers differ, so MD&A emphasis is often
   zero for foreign private issuers and Canadian MJDS filers.
5. **Relative scale.** Adding or removing companies changes every percentile.
6. **No patent or hiring data.** Both are excluded rather than approximated.
7. **Capital proxies.** R&D and capex are total-company figures; no issuer
   reports an AI-specific budget. Banks and utilities often lack both tags and
   are therefore absent from the capital view.

## Ethical considerations

- The score could be misread as an accusation of "AI washing". The README and
  dashboard state the disclosure-only interpretation.
- Companies with aggressive legal disclosure score higher; this is a feature of
  the measurement, not a judgment about honesty.
- No personal data is scored.

## Maintenance

- Re-run the pipeline when new annual filings appear.
- Revisit the keyword list annually; language drifts ("GenAI" → "agentic AI").
- Add patent data only with a documented source and a validation check.
- Keep the data card, model card, and validation summary in sync with code.
- v0.5 changed the cockpit and documentation only. The score formula, weights
  and normalization are unchanged from v0.4.0.
