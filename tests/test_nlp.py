"""Tests for AI signal extraction."""

from __future__ import annotations

from nexus.nlp.extract import (
    analyze_filing,
    count_ai_mentions,
    extract_context_snippets,
)

KEYWORDS = [
    "artificial intelligence",
    "machine learning",
    "large language model",
    "generative ai",
]


def test_count_ai_mentions_case_insensitive() -> None:
    text = "We use Artificial Intelligence and MACHINE LEARNING. AI is core."
    assert count_ai_mentions(text, KEYWORDS) == 2


def test_count_ai_mentions_merges_overlapping_phrases() -> None:
    assert count_ai_mentions("Our generative AI platform.", KEYWORDS + ["ai"]) == 1


def test_count_ai_mentions_short_keyword_needs_boundaries() -> None:
    text = "He said the aid package was paid."
    assert count_ai_mentions(text, ["ai"]) == 0


def test_count_ai_mentions_zero() -> None:
    assert count_ai_mentions("We sell shoes.", KEYWORDS) == 0


def test_extract_context_snippets() -> None:
    text = "Our machine learning platform helps customers."
    snippets = extract_context_snippets(text, ["machine learning"], window=10)
    assert len(snippets) == 1
    assert "machine learning" in snippets[0]


def test_analyze_filing_detects_sections() -> None:
    text = (
        "Item 1. Business. We invest in artificial intelligence and machine learning. "
        "Item 1A. Risk Factors. AI governance and ethics are important. "
        "Item 2. Properties. We lease our offices. "
        "Item 7. MD&A. Our AI strategy includes generative ai. "
        "Item 8. Financial Statements."
    )
    config = {"nlp": {"ai_keywords": KEYWORDS, "min_context_chars": 20}}
    result = analyze_filing(text, config)
    assert result["total_ai_mentions"] >= 3
    assert result["has_business_section"]
    assert result["has_risk_section"]
    assert result["has_mdna_section"]
    assert result["governance_mentions"] >= 1
    assert len(result["snippets"]) >= 1


def test_analyze_filing_no_ai() -> None:
    config = {"nlp": {"ai_keywords": KEYWORDS, "min_context_chars": 20}}
    result = analyze_filing("Item 1. Business. We sell shoes.", config)
    assert result["total_ai_mentions"] == 0


def test_mdna_requires_form_specific_body_and_ignores_references():
    config = {"nlp": {"ai_keywords": ["ai"], "min_context_chars": 20}}
    text = (
        "See “Item 5. Operating and Financial Review” for details. AI risk. "
        "ITEM 5. OPERATING AND FINAN CIAL REVIEW AND PROSPECTS. AI investment. "
        "As described in Item 6. Directors, we use AI. "
        "ITE M 6. DIRECTORS, SENIOR MANAGEMENT AND EMPLOYEES. AI policy."
    )
    result = analyze_filing(text, config, "20-F")
    assert result["section_mentions"]["item 7"] == 2
    assert analyze_filing(text, config, "40-F")["has_mdna_section"] is False
    quoted = "See “Item 5. Operating and Financial Review” below. AI strategy."
    assert analyze_filing(quoted, config, "20-F")["has_mdna_section"] is False


def test_running_page_headers_do_not_end_mdna():
    config = {"nlp": {"ai_keywords": ["ai"], "min_context_chars": 20}}
    text = (
        "Part II Item 7 Item 7. Management’s Discussion. AI growth. "
        'See Part II, Item 8, "Financial Statements". Part II Item 7. AI costs. '
        "Item 7A. Quantitative Disclosures. AI risk."
    )
    assert analyze_filing(text, config)["section_mentions"]["item 7"] == 2
