"""Validation checks for the Nexus AI Strategy Score.

Produces ``reports/validation_report.json`` and ``reports/validation_summary.md``.

The checks answer three questions a careful reader should ask:

1. **Construct validity** — does the score track the thing it claims to measure?
2. **Weight sensitivity** — how much does the ranking change under alternative
   weightings?
3. **Coverage and data quality** — how many filings, how much text, and which
   companies are ineligible?
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import pandas as pd
from scipy.stats import spearmanr

from nexus.config import load_config, project_root
from nexus.scoring.capital import build_capital_view, capital_summary
from nexus.scoring.composite import compute_company_scores
from nexus.scoring.sensitivity import weight_scenarios


def _rank_correlation(a: pd.Series, b: pd.Series) -> float:
    """Spearman rank correlation between two score vectors."""
    rho, _ = spearmanr(a, b)
    return float(rho)


def load_inputs(
    root: Path, config_path: str = "configs/base.yaml"
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    signals = pd.read_parquet(root / "data" / "processed" / "nlp_signals.parquet")
    manifest_json = root / "data" / "raw" / "filings_manifest.json"
    manifest_csv = root / "reports" / "filings_manifest.csv"
    if manifest_json.exists():
        raw = json.loads(manifest_json.read_text())
        filings = pd.DataFrame(raw["filings"])
    elif manifest_csv.exists():
        # A fresh clone has the committed manifest but not the raw download.
        filings = pd.read_csv(manifest_csv)
    else:
        raise SystemExit(
            "No filing manifest found. Run scripts/download_data.py first."
        )
    config = load_config(config_path)

    companies = pd.DataFrame(config["companies"])[
        ["ticker", "name", "country", "sector"]
    ]
    signals = signals.merge(companies, on="ticker", how="left")
    return signals, filings, config


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="configs/base.yaml")
    args = parser.parse_args()

    root = project_root()
    signals, filings, config = load_inputs(root, args.config)

    baseline = compute_company_scores(signals, config)
    baseline_scores = baseline.set_index("ticker")["ai_strategy_score"]
    retained = baseline_scores.sort_index().sample(frac=0.9, random_state=42).index
    reduced = compute_company_scores(signals[signals["ticker"].isin(retained)], config)
    reduced_scores = reduced.set_index("ticker")["ai_strategy_score"]
    universe_rho = _rank_correlation(
        baseline_scores.loc[reduced_scores.index], reduced_scores
    )

    # --- Weight sensitivity -------------------------------------------------
    alternatives = weight_scenarios(config)
    sensitivity: dict[str, float] = {}
    for name, alt_config in alternatives.items():
        alt = compute_company_scores(signals, alt_config).set_index("ticker")[
            "ai_strategy_score"
        ]
        aligned = pd.concat([baseline_scores, alt], axis=1, join="inner")
        sensitivity[name] = _rank_correlation(aligned.iloc[:, 0], aligned.iloc[:, 1])

    # --- Construct checks ---------------------------------------------------
    latest = signals.sort_values("filing_date").groupby("ticker").tail(1)
    construct = latest.merge(
        baseline_scores.rename("score"), left_on="ticker", right_index=True
    )

    construct_checks = {
        "spearman_score_vs_total_mentions": _rank_correlation(
            construct["score"], construct["total_ai_mentions"]
        ),
        "spearman_score_vs_investment_mentions": _rank_correlation(
            construct["score"], construct["investment_mentions"]
        ),
        "spearman_score_vs_governance_mentions": _rank_correlation(
            construct["score"], construct["governance_mentions"]
        ),
        "spearman_disclosure_vs_item7_mentions": _rank_correlation(
            construct["total_ai_mentions"], construct["item7_mentions"]
        ),
    }

    # --- Coverage -----------------------------------------------------------
    coverage = {
        "n_companies_configured": len(config["companies"]),
        "n_companies_with_filings": int(filings["ticker"].nunique()),
        "uncovered_tickers": sorted(
            {c["ticker"] for c in config["companies"]} - set(filings["ticker"])
        ),
        "n_companies_scored": int(baseline["ticker"].nunique()),
        "n_filings_analyzed": len(signals),
        "n_filings_in_manifest": len(filings),
        "n_eligible_companies": int(baseline["eligible"].sum()),
        "n_ineligible_companies": int((~baseline["eligible"]).sum()),
        "total_characters_analyzed": int(signals["text_length"].sum()),
        "median_characters_per_filing": int(signals["text_length"].median()),
        "median_filings_per_company": float(filings.groupby("ticker").size().median()),
        "forms": {
            str(form): int(count)
            for form, count in filings["form"].value_counts().sort_index().items()
        },
        "filing_years": {
            str(year): int(count)
            for year, count in filings["year"].value_counts().sort_index().items()
        },
        "countries": sorted(baseline["country"].unique().tolist()),
        "sectors": sorted(baseline["sector"].unique().tolist()),
    }

    # --- Capital versus disclosure -----------------------------------------
    reports_dir = root / "reports"
    financials_path = reports_dir / "company_financials.csv"
    capital = None
    if financials_path.exists():
        financials = pd.read_csv(financials_path)
        capital_view = build_capital_view(baseline, financials)
        capital = capital_summary(capital_view)

    # --- Form asymmetry -----------------------------------------------------
    form_asymmetry = []
    for form, group in signals.groupby("form"):
        form_asymmetry.append(
            {
                "form": str(form),
                "filings": len(group),
                "item7_detection_rate": float(group["has_mdna_section"].mean()),
                "item7_ai_mention_rate": float(group["item7_mentions"].gt(0).mean()),
                "median_item7_mentions": float(group["item7_mentions"].median()),
            }
        )

    # --- Top/bottom for manual review --------------------------------------
    top = baseline.head(10)[["ticker", "name", "country", "ai_strategy_score"]]
    bottom = baseline.tail(10)[["ticker", "name", "country", "ai_strategy_score"]]

    report = {
        "coverage": coverage,
        "universe_sensitivity_spearman": universe_rho,
        "form_asymmetry": form_asymmetry,
        "weight_sensitivity_spearman": sensitivity,
        "construct_checks_spearman": construct_checks,
        "capital_checks": capital,
        "top_10": top.to_dict(orient="records"),
        "bottom_10": bottom.to_dict(orient="records"),
    }

    reports_dir.mkdir(parents=True, exist_ok=True)
    (reports_dir / "validation_report.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )

    lines = [
        "# Nexus validation summary",
        "",
        "Generated by `scripts/validate.py` from the current pipeline outputs.",
        "",
        "## Coverage",
        "",
        f"- Companies configured: **{coverage['n_companies_configured']}**",
        f"- Companies with at least one filing: **{coverage['n_companies_with_filings']}**",
        f"- Uncovered tickers: **{', '.join(coverage['uncovered_tickers']) or 'none'}**",
        f"- Companies scored: **{coverage['n_companies_scored']}**",
        f"- Filings analyzed: **{coverage['n_filings_analyzed']}**",
        f"- Median filings per company: **{coverage['median_filings_per_company']:.0f}**",
        f"- Forms: **{coverage['forms']}**",
        f"- Filing years: **{coverage['filing_years']}**",
        f"- Eligible companies (>= threshold AI mentions): **{coverage['n_eligible_companies']}**",
        f"- Total characters analyzed: **{coverage['total_characters_analyzed']:,}**",
        f"- Median characters per filing: **{coverage['median_characters_per_filing']:,}**",
        "",
        "## Form asymmetry",
        "",
        "| Form | Filings | MD&A section detected | MD&A with AI mentions | Median MD&A mentions |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for row in form_asymmetry:
        lines.append(
            f"| {row['form']} | {row['filings']} | "
            f"{row['item7_detection_rate']:.1%} | {row['item7_ai_mention_rate']:.1%} | "
            f"{row['median_item7_mentions']:.0f} |"
        )

    lines += [
        "",
        "## Weight sensitivity (Spearman rank correlation vs baseline)",
        "",
        "| Alternative weighting | Rank correlation |",
        "| --- | --- |",
    ]
    for name, value in sensitivity.items():
        lines.append(f"| {name} | {value:.3f} |")

    lines += [
        "",
        "## Sensitivity to universe changes",
        "",
        (
            f"Retaining {len(retained)} companies (random seed 42) gave a rank correlation of "
            f"{universe_rho:.3f} on overlapping companies."
        ),
        "",
        "## Construct checks (Spearman rank correlation)",
        "",
        "| Relationship | Correlation |",
        "| --- | --- |",
    ]
    for name, value in construct_checks.items():
        lines.append(f"| {name} | {value:.3f} |")

    if capital:
        lines += [
            "",
            "## Capital versus disclosure",
            "",
            (
                f"- Eligible companies with capital data: **{capital['companies_with_capital']} "
                f"of {capital['companies_eligible']}** "
                f"({capital['coverage']:.1%})"
            ),
            f"- R&D facts available: **{capital['rnd_available']}**",
            f"- Capex facts available: **{capital['capex_available']}**",
            (
                "- Spearman rank correlation between AI score and capital rank: "
                f"**{capital['spearman_score_vs_capital']:.3f}** "
                f"(p = {capital['spearman_p_value']:.3f})"
            ),
            "",
            "| Quadrant | Companies | Median score | Median R&D intensity | Median capex intensity |",
            "| --- | ---: | ---: | ---: | ---: |",
        ]
        for label, row in capital["quadrants"].items():
            rnd = (
                f"{row['median_rnd_intensity']:.1%}"
                if row.get("median_rnd_intensity") is not None
                else "n/a"
            )
            capex = (
                f"{row['median_capex_intensity']:.1%}"
                if row.get("median_capex_intensity") is not None
                else "n/a"
            )
            lines.append(
                f"| {label} | {row['count']} | {row['median_score']:.1f} | "
                f"{rnd} | {capex} |"
            )

        if capital["within_sector_spearman"]:
            lines += [
                "",
                "Within-sector rank correlations (sectors with at least 8 companies):",
                "",
                "| Sector | Spearman rho |",
                "| --- | ---: |",
            ]
            for sector, rho in capital["within_sector_spearman"].items():
                lines.append(f"| {sector} | {rho:.3f} |")

        lines += [
            "",
            (
                "R&D and capex are **total company** figures from SEC XBRL, not "
                "AI-specific spend. A near-zero global correlation means the "
                "disclosure score and capital intensity are different axes; it "
                "does not mean AI investment is absent."
            ),
        ]

    lines += [
        "",
        "## Manual review set",
        "",
        "### Top 10",
        "",
        "| Ticker | Company | Country | Score |",
        "| --- | --- | --- | --- |",
    ]
    for row in report["top_10"]:
        lines.append(
            f"| {row['ticker']} | {row['name']} | {row['country']} | "
            f"{row['ai_strategy_score']:.1f} |"
        )
    lines += [
        "",
        "### Bottom 10",
        "",
        "| Ticker | Company | Country | Score |",
        "| --- | --- | --- | --- |",
    ]
    for row in report["bottom_10"]:
        lines.append(
            f"| {row['ticker']} | {row['name']} | {row['country']} | "
            f"{row['ai_strategy_score']:.1f} |"
        )

    (reports_dir / "validation_summary.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    print(f"Wrote {reports_dir / 'validation_report.json'}")
    print(f"Wrote {reports_dir / 'validation_summary.md'}")
    print(json.dumps(coverage, indent=2))


if __name__ == "__main__":
    main()
