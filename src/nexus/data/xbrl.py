"""Extract annual financial facts from SEC XBRL company facts.

Nexus already measures what companies *say* about AI. This module adds what
they *spend*: revenue, R&D, capital expenditure, operating income, net income
and total assets from the same SEC EDGAR source.

The SEC publishes a ``companyfacts`` JSON document per issuer. Each concept
contains facts for multiple periods, units and forms. We keep only annual
facts from 10-K, 20-F and 40-F filings, match the issuer's reporting currency,
and select the latest filed value for each fiscal year.

Important limits:

- R&D is total company R&D, not AI-specific R&D. Many issuers do not tag it.
- Capex is total capital expenditure, not AI infrastructure.
- Foreign issuers may report in CNY, EUR, TWD or another currency. We never
  mix currencies inside a ratio; a missing local-currency fact stays missing.
- XBRL tags change over time. We choose the tag with the most recent annual
  fact rather than assuming one tag is used forever.

Raw JSON is cached under ``data/raw/xbrl/`` and is git-ignored. The committed
artifacts are the compact panel and latest-company tables under ``reports/``.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd

from nexus.data.sec_edgar import _get_with_retries

ANNUAL_FORMS = {
    "10-K",
    "10-K/A",
    "20-F",
    "20-F/A",
    "40-F",
    "40-F/A",
}

# Ordered fallbacks. The first tag with the most recent annual fact wins.
REVENUE_TAGS = [
    ("us-gaap", "RevenueFromContractWithCustomerExcludingAssessedTax"),
    ("us-gaap", "Revenues"),
    ("us-gaap", "RevenueFromContractWithCustomerIncludingAssessedTax"),
    ("us-gaap", "SalesRevenueNet"),
    ("us-gaap", "SalesRevenueGoodsNet"),
    # Investment banks report revenue net of interest expense.
    ("us-gaap", "RevenuesNetOfInterestExpense"),
    ("ifrs-full", "Revenue"),
    ("ifrs-full", "RevenueFromContractsWithCustomers"),
]

RND_TAGS = [
    ("us-gaap", "ResearchAndDevelopmentExpense"),
    ("us-gaap", "ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost"),
    ("ifrs-full", "ResearchAndDevelopmentExpense"),
]

CAPEX_TAGS = [
    ("us-gaap", "PaymentsToAcquirePropertyPlantAndEquipment"),
    ("us-gaap", "PaymentsToAcquireProductiveAssets"),
    (
        "ifrs-full",
        "PurchaseOfPropertyPlantAndEquipmentIntangibleAssetsOtherThanGoodwillInvestmentPropertyAndOtherNoncurrentAssets",
    ),
    ("ifrs-full", "PurchaseOfPropertyPlantAndEquipment"),
    ("ifrs-full", "PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities"),
]

OPERATING_INCOME_TAGS = [
    ("us-gaap", "OperatingIncomeLoss"),
    ("ifrs-full", "ProfitLossFromOperatingActivities"),
]

NET_INCOME_TAGS = [
    ("us-gaap", "NetIncomeLoss"),
    ("ifrs-full", "ProfitLoss"),
]

ASSET_TAGS = [
    ("us-gaap", "Assets"),
    ("ifrs-full", "Assets"),
]

FLOW_METRICS = {
    "revenue": REVENUE_TAGS,
    "rnd": RND_TAGS,
    "capex": CAPEX_TAGS,
    "operating_income": OPERATING_INCOME_TAGS,
    "net_income": NET_INCOME_TAGS,
}

INSTANT_METRICS = {"assets": ASSET_TAGS}


@dataclass(frozen=True)
class Series:
    """Annual records for one tag and one unit."""

    taxonomy: str
    tag: str
    unit: str
    priority: int
    records: list[dict[str, Any]]

    @property
    def latest(self) -> str:
        return self.records[-1]["end"]


def _is_currency(unit: str) -> bool:
    return len(unit) == 3 and unit.isalpha() and unit.isupper()


def _annual_records(
    concept: dict[str, Any], unit: str, *, instant: bool
) -> list[dict[str, Any]]:
    """Return deduplicated annual facts for one concept and unit.

    For flow concepts, the period must span roughly a year. This excludes
    quarterly facts that carry an annual fiscal-year label. For instant
    concepts such as assets, only the end date matters.
    """
    facts = concept.get("units", {}).get(unit, [])
    records: list[dict[str, Any]] = []
    for fact in facts:
        if fact.get("fp") != "FY" or fact.get("form") not in ANNUAL_FORMS:
            continue
        end = fact.get("end")
        if not end or fact.get("val") is None:
            continue
        start = fact.get("start")
        if not instant:
            if not start:
                continue
            try:
                days = (date.fromisoformat(end) - date.fromisoformat(start)).days
            except ValueError:
                continue
            if not 300 <= days <= 400:
                continue
        records.append(
            {
                "start": start,
                "end": end,
                "val": float(fact["val"]),
                "fy": fact.get("fy"),
                "form": fact.get("form"),
                "filed": fact.get("filed", ""),
                "accn": fact.get("accn", ""),
                "unit": unit,
            }
        )

    # Restatements share an end date. Keep the latest filed value.
    records.sort(key=lambda r: (r["end"], r["filed"], r["accn"]))
    dedup: dict[str, dict[str, Any]] = {}
    for record in records:
        dedup[record["end"]] = record
    return sorted(dedup.values(), key=lambda r: r["end"])


def _candidates(
    facts: dict[str, Any], tags: Iterable[tuple[str, str]], *, instant: bool
) -> list[Series]:
    candidates: list[Series] = []
    for priority, (taxonomy, tag) in enumerate(tags):
        concept = facts.get(taxonomy, {}).get(tag)
        if not concept:
            continue
        for unit in concept.get("units", {}):
            if not _is_currency(unit):
                continue
            records = _annual_records(concept, unit, instant=instant)
            if records:
                candidates.append(
                    Series(
                        taxonomy=taxonomy,
                        tag=tag,
                        unit=unit,
                        priority=priority,
                        records=records,
                    )
                )
    return candidates


def _choose_series(
    facts: dict[str, Any],
    tags: Iterable[tuple[str, str]],
    unit: str,
    *,
    instant: bool,
) -> Series | None:
    candidates = [
        c for c in _candidates(facts, tags, instant=instant) if c.unit == unit
    ]
    if not candidates:
        return None
    # Latest annual fact wins; tag priority breaks ties.
    return max(candidates, key=lambda c: (c.latest, -c.priority))


def choose_reporting_currency(facts: dict[str, Any], country: str) -> Series | None:
    """Choose the issuer's reporting currency from its revenue facts.

    US issuers use USD. Non-US issuers prefer a non-USD unit when one exists,
    because the USD figures in a 20-F are usually convenience translations.
    """
    candidates = _candidates(facts, REVENUE_TAGS, instant=False)
    if not candidates:
        return None
    latest = max(c.latest for c in candidates)
    recent = [c for c in candidates if c.latest == latest]
    if country.upper() == "US":
        preferred = [c for c in recent if c.unit == "USD"] or recent
    else:
        preferred = [c for c in recent if c.unit != "USD"] or recent
    # More history is a better signal than a one-year convenience translation.
    preferred.sort(key=lambda c: (-len(c.records), c.unit))
    return preferred[0]


def _record_for_year(
    series: Series | None, year: int, end: str
) -> dict[str, Any] | None:
    if series is None:
        return None
    exact = [r for r in series.records if r["end"] == end]
    if exact:
        return exact[-1]
    same_year = [r for r in series.records if int(r["end"][:4]) == year]
    return same_year[-1] if same_year else None


def extract_company_financials(
    facts: dict[str, Any],
    *,
    ticker: str,
    cik: str,
    country: str,
) -> pd.DataFrame:
    """Build one row per fiscal year for a single issuer."""
    # Accept either the full companyfacts document or its inner facts block.
    facts = facts.get("facts", facts)
    revenue = choose_reporting_currency(facts, country)
    if revenue is None:
        return pd.DataFrame()

    currency = revenue.unit
    series: dict[str, Series | None] = {"revenue": revenue}
    for metric, tags in FLOW_METRICS.items():
        if metric == "revenue":
            continue
        series[metric] = _choose_series(facts, tags, currency, instant=False)
    for metric, tags in INSTANT_METRICS.items():
        series[metric] = _choose_series(facts, tags, currency, instant=True)

    rows: dict[int, dict[str, Any]] = {}
    for record in revenue.records:
        year = int(record["end"][:4])
        row: dict[str, Any] = {
            "ticker": ticker,
            "cik": cik,
            "country": country,
            "fiscal_year": year,
            "period_end": record["end"],
            "currency": currency,
            "revenue": record["val"],
            "revenue_tag": revenue.tag,
            "revenue_taxonomy": revenue.taxonomy,
            "revenue_form": record["form"],
            "revenue_filed": record["filed"],
            "revenue_accn": record["accn"],
        }
        for metric, metric_series in series.items():
            if metric == "revenue":
                continue
            match = _record_for_year(metric_series, year, record["end"])
            row[metric] = match["val"] if match else None
            row[f"{metric}_tag"] = metric_series.tag if metric_series else None
            row[f"{metric}_accn"] = match["accn"] if match else None
            row[f"{metric}_form"] = match["form"] if match else None
            row[f"{metric}_filed"] = match["filed"] if match else None
        rows[year] = row

    frame = pd.DataFrame(rows.values()).sort_values("fiscal_year")
    if frame.empty:
        return frame
    cik_digits = str(cik).zfill(10)
    accn = str(frame.iloc[-1]["revenue_accn"]).replace("-", "")
    frame["financial_source_url"] = (
        f"https://www.sec.gov/Archives/edgar/data/{int(cik_digits)}/{accn}/"
    )
    return frame.reset_index(drop=True)


def fetch_companyfacts(
    cik: str, cache_dir: Path, *, refresh: bool = False
) -> dict[str, Any]:
    """Fetch and cache one SEC companyfacts document."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_dir / f"CIK{str(cik).zfill(10)}.json"
    if path.exists() and not refresh:
        return json.loads(path.read_text(encoding="utf-8"))

    url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{str(cik).zfill(10)}.json"
    response = _get_with_retries(url, timeout=120)
    text = response.text
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)
    return response.json()


