"""Download SEC EDGAR filings for all configured companies."""

from __future__ import annotations

import argparse
import json

from nexus.config import load_config, project_root
from nexus.data.sec_edgar import run_sec_ingestion


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default=None)
    parser.add_argument(
        "--workers",
        type=int,
        default=4,
        help="Concurrent company downloads (default: 4). Use 1 for serial.",
    )
    parser.add_argument(
        "--tickers",
        default=None,
        help="Optional comma-separated ticker subset (for resuming).",
    )
    parser.add_argument(
        "--no-manifest",
        action="store_true",
        help="Download filings but do not overwrite the manifest (for parallel runs).",
    )
    args = parser.parse_args()

    config = load_config(args.config)
    root = project_root()
    raw_dir = root / config["raw_dir"]
    raw_dir.mkdir(parents=True, exist_ok=True)

    tickers = [t.strip() for t in args.tickers.split(",")] if args.tickers else None

    print("Downloading SEC EDGAR filings...")
    filings = run_sec_ingestion(config, raw_dir, workers=args.workers, tickers=tickers)

    if args.no_manifest:
        print(f"Downloaded {len(filings)} filings (manifest not written).")
        return

    if filings.empty:
        raise SystemExit(
            "No matching filings downloaded. Existing manifests were preserved."
        )
    if tickers:
        print(
            "Subset cached. Run scripts/rebuild_manifest.py to refresh the full index."
        )
        return

    out_path = raw_dir / "filings_manifest.parquet"
    filings.to_parquet(out_path, index=False)

    manifest = {
        "n_filings": len(filings),
        "n_companies": int(filings["ticker"].nunique()) if not filings.empty else 0,
        "forms": config["sec"]["forms"],
        "years": config["sec"]["years"],
        "filings": filings.to_dict(orient="records"),
    }
    (raw_dir / "filings_manifest.json").write_text(
        json.dumps(manifest, indent=2, default=str), encoding="utf-8"
    )

    # Keep a small, shareable copy of the filing index with the committed
    # reports so a reviewer can see coverage without downloading raw filings.
    reports_dir = root / config["output_dir"]
    reports_dir.mkdir(parents=True, exist_ok=True)
    filings.drop(columns=["document_path"]).sort_values(
        ["ticker", "filing_date", "accession_number"]
    ).to_csv(reports_dir / "filings_manifest.csv", index=False)

    print(f"Saved {len(filings)} filings -> {out_path}")


if __name__ == "__main__":
    main()
