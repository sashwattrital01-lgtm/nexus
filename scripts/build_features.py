"""Run NLP analysis on downloaded filings and build the signal table."""

from __future__ import annotations

import argparse

import pandas as pd

from nexus.config import load_config, project_root
from nexus.nlp.extract import run_nlp_analysis


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default=None)
    args = parser.parse_args()

    config = load_config(args.config)
    root = project_root()
    raw_dir = root / config["raw_dir"]
    processed_dir = root / config["data_dir"]
    processed_dir.mkdir(parents=True, exist_ok=True)

    manifest_path = raw_dir / "filings_manifest.parquet"
    if not manifest_path.exists():
        raise SystemExit(
            "No filings manifest found. Run scripts/download_data.py first."
        )

    filings = pd.read_parquet(manifest_path)
    print(f"Analyzing {len(filings)} filings for AI signals...")

    signals = run_nlp_analysis(filings, config, processed_dir)
    print(
        f"Saved {len(signals)} signal rows -> {processed_dir / 'nlp_signals.parquet'}"
    )


if __name__ == "__main__":
    main()
