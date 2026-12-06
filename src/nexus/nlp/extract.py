"""Extract AI-relevant sections and signals from SEC filing text.

We count AI mentions across annual filings and locate form-specific sections:

- **Item 1 (Business)** — what the company says it does with AI
- **Item 1A (Risk Factors)** — AI-related risks disclosed
- **Item 7 (MD&A)** — management discussion of AI investment
- **20-F Items 3, 4 and 5** — key information, business and operating review
- **40-F** — whole-document counts only

The output is a per-filing signal table: mention counts, context snippets,
and section-level flags that feed into the composite score.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pandas as pd


# Headings can contain spaces inside words after EDGAR HTML is stripped.
# Only title text is matched loosely. Mention counting uses the original text.
def _title_pattern(title: str) -> str:
    return r"\s+".join(r"\s*".join(map(re.escape, word)) for word in title.split())


_FORM_HEADINGS = {
    "10-K": {
        "1": ["business"],
        "1a": ["risk factors"],
        "1b": ["unresolved staff comments"],
        "1c": ["cybersecurity"],
        "2": ["properties"],
        "7": ["management", "md&a"],
        "7a": ["quantitative"],
        "8": ["financial statements"],
    },
    "20-F": {
        "3": ["key information"],
        "4": ["information on the company"],
        "4a": ["unresolved staff comments"],
        "5": ["operating and financial review"],
        "6": ["directors"],
    },
}
_SECTION_BOUNDS = {
    "10-K": {
        "item 1": ("1", {"1a", "1b", "1c", "2"}),
        "item 1a": ("1a", {"1b", "1c", "2"}),
        "item 7": ("7", {"7a", "8"}),
    },
    "20-F": {
        "item 1": ("4", {"4a", "5"}),
        "item 1a": ("3", {"4"}),
        "item 7": ("5", {"6"}),
    },
}


def _find_sections(text: str, form: str = "10-K") -> dict[str, str]:
    """Keep bounded section bodies with a form-specific opening and closing title."""
    if form not in _FORM_HEADINGS:
        return {}
    events = []
    for number, titles in _FORM_HEADINGS[form].items():
        alternatives = "|".join(_title_pattern(title) for title in titles)
        pattern = rf"\bi\s*t\s*e\s*m\s+{number}\b[. :\s]*(?:{alternatives})"
        for match in re.finditer(pattern, text, re.IGNORECASE):
            # Quoted references and phrases such as "as defined in Item 7"
            # also contain the full title, but do not delimit a section.
            prefix = text[max(0, match.start() - 45) : match.start()].rstrip()
            if re.search(
                r'(?:["“‘]|\b(?:in|under|see|of|and|through|to|this|within))$',
                prefix,
                re.IGNORECASE,
            ):
                continue
            events.append((match.start(), number))
    events.sort()

    sections = {}
    for key, (opening, closings) in _SECTION_BOUNDS[form].items():
        start = None
        for pos, number in events:
            if number == opening:
                start = pos
            elif start is not None and number in closings:
                body = text[start:pos]
                # The same title pair often appears in the contents.
                if len(body) > len(sections.get(key, "")):
                    sections[key] = body
                start = None
    return sections


def _keyword_pattern(keyword: str) -> str:
    """Word-boundary pattern for a keyword, allowing simple plurals.

    Substring matching would count "ai" inside "said" or "aid", so short
    keywords need boundaries. The optional plural keeps "LLMs" and "models"
    working without a separate dictionary entry.
    """
    return r"\b" + re.escape(keyword) + r"(?:s|es)?\b"


def count_ai_mentions(text: str, keywords: list[str]) -> int:
    """Count AI keyword mentions, merging overlapping matches.

    A phrase like "generative AI" matches both "generative ai" and "ai". We
    count the union of matched spans so one phrase contributes one mention,
    while distinct phrases in the same sentence still count separately.
    """
    lower = text.lower()
    spans: list[tuple[int, int]] = []
    for kw in keywords:
        if kw.lower() not in lower:
            continue
        for match in re.finditer(_keyword_pattern(kw.lower()), lower):
            spans.append((match.start(), match.end()))
    if not spans:
        return 0

    spans.sort()
    merged = 1
    current_end = spans[0][1]
    for start, end in spans[1:]:
        if start >= current_end:
            merged += 1
            current_end = end
        else:
            current_end = max(current_end, end)
    return merged


def extract_context_snippets(
    text: str, keywords: list[str], window: int = 300, max_snippets: int = 10
) -> list[str]:
    """Extract surrounding context around each AI keyword mention."""
    lower = text.lower()
    snippets: list[str] = []
    for kw in keywords:
        if kw.lower() not in lower:
            continue
        for m in re.finditer(_keyword_pattern(kw.lower()), lower):
            start = max(0, m.start() - window)
            end = min(len(text), m.end() + window)
            snippets.append(text[start:end])
            if len(snippets) >= max_snippets:
                return snippets
    return snippets


def analyze_filing(
    text: str, config: dict[str, Any], form: str = "10-K"
) -> dict[str, Any]:
    """Analyze a single filing for AI signals.

    Returns a dict with mention counts, section flags, and context.
    """
    nlp_cfg = config["nlp"]
    keywords = nlp_cfg["ai_keywords"]

    sections = _find_sections(text, form)

    total_mentions = count_ai_mentions(text, keywords)
    section_mentions: dict[str, int] = {}
    for sec_name, sec_text in sections.items():
        section_mentions[sec_name] = count_ai_mentions(sec_text, keywords)

    snippets = extract_context_snippets(
        text, keywords, window=nlp_cfg["min_context_chars"], max_snippets=5
    )

    # Investment intensity signal: mentions of investment/spend near AI keywords
    investment_patterns = [
        r"\binvest\w*\s+in\s+ai\b",
        r"\bai\b[\w\s-]{0,20}\binvest(?:ment|ments|ing)?\b",
        r"\bspend\w*\s+on\s+ai\b",
        r"\bai\b[\w\s-]{0,20}\bspend(?:ing)?\b",
        r"\bai\b[\w\s-]{0,20}\bbudget\b",
        r"\bai\b[\w\s-]{0,20}\binitiative(?:s)?\b",
    ]
    lower = text.lower()
    investment_mentions = sum(
        len(re.findall(pat, lower)) for pat in investment_patterns
    )

    # Governance signal
    governance_patterns = [
        r"\bai\b[\w\s-]{0,20}\bgovernance\b",
        r"\bai\b[\w\s-]{0,20}\bethics\b",
        r"\bai\b[\w\s-]{0,20}\bcommittee\b",
        r"\bresponsible\s+ai\b",
        r"\bai\b[\w\s-]{0,20}\boversight\b",
    ]
    governance_mentions = sum(
        len(re.findall(pat, lower)) for pat in governance_patterns
    )

    return {
        "total_ai_mentions": total_mentions,
        "investment_mentions": investment_mentions,
        "governance_mentions": governance_mentions,
        "section_mentions": section_mentions,
        "snippets": snippets,
        "has_business_section": "item 1" in sections,
        "has_risk_section": "item 1a" in sections,
        "has_mdna_section": "item 7" in sections,
    }


def run_nlp_analysis(
    filings_df: pd.DataFrame, config: dict[str, Any], output_dir: Path
) -> pd.DataFrame:
    """Run NLP analysis on all filings. Returns a per-filing signal DataFrame."""
    output_dir.mkdir(parents=True, exist_ok=True)

    records: list[dict[str, Any]] = []
    for _, row in filings_df.iterrows():
        doc_path = Path(row["document_path"])
        if not doc_path.exists():
            continue
        text = doc_path.read_text(encoding="utf-8", errors="ignore")
        analysis = analyze_filing(text, config, row["form"])

        record = {
            "ticker": row["ticker"],
            "cik": row["cik"],
            "form": row["form"],
            "filing_date": row["filing_date"],
            "year": row["year"],
            "accession_number": row["accession_number"],
            "text_length": row["text_length"],
            "total_ai_mentions": analysis["total_ai_mentions"],
            "investment_mentions": analysis["investment_mentions"],
            "governance_mentions": analysis["governance_mentions"],
            "has_business_section": analysis["has_business_section"],
            "has_risk_section": analysis["has_risk_section"],
            "has_mdna_section": analysis["has_mdna_section"],
            "item1_mentions": analysis["section_mentions"].get("item 1", 0),
            "item1a_mentions": analysis["section_mentions"].get("item 1a", 0),
            "item7_mentions": analysis["section_mentions"].get("item 7", 0),
            "snippet_count": len(analysis["snippets"]),
        }
        records.append(record)

    result = pd.DataFrame(records)
    result.to_parquet(output_dir / "nlp_signals.parquet", index=False)
    return result
