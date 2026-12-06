"""Rebuild the filing manifest from downloaded text files.

Useful after a parallel or interrupted download: the manifest is derived from
the filenames on disk, so it always matches the corpus actually present.

Filename convention: ``{ticker}_{form}_{filing_date}_{accession}.txt``.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from nexus.config import load_config, project_root


def parse_filename(path: Path) -> dict[str, object] | None:
    parts = path.stem.split("_")
    if len(parts) != 4:
        return None
    ticker, form, filing_date, accession = parts
    try:
        year = int(filing_date[:4])
    except ValueError:
        return None
    text = path.read_text(encoding="utf-8", errors="ignore")
    return {
        "ticker": ticker,
        "form": form,
        "filing_date": filing_date,
        "year": year,
        "accession_number": accession,
        "document_path": str(path),
        "text_length": len(text),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=None)
    args = parser.parse_args()

    config = load_config(args.config)
    root = project_root()
    raw_dir = root / config["raw_dir"]
    text_dir = raw_dir / "filings_text"

    universe = {c["ticker"] for c in config["companies"]}

    records = []
    for path in sorted(text_dir.glob("*.txt")):
        if path.stem.split("_")[0] not in universe:
            # Stale cache from an older, larger universe. Keep the file on
            # disk but exclude it from the corpus manifest.
            continue
        record = parse_filename(path)
        if record is not None:
            records.append(record)

    filings = pd.DataFrame(records)
    if filings.empty:
        raise SystemExit(f"No filing text found in {text_dir}")

    filings = filings[filings["year"].isin(config["sec"]["years"])]
    filings = filings[filings["form"].isin(config["sec"]["forms"])]
    # Foreign issuers can have no CIK in the universe CSV. Prefer the issuer
    # CIK from ingestion over the filing agent's accession prefix.
    ciks = {c["ticker"]: c.get("cik") for c in config["companies"]}
    index = root / config["output_dir"] / "filings_manifest.csv"
    if index.exists():
        previous = pd.read_csv(index, dtype=str)
        if "cik" in previous:
            ciks.update(previous.set_index("ticker")["cik"].dropna().to_dict())
    filings.insert(1, "cik", filings["ticker"].map(ciks))
    missing = filings.loc[filings["cik"].isna(), "ticker"].unique()
    if len(missing):
        from nexus.data.sec_edgar import get_company_tickers

        lookup = get_company_tickers().set_index("ticker")["cik"].to_dict()
        filings["cik"] = filings["cik"].fillna(filings["ticker"].map(lookup))
        if filings["cik"].isna().any():
            raise SystemExit("Missing issuer CIK. Check the configured universe.")
    filings = (
        filings.sort_values(["ticker", "filing_date"])
        .groupby("ticker", group_keys=False)
        .tail(config["sec"]["filings_per_company"])
        .reset_index(drop=True)
    )

    filings.to_parquet(raw_dir / "filings_manifest.parquet", index=False)
    manifest = {
        "n_filings": len(filings),
        "n_companies": int(filings["ticker"].nunique()),
        "forms": config["sec"]["forms"],
        "years": config["sec"]["years"],
        "filings": filings.to_dict(orient="records"),
    }
    (raw_dir / "filings_manifest.json").write_text(
        json.dumps(manifest, indent=2, default=str), encoding="utf-8"
    )

    reports_dir = root / config["output_dir"]
    reports_dir.mkdir(parents=True, exist_ok=True)
    # Drop machine-specific absolute paths from the committed copy.
    shareable = filings.drop(columns=["document_path"])
    shareable.to_csv(reports_dir / "filings_manifest.csv", index=False)

    print(
        f"Manifest rebuilt: {len(filings)} filings, "
        f"{filings['ticker'].nunique()} companies"
    )
    print(f" -> {raw_dir / 'filings_manifest.json'}")
    print(f" -> {reports_dir / 'filings_manifest.csv'}")


if __name__ == "__main__":
    main()
