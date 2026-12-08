"""Regression checks for evidence provenance and comparable peer metrics."""

import itertools

import pandas as pd
import pytest

from nexus.config import load_config, project_root
from nexus.research import (
    evidence_windows,
    filing_url,
    input_fingerprint,
    load_research,
    peer_table,
    research_brief,
)
from nexus.scoring.composite import compute_company_scores
from nexus.scoring.sensitivity import weight_scenarios


def test_evidence_offsets_are_exact_and_windows_do_not_overlap():
    text = (
        "İstanbul. "
        + "context " * 50
        + "Generative AI. "
        + "more " * 150
        + "AI governance."
    )
    windows = evidence_windows(text, ["ai", "generative ai", "ai governance"])
    assert windows
    for item in windows:
        assert text[item["start"] : item["end"]] == item["text"]
        assert "ai" in item["text"].lower()
    assert all(a["end"] <= b["start"] for a, b in itertools.pairwise(windows))
    assert evidence_windows("We sell shoes.", ["ai"]) == []


def test_filing_link_preserves_leading_zero_accession():
    assert filing_url("0001326801", "0001326801-26-000001").endswith(
        "/1326801/000132680126000001/0001326801-26-000001-index.htm"
    )
    with pytest.raises(ValueError):
        filing_url("0001326801", "123")


def test_committed_research_matches_signals_and_peer_rank_bounds():
    root = project_root()
    bundle = load_research(root)
    filings = pd.DataFrame(bundle["filings"]).set_index("accession_number").sort_index()
    signals = (
        pd.read_parquet(root / "data/processed/nlp_signals.parquet")
        .set_index("accession_number")
        .sort_index()
    )
    assert len(filings) == len(signals)
    pd.testing.assert_frame_equal(filings[signals.columns], signals, check_dtype=False)
    assert filings["word_count"].gt(0).all()
    assert filings["mentions_per_10k_words"].tolist() == pytest.approx(
        (filings["total_ai_mentions"] / filings["word_count"] * 10000).tolist()
    )
    scores = pd.read_csv(
        root / "reports/company_scores.csv", dtype={"cik": str, "accession_number": str}
    )
    peers = peer_table(scores, bundle)
    base_ranks = peers["ai_strategy_score"].rank(ascending=False, method="min")
    assert (peers["best_rank"] <= base_ranks).all()
    assert (peers["worst_rank"] >= base_ranks).all()
    assert peers["ticker"].nunique() == len(scores)
    config = load_config()
    metadata = pd.DataFrame(config["companies"])[
        ["ticker", "name", "country", "sector"]
    ]
    inputs = signals.reset_index().merge(metadata, on="ticker", validate="many_to_one")
    for name, scenario in {"baseline": config, **weight_scenarios(config)}.items():
        expected = compute_company_scores(inputs, scenario).set_index("ticker")
        expected_ranks = expected["ai_strategy_score"].rank(
            method="min", ascending=False
        )
        actual = pd.DataFrame(bundle["rank_scenarios"])
        actual = (
            actual[actual["scenario"] == name].set_index("ticker").loc[expected.index]
        )
        assert actual["rank"].tolist() == expected_ranks.tolist()
        assert actual["ai_strategy_score"].tolist() == pytest.approx(
            expected["ai_strategy_score"].tolist()
        )
    brief = research_brief(peers[peers["ticker"] == "BIDU"], bundle)
    assert "MD&A undetected" in brief
    assert "sec.gov/Archives/edgar/data/" in brief
    assert "statistical confidence" in brief


def test_fingerprint_is_portable_and_detects_stale_inputs(tmp_path):
    for name in [
        "reports/company_scores.csv",
        "reports/filings_manifest.csv",
        "configs/base.yaml",
        "configs/universe.csv",
    ]:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"a,b\r\n1,2\r\n")
    signals = tmp_path / "data/processed/nlp_signals.parquet"
    signals.parent.mkdir(parents=True)
    signals.write_bytes(b"fixture")
    before = input_fingerprint(tmp_path)
    (tmp_path / "reports/company_scores.csv").write_bytes(b"a,b\n1,2\n")
    assert input_fingerprint(tmp_path) == before
    signals.write_bytes(b"changed")
    assert input_fingerprint(tmp_path) != before


def test_brief_includes_saved_excerpts_for_selected_issuers_only():
    root = project_root()
    bundle = load_research(root)
    scores = pd.read_csv(
        root / "reports/company_scores.csv",
        dtype={"cik": str, "accession_number": str},
    )
    peers = peer_table(scores, bundle)
    filing = next(
        row for row in bundle["filings"] if row["ticker"] == "MSFT" and row["excerpts"]
    )
    excerpt = {
        **filing,
        **filing["excerpts"][0],
        "text": "A source excerpt with [brackets].",
    }
    outside_comparison = {**excerpt, "ticker": "SAP", "text": "Outside the comparison."}
    brief = research_brief(
        peers[peers["ticker"] == "MSFT"], bundle, (excerpt, outside_comparison)
    )
    assert r"> A source excerpt with \[brackets\]." in brief
    assert (
        f"[SEC accession {filing['accession_number']}]({filing['source_url']})" in brief
    )
    assert "Outside the comparison." not in brief
