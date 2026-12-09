"""Build the Nexus financial panel from SEC XBRL company facts.

Usage:
    $env:PYTHONPATH='src'
    python scripts/build_financials.py --config configs/base.yaml --workers 6
"""

from __future__ import annotations

import argparse
import json

import pandas as pd

from nexus.config import load_config, project_root
from nexus.data.sec_edgar import get_company_tickers
from nexus.data.xbrl import (
    build_financial_panel,
    latest_company_financials,
)


def _has_cik(company: dict) -> bool:
    cik = company.get("cik")
    return cik is not None and not (isinstance(cik, float) and pd.isna(cik))


def resolve_missing_ciks(companies: list[dict]) -> list[str]:
    """Fill CIKs from the SEC ticker map; return unresolved tickers."""
    missing = [c for c in companies if not _has_cik(c)]
    if not missing:
        return []
    mapping = get_company_tickers()
    mapping["ticker"] = mapping["ticker"].str.upper()
    unresolved: list[str] = []
    for company in missing:
        match = mapping[mapping["ticker"] == str(company["ticker"]).upper()]
        if match.empty:
            unresolved.append(str(company["ticker"]))
            continue
        company["cik"] = match.iloc[0]["cik"]
    return unresolved


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="configs/base.yaml")
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="Re-download company facts even when cached.",
    )
    args = parser.parse_args()

    config = load_config(args.config)
    root = project_root()
    reports = root / config.get("output_dir", "reports")
    reports.mkdir(parents=True, exist_ok=True)

    companies = [c for c in config["companies"] if c.get("ticker")]
    unresolved = resolve_missing_ciks(companies)
    companies = [c for c in companies if _has_cik(c)]
    print(f"Fetching XBRL facts for {len(companies)} companies...")
    if unresolved:
        print(f"No CIK for {len(unresolved)}: {', '.join(unresolved)}")
    panel, failures = build_financial_panel(
        companies,
        root / "data" / "raw" / "xbrl",
        refresh=args.refresh,
        workers=args.workers,
    )
    if panel.empty:
        raise SystemExit("No financial facts were parsed.")

    latest = latest_company_financials(panel)
    panel_path = reports / "company_financials_panel.csv"
    latest_path = reports / "company_financials.csv"
    panel.to_csv(panel_path, index=False)
    latest.to_csv(latest_path, index=False)

    coverage = {
        "companies_requested": len(companies),
        "companies_with_revenue": int(latest["ticker"].nunique()),
        "company_years": len(panel),
        "latest_year_range": [
            int(latest["fiscal_year"].min()),
            int(latest["fiscal_year"].max()),
        ],
        "with_rnd": int(latest["rnd"].notna().sum()),
        "with_capex": int(latest["capex"].notna().sum()),
        "with_both": int((latest["rnd"].notna() & latest["capex"].notna()).sum()),
        "currencies": latest["currency"].value_counts().to_dict(),
        "missing_cik": unresolved,
        "failures": failures,
    }
    (reports / "financials_coverage.json").write_text(
        json.dumps(coverage, indent=2), encoding="utf-8"
    )
    print(json.dumps({k: v for k, v in coverage.items() if k != "failures"}, indent=2))
    if failures:
        print(f"Failures: {len(failures)}")
        for failure in failures[:10]:
            print(f"  {failure['ticker']}: {failure['error']}")
    print(f"Wrote {panel_path}")
    print(f"Wrote {latest_path}")


if __name__ == "__main__":
    main()
