"""Build the capital-versus-disclosure view.

Usage:
    $env:PYTHONPATH='src'
    python scripts/build_capital.py
"""

from __future__ import annotations

import argparse
import json

import pandas as pd

from nexus.config import load_config, project_root
from nexus.scoring.capital import build_capital_view, capital_summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="configs/base.yaml")
    args = parser.parse_args()

    config = load_config(args.config)
    root = project_root()
    reports = root / config.get("output_dir", "reports")

    scores = pd.read_csv(reports / "company_scores.csv")
    fin_path = reports / "company_financials.csv"
    if not fin_path.exists():
        raise SystemExit(
            "Missing reports/company_financials.csv. "
            "Run scripts/build_financials.py first."
        )
    financials = pd.read_csv(fin_path)

    view = build_capital_view(scores, financials)
    summary = capital_summary(view)

    columns = [
        "ticker",
        "name",
        "country",
        "sector",
        "ai_strategy_score",
        "score_percentile_global",
        "fin_fiscal_year",
        "fin_currency",
        "fin_revenue_billions",
        "fin_rnd_intensity",
        "fin_capex_intensity",
        "rnd_percentile",
        "capex_percentile",
        "capital_rank",
        "disclosure_gap",
        "quadrant",
        "has_capital_data",
        "fin_rnd",
        "fin_capex",
        "fin_revenue_form",
        "fin_revenue_filed",
    ]
    output = view[[c for c in columns if c in view.columns]].copy()
    output.to_csv(reports / "capital_view.csv", index=False)
    (reports / "capital_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )

    print(json.dumps(summary, indent=2))
    print(f"\nWrote {reports / 'capital_view.csv'}")
    print(f"Wrote {reports / 'capital_summary.json'}")


if __name__ == "__main__":
    main()
