"""Pure, testable analytics for the Nexus cockpit.

Nothing in this module imports Streamlit. The dashboard turns these tables into
charts and cards, and the unit tests exercise the same functions.
"""

from __future__ import annotations

import math
import re
from typing import Any

import pandas as pd

SIGNAL_ORDER: tuple[str, ...] = (
    "disclosure_score",
    "investment_score",
    "mdna_score",
    "governance_score",
)

SIGNAL_LABELS: dict[str, str] = {
    "disclosure_score": "Disclosure depth",
    "investment_score": "Investment intensity",
    "mdna_score": "MD&A emphasis",
    "governance_score": "Governance mention",
}

SIGNAL_SHORT: dict[str, str] = {
    "disclosure_score": "Disclosure",
    "investment_score": "Investment",
    "mdna_score": "MD&A",
    "governance_score": "Governance",
}

# Configured weights before the patent signal is removed. They are normalized
# again inside weight_frame(), which reproduces the published 44.4/27.8/16.7/11.1.
BASE_WEIGHTS: dict[str, float] = {
    "disclosure_score": 0.40,
    "investment_score": 0.25,
    "mdna_score": 0.15,
    "governance_score": 0.10,
}

_ALIASES = {
    "disclosure": "disclosure_score",
    "investment": "investment_score",
    "mdna": "mdna_score",
    "governance": "governance_score",
}


def weight_frame(weights: dict[str, float] | None = None) -> pd.DataFrame:
    """Return active signals with normalized weights.

    ``weights`` may use short names (``disclosure``) or score columns
    (``disclosure_score``). Missing keys fall back to the configured baseline.
    All weights must be finite and at least one must be positive.
    """
    values = dict(BASE_WEIGHTS)
    if weights:
        for key, value in weights.items():
            column = _ALIASES.get(key, key)
            if column not in values:
                raise ValueError(f"Unknown signal weight: {key}")
            numeric = float(value)
            if not math.isfinite(numeric):
                raise ValueError(f"Signal weight must be finite: {key}")
            values[column] = max(numeric, 0.0)
    total = sum(values.values())
    if total <= 0:
        raise ValueError("At least one signal weight must be positive.")
    rows = [
        {
            "column": column,
            "signal": SIGNAL_LABELS[column],
            "short": SIGNAL_SHORT[column],
            "weight": values[column] / total,
        }
        for column in SIGNAL_ORDER
    ]
    return pd.DataFrame(rows)


def score_contributions(
    row: pd.Series, weights: dict[str, float] | None = None
) -> pd.DataFrame:
    """Decompose one company's score into weighted signal points."""
    frame = weight_frame(weights)
    normalized = []
    for column in frame["column"]:
        value = row.get(column, 0.0)
        normalized.append(0.0 if pd.isna(value) else float(value))
    frame["normalized"] = normalized
    frame["points"] = 100.0 * frame["weight"] * frame["normalized"]
    return frame


def scenario_scores(
    scores: pd.DataFrame,
    weights: dict[str, float] | None = None,
    score_column: str = "ai_strategy_score",
) -> pd.DataFrame:
    """Recompute scores and ranks under an alternative weighting.

    Positive ``rank_change`` means the company moved up. Ranks are computed
    across every row supplied, so filter for display only after calling this.
    """
    if score_column not in scores.columns:
        raise KeyError(f"Missing score column: {score_column}")
    frame = scores.copy()
    frame["base_rank"] = (
        frame[score_column].rank(ascending=False, method="min").astype(int)
    )
    weights_frame = weight_frame(weights)
    weighted = pd.Series(0.0, index=frame.index, dtype="float64")
    for _, signal in weights_frame.iterrows():
        column = signal["column"]
        values = pd.to_numeric(frame[column], errors="coerce").fillna(0.0)
        weighted = weighted + values * float(signal["weight"])
    frame["scenario_score"] = 100.0 * weighted
    frame["scenario_rank"] = (
        frame["scenario_score"].rank(ascending=False, method="min").astype(int)
    )
    frame["rank_change"] = frame["base_rank"] - frame["scenario_rank"]
    frame["score_change"] = frame["scenario_score"] - frame[score_column]
    return frame


def filter_scores(
    scores: pd.DataFrame,
    countries: list[str] | tuple[str, ...] | None = None,
    sectors: list[str] | tuple[str, ...] | None = None,
    query: str = "",
    eligible_only: bool = False,
) -> pd.DataFrame:
    """Apply the cockpit's standard universe filters."""
    frame = scores
    if eligible_only and "eligible" in frame.columns:
        frame = frame[frame["eligible"].fillna(False).astype(bool)]
    if countries:
        frame = frame[frame["country"].isin(countries)]
    if sectors:
        frame = frame[frame["sector"].isin(sectors)]
    needle = query.strip().lower()
    if needle:
        match = frame["ticker"].str.lower().str.contains(needle, regex=False)
        match = match | frame["name"].str.lower().str.contains(needle, regex=False)
        frame = frame[match]
    return frame.copy()


