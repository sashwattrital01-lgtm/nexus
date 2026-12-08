"""Issuer-held-out evaluation of passage triage on the frozen filing snapshot."""

from __future__ import annotations

import csv
import hashlib
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

from nexus.nlp.extract import count_ai_mentions

LABELS = {
    "O": "Operational use",
    "I": "Investment or specific commitment",
    "G": "Governance action",
    "R": "Risk, market context or general language",
    "U": "Unclear or incidental",
}
EVIDENCE_LABELS = {"O", "I", "G"}


def _sample_order(value: str) -> str:
    return hashlib.sha256(f"nexus-passage-v1:{value}".encode()).hexdigest()


def sample_passages(bundle: dict) -> pd.DataFrame:
    """Choose one filing per issuer with at least two preview excerpts."""
    filings = pd.DataFrame(bundle["filings"])
    eligible = filings[filings["excerpts"].str.len().ge(2)].copy()
    eligible["issuer_order"] = eligible["ticker"].map(_sample_order)
    eligible["filing_order"] = eligible["accession_number"].map(_sample_order)
    sampled = []
    seen: set[str] = set()
    for form, size, test_size in [("10-K", 38, 13), ("20-F", 10, 4), ("40-F", 1, 1)]:
        choices = (
            eligible[eligible["form"].eq(form) & ~eligible["ticker"].isin(seen)]
            .sort_values(["issuer_order", "filing_order"])
            .drop_duplicates("ticker")
            .head(size)
        )
        for index, filing in enumerate(choices.itertuples()):
            seen.add(filing.ticker)
            for passage in filing.excerpts:
                sampled.append(
                    {
                        "ticker": filing.ticker,
                        "accession_number": filing.accession_number,
                        "form": filing.form,
                        "filing_date": filing.filing_date,
                        "source_url": filing.source_url,
                        "split": "test" if index < test_size else "development",
                        **passage,
                        "text_sha256": hashlib.sha256(
                            passage["text"].encode()
                        ).hexdigest(),
                    }
                )
    return pd.DataFrame(sampled)


def labelled_passages(bundle: dict, path: Path) -> pd.DataFrame:
    keys = ["ticker", "accession_number", "start", "end", "text_sha256", "split"]
    with path.open(encoding="utf-8", newline="") as handle:
        labels = pd.DataFrame(csv.DictReader(handle))
    labels[["start", "end"]] = labels[["start", "end"]].astype(int)
    sample = sample_passages(bundle)
    combined = sample.merge(
        labels, on=keys, how="outer", validate="one_to_one", indicator=True
    )
    if not combined["_merge"].eq("both").all():
        raise ValueError("Passage labels and source snapshot differ.")
    if (
        not combined["label"].isin(LABELS).all()
        or combined["reason"].str.strip().eq("").any()
    ):
        raise ValueError("Each passage needs a valid label and review reason.")
    if combined.groupby("ticker")["split"].nunique().gt(1).any():
        raise ValueError("Issuer leakage between development and test.")
    return combined.drop(columns="_merge").assign(
        evidence=lambda rows: rows["label"].isin(EVIDENCE_LABELS)
    )


def _first_results(passages: pd.DataFrame, ranking: str) -> pd.Series:
    ordered = passages.sort_values([ranking, "start"], ascending=[False, True])
    return (
        ordered.drop_duplicates("ticker").set_index("ticker")["evidence"].sort_index()
    )


def evaluate(passages: pd.DataFrame, keywords: list[str]) -> dict:
    """Fit a fixed text model on development issuers and score the held-out set."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import average_precision_score
    from sklearn.pipeline import make_pipeline

    development = passages[passages["split"].eq("development")]
    test = passages[passages["split"].eq("test")].copy()
    model = make_pipeline(
        TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True),
        LogisticRegression(
            C=1.0, class_weight="balanced", solver="liblinear", random_state=42
        ),
    )
    model.fit(development["text"], development["evidence"])
    test["source_order"] = -test["start"]
    test["keyword_density"] = test["text"].map(
        lambda excerpt: count_ai_mentions(excerpt, keywords) * 100 / len(excerpt)
    )
    test["text_model"] = model.decision_function(test["text"])
    available = test.groupby("ticker")["evidence"].any()
    results = {}
    for method in ["source_order", "keyword_density", "text_model"]:
        first = _first_results(test, method)
        results[method] = {
            "first_hits": int(first.sum()),
            "first_hit_rate": float(first.mean()),
            "first_hit_rate_when_evidence_exists": float(first[available].mean()),
            "average_precision": float(
                average_precision_score(test["evidence"], test[method])
            ),
        }

    # Paired resampling keeps all methods paired on the same issuer.
    delta = _first_results(test, "text_model").astype(int) - _first_results(
        test, "source_order"
    ).astype(int)
    bootstrap = np.random.default_rng(42).choice(delta.to_numpy(), (5000, len(delta)))
    gains = np.quantile(bootstrap.mean(axis=1), [0.025, 0.975])
    ordered = test.sort_values(["text_model", "start"], ascending=[False, True])
    top = ordered.drop_duplicates("ticker")
    misses = top[~top["evidence"] & top["ticker"].map(available)]
    return {
        "total_passages": len(passages),
        "issuers": int(passages["ticker"].nunique()),
        "development_passages": len(development),
        "development_issuers": int(development["ticker"].nunique()),
        "test_passages": len(test),
        "test_issuers": len(available),
        "test_issuers_with_evidence": int(available.sum()),
        "test_labels": dict(sorted(Counter(test["label"]).items())),
        "forms": dict(sorted(Counter(passages["form"]).items())),
        "filing_years": sorted(passages["filing_date"].str[:4].unique().tolist()),
        "results": results,
        "model_minus_source_first_hit": float(delta.mean()),
        "model_minus_source_interval": gains.tolist(),
        "misses_with_evidence": misses[["ticker", "source_url", "label", "reason"]]
        .sort_values("ticker")
        .to_dict("records"),
    }
