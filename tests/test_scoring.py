"""Tests for composite scoring."""

from __future__ import annotations

import pandas as pd

from nexus.scoring.composite import _minmax, compute_company_scores

CONFIG = {
    "scoring": {
        "weights": {
            "disclosure_depth": 0.40,
            "investment_intensity": 0.25,
            "mdna_emphasis": 0.15,
            "governance_mention": 0.10,
            "patent_output": 0.10,
        },
        "min_mentions_threshold": 3,
    }
}


def _sample_signals() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "ticker": ["AAA", "BBB", "CCC"],
            "name": ["Alpha", "Beta", "Gamma"],
            "country": ["US", "CN", "DE"],
            "sector": ["Technology", "Technology", "Industrials"],
            "filing_date": ["2024-01-01", "2024-02-01", "2024-03-01"],
            "year": [2024, 2024, 2024],
            "total_ai_mentions": [50, 10, 1],
            "investment_mentions": [10, 2, 0],
            "governance_mentions": [5, 1, 0],
            "item7_mentions": [20, 4, 0],
        }
    )


def test_minmax_handles_constant_series() -> None:
    series = pd.Series([5, 5, 5])
    result = _minmax(series)
    assert (result == 0.5).all()


def test_minmax_range() -> None:
    series = pd.Series([0, 5, 10])
    result = _minmax(series)
    assert result.min() == 0.0
    assert result.max() == 1.0


def test_compute_company_scores_ranking() -> None:
    scores = compute_company_scores(_sample_signals(), CONFIG)
    assert len(scores) == 3
    assert scores.iloc[0]["ticker"] == "AAA"
    assert scores.iloc[0]["ai_strategy_score"] > scores.iloc[-1]["ai_strategy_score"]


def test_compute_company_scores_bounds() -> None:
    scores = compute_company_scores(_sample_signals(), CONFIG)
    assert scores["ai_strategy_score"].between(0, 100).all()
    assert scores["score_percentile_global"].between(0, 100).all()


def test_compute_company_scores_eligibility() -> None:
    scores = compute_company_scores(_sample_signals(), CONFIG)
    ccc = scores[scores["ticker"] == "CCC"].iloc[0]
    assert ccc["eligible"] == False


def test_patent_data_is_used_when_supplied() -> None:
    patents = pd.DataFrame(
        {"ticker": ["AAA", "BBB", "CCC"], "ai_patent_count": [100, 10, 0]}
    )
    scores = compute_company_scores(_sample_signals(), CONFIG, patents)
    aaa = scores[scores["ticker"] == "AAA"].iloc[0]
    assert aaa["patent_score"] == 1.0


def test_missing_patent_data_does_not_move_score() -> None:
    scores = compute_company_scores(_sample_signals(), CONFIG)
    assert scores["patent_score"].isna().all()
    assert scores["ai_strategy_score"].between(0, 100).all()