def company_trend(signals: pd.DataFrame, ticker: str) -> pd.DataFrame:
    """Build one company's year-by-year AI disclosure series.

    Mentions are combined and divided by combined characters, so duplicate
    annual filings in the same year do not double-count length.
    """
    empty = pd.DataFrame(
        columns=[
            "year",
            "filings",
            "mentions",
            "characters",
            "density",
            "investment_mentions",
            "governance_mentions",
        ]
    )
    if signals.empty or "ticker" not in signals.columns:
        return empty
    frame = signals[signals["ticker"] == ticker].copy()
    if frame.empty:
        return empty
    aggregations: dict[str, tuple[str, str]] = {
        "mentions": ("total_ai_mentions", "sum"),
        "characters": ("text_length", "sum"),
    }
    if "accession_number" in frame.columns:
        aggregations["filings"] = ("accession_number", "nunique")
    if "investment_mentions" in frame.columns:
        aggregations["investment_mentions"] = ("investment_mentions", "sum")
    if "governance_mentions" in frame.columns:
        aggregations["governance_mentions"] = ("governance_mentions", "sum")
    grouped = frame.groupby("year", as_index=False).agg(**aggregations)
    if "filings" not in grouped.columns:
        grouped["filings"] = 1
    grouped["density"] = grouped["mentions"] / grouped["characters"].replace(0, pd.NA)
    grouped["density"] = grouped["density"].fillna(0.0) * 100_000
    return grouped.sort_values("year").reset_index(drop=True)


def sec_filing_url(cik: Any, accession: Any) -> str | None:
    """Build the SEC filing index URL from a CIK and accession number."""
    if pd.isna(cik) or pd.isna(accession):
        return None
    digits = str(accession).replace("-", "").strip()
    if not re.fullmatch(r"\d{18}", digits):
        return None
    dashed = f"{digits[:10]}-{digits[10:12]}-{digits[12:]}"
    try:
        cik_number = int(str(cik).strip())
    except (TypeError, ValueError):
        return None
    return (
        "https://www.sec.gov/Archives/edgar/data/"
        f"{cik_number}/{digits}/{dashed}-index.htm"
    )


def peer_frame(scores: pd.DataFrame, row: pd.Series, limit: int = 9) -> pd.DataFrame:
    """Return a company's sector peers, always including the company itself."""
    peers = scores[scores["sector"] == row["sector"]].copy()
    peers = peers.sort_values("ai_strategy_score", ascending=False)
    top = peers.head(limit)
    if row["ticker"] not in set(top["ticker"]):
        top = pd.concat([top, peers[peers["ticker"] == row["ticker"]]])
        top = top.drop_duplicates(subset=["ticker"])
    top["is_selected"] = top["ticker"] == row["ticker"]
    return top.sort_values("ai_strategy_score")


def quality_notes(row: pd.Series, capital_row: pd.Series | None = None) -> list[str]:
    """Plain-language caveats for one company's published result."""
    notes: list[str] = []
    if "eligible" in row.index and not bool(row["eligible"]):
        notes.append(
            "Below the minimum AI-mention threshold. The score is reported but "
            "the company is excluded from eligible-company views."
        )
    if "has_mdna_section" in row.index and not bool(row["has_mdna_section"]):
        notes.append(
            "MD&A boundaries were not detected in the latest filing, so that "
            "signal contributes zero."
        )
    form = str(row.get("form", ""))
    if form in {"20-F", "40-F"}:
        notes.append(
            f"{form} issuers use a different filing structure; section detection "
            "is less complete than for 10-K filers."
        )
    has_capital = bool(capital_row is not None and capital_row.get("has_capital_data"))
    if not has_capital:
        notes.append(
            "No usable XBRL revenue and intensity facts. The company is excluded "
            "from the capital view rather than scored as zero."
        )
    return notes


def latest_filing_excerpts(
    bundle: dict[str, Any], ticker: str, limit: int = 3
) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    """Return the latest bundled filing and its first excerpts for a ticker."""
    rows = [
        filing for filing in bundle.get("filings", []) if filing["ticker"] == ticker
    ]
    if not rows:
        return None, []
    latest = max(rows, key=lambda filing: filing["filing_date"])
    return latest, list(latest.get("excerpts", []))[:limit]