def build_financial_panel(
    companies: list[dict[str, Any]],
    cache_dir: Path,
    *,
    refresh: bool = False,
    workers: int = 6,
) -> tuple[pd.DataFrame, list[dict[str, str]]]:
    """Fetch and parse every configured company with a CIK.

    Returns the full company-year panel and a list of failures. A failure is
    reported, not silently replaced with zero.
    """
    from concurrent.futures import ThreadPoolExecutor, as_completed

    failures: list[dict[str, str]] = []

    def _one(company: dict[str, Any]) -> pd.DataFrame:
        cik = company.get("cik")
        if cik is None or (isinstance(cik, float) and pd.isna(cik)):
            return pd.DataFrame()
        facts = fetch_companyfacts(str(cik), cache_dir, refresh=refresh)
        return extract_company_financials(
            facts,
            ticker=str(company["ticker"]),
            cik=str(cik),
            country=str(company.get("country", "")),
        )

    frames: list[pd.DataFrame] = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(_one, c): c for c in companies}
        for future in as_completed(futures):
            company = futures[future]
            try:
                frame = future.result()
                if not frame.empty:
                    frames.append(frame)
            except Exception as exc:  # noqa: BLE001 - one issuer must not stop the run
                failures.append(
                    {"ticker": str(company.get("ticker")), "error": str(exc)}
                )

    if not frames:
        return pd.DataFrame(), failures
    panel = pd.concat(frames, ignore_index=True)
    panel = panel.sort_values(["ticker", "fiscal_year"]).reset_index(drop=True)
    return panel, failures


def latest_company_financials(panel: pd.DataFrame) -> pd.DataFrame:
    """One latest-revenue row per company, with derived intensity ratios."""
    if panel.empty:
        return panel
    latest = (
        panel.dropna(subset=["revenue"])
        .sort_values(["ticker", "fiscal_year"])
        .groupby("ticker", as_index=False)
        .tail(1)
        .copy()
    )
    latest = latest[latest["revenue"] > 0].copy()
    latest["rnd_intensity"] = latest["rnd"] / latest["revenue"]
    latest["capex_intensity"] = latest["capex"] / latest["revenue"]
    latest["rnd_intensity"] = latest["rnd_intensity"].where(
        latest["rnd"].notna() & latest["rnd"].ge(0) & latest["rnd_intensity"].le(2)
    )
    latest["capex_intensity"] = latest["capex_intensity"].where(
        latest["capex"].notna()
        & latest["capex"].ge(0)
        & latest["capex_intensity"].le(2)
    )
    latest["revenue_billions"] = latest["revenue"] / 1e9
    return latest.sort_values("ticker").reset_index(drop=True)
