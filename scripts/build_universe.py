"""Build a global company universe for Nexus from public sources.

Sources:
- Wikipedia S&P 500 constituents (ticker, name, GICS sector, CIK)
- A hand-curated set of Chinese ADRs and global comparators

The output is ``configs/universe.csv`` with columns:
ticker, name, country, sector, cik, source
"""

from __future__ import annotations

import io
from pathlib import Path

import pandas as pd
import requests

WIKI_URL = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"
USER_AGENT = "Nexus Research nexus.research@example.com"

# Stratified sample sizes by GICS sector (keeps the universe broad, not tech-only)
SECTOR_QUOTAS = {
    "Information Technology": 35,
    "Health Care": 20,
    "Financials": 18,
    "Consumer Discretionary": 15,
    "Industrials": 12,
    "Communication Services": 8,
    "Consumer Staples": 8,
    "Energy": 5,
    "Utilities": 4,
    "Materials": 4,
    "Real Estate": 4,
}

# AI leaders that must be in the universe regardless of the sector sample.
# A global AI strategy index that omits Microsoft, Amazon, Meta, or Nvidia is
# not credible, so these are force-included before the stratified sample.
FORCED_TICKERS = [
    "MSFT",
    "AMZN",
    "META",
    "NVDA",
    "TSLA",
    "ORCL",
    "CSCO",
    "ADBE",
    "CRM",
    "ACN",
    "NOW",
    "PLTR",
    "UBER",
    "DELL",
    "ANET",
    "CDNS",
    "ADI",
    "KLAC",
    "AMAT",
    "MRVL",
    "ON",
    "SMCI",
]

# Chinese ADRs / US-listed China companies (file 20-F)
CHINA_ADRS = [
    ("BABA", "Alibaba Group Holding Ltd.", "Consumer Discretionary"),
    ("BIDU", "Baidu Inc.", "Communication Services"),
    ("JD", "JD.com Inc.", "Consumer Discretionary"),
    ("PDD", "PDD Holdings Inc.", "Consumer Discretionary"),
    ("NIO", "NIO Inc.", "Consumer Discretionary"),
    ("LI", "Li Auto Inc.", "Consumer Discretionary"),
    ("BILI", "Bilibili Inc.", "Communication Services"),
    ("TCOM", "Trip.com Group Ltd.", "Consumer Discretionary"),
    ("NTES", "NetEase Inc.", "Communication Services"),
    ("YUMC", "Yum China Holdings Inc.", "Consumer Discretionary"),
]

# Global comparators outside the S&P 500 (file 20-F)
GLOBAL_COMPARATORS = [
    ("SAP", "SAP SE", "Germany", "Information Technology"),
    ("ASML", "ASML Holding N.V.", "Netherlands", "Information Technology"),
    (
        "TSM",
        "Taiwan Semiconductor Manufacturing Co.",
        "Taiwan",
        "Information Technology",
    ),
    ("SHOP", "Shopify Inc.", "Canada", "Information Technology"),
    ("SPOT", "Spotify Technology S.A.", "Sweden", "Communication Services"),
    ("ARM", "Arm Holdings plc", "United Kingdom", "Information Technology"),
]


def fetch_sp500() -> pd.DataFrame:
    resp = requests.get(WIKI_URL, headers={"User-Agent": USER_AGENT}, timeout=60)
    resp.raise_for_status()
    tables = pd.read_html(io.StringIO(resp.text))
    df = tables[0]
    df = df.rename(
        columns={
            "Symbol": "ticker",
            "Security": "name",
            "GICS Sector": "sector",
            "CIK": "cik",
        }
    )
    df["ticker"] = df["ticker"].str.replace(".", "-", regex=False).str.upper()
    df["country"] = "US"
    df["source"] = "S&P 500"
    return df[["ticker", "name", "country", "sector", "cik", "source"]]


def stratified_sample(df: pd.DataFrame, seed: int = 42) -> pd.DataFrame:
    parts = []
    for sector, quota in SECTOR_QUOTAS.items():
        pool = df[df["sector"] == sector].sort_values("ticker")
        if pool.empty:
            continue
        n = min(quota, len(pool))
        parts.append(pool.sample(n=n, random_state=seed))
    return pd.concat(parts, ignore_index=True)


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    out_path = root / "configs" / "universe.csv"

    sp500 = fetch_sp500()
    forced = sp500[sp500["ticker"].isin(FORCED_TICKERS)]
    remaining = sp500[~sp500["ticker"].isin(FORCED_TICKERS)]
    sample = pd.concat(
        [forced, stratified_sample(remaining)], ignore_index=True
    ).drop_duplicates(subset=["ticker"], keep="first")

    rows = sample.to_dict(orient="records")

    # Add China ADRs (CIK resolved later by the downloader via SEC ticker map)
    for ticker, name, sector in CHINA_ADRS:
        rows.append(
            {
                "ticker": ticker,
                "name": name,
                "country": "CN",
                "sector": sector,
                "cik": None,
                "source": "China ADR",
            }
        )

    # Add global comparators
    for ticker, name, country, sector in GLOBAL_COMPARATORS:
        rows.append(
            {
                "ticker": ticker,
                "name": name,
                "country": country,
                "sector": sector,
                "cik": None,
                "source": "Global comparator",
            }
        )

    universe = pd.DataFrame(rows).drop_duplicates(subset=["ticker"], keep="first")
    universe = universe.sort_values(["country", "ticker"]).reset_index(drop=True)
    universe.to_csv(out_path, index=False)

    print(f"Universe: {len(universe)} companies -> {out_path}")
    print(universe.groupby("country").size().sort_values(ascending=False).to_string())
    print("\nBy sector:")
    print(universe.groupby("sector").size().sort_values(ascending=False).to_string())


if __name__ == "__main__":
    main()