def _md(value: Any) -> str:
    """Escape a value for a Markdown table cell."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "n/a"
    return str(value).replace("|", "\\|").replace("\n", " ")


def _pct(value: Any) -> str:
    if value is None or pd.isna(value):
        return "n/a"
    return f"{float(value) * 100:.1f}%"


def _num(value: Any, digits: int = 1, suffix: str = "") -> str:
    if value is None or pd.isna(value):
        return "n/a"
    return f"{float(value):.{digits}f}{suffix}"


def company_brief(
    row: pd.Series,
    scores: pd.DataFrame,
    capital_row: pd.Series | None = None,
    trajectory_row: pd.Series | None = None,
    excerpts: list[dict[str, Any]] | None = None,
    weights: dict[str, float] | None = None,
) -> str:
    """Build a source-linked Markdown brief for one company."""
    ticker = row["ticker"]
    global_rank = int(
        (scores["ai_strategy_score"] > row["ai_strategy_score"]).sum() + 1
    )
    sector_peers = scores[scores["sector"] == row["sector"]]
    sector_rank = int(
        (sector_peers["ai_strategy_score"] > row["ai_strategy_score"]).sum() + 1
    )
    contributions = score_contributions(row, weights)
    total_points = contributions["points"].sum()
    source = sec_filing_url(row.get("cik"), row.get("accession_number"))

    lines = [
        f"# {row['name']} ({ticker})",
        "",
        (
            f"*{row['sector']} · {row['country']} · Form {row['form']} filed "
            f"{row['filing_date']}*"
        ),
        "",
        "## AI Strategy Score",
        "",
        (
            f"**{row['ai_strategy_score']:.1f} / 100** · global position "
            f"{global_rank} of {len(scores)} · sector position {sector_rank} of "
            f"{len(sector_peers)}"
        ),
        "",
        "| Signal | Weight | Normalized (0–1) | Points |",
        "| --- | ---: | ---: | ---: |",
    ]
    for _, signal in contributions.iterrows():
        lines.append(
            f"| {signal['signal']} | {signal['weight'] * 100:.1f}% | "
            f"{signal['normalized']:.3f} | {signal['points']:.1f} |"
        )
    lines.append(f"| **Composite** | **100.0%** |  | **{total_points:.1f}** |")
    lines.append("")

    if capital_row is not None and bool(capital_row.get("has_capital_data")):
        lines.extend(
            [
                "## Capital capacity (total-company proxies)",
                "",
                f"- Reporting currency: {_md(capital_row.get('fin_currency'))}",
                f"- Revenue: {_num(capital_row.get('fin_revenue_billions'), suffix='B')}",
                f"- R&D / revenue: {_pct(capital_row.get('fin_rnd_intensity'))}",
                f"- Capex / revenue: {_pct(capital_row.get('fin_capex_intensity'))}",
                f"- Capital rank: {_num(capital_row.get('capital_rank'), 2)}",
                f"- Quadrant: {_md(capital_row.get('quadrant'))}",
                "",
                "R&D and capex are total-company figures, not AI-specific spend.",
                "",
            ]
        )
    else:
        lines.extend(
            [
                "## Capital capacity",
                "",
                (
                    "No usable SEC XBRL revenue and intensity facts; this company is "
                    "excluded from the capital view rather than scored as zero."
                ),
                "",
            ]
        )

    if trajectory_row is not None:
        lines.extend(
            [
                "## Disclosure trajectory",
                "",
                (
                    f"- First observed year: {int(trajectory_row['first_year'])} at "
                    f"{trajectory_row['first_mentions_per_100k']:.1f} mentions per "
                    "100,000 characters"
                ),
                (
                    f"- Last observed year: {int(trajectory_row['last_year'])} at "
                    f"{trajectory_row['last_mentions_per_100k']:.1f} mentions per "
                    "100,000 characters"
                ),
                (
                    f"- Change: {trajectory_row['delta']:+.1f} per 100,000 characters "
                    f"across {int(trajectory_row['n_years'])} filing years"
                ),
                "",
            ]
        )

    lines.extend(
        [
            "## Sector context",
            "",
            "| Company | Score |",
            "| --- | ---: |",
        ]
    )
    for _, peer in (
        peer_frame(scores, row, limit=6)
        .sort_values("ai_strategy_score", ascending=False)
        .iterrows()
    ):
        marker = " **←**" if peer["ticker"] == ticker else ""
        lines.append(
            f"| {_md(peer['ticker'])} | {peer['ai_strategy_score']:.1f}{marker} |"
        )
    lines.append("")

    if excerpts:
        lines.extend(["## Filing evidence", ""])
        for excerpt in excerpts:
            text = " ".join(str(excerpt.get("text", "")).split())
            lines.append(f"> {text}")
            lines.append("")
            if source:
                lines.append(
                    f"Source: [{row['form']} filed {row['filing_date']}]({source}), "
                    f"characters {excerpt.get('start')}–{excerpt.get('end')}."
                )
                lines.append("")
    elif source:
        lines.extend(
            [
                "## Filing evidence",
                "",
                f"[Read the original {row['form']}]({source}).",
                "",
            ]
        )

    lines.extend(
        [
            "## How to read this",
            "",
            (
                "The score measures **disclosed AI strategy** in annual filings, not "
                "deployed capability or financial return. Signals are min-max "
                "normalized within the sample and weighted; the score is relative to "
                "the 170-company universe. Patent output is excluded until a public "
                "dataset is integrated. R&D and capex are capacity proxies."
            ),
            "",
            (
                "Generated by Nexus from committed pipeline artifacts. "
                "Not investment advice."
            ),
            "",
        ]
    )
    return "\n".join(lines)
