"""Tests for configuration loading and universe integrity."""

from __future__ import annotations

from nexus.config import load_config, project_root


def test_config_loads() -> None:
    config = load_config()
    assert "companies" in config
    assert len(config["companies"]) >= 100
    assert config["sec"]["forms"] == ["10-K", "20-F", "40-F"]


def test_universe_has_required_fields() -> None:
    config = load_config()
    for company in config["companies"]:
        assert company["ticker"]
        assert company["name"]
        assert company["country"]
        assert company["sector"]


def test_universe_spans_multiple_countries() -> None:
    config = load_config()
    countries = {c["country"] for c in config["companies"]}
    assert {"US", "CN"}.issubset(countries)
    assert len(countries) >= 5


def test_universe_spans_multiple_sectors() -> None:
    config = load_config()
    sectors = {c["sector"] for c in config["companies"]}
    assert len(sectors) >= 8


def test_universe_includes_ai_leaders() -> None:
    config = load_config()
    tickers = {c["ticker"] for c in config["companies"]}
    assert {"MSFT", "AMZN", "GOOGL", "META", "NVDA", "TSLA"}.issubset(tickers)


def test_universe_includes_china_adrs() -> None:
    config = load_config()
    tickers = {c["ticker"] for c in config["companies"]}
    assert {"BABA", "BIDU", "JD", "PDD", "NIO", "LI", "BILI"}.issubset(tickers)


def test_project_root_contains_configs() -> None:
    assert (project_root() / "configs" / "base.yaml").exists()
