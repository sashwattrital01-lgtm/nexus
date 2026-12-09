# Choosing which AI disclosures to read

A strategy analyst preparing a competitive review needs a short reading list and a reason to open each filing. Nexus puts **Meta, SAP and Microsoft** at the top of that list. Meta leads on investment language, while SAP stands out for how frequently it discusses AI in its operating review. Those differences give an analyst two concrete questions to take into the filings. [Company scorecard](../reports/company_scores.csv)

## What the comparison covers

The December 6, 2026 snapshot includes 828 annual reports from 170 of 171 configured companies across eight countries and eleven sectors. Vylor had filed a quarterly report and registration statements, but no 10-K, 20-F or 40-F. The index spans filing years 2022–2026. Companies with shorter histories contribute the annual reports available for them. [Filing manifest](../reports/filings_manifest.csv) · [Vylor SEC submissions](https://data.sec.gov/submissions/CIK0002128626.json)

Each company's latest available report supplies four inputs. The index combines log-scaled AI mentions, investment-language matches, AI mentions in management's discussion and governance-language matches. The median company scores **27.17**. The scorecard includes all 170 companies and flags the 160 with at least three AI mentions. [Method and weights](MODEL_CARD.md) · [Validation results](../reports/validation_summary.md)

| Company | Score | AI mentions | Investment matches | AI mentions in management's discussion | Governance matches |
| --- | ---: | ---: | ---: | ---: | ---: |
| Meta | 71.41 | 156 | 19 | 15 | 0 |
| SAP | 67.84 | 144 | 5 | 53 | 4 |
| Microsoft | 63.26 | 158 | 9 | 22 | 3 |

The time series suggests a different reading list. AMD recorded the largest increase in AI mentions per 100,000 characters, from **5.2** in 2022 to **53.1** in 2026, ahead of Adobe and ServiceNow. Alibaba posted the largest gain among Chinese issuers: **2.3 to 25.7** per 100,000 characters, equivalent to 24 to 314 raw mentions. The later filing connects its AI narrative to cloud investment and products including Qwen. An analyst evaluating delivery would still need product adoption, revenue and financial evidence. [Disclosure changes](../reports/company_trajectories.csv)

## What changed after reading the filings

An early parser attributed 319 of Baidu's 321 AI mentions to management's discussion. The opening text was a quoted reference to Item 5 in a different part of its 20-F. Microsoft's 10-K showed the opposite problem. A reference inside the discussion cut off the section early.

The release requires a recognisable opening and closing title for each section and skips common cross-references. It locates 22 AI mentions in Microsoft's discussion. Baidu's primary text has no reliably bounded Item 5 body under this rule, so the parser leaves the detection flag false. Baidu retains all 321 whole-filing mentions and scores 54.68. Missing section boundaries can depress the score for an issuer that discusses AI extensively. The public signal table includes the detection flag for this reason. [Filing-level signals](../data/processed/nlp_signals.parquet) · [Extraction rules](../src/nexus/nlp/extract.py)

## Passage audit

The review sampled keyword context from the latest filings of the top and bottom ten. For zero-hit filings, it also inspected technology or automation language. The labels describe the passages read. They do not establish what a company deployed.

| Top-ten review | Reading of the passages |
| --- | --- |
| Meta, SAP | Mixed. Meta describes smart glasses and model risks. SAP describes integration in business workflows and intellectual-property uncertainty. |
| Microsoft, Alibaba | Substantive. Microsoft links its strategy to enterprise data and infrastructure capacity. Alibaba discusses cloud investment and the use of recommendations in its services. |
| Baidu | Substantive. The text discusses the ERNIE model family, infrastructure spending and the risk of recovering those costs. |
| Palantir, Fortinet | Mixed. AIP and FortiAI are identifiable products. Both filings also discuss risks of using AI. |
| Alphabet, Adobe, Nvidia | Mixed. Gemini, Firefly and Blackwell supply concrete examples alongside regulatory, liability or export-risk language. |

| Bottom-ten review | Reading of the passages |
| --- | --- |
| Darden, O'Reilly, Targa Resources, Texas Instruments, Wynn Resorts | Primarily risk language. The passages discuss cybersecurity, vendor exposure or oversight. Texas Instruments also illustrates how an expanded term and its parenthetical acronym can count twice. |
| U.S. Bancorp | Substantive despite only two mentions. The filing describes an employee training channel for approved AI tools. Low frequency can obscure a concrete internal use. |
| APA, CooperCompanies, Packaging Corporation of America, West Pharmaceutical Services | No dictionary hits. Technology passages discussed recruiting, controls, cybersecurity or medical technology. No conclusion about AI adoption follows from a zero. |

This was a single-reviewer check of selected passages. The scorecard and manifest contain the filing dates, CIKs and accession numbers needed to repeat it. [Scorecard](../reports/company_scores.csv) · [Filing manifest](../reports/filings_manifest.csv)

## How much confidence to place in a rank

Across five alternative weightings, the lowest Spearman rank correlation was **0.990** to three decimals. Correlation with total AI mentions was **0.984**, compared with **0.556** for investment-language matches. The ordering is stable under these weight changes and is strongly influenced by how much a company writes. [Validation tables](../reports/validation_summary.md)

The ten sampled Chinese issuers averaged **34.60**, and the 154 US issuers averaged **27.43**. Sector mix, filing structure and sample selection differ. The other six countries have one issuer each. These figures support choosing individual peers for a closer read. They do not support national estimates of AI investment. [Summary data](../reports/summary.json)


## Capital vs. rhetoric

Disclosure measures what a company says. A strategy review also needs to know whether the company can fund it. The v0.4 release joins each score to annual XBRL facts from the same SEC source: revenue, R&D, capital expenditure, operating income, net income and assets.

The parser keeps only annual facts from 10-K, 20-F and 40-F filings, requires flow periods of roughly one year, deduplicates restatements by keeping the latest filed value, and selects the issuer's reporting currency before computing ratios. It never converts currencies. **168 of 171** issuers have usable revenue, covering **1,858 company-years**; **102** disclose R&D and **152** disclose capex. The remaining issuers either do not tag those concepts or have no annual filing.

Capital rank averages each company's **sector percentile** on R&D intensity and capex intensity, using whichever facts exist. A company with no usable fact is excluded, not scored as zero. The AI score and capital rank are then compared:

| Measure | Result |
| --- | ---: |
| Eligible companies with capital data | 149 of 160 (93.1%) |
| Spearman rho, AI score vs. capital rank | −0.01 (p = 0.96) |
| R&D facts available among those companies | 99 |
| Capex facts available among those companies | 144 |

The near-zero global correlation is the finding, not a failure. Disclosure and capital intensity are different axes. The quadrant split makes the difference legible:

| Quadrant | Companies | Median AI score | Median R&D intensity | Median capex intensity |
| --- | ---: | ---: | ---: | ---: |
| Funded leaders | 40 | 38.31 | 18.0% | 4.9% |
| Disclosure-led | 35 | 37.34 | 9.4% | 1.0% |
| Capital-led, quiet | 40 | 21.81 | 8.0% | 5.9% |
| Lagging | 34 | 21.48 | 2.7% | 2.6% |

The relationship is not uniform across sectors. Within-sector rank correlations are **0.41** in Communication Services and **0.34** in Industrials, but **−0.14** in Financials, where R&D and capex are weak descriptions of AI capacity. The global figure mixes those regimes.

Two outliers are worth a manual read. GoDaddy has the largest positive disclosure-minus-capital gap: top-decile AI disclosure, bottom-decile capital rank. Sempra is the mirror image: top-percentile capital intensity, bottom-quintile disclosure. Neither result proves that one company is underinvesting or the other is overclaiming. They identify where an analyst should look next.

The limitation is structural. No issuer reports an **AI-specific** R&D or capex line. Total R&D and total capex are capacity proxies, and banks, insurers and utilities often lack one or both. Ratios above 200% are treated as missing rather than winsorized. The XBRL tag set changes over time, so the parser chooses the tag with the most recent annual fact instead of assuming one tag forever. [Capital table](../reports/capital_view.csv) · [Validation](../reports/validation_summary.md) · [Data card](DATA_CARD.md)

## From a ranking to a research workflow

The v0.2 peer workspace makes the weighting check visible for individual companies. Across the baseline and five alternatives, Microsoft remains third, while AMD ranges from 11th to 37th. The overall Spearman correlation concealed that distinction. An analyst can now inspect the full scenario table before relying on a rank.

The default Microsoft, Alphabet and Alibaba comparison adds document-length adjustment, historical filings and direct evidence inspection. A researcher can download the metrics and source links as a briefing for follow-up. This release has technical and browser verification. Its effect on analyst speed and decision quality remains unmeasured. The next evaluation should use timed peer-review tasks with independent analysts. [Research bundle](../reports/research_bundle.json)

## Filing evidence you can take into a review

An analyst can save an excerpt from one issuer, move to a different filing or issuer and save a second excerpt. The brief carries each quotation and its filing date, accession and extracted-text offsets. Those details make it possible to verify the citation and read the surrounding statement before relying on it.

The passage pilot tested whether automatic ordering could surface concrete evidence sooner. The text model put an eligible excerpt first for eight of seventeen held-out issuers. Filing order did so for five, and keyword density for six. In one failure, the model ranked a general ASML outlook ahead of a disclosed equity investment. A trial with independent reviewers and more issuers is needed before using the model to prioritize excerpts. [Benchmark results](../reports/passage_benchmark.md) · [Analyst trial protocol](ANALYST_TRIAL.md)
