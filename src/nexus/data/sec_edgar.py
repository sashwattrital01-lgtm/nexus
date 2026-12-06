"""SEC EDGAR ingestion: fetch company metadata and annual filings.

The U.S. Securities and Exchange Commission publishes all public company
filings through EDGAR. We download company tickers (ticker -> CIK mapping),
then fetch recent 10-K (US issuers), 20-F (foreign private issuers), and 40-F
(Canadian MJDS issuers) annual reports for each configured company. If a
company's annual report has left the recent submissions window, the paginated
older indexes are scanned.

SEC requires a descriptive User-Agent header on every request. We respect
their rate limits (max ~10 requests/second) with a configurable delay.

Raw filings are git-ignored; processed text and features are committed.
"""

from __future__ import annotations

import os
import re
import time
import warnings
from pathlib import Path
from threading import Lock
from typing import Any

import pandas as pd
import requests
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)


USER_AGENT = "Nexus Research nexus.research@example.com"
_request_lock = Lock()
_next_request = 0.0


def _get_with_retries(
    url: str,
    *,
    headers: dict[str, str] | None = None,
    timeout: int = 120,
    retries: int = 5,
    backoff: float = 2.0,
) -> requests.Response:
    """GET with exponential backoff for transient network and 5xx errors."""
    global _next_request
    hdrs = {"User-Agent": os.environ.get("SEC_USER_AGENT", USER_AGENT)}
    if headers:
        hdrs.update(headers)
    last_exc: Exception | None = None
    for attempt in range(retries):
        try:
            # All company workers and retries share the same request budget.
            with _request_lock:
                time.sleep(max(0.0, _next_request - time.monotonic()))
                _next_request = time.monotonic() + 0.11
            resp = requests.get(url, headers=hdrs, timeout=timeout)
            if resp.status_code in {429, 500, 502, 503, 504}:
                raise requests.HTTPError(f"HTTP {resp.status_code} for {url}")
            resp.raise_for_status()
            return resp
        except (requests.ConnectionError, requests.Timeout, requests.HTTPError) as exc:
            last_exc = exc
            if attempt == retries - 1:
                break
            time.sleep(backoff**attempt)
    raise last_exc  # type: ignore[misc]


def get_company_tickers() -> pd.DataFrame:
    """Download the SEC company_tickers.json mapping (ticker -> CIK)."""
    url = "https://www.sec.gov/files/company_tickers.json"
    resp = _get_with_retries(url, timeout=60)
    data = resp.json()
    rows = []
    for entry in data.values():
        rows.append(
            {
                "cik": str(entry["cik_str"]).zfill(10),
                "ticker": entry["ticker"].upper(),
                "title": entry["title"],
            }
        )
    return pd.DataFrame(rows)


def get_submissions(cik: str) -> dict[str, Any]:
    """Fetch a company's JSON submissions feed from EDGAR."""
    url = f"https://data.sec.gov/submissions/CIK{cik}.json"
    resp = _get_with_retries(url, timeout=60)
    return resp.json()


def _collect_matches(
    columns: dict[str, list[Any]],
    forms: list[str],
    years: list[int],
    limit: int,
) -> list[dict[str, Any]]:
    """Collect form/year matches from an EDGAR columnar filing block."""
    form_list = columns.get("form", [])
    date_list = columns.get("filingDate", [])
    accession_list = columns.get("accessionNumber", [])
    primary_doc_list = columns.get("primaryDocument", [])

    matches: list[dict[str, Any]] = []
    for i, form in enumerate(form_list):
        if form not in forms:
            continue
        try:
            year = int(date_list[i][:4])
        except (ValueError, IndexError):
            continue
        if year not in years:
            continue
        try:
            accession = accession_list[i].replace("-", "")
            primary_document = primary_doc_list[i]
        except IndexError:
            continue
        matches.append(
            {
                "form": form,
                "filing_date": date_list[i],
                "accession_number": accession,
                "primary_document": primary_document,
                "year": year,
            }
        )
        if len(matches) >= limit:
            break

    return matches


def find_filings(
    submissions: dict[str, Any],
    forms: list[str],
    years: list[int],
    max_filings: int = 5,
) -> list[dict[str, Any]]:
    """Find recent filings matching the given forms and years."""
    recent = submissions.get("filings", {}).get("recent", {})
    if not recent:
        return []
    return _collect_matches(recent, forms, years, max_filings)


def find_filings_in_older_files(
    submissions: dict[str, Any],
    forms: list[str],
    years: list[int],
    limit: int,
) -> list[dict[str, Any]]:
    """Scan EDGAR's paginated older filing indexes for additional matches.

    The submissions API only keeps roughly the last 12 months and 1,000
    records inline. High-volume filers such as banks push their annual report
    out of that window within weeks, so the document is only present in the
    paginated files. This walks those pages newest-first and stops as soon as
    enough matches are found.
    """
    files = submissions.get("filings", {}).get("files", [])
    matches: list[dict[str, Any]] = []
    for meta in files:
        if len(matches) >= limit:
            break
        name = meta.get("name")
        if not name:
            continue
        url = f"https://data.sec.gov/submissions/{name}"
        page = _get_with_retries(url, timeout=60).json()
        matches.extend(_collect_matches(page, forms, years, limit - len(matches)))
    return matches


