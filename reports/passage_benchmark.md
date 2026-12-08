# Filing passage benchmark

The pilot reviewed 139 excerpts from 48 issuers. The test uses 50 excerpts from 17 held-out issuers. 12 of those issuers have eligible evidence in the available excerpts.

| Ranking | First hit | First hit when evidence exists | Average precision |
| --- | ---: | ---: | ---: |
| Source order | 5/17 (29.4%) | 41.7% | 0.375 |
| Keyword density | 6/17 (35.3%) | 50.0% | 0.365 |
| TF-IDF logistic regression | 8/17 (47.1%) | 66.7% | 0.585 |

The model changed the first-hit rate versus source order by +17.6 percentage points. The paired issuer bootstrap interval runs from -5.9 to +41.2 points.

## Held-out label counts

- Operational use — 12
- Investment or specific commitment — 5
- Governance action — 1
- Risk, market context or general language — 28
- Unclear or incidental — 4

## First-result misses where eligible evidence was available

- ASML — General forward-looking disclosure. [SEC filing](https://www.sec.gov/Archives/edgar/data/937966/000162828026011378/0001628280-26-011378-index.htm)
- RL — General adaptation objective. [SEC filing](https://www.sec.gov/Archives/edgar/data/1037038/000103703824000014/0001037038-24-000014-index.htm)
- SAP — Data and AI legislation. [SEC filing](https://www.sec.gov/Archives/edgar/data/1000184/000110465925017815/0001104659-25-017815-index.htm)
- TCOM — Third-party executive biography. [SEC filing](https://www.sec.gov/Archives/edgar/data/1269238/000119312523080422/0001193125-23-080422-index.htm)

The labels are a single AI review of short, keyword-selected excerpts. The pilot measures triage within those excerpts. Whole-filing recall, reviewer agreement, and time savings require separate evaluation.

[Sampling and labels](../docs/VALIDATION_PROTOCOL.md#passage-triage-pilot)
