"""The published scorecard must be reproducible from the portable filing data."""

import pandas as pd

from nexus.config import load_config, project_root
from nexus.scoring.composite import compute_company_scores


def test_published_scores_trace_to_configured_annual_filings():
    root = project_root()
    config = load_config()
    identifiers = {"cik": str, "accession_number": str}
    manifest = pd.read_csv(root / "reports/filings_manifest.csv", dtype=identifiers)
    signals = pd.read_parquet(root / "data/processed/nlp_signals.parquet")
    assert "document_path" not in manifest
    assert manifest["accession_number"].is_unique
    assert manifest["accession_number"].str.fullmatch(r"\d{18}").all()
    assert manifest["cik"].str.fullmatch(r"\d{10}").all()
    assert manifest["form"].isin(config["sec"]["forms"]).all()
    assert manifest["year"].isin(config["sec"]["years"]).all()
    keys = ["ticker", "filing_date", "accession_number", "cik", "form", "text_length"]
    pd.testing.assert_frame_equal(
        signals[keys].sort_values(keys).reset_index(drop=True),
        manifest[keys].sort_values(keys).reset_index(drop=True),
        check_dtype=False,
    )
    companies = pd.DataFrame(config["companies"])[
        ["ticker", "name", "country", "sector"]
    ]
    expected = compute_company_scores(signals.merge(companies, on="ticker"), config)
    published = pd.read_csv(root / "reports/company_scores.csv", dtype=identifiers)
    pd.testing.assert_frame_equal(
        expected.reset_index(drop=True), published, check_dtype=False
    )