def fetch_filing_document(
    cik: str, accession_number: str, primary_document: str
) -> str:
    """Download the raw text of a single filing document."""
    base = "https://www.sec.gov/Archives/edgar/data"
    url = f"{base}/{cik}/{accession_number}/{primary_document}"
    resp = _get_with_retries(url, timeout=120)
    return resp.text


def extract_plain_text(html_or_sgml: str) -> str:
    """Strip HTML/SGML tags and collapse whitespace into readable text."""
    soup = BeautifulSoup(html_or_sgml, "lxml")
    # Remove script and style elements
    for tag in soup(["script", "style", "table"]):
        tag.decompose()
    text = soup.get_text(separator=" ")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def download_company_filings(
    ticker: str,
    cik: str,
    forms: list[str],
    years: list[int],
    max_filings: int,
    output_dir: Path,
    delay: float = 0.1,
) -> list[dict[str, Any]]:
    """Download and parse recent filings for one company.

    Returns a list of metadata dicts with the extracted text saved to disk.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, Any]] = []

    submissions = get_submissions(cik)
    filings = find_filings(submissions, forms, years, max_filings=max_filings)
    if len(filings) < max_filings:
        older = find_filings_in_older_files(
            submissions, forms, years, limit=max_filings - len(filings)
        )
        seen = {f["accession_number"] for f in filings}
        filings.extend(f for f in older if f["accession_number"] not in seen)

    for filing in filings:
        accession = filing["accession_number"]
        doc = filing["primary_document"]
        safe_name = f"{ticker}_{filing['form']}_{filing['filing_date']}_{accession}.txt"
        out_path = output_dir / safe_name

        if out_path.exists():
            text = out_path.read_text(encoding="utf-8", errors="ignore")
        else:
            raw = fetch_filing_document(cik, accession, doc)
            text = extract_plain_text(raw)
            out_path.write_text(text, encoding="utf-8")

        records.append(
            {
                "ticker": ticker,
                "cik": cik,
                "form": filing["form"],
                "filing_date": filing["filing_date"],
                "year": filing["year"],
                "accession_number": accession,
                "document_path": str(out_path),
                "text_length": len(text),
            }
        )
        time.sleep(delay)

    return records


def run_sec_ingestion(
    config: dict[str, Any],
    output_dir: Path,
    workers: int = 4,
    tickers: list[str] | None = None,
) -> pd.DataFrame:
    """Run full SEC ingestion for all configured companies.

    Companies are fetched concurrently because each filing request is
    network-bound. Per-company failures are logged and skipped so one bad CIK
    or one unreachable document cannot kill the run.

    ``tickers`` optionally restricts the run to a subset, which is useful for
    resuming a stalled download in a second process.

    Returns a DataFrame with one row per downloaded filing.
    """
    from concurrent.futures import ThreadPoolExecutor, as_completed

    sec_cfg = config["sec"]
    company_map = get_company_tickers()

    wanted = {t.upper() for t in tickers} if tickers else None
    jobs: list[tuple[str, str]] = []
    for company in config["companies"]:
        ticker = company["ticker"]
        if wanted is not None and ticker not in wanted:
            continue
        cik = company.get("cik")
        if cik is None or (isinstance(cik, float) and pd.isna(cik)):
            match = company_map[company_map["ticker"] == ticker]
            if match.empty:
                print(f"  SKIP {ticker}: not found in SEC company_tickers")
                continue
            cik = match.iloc[0]["cik"]
        jobs.append((ticker, str(cik).zfill(10)))

    def _fetch(job: tuple[str, str]) -> tuple[str, list[dict[str, Any]] | None, str]:
        ticker, cik = job
        print(f"  FETCH {ticker} (CIK {cik}) ...")
        try:
            recs = download_company_filings(
                ticker=ticker,
                cik=cik,
                forms=sec_cfg["forms"],
                years=sec_cfg["years"],
                max_filings=sec_cfg["filings_per_company"],
                output_dir=output_dir / "filings_text",
                delay=sec_cfg.get("delay_seconds", 0.1),
            )
            print(f"    -> {ticker}: {len(recs)} filings")
            return ticker, recs, ""
        except Exception as exc:  # noqa: BLE001 - keep the run alive per company
            print(f"    !! FAILED {ticker}: {exc}")
            return ticker, None, str(exc)

    all_records: list[dict[str, Any]] = []
    if workers <= 1:
        for job in jobs:
            _, recs, _ = _fetch(job)
            if recs:
                all_records.extend(recs)
    else:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = {pool.submit(_fetch, job): job[0] for job in jobs}
            for future in as_completed(futures):
                _, recs, _ = future.result()
                if recs:
                    all_records.extend(recs)

    return pd.DataFrame(all_records)
