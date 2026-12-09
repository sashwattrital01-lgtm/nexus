# ADR 0004: Keep the capital view separate from the AI strategy score

- **Status:** Accepted
- **Date:** 2026-12-08
- **Context:** Nexus v0.4 adds SEC XBRL revenue, R&D and capex facts.

## Context

The AI strategy score measures **disclosure**. A reviewer also wants to know
whether a company has the financial capacity to fund an AI program. The SEC
XBRL `companyfacts` API provides audited, machine-readable annual facts at no
cost.

No issuer reports an **AI-specific** R&D or capex line. Any use of total R&D or
total capex is therefore a proxy for capacity, not a measure of AI spending.

## Decision

1. Keep the capital view **outside** the composite score. Do not add R&D or
   capex to the score formula.
2. Compute two intensities, `R&D / revenue` and `capex / revenue`, inside the
   issuer's reporting currency. Never convert currencies.
3. Convert each intensity to a **within-sector percentile** and average the
   available percentiles into a capital rank.
4. Exclude a company with no usable fact. Do not impute or score it as zero.
5. Label R&D and capex as **total-company capacity proxies** wherever the
   capital view appears: README, dashboard, PDF, data card, and model card.
6. Report the correlation between the score and capital rank as a descriptive
   result, not a pass/fail test.

## Consequences

- The score remains a pure disclosure measure and keeps its existing validation.
- The capital view can be interpreted only as a capacity screen. It cannot
  answer "how much did this company spend on AI?"
- Banks, insurers and utilities are under-represented because they often do not
  tag R&D or capex. Coverage is reported rather than hidden.
- A near-zero score-to-capital correlation is an expected and reportable
  finding, not a defect.
