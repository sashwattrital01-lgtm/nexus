"""The published pilot must replay from the same issuer groups and offsets."""

import json

import pytest

from nexus.config import load_config, project_root
from nexus.nlp.benchmark import evaluate, labelled_passages


def test_published_passage_benchmark_matches_frozen_labels():
    root = project_root()
    bundle = json.loads(
        (root / "reports/research_bundle.json").read_text(encoding="utf-8")
    )
    passages = labelled_passages(bundle, root / "data/passage_labels.csv")
    actual = evaluate(passages, load_config()["nlp"]["ai_keywords"])
    published = json.loads(
        (root / "reports/passage_benchmark.json").read_text(encoding="utf-8")
    )
    assert actual["test_issuers"] == published["test_issuers"]
    assert actual["test_labels"] == published["test_labels"]
    for method, result in actual["results"].items():
        assert result == pytest.approx(published["results"][method], abs=1e-6)
    assert actual["model_minus_source_interval"] == pytest.approx(
        published["model_minus_source_interval"]
    )
