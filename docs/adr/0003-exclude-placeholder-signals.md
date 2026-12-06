# ADR 0003: Exclude placeholder signals from the composite

- **Status:** Accepted
- **Date:** 2026-12-06

## Context

The initial design used five signals, including patent output and hiring
intensity. Neither had a real data feed at v0.1.0:

- Patent output defaulted to a neutral 0.5 for every company.
- Hiring intensity was proxied by MD&A AI mentions plus investment mentions,
  which duplicated two existing signals.

A constant 0.5 at 20% weight does not measure patents. It compresses every
score toward the middle and gives the false impression that patent data was
considered. A duplicated proxy inflates one dimension under two names.

## Decision

1. **Drop hiring intensity.** Replace it with **MD&A emphasis**, computed from
   AI mentions in Item 7, and label it honestly.
2. **Exclude patent output** when no patent table is supplied. Remove its weight
   and renormalize the remaining weights so they sum to 1.0.
3. Keep the patent code path so real USPTO data can be plugged in later; when a
   `patent_df` is provided, the patent weight is restored.

## Consequences

**Positive**

- No placeholder value moves a company's score.
- The score's active components match the available evidence.
- The app states patent output is "n/a" rather than showing a fake 0.5.
- Future patent integration is additive, not a rewrite.

**Negative**

- The composite has four active signals instead of five.
- The configured 40/25/15/10 weights renormalize to 44.4/27.8/16.7/11.1.
- Patent-intensive companies are not rewarded until the data is integrated.

## Mitigations

- The model card lists the effective weights explicitly.
- The roadmap names USPTO PatentsView as the next data source.
- The dashboard methodology page explains the exclusion.
