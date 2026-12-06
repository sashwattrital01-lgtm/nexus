"""Tests for SEC EDGAR ingestion helpers."""

from __future__ import annotations

import pytest

from nexus.data import sec_edgar
from nexus.data.sec_edgar import (
    extract_plain_text,
    find_filings,
    find_filings_in_older_files,
)

FORMS = ["10-K", "20-F"]
YEARS = [2021, 2022, 2023, 2024, 2025]


def _submissions(
    forms: list[str], dates: list[str], accessions: list[str], docs: list[str]
) -> dict:
    return {
        "filings": {
            "recent": {
                "form": forms,
                "filingDate": dates,
                "accessionNumber": accessions,
                "primaryDocument": docs,
            }
        }
    }


def test_find_filings_filters_form_and_year() -> None:
    submissions = _submissions(
        ["10-K", "10-Q", "20-F", "8-K"],
        ["2024-01-01", "2024-05-01", "2023-03-01", "2022-02-01"],
        ["0001-24-000001", "0001-24-000002", "0001-23-000003", "0001-22-000004"],
        ["a.htm", "b.htm", "c.htm", "d.htm"],
    )
    matches = find_filings(submissions, FORMS, YEARS, max_filings=5)
    assert [m["form"] for m in matches] == ["10-K", "20-F"]
    assert matches[0]["accession_number"] == "000124000001"
    assert matches[1]["year"] == 2023


def test_find_filings_respects_max() -> None:
    submissions = _submissions(
        ["10-K"] * 6,
        [f"202{i}-01-01" for i in range(6)],
        [f"0001-2{i}-00000{i}" for i in range(6)],
        [f"doc{i}.htm" for i in range(6)],
    )
    matches = find_filings(submissions, FORMS, list(range(2020, 2026)), max_filings=3)
    assert len(matches) == 3


def test_find_filings_empty_recent() -> None:
    assert find_filings({}, FORMS, YEARS) == []


def test_extract_plain_text_removes_markup() -> None:
    html = """
    <html><head><style>.x { color: red; }</style></head>
    <body><script>alert('x')</script>
    <p>Hello   world</p><table><tr><td>999</td></tr></table></body></html>
    """
    text = extract_plain_text(html)
    assert "Hello world" in text
    assert "alert" not in text
    assert "999" not in text
    assert "color: red" not in text
    assert "  " not in text


def test_find_filings_in_older_files(monkeypatch: pytest.MonkeyPatch) -> None:
    """Paginated indexes are columnar and should be scanned newest-first."""

    def fake_get(url: str, **_kwargs: object) -> object:
        class Resp:
            def json(self) -> dict:
                return {
                    "form": ["10-K", "424B2"],
                    "filingDate": ["2025-02-14", "2025-03-01"],
                    "accessionNumber": ["0001-25-000001", "0001-25-000002"],
                    "primaryDocument": ["annual.htm", "prospectus.htm"],
                }

        return Resp()

    monkeypatch.setattr(sec_edgar, "_get_with_retries", fake_get)
    submissions = {
        "filings": {
            "recent": {},
            "files": [{"name": "CIK0000000001-submissions-001.json"}],
        }
    }
    matches = find_filings_in_older_files(
        submissions, ["10-K"], [2022, 2023, 2024, 2025, 2026], limit=5
    )
    assert len(matches) == 1
    assert matches[0]["accession_number"] == "000125000001"
    assert matches[0]["form"] == "10-K"


def test_find_filings_in_older_files_stops_at_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = {"n": 0}

    def fake_get(url: str, **_kwargs: object) -> object:
        calls["n"] += 1

        class Resp:
            def json(self) -> dict:
                return {
                    "form": ["10-K", "10-K"],
                    "filingDate": ["2024-02-01", "2023-02-01"],
                    "accessionNumber": ["0001-24-000001", "0001-23-000001"],
                    "primaryDocument": ["a.htm", "b.htm"],
                }

        return Resp()

    monkeypatch.setattr(sec_edgar, "_get_with_retries", fake_get)
    submissions = {
        "filings": {
            "files": [
                {"name": "page1.json"},
                {"name": "page2.json"},
            ]
        }
    }
    matches = find_filings_in_older_files(submissions, ["10-K"], [2022, 2023, 2024], 2)
    assert len(matches) == 2
    assert calls["n"] == 1
