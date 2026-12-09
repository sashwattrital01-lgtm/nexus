"""Tests for SEC XBRL company-facts extraction."""

from __future__ import annotations

from nexus.data.xbrl import (
    _annual_records,
    choose_reporting_currency,
    extract_company_financials,
    latest_company_financials,
)


def _fact(
    start: str,
    end: str,
    value: float,
    *,
    filed: str = "2025-02-01",
    accn: str = "0001-25-000001",
    form: str = "10-K",
) -> dict:
    return {
        "start": start,
        "end": end,
        "val": value,
        "fy": 2024,
        "fp": "FY",
        "form": form,
        "filed": filed,
        "accn": accn,
    }


def _facts() -> dict:
    revenue = {
        "units": {
            "USD": [
                _fact("2022-01-01", "2022-12-31", 90.0, filed="2023-02-01"),
                _fact("2023-01-01", "2023-12-31", 100.0, filed="2024-02-01"),
                _fact("2024-01-01", "2024-03-31", 30.0, filed="2024-05-01"),
                _fact("2024-01-01", "2024-12-31", 118.0, filed="2024-11-01"),
                _fact("2024-01-01", "2024-12-31", 120.0, filed="2025-02-01"),
            ]
        }
    }
    return {
        "facts": {
            "us-gaap": {
                "Revenues": revenue,
                "ResearchAndDevelopmentExpense": {
                    "units": {"USD": [_fact("2024-01-01", "2024-12-31", 24.0)]}
                },
                "PaymentsToAcquirePropertyPlantAndEquipment": {
                    "units": {"USD": [_fact("2024-01-01", "2024-12-31", 12.0)]}
                },
                "Assets": {
                    "units": {"USD": [_fact("2024-12-31", "2024-12-31", 500.0)]}
                },
            }
        }
    }


def test_annual_records_excludes_quarters_and_keeps_latest_filing() -> None:
    revenue = _facts()["facts"]["us-gaap"]["Revenues"]
    records = _annual_records(revenue, "USD", instant=False)
    assert [record["end"] for record in records] == [
        "2022-12-31",
        "2023-12-31",
        "2024-12-31",
    ]
    assert records[-1]["val"] == 120.0
    assert records[-1]["filed"] == "2025-02-01"


def test_extract_company_financials_accepts_full_document() -> None:
    frame = extract_company_financials(
        _facts(), ticker="TEST", cik="0000000001", country="US"
    )
    assert len(frame) == 3
    assert frame.iloc[-1]["fiscal_year"] == 2024
    assert frame.iloc[-1]["revenue"] == 120.0
    assert frame.iloc[-1]["rnd"] == 24.0
    assert frame.iloc[-1]["capex"] == 12.0
    assert frame.iloc[-1]["assets"] == 500.0
    assert (
        frame["financial_source_url"]
        .iloc[-1]
        .startswith("https://www.sec.gov/Archives/edgar/data/1/")
    )


def test_reporting_currency_prefers_local_currency_for_foreign_issuer() -> None:
    facts = _facts()
    revenue = facts["facts"]["us-gaap"]["Revenues"]
    revenue["units"]["EUR"] = [
        _fact("2023-01-01", "2023-12-31", 95.0, filed="2024-02-01"),
        _fact("2024-01-01", "2024-12-31", 110.0, filed="2025-02-01"),
    ]
    chosen = choose_reporting_currency(facts["facts"], "Germany")
    assert chosen is not None
    assert chosen.unit == "EUR"


def test_reporting_currency_prefers_usd_for_us_issuer() -> None:
    revenue = _facts()["facts"]["us-gaap"]["Revenues"]
    revenue["units"]["EUR"] = [
        _fact("2024-01-01", "2024-12-31", 110.0, filed="2025-02-01")
    ]
    chosen = choose_reporting_currency(_facts()["facts"], "US")
    assert chosen is not None
    assert chosen.unit == "USD"


def test_latest_financials_caps_implausible_intensities() -> None:
    frame = extract_company_financials(
        _facts(), ticker="TEST", cik="0000000001", country="US"
    )
    frame.loc[frame.index[-1], "rnd"] = 400.0
    latest = latest_company_financials(frame)
    assert len(latest) == 1
    assert latest.iloc[0]["rnd_intensity"] != latest.iloc[0]["rnd_intensity"]
    assert latest.iloc[0]["capex_intensity"] == 0.1
