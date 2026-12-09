"""Tests for the cockpit's pure analytics helpers."""

from __future__ import annotations

import pandas as pd
import pytest

from nexus.dashboard.insights import (
    company_brief,
    company_trend,
    filter_scores,
    latest_filing_excerpts,
    quality_notes,
    scenario_scores,
    score_contributions,
    sec_filing_url,
    weight_frame,
)


def _scores() -> pd.DataFrame:
    rows = [
        ("AAA", "Alpha", "US", "Information Technology", 1.0, 0.0, 0.0, 0.0),
        ("BBB", "Beta", "US", "Information Technology", 0.0, 0.0, 0.0, 1.0),
        ("CCC", "Gamma", "CN", "Consumer Discretionary", 0.5, 0.5, 0.5, 0.5),
    ]
    frame = pd.DataFrame(
        rows,
        columns=[
            "ticker",
            "name",
            "country",
            "sector",
            "disclosure_score",
            "investment_score",
            "mdna_score",
            "governance_score",
        ],
    )
    weights = weight_frame().set_index("column")["weight"]
    frame["ai_strategy_score"] = 100 * sum(
        frame[column] * weights[column] for column in weights.index
    )
    frame["score_percentile_global"] = frame["ai_strategy_score"].rank(pct=True) * 100
    frame["score_percentile_sector"] = (
        frame.groupby("sector")["ai_strategy_score"].rank(pct=True) * 100
    )
    frame["eligible"] = True
    return frame


def test_weight_frame_matches_published_active_weights() -> None:
    frame = weight_frame().set_index("column")
    assert frame["weight"].sum() == pytest.approx(1.0)
    assert frame.loc["disclosure_score", "weight"] == pytest.approx(0.4 / 0.9)
    assert frame.loc["investment_score", "weight"] == pytest.approx(0.25 / 0.9)
    assert frame.loc["mdna_score", "weight"] == pytest.approx(0.15 / 0.9)
    assert frame.loc["governance_score", "weight"] == pytest.approx(0.1 / 0.9)


def test_weight_frame_rejects_empty_and_unknown_signals() -> None:
    with pytest.raises(ValueError):
        weight_frame({"disclosure": 0, "investment": 0, "mdna": 0, "governance": 0})
    with pytest.raises(ValueError):
        weight_frame({"hiring": 10})


def test_contributions_sum_to_composite() -> None:
    scores = _scores()
    row = scores.iloc[0]
    contributions = score_contributions(row)
    assert contributions["points"].sum() == pytest.approx(row["ai_strategy_score"])
    assert contributions["normalized"].tolist() == [1.0, 0.0, 0.0, 0.0]


def test_baseline_scenario_reproduces_published_score_and_rank() -> None:
    scores = _scores()
    scenario = scenario_scores(scores)
    assert scenario["scenario_score"].tolist() == pytest.approx(
        scores["ai_strategy_score"].tolist()
    )
    assert scenario["rank_change"].tolist() == [0, 0, 0]
    assert scenario["score_change"].abs().max() < 1e-9


def test_reweighting_moves_rank_toward_the_emphasized_signal() -> None:
    scores = _scores()
    scenario = scenario_scores(
        scores,
        {"disclosure": 0, "investment": 0, "mdna": 0, "governance": 100},
    ).set_index("ticker")
    assert scenario.loc["BBB", "scenario_score"] == pytest.approx(100.0)
    assert scenario.loc["BBB", "rank_change"] > 0
    assert scenario.loc["AAA", "rank_change"] < 0


def test_filter_scores_combines_country_sector_and_query() -> None:
    scores = _scores()
    filtered = filter_scores(scores, countries=["US"], query="alpha")
    assert filtered["ticker"].tolist() == ["AAA"]
    assert filter_scores(scores, sectors=["Consumer Discretionary"]).shape[0] == 1
    assert filter_scores(scores, eligible_only=True).shape[0] == 3
    assert filter_scores(scores, query="missing").empty


def test_company_trend_aggregates_by_year_and_normalizes_length() -> None:
    signals = pd.DataFrame(
        {
            "ticker": ["AAA", "AAA", "AAA", "BBB"],
            "year": [2022, 2022, 2023, 2022],
            "accession_number": ["1", "2", "3", "4"],
            "total_ai_mentions": [2, 2, 6, 100],
            "text_length": [100_000, 100_000, 200_000, 100_000],
            "investment_mentions": [0, 1, 2, 10],
            "governance_mentions": [0, 0, 1, 3],
        }
    )
    trend = company_trend(signals, "AAA")
    assert trend["year"].tolist() == [2022, 2023]
    assert trend.loc[0, "mentions"] == 4
    assert trend.loc[0, "filings"] == 2
    assert trend.loc[0, "density"] == pytest.approx(2.0)
    assert trend.loc[1, "density"] == pytest.approx(3.0)
    assert company_trend(signals, "MISSING").empty


def test_sec_filing_url_handles_valid_and_invalid_identifiers() -> None:
    url = sec_filing_url("1326801", "000132680126000012")
    assert url == (
        "https://www.sec.gov/Archives/edgar/data/1326801/"
        "000132680126000012/0001326801-26-000012-index.htm"
    )
    assert sec_filing_url(None, "000132680126000012") is None
    assert sec_filing_url("1326801", "short") is None


def test_quality_notes_surface_missing_inputs() -> None:
    row = pd.Series(
        {
            "eligible": False,
            "has_mdna_section": False,
            "form": "20-F",
        }
    )
    notes = quality_notes(row, None)
    joined = " ".join(notes)
    assert "minimum AI-mention threshold" in joined
    assert "MD&A boundaries" in joined
    assert "20-F" in joined
    assert "No usable XBRL" in joined


def test_company_brief_is_source_linked_and_handles_missing_capital() -> None:
    scores = _scores()
    row = scores.iloc[0]
    row = row.copy()
    row["form"] = "10-K"
    row["filing_date"] = "2026-01-30"
    row["cik"] = "1326801"
    row["accession_number"] = "000132680126000012"
    row["has_mdna_section"] = True
    brief = company_brief(row, scores)
    assert "# Alpha (AAA)" in brief
    assert "## AI Strategy Score" in brief
    assert "44.4%" in brief
    assert "No usable SEC XBRL" in brief
    assert "0001326801-26-000012-index.htm" in brief


def test_latest_filing_excerpts_uses_latest_filing() -> None:
    bundle = {
        "filings": [
            {
                "ticker": "AAA",
                "filing_date": "2022-01-01",
                "excerpts": [{"text": "old", "start": 1, "end": 2}],
            },
            {
                "ticker": "AAA",
                "filing_date": "2024-01-01",
                "excerpts": [
                    {"text": "new", "start": 3, "end": 4},
                    {"text": "newer", "start": 5, "end": 6},
                ],
            },
        ]
    }
    latest, excerpts = latest_filing_excerpts(bundle, "AAA", limit=1)
    assert latest is not None
    assert latest["filing_date"] == "2024-01-01"
    assert excerpts[0]["text"] == "new"
    assert latest_filing_excerpts(bundle, "MISSING") == (None, [])
