# ADR 0002: Deterministic keyword NLP instead of an LLM classifier

- **Status:** Accepted
- **Date:** 2026-12-06

## Context

The pipeline must extract AI strategy signals from hundreds of long filing
documents. Options:

1. **Keyword and pattern matching** — deterministic, auditable, zero marginal
   cost, no model download.
2. **Embedding similarity** — better paraphrase recall, but requires a model,
   vector storage, and threshold tuning with no labelled ground truth.
3. **LLM classification** — strongest semantic understanding, but introduces
   per-call cost, non-determinism, prompt drift, and a dependency on an external
   API key that reviewers may not have.

The project has no labelled dataset of "AI strategy depth" to train or validate
a supervised classifier against. Any learned model would inherit an unvalidated
label source.

## Decision

Use a transparent keyword dictionary plus regular-expression patterns for
investment and governance language. Count matches per section and per filing.
Expose the keyword list in `configs/base.yaml` so a reviewer can inspect and
modify it.

## Consequences

**Positive**

- Fully reproducible: same text and config produce the same counts.
- No API keys, model weights, or GPU requirements.
- Every score component can be traced to a specific pattern.
- Cheap enough to analyze every filing in the universe.

**Negative**

- Misses paraphrases ("cognitive computing", "intelligent automation").
- Counts boilerplate risk-factor language alongside genuine strategy.
- Keyword density favors long filings.
- Cannot distinguish commitment from caution ("we do not currently use AI").

## Mitigations

- Log-scaling reduces the influence of raw document length.
- Separate patterns isolate investment and governance language.
- Validation protocol includes manual review of top and bottom companies.
- Future work: embedding-based recall check, not a replacement without labels.
