# Nexus documentation

Nexus scores public companies on how deeply they disclose an AI strategy in
annual filings. This folder holds the documents a reviewer needs to judge the
work without reading the source code first.

## Start here

1. [Data card](DATA_CARD.md) — what is collected, how, and what is excluded.
2. [Model card](MODEL_CARD.md) — the score formula, weights, and intended use.
3. [Validation protocol](VALIDATION_PROTOCOL.md) — how the score is stress-tested.
4. [Business case](BUSINESS_CASE.md) — who would pay for this and why.
5. [Architecture](ARCHITECTURE.md) — pipeline stages, modules, extension points.
6. [Case study](CASE_STUDY.md) — the narrative version with results.

## Architecture decisions

- [ADR 0001](adr/0001-sec-edgar-primary-source.md) — SEC EDGAR as the primary source.
- [ADR 0002](adr/0002-deterministic-keyword-nlp.md) — deterministic NLP over an LLM.
- [ADR 0003](adr/0003-exclude-placeholder-signals.md) — no placeholder signals in the score.
- [ADR 0004](adr/0004-capital-view-separate-from-score.md) — capital is a separate capacity view, not part of the score.

## Reproduce

```powershell
$env:PYTHONPATH = "src"
python scripts/download_data.py --config configs/base.yaml
python scripts/build_features.py --config configs/base.yaml
python scripts/train_model.py --config configs/base.yaml
python scripts/build_financials.py --workers 6
python scripts/build_capital.py
python scripts/validate.py --config configs/base.yaml
python -m streamlit run src/nexus/dashboard/app.py
```

## Reading paths

- **Recruiter / business reader:** README → case study → business case.
- **Data scientist:** data card → model card → validation protocol → ADRs.
- **Engineer:** README → ADRs → `src/nexus/` → tests.
