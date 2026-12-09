"""Link AI disclosure scores to disclosed capital deployment.

Nexus measures what companies *say* about AI. This module adds the other side
of the strategy question: what do they *spend* on the inputs that make AI
possible?

The honest answer is that no public company tags "AI R&D" in its financial
statements. We therefore use two total-company proxies from SEC XBRL:

- **R&D intensity** — research and development expense / revenue
- **Capex intensity** — capital expenditure / revenue

Both are sector-relative. A bank with no R&D tag is not scored as zero; it is
left missing, and its capital rank comes from capex alone when available.
Every output states that these are *total* company inputs, not AI-specific
spend. That limitation is the point: the comparison shows whether AI rhetoric
is backed by a measurable capacity to fund it, not a precise AI budget.

The output is a company-level table with sector percentiles, a capital rank,
a disclosure-minus-capital gap, and one of four strategy quadrants.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

QUADRANT_LABELS = {
    "high-high": "Funded leaders",
    "high-low": "Disclosure-led",
    "low-high": "Capital-led, quiet",
    "low-low": "Lagging",
}

QUADRANT_ORDER = [
    "Funded leaders",
    "Disclosure-led",
    "Capital-led, quiet",
    "Lagging",
]

MIN_SECTOR_PEERS = 5
MIN_SECTOR_RHO = 8


def attach_financials(scores: pd.DataFrame, financials: pd.DataFrame) -> pd.DataFrame:
    """Join the latest financial year onto each company score row."""
    if financials.empty:
        merged = scores.copy()
        for column in (
            "fin_fiscal_year",
            "fin_currency",
            "fin_revenue",
            "fin_rnd",
            "fin_capex",
            "fin_rnd_intensity",
            "fin_capex_intensity",
            "fin_revenue_billions",
            "fin_revenue_form",
            "fin_revenue_filed",
        ):
            merged[column] = np.nan
        return merged

    keep = [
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
    fin = financials[[c for c in keep if c in financials.columns]].copy()
    fin = fin.rename(columns={c: f"fin_{c}" for c in fin.columns if c != "ticker"})
    return scores.merge(fin, on="ticker", how="left")


def _sector_percentile(frame: pd.DataFrame, column: str) -> pd.Series:
    """Percentile within sector, falling back to global for thin sectors."""
    valid = frame[column].notna()
    sector_n = frame.groupby("sector")[column].transform("count")
    sector_pct = frame.groupby("sector")[column].rank(pct=True)
    global_pct = frame[column].rank(pct=True)
    return sector_pct.where(sector_n >= MIN_SECTOR_PEERS, global_pct).where(valid)


def build_capital_view(scores: pd.DataFrame, financials: pd.DataFrame) -> pd.DataFrame:
    """Add capital ranks, quadrants and gaps to the scorecard."""
    view = attach_financials(scores, financials)
    view = view[view["eligible"]].copy()

    view["rnd_percentile"] = _sector_percentile(view, "fin_rnd_intensity")
    view["capex_percentile"] = _sector_percentile(view, "fin_capex_intensity")
    view["capital_rank"] = view[["rnd_percentile", "capex_percentile"]].mean(
        axis=1, skipna=True
    )
    view["has_capital_data"] = view["capital_rank"].notna()
    view["disclosure_gap"] = (
        view["score_percentile_global"] / 100.0 - view["capital_rank"]
    )

    scored = view[view["has_capital_data"]]
    score_cut = scored["ai_strategy_score"].median()
    high_score = view["ai_strategy_score"] >= score_cut
    high_capital = view["capital_rank"] >= 0.5
    keys = np.select(
        [
            high_score & high_capital,
            high_score & ~high_capital,
            ~high_score & high_capital,
            ~high_score & ~high_capital,
        ],
        ["high-high", "high-low", "low-high", "low-low"],
        default="low-low",
    )
    view["quadrant"] = pd.Series(keys, index=view.index).map(QUADRANT_LABELS)
    view.loc[~view["has_capital_data"], "quadrant"] = "No capital data"

    view = view.sort_values(
        ["ai_strategy_score", "capital_rank"], ascending=False
    ).reset_index(drop=True)
    return view


def capital_summary(view: pd.DataFrame) -> dict:
    """Headline facts for reports, validation and the cockpit."""
    scored = view[view["has_capital_data"]].copy()
    if scored.empty:
        return {
            "companies_eligible": len(view),
            "companies_with_capital": 0,
            "coverage": 0.0,
        }

    rho, p_value = spearmanr(scored["ai_strategy_score"], scored["capital_rank"])

    within_sector: dict[str, float] = {}
    for sector, group in scored.groupby("sector"):
        if len(group) < MIN_SECTOR_RHO:
            continue
        if group["capital_rank"].nunique() < 3:
            continue
        sector_rho, _ = spearmanr(group["ai_strategy_score"], group["capital_rank"])
        if not np.isnan(sector_rho):
            within_sector[sector] = round(float(sector_rho), 3)

    quadrants = {}
    for label in QUADRANT_ORDER:
        group = scored[scored["quadrant"] == label]
        if group.empty:
            quadrants[label] = {"count": 0}
            continue
        quadrants[label] = {
            "count": len(group),
            "median_score": round(float(group["ai_strategy_score"].median()), 2),
            "median_rnd_intensity": _round_or_none(group["fin_rnd_intensity"].median()),
            "median_capex_intensity": _round_or_none(
                group["fin_capex_intensity"].median()
            ),
            "examples": group["ticker"].head(5).tolist(),
        }

    over = scored.nlargest(5, "disclosure_gap")[
        ["ticker", "name", "ai_strategy_score", "capital_rank", "disclosure_gap"]
    ]
    under = scored.nsmallest(5, "disclosure_gap")[
        ["ticker", "name", "ai_strategy_score", "capital_rank", "disclosure_gap"]
    ]

    return {
        "companies_eligible": len(view),
        "companies_with_capital": len(scored),
        "coverage": round(len(scored) / len(view), 4),
        "score_cut": round(float(scored["ai_strategy_score"].median()), 2),
        "capital_cut": 0.5,
        "spearman_score_vs_capital": round(float(rho), 3),
        "spearman_p_value": float(f"{p_value:.3g}"),
        "within_sector_spearman": within_sector,
        "quadrants": quadrants,
        "most_disclosure_heavy": over.to_dict(orient="records"),
        "most_capital_heavy": under.to_dict(orient="records"),
        "rnd_available": int(scored["fin_rnd"].notna().sum()),
        "capex_available": int(scored["fin_capex"].notna().sum()),
        "currency_mix": (
            scored["fin_currency"].value_counts().head(8).to_dict()
            if "fin_currency" in scored
            else {}
        ),
        "caveat": (
            "R&D and capex are total company figures, not AI-specific spend. "
            "Cross-currency ratios are within-company and never converted."
        ),
    }


def _round_or_none(value: float) -> float | None:
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return None
    return round(float(value), 4)
