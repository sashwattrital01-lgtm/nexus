"""Portable, source-linked evidence and peer comparisons."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pandas as pd

from nexus.nlp.extract import _keyword_pattern
from nexus.scoring.composite import compute_company_scores
from nexus.scoring.sensitivity import weight_scenarios


def filing_url(cik: str, accession: str) -> str:
    accession = str(accession).replace("-", "")
    if not re.fullmatch(r"\d{18}", accession):
        raise ValueError("An accession must contain 18 digits.")
    dashed = f"{accession[:10]}-{accession[10:12]}-{accession[12:]}"
    return f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession}/{dashed}-index.htm"


def input_fingerprint(root: Path) -> str:
    """Hash portable inputs, normalizing text newlines across operating systems."""
    digest = hashlib.sha256()
    for name in (
        "reports/company_scores.csv",
        "reports/filings_manifest.csv",
        "configs/base.yaml",
        "configs/universe.csv",
    ):
        digest.update(name.encode())
        digest.update((root / name).read_text(encoding="utf-8").encode())
    digest.update((root / "data/processed/nlp_signals.parquet").read_bytes())
    return digest.hexdigest()


def evidence_windows(text: str, keywords: list[str]) -> list[dict]:
    """Choose at most three non-overlapping, exact excerpts across the document."""
    lower = text.lower()
    positions = sorted(
        {
            match.start()
            for word in keywords
            if word.lower() in lower
            for match in re.finditer(
                _keyword_pattern(word.lower()), text, re.IGNORECASE
            )
        }
    )
    if not positions:
        return []
    result = []
    for pos in dict.fromkeys(
        [positions[0], positions[len(positions) // 2], positions[-1]]
    ):
        start, end = max(0, pos - 90), min(len(text), pos + 170)
        if result and start < result[-1]["end"]:
            continue
        result.append({"start": start, "end": end, "text": text[start:end]})
    return result


def build_research(root: Path, config: dict) -> dict:
    fingerprint = input_fingerprint(root)
    signals = pd.read_parquet(root / config["data_dir"] / "nlp_signals.parquet")
    companies = pd.DataFrame(config["companies"])[
        ["ticker", "name", "country", "sector"]
    ]
    enriched = signals.merge(companies, on="ticker", validate="many_to_one")
    filings = []
    # Use portable filenames, so corpus caches can move between machines.
    for row in signals.sort_values(["ticker", "filing_date"]).to_dict("records"):
        filename = f"{row['ticker']}_{row['form']}_{row['filing_date']}_{row['accession_number']}.txt"
        text = (root / config["raw_dir"] / "filings_text" / filename).read_text(
            encoding="utf-8"
        )
        if len(text) != row["text_length"]:
            raise ValueError(f"Corpus changed for {filename}. Rebuild features first.")
        words = len(re.findall(r"\b\w+\b", text))
        if not words:
            raise ValueError(f"Empty extracted text in {filename}.")
        row.update(
            word_count=words,
            mentions_per_10k_words=row["total_ai_mentions"] / words * 10000,
            source_sha256=hashlib.sha256(text.encode()).hexdigest(),
            source_url=filing_url(row["cik"], row["accession_number"]),
            excerpts=evidence_windows(text, config["nlp"]["ai_keywords"]),
        )
        filings.append(row)
    ranks = []
    for name, scenario in {"baseline": config, **weight_scenarios(config)}.items():
        scores = compute_company_scores(enriched, scenario)
        scores["rank"] = (
            scores["ai_strategy_score"].rank(method="min", ascending=False).astype(int)
        )
        for row in scores[["ticker", "rank", "ai_strategy_score"]].to_dict("records"):
            ranks.append({"scenario": name, **row})
    if input_fingerprint(root) != fingerprint:
        raise ValueError("Inputs changed during the build. Run it again.")
    return {
        "schema_version": 1,
        "input_fingerprint": fingerprint,
        "filings": filings,
        "rank_scenarios": ranks,
    }


def load_research(root: Path) -> dict:
    bundle = json.loads(
        (root / "reports/research_bundle.json").read_text(encoding="utf-8")
    )
    if bundle.get("schema_version") != 1 or bundle.get(
        "input_fingerprint"
    ) != input_fingerprint(root):
        raise ValueError(
            "Research data differs from the scorecard or configuration. Run scripts/build_research.py."
        )
    return bundle


def peer_table(scores: pd.DataFrame, bundle: dict) -> pd.DataFrame:
    filings = pd.DataFrame(bundle["filings"])
    latest = (
        filings.sort_values(["filing_date", "accession_number"])
        .groupby("ticker")
        .tail(1)
    )
    columns = [
        "ticker",
        "word_count",
        "mentions_per_10k_words",
        "has_mdna_section",
        "source_url",
    ]
    peers = scores.merge(latest[columns], on="ticker", validate="one_to_one")
    peers["filing_years"] = peers["ticker"].map(
        filings.groupby("ticker")["year"].nunique()
    )
    peers["sector_size"] = peers.groupby("sector")["ticker"].transform("size")
    peers["density_percentile_sector"] = (
        peers.groupby("sector")["mentions_per_10k_words"].rank(pct=True) * 100
    )
    ranks = pd.DataFrame(bundle["rank_scenarios"])
    bounds = ranks.groupby("ticker")["rank"].agg(best_rank="min", worst_rank="max")
    return peers.merge(bounds, on="ticker", validate="one_to_one")


def quote_excerpt(text: str) -> str:
    """Render source text as a Markdown quote with literal punctuation."""
    plain = re.sub(r"([\\`*_{}\[\]<>!~$])", r"\\\1", text)
    return "\n".join(f"> {line}" for line in plain.splitlines())


def research_brief(
    peers: pd.DataFrame, bundle: dict, citations: tuple[dict, ...] = ()
) -> str:
    """Export selected metrics, coverage and source links for analyst follow-up."""
    lines = [
        "# Nexus peer research brief",
        "",
        "Scores reflect language in each company's latest available annual filing.",
        "Rank ranges span the baseline and five alternative weightings across the full universe.",
        "They describe sensitivity to those assumptions. They carry no statistical confidence level.",
        "",
        f"Input fingerprint `{bundle['input_fingerprint']}`",
        "",
    ]
    for row in peers.itertuples():
        detection = "detected" if row.has_mdna_section else "undetected"
        lines.extend(
            [
                f"## {row.name} ({row.ticker})",
                "",
                f"Latest filing {row.filing_date}. Form {row.form}.",
                f"Score {row.ai_strategy_score:.2f}. Full-universe rank range {row.best_rank}–{row.worst_rank}.",
                (
                    f"AI mentions per 10,000 extracted words {row.mentions_per_10k_words:.2f}. "
                    f"Sector density percentile {row.density_percentile_sector:.1f} across {row.sector_size} companies."
                ),
                f"Coverage includes {row.filing_years} filing years. MD&A {detection}.",
                f"[Open the SEC filing]({row.source_url})",
                "",
            ]
        )
        for citation in citations:
            if citation["ticker"] == row.ticker:
                lines.extend(
                    [
                        quote_excerpt(citation["text"]),
                        "",
                        (
                            f"Form {citation['form']} filed {citation['filing_date']}. "
                            f"Extracted-text characters {citation['start']}–{citation['end']}. "
                            f"[SEC accession {citation['accession_number']}]({citation['source_url']})"
                        ),
                        "",
                    ]
                )
    lines.extend(
        [
            "## Questions for review",
            "",
            "- Which passages describe an operating use, specific investment or governance action?",
            "- How much of the language concerns risks or regulation?",
            "- What external evidence would confirm implementation?",
            "",
        ]
    )
    lines.extend(
        [
            "## Interpretation",
            "",
            (
                "Length adjustment controls document size only. Keyword ambiguity, risk language and "
                "section extraction still affect comparisons. Compare reporting dates and forms before "
                "interpreting differences. Missing MD&A contributes zero to the baseline score."
            ),
            "",
        ]
    )
    return "\n".join(lines)
