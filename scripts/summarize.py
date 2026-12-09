"""Print a compact JSON summary of the latest Nexus run.

Every headline number in the README and case study should come from this
script, not from manual counting. It reads only committed artifacts.
"""

from __future__ import annotations

import json
import sys

import pandas as pd

from nexus.config import load_config, project_root


def main() -> None:
    config = load_config("configs/base.yaml")
    root = project_root()
    reports = root / config["output_dir"]

    scores = pd.read_csv(reports / "company_scores.csv")
    trajectories = pd.read_csv(reports / "company_trajectories.csv")
    manifest = pd.read_csv(reports / "filings_manifest.csv")
    validation = json.loads((reports / "validation_report.json").read_text())
    capital_path = reports / "capital_summary.json"
    capital = json.loads(capital_path.read_text()) if capital_path.exists() else None

    eligible = scores[scores["eligible"]]
    china = scores[scores["country"] == "CN"]
    us = scores[scores["country"] == "US"]

    summary = {
        "companies_configured": len(config["companies"]),
        "companies_with_filings": int(manifest["ticker"].nunique()),
        "companies_scored": int(scores["ticker"].nunique()),
        "companies_eligible": int(scores["eligible"].sum()),
        "filings": len(manifest),
        "characters": int(manifest["text_length"].sum()),
        "median_characters_per_filing": int(manifest["text_length"].median()),
        "forms": manifest["form"].value_counts().to_dict(),
        "filing_years": manifest["year"].value_counts().sort_index().to_dict(),
        "countries": int(scores["country"].nunique()),
        "sectors": int(scores["sector"].nunique()),
        "median_score": round(float(scores["ai_strategy_score"].median()), 2),
        "top_10": scores.head(10)[
            ["ticker", "name", "country", "sector", "ai_strategy_score"]
        ]
        .round(2)
        .to_dict(orient="records"),
        "top_eligible": eligible.head(10)[
            ["ticker", "name", "country", "sector", "ai_strategy_score"]
        ]
        .round(2)
        .to_dict(orient="records"),
        "china_mean_score": round(float(china["ai_strategy_score"].mean()), 2),
        "us_mean_score": round(float(us["ai_strategy_score"].mean()), 2),
        "sector_means": scores.groupby("sector")["ai_strategy_score"]
        .mean()
        .round(2)
        .sort_values(ascending=False)
        .to_dict(),
        "country_means": scores.groupby("country")["ai_strategy_score"]
        .mean()
        .round(2)
        .sort_values(ascending=False)
        .to_dict(),
        "biggest_movers": trajectories.head(10)[
            ["ticker", "name", "first_year", "last_year", "delta"]
        ]
        .round(2)
        .to_dict(orient="records"),
        "min_weight_sensitivity": round(
            min(validation["weight_sensitivity_spearman"].values()), 3
        ),
        "weight_sensitivity": validation["weight_sensitivity_spearman"],
        "construct_checks": validation["construct_checks_spearman"],
        "form_asymmetry": validation.get("form_asymmetry", []),
        "capital": capital,
    }

    print(json.dumps(summary, indent=2))
    out = reports / "summary.json"
    out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\nWrote {out}", file=sys.stderr)


if __name__ == "__main__":
    main()
