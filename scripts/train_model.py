"""Compute the composite AI Strategy Score and save the scorecard."""

from __future__ import annotations

import argparse

import pandas as pd

from nexus.config import load_config, project_root
from nexus.scoring.composite import run_scoring


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default=None)
    args = parser.parse_args()

    config = load_config(args.config)
    root = project_root()
    processed_dir = root / config["data_dir"]
    reports_dir = root / config["output_dir"]
    reports_dir.mkdir(parents=True, exist_ok=True)

    signals_path = processed_dir / "nlp_signals.parquet"
    if not signals_path.exists():
        raise SystemExit("No NLP signals found. Run scripts/build_features.py first.")

    signals = pd.read_parquet(signals_path)

    # Merge company metadata (drop CIK to avoid a collision with filing CIKs)
    companies = pd.DataFrame(config["companies"])[
        ["ticker", "name", "country", "sector"]
    ]
    signals = signals.merge(companies, on="ticker", how="left")

    print(f"Scoring {signals['ticker'].nunique()} companies...")
    scores = run_scoring(signals, config, reports_dir)
    print(f"Saved scorecard -> {reports_dir / 'company_scores.csv'}")

    # --- Disclosure trajectories -------------------------------------------
    # Normalize mentions by document length, then compare the first and last
    # observed year. Raw counts would treat a short wrapper filing as a
    # strategic pullback: Alibaba's 2025 20-F is 355k characters against 1.2M
    # in 2026, so raw mentions fall before rising again. Mentions per 100k
    # characters removes that artifact.
    yearly = (
        signals.groupby(["ticker", "year"], as_index=False)
        .agg(
            mentions=("total_ai_mentions", "sum"),
            chars=("text_length", "sum"),
            filings=("total_ai_mentions", "size"),
        )
        .assign(mentions_per_100k=lambda d: d["mentions"] / (d["chars"] / 100_000))
    )
    pivot = yearly.pivot(
        index="ticker", columns="year", values="mentions_per_100k"
    ).sort_index()

    records = []
    for ticker, row in pivot.iterrows():
        series = row.dropna()
        if len(series) < 2:
            continue
        first_year = int(series.index.min())
        last_year = int(series.index.max())
        first = float(series.loc[first_year])
        last = float(series.loc[last_year])
        records.append(
            {
                "ticker": ticker,
                "first_year": first_year,
                "last_year": last_year,
                "first_mentions_per_100k": first,
                "last_mentions_per_100k": last,
                "delta": last - first,
                "pct_change": ((last - first) / first * 100) if first > 0 else None,
                "n_years": len(series),
            }
        )

    trajectories = pd.DataFrame(records).merge(companies, on="ticker", how="left")
    trajectories = trajectories.sort_values("delta", ascending=False)
    trajectories.to_csv(reports_dir / "company_trajectories.csv", index=False)
    print(f"Saved trajectories -> {reports_dir / 'company_trajectories.csv'}")

    print(scores[["ticker", "ai_strategy_score", "score_percentile_global"]].head(10))


if __name__ == "__main__":
    main()
