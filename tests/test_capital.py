"""Tests for the capital-versus-disclosure view."""

from __future__ import annotations

import pandas as pd
import pytest

from nexus.scoring.capital import build_capital_view, capital_summary


def _scores() -> pd.DataFrame:
    rows = [
        ("AAA", "Alpha", "US", "Information Technology", 70.0, True),
        ("BBB", "Beta", "US", "Information Technology", 55.0, True),
        ("CCC", "Gamma", "US", "Information Technology", 40.0, True),
        ("DDD", "Delta", "US", "Information Technology", 25.0, True),
        ("EEE", "Epsilon", "US", "Information Technology", 10.0, True),
        ("FFF", "Zeta", "US", "Health Care", 60.0, True),
        ("GGG", "Eta", "US", "Health Care", 30.0, True),
        ("HHH", "Theta", "US", "Health Care", 20.0, True),
        ("III", "Iota", "US", "Health Care", 15.0, False),
    ]
    frame = pd.DataFrame(
        rows,
        columns=[
            "ticker",
            "name",
            "country",
            "sector",
            "ai_strategy_score",
            "eligible",
        ],
    )
    frame["score_percentile_global"] = frame["ai_strategy_score"].rank(pct=True) * 100
    return frame


def _financials() -> pd.DataFrame:
    rows = [
        ("AAA", 2024, 0.30, 0.20),
        ("BBB", 2024, 0.25, 0.15),
        ("CCC", 2024, 0.20, 0.10),
        ("DDD", 2024, 0.05, 0.02),
        ("EEE", 2024, 0.02, 0.01),
        ("FFF", 2024, 0.28, 0.05),
        ("GGG", 2024, 0.10, 0.04),
        ("HHH", 2024, 0.04, 0.03),
        ("III", 2024, 0.50, 0.50),
    ]
    frame = pd.DataFrame(
        rows, columns=["ticker", "fiscal_year", "rnd_intensity", "capex_intensity"]
    )
    frame["currency"] = "USD"
    frame["revenue"] = 1_000.0
    frame["rnd"] = frame["rnd_intensity"] * frame["revenue"]
    frame["capex"] = frame["capex_intensity"] * frame["revenue"]
    frame["revenue_billions"] = frame["revenue"] / 1e9
    frame["revenue_form"] = "10-K"
    frame["revenue_filed"] = "2025-02-01"
    return frame


def test_capital_view_filters_ineligible_and_assigns_quadrants() -> None:
    view = build_capital_view(_scores(), _financials())
    assert "III" not in set(view["ticker"])
    assert view["has_capital_data"].all()
    assert set(view["quadrant"]).issubset(
        {"Funded leaders", "Disclosure-led", "Capital-led, quiet", "Lagging"}
    )
    assert view["capital_rank"].between(0, 1).all()


def test_capital_rank_uses_sector_percentiles() -> None:
    view = build_capital_view(_scores(), _financials()).set_index("ticker")
    # AAA has the highest R&D and capex intensity in its sector.
    assert view.loc["AAA", "rnd_percentile"] == pytest.approx(1.0)
    assert view.loc["AAA", "capital_rank"] == pytest.approx(1.0)
    assert view.loc["EEE", "capital_rank"] < view.loc["CCC", "capital_rank"]


def test_disclosure_gap_is_percentile_minus_capital_rank() -> None:
    view = build_capital_view(_scores(), _financials())
    row = view[view["ticker"] == "AAA"].iloc[0]
    assert row["disclosure_gap"] == pytest.approx(
        row["score_percentile_global"] / 100.0 - row["capital_rank"]
    )


def test_summary_reports_coverage_and_correlation() -> None:
    summary = capital_summary(build_capital_view(_scores(), _financials()))
    assert summary["companies_eligible"] == 8
    assert summary["companies_with_capital"] == 8
    assert summary["coverage"] == 1.0
    assert -1.0 <= summary["spearman_score_vs_capital"] <= 1.0
    assert sum(row["count"] for row in summary["quadrants"].values()) == 8
    assert summary["rnd_available"] == 8


def test_missing_financials_are_excluded_not_zeroed() -> None:
    empty = pd.DataFrame(
        columns=[
            "ticker",
            "fiscal_year",
            "currency",
            "revenue",
            "rnd",
            "capex",
            "rnd_intensity",
            "capex_intensity",
            "revenue_billions",
            "revenue_form",
            "revenue_filed",
        ]
    )
    view = build_capital_view(_scores(), empty)
    assert not view["has_capital_data"].any()
    assert (view["quadrant"] == "No capital data").all()
    summary = capital_summary(view)
    assert summary["companies_with_capital"] == 0
    assert summary["coverage"] == 0.0
