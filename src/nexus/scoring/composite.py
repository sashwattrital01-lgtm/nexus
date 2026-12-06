"""Composite AI Strategy Score.

Combines multiple signals into a 0-100 score per company:

- Disclosure depth: how much the company talks about AI in filings
- Investment intensity: AI investment/spend mentions
- MD&A emphasis: AI mentions in management discussion (Item 7)
- Governance mention: AI ethics/governance oversight
- Patent output: AI patent filings (only used when real data is supplied)

Weights are configurable. A weight whose input is missing is removed and the
remaining weights are renormalized, so a placeholder never moves the score.
Scores are percentile-ranked within sector and globally so a reader can see
where a company stands vs. peers.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import pandas as pd


def compute_company_scores(
    nlp_df: pd.DataFrame,
    config: dict[str, Any],
    patent_df: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Compute composite AI Strategy Score per company (latest filing)."""
    weights = dict(config["scoring"]["weights"])
    min_mentions = config["scoring"]["min_mentions_threshold"]

    # Keep latest filing per company
    nlp_df = nlp_df.sort_values("filing_date")
    latest = nlp_df.groupby("ticker").tail(1).copy()

    # Normalize each signal to 0-1 within the sample
    signals = latest.copy()

    # Disclosure depth = total AI mentions (log-scaled)
    signals["disclosure_raw"] = signals["total_ai_mentions"].apply(
        lambda x: 0 if x == 0 else math.log1p(x)
    )
    signals["disclosure_score"] = _minmax(signals["disclosure_raw"])

    # Investment intensity
    signals["investment_raw"] = signals["investment_mentions"]
    signals["investment_score"] = _minmax(signals["investment_raw"])

    # MD&A emphasis: AI mentions in Item 7 (management discussion)
    signals["mdna_raw"] = signals["item7_mentions"]
    signals["mdna_score"] = _minmax(signals["mdna_raw"])

    # Governance mention
    signals["governance_score"] = _minmax(signals["governance_mentions"])

    # Patent output, only when a real patent table is supplied
    has_patents = patent_df is not None and not patent_df.empty
    if has_patents:
        patents = patent_df[["ticker", "ai_patent_count"]].copy()
        signals = signals.merge(patents, on="ticker", how="left")
        signals["patent_score"] = _minmax(signals["ai_patent_count"].fillna(0))
    else:
        signals["patent_score"] = float("nan")
        weights.pop("patent_output", None)

    # Renormalize so active weights always sum to 1.0
    active_total = sum(weights.values())
    weights = {key: value / active_total for key, value in weights.items()}

    # Weighted composite
    signals["ai_strategy_score"] = (
        signals["disclosure_score"] * weights["disclosure_depth"]
        + signals["investment_score"] * weights["investment_intensity"]
        + signals["mdna_score"] * weights["mdna_emphasis"]
        + signals["governance_score"] * weights["governance_mention"]
        + (
            signals["patent_score"] * weights["patent_output"]
            if "patent_output" in weights
            else 0.0
        )
    ) * 100

    # Percentile ranks
    signals["score_percentile_global"] = (
        signals["ai_strategy_score"].rank(pct=True) * 100
    )
    signals["score_percentile_sector"] = (
        signals.groupby("sector")["ai_strategy_score"].rank(pct=True) * 100
    )

    # Eligibility flag: needs minimum AI mentions to be scored
    signals["eligible"] = signals["total_ai_mentions"] >= min_mentions

    # Keep key columns
    keep = [
        "ticker",
        "name",
        "country",
        "sector",
        "cik",
        "form",
        "filing_date",
        "accession_number",
        "year",
        "total_ai_mentions",
        "investment_mentions",
        "governance_mentions",
        "item7_mentions",
        "disclosure_score",
        "investment_score",
        "mdna_score",
        "patent_score",
        "governance_score",
        "ai_strategy_score",
        "score_percentile_global",
        "score_percentile_sector",
        "eligible",
    ]
    available = [c for c in keep if c in signals.columns]
    result = signals[available].sort_values(
        ["ai_strategy_score", "ticker"], ascending=[False, True]
    )
    return result


def _minmax(series: pd.Series) -> pd.Series:
    """Min-max normalize a series to 0-1, handling constant series."""
    if series.max() == series.min():
        return pd.Series(0.5, index=series.index)
    return (series - series.min()) / (series.max() - series.min())


def run_scoring(
    nlp_df: pd.DataFrame,
    config: dict[str, Any],
    output_dir: Path,
    patent_df: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Run scoring and save results."""
    output_dir.mkdir(parents=True, exist_ok=True)
    scores = compute_company_scores(nlp_df, config, patent_df)
    scores.to_csv(output_dir / "company_scores.csv", index=False)
    scores.to_parquet(output_dir / "company_scores.parquet", index=False)
    return scores
