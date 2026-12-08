"""Reproduce the Nexus passage evaluation from the committed snapshot."""

import argparse
import json
from pathlib import Path

from nexus.config import load_config, project_root
from nexus.nlp.benchmark import LABELS, evaluate, labelled_passages, sample_passages

METHODS = {
    "source_order": "Source order",
    "keyword_density": "Keyword density",
    "text_model": "TF-IDF logistic regression",
}


def report_markdown(report: dict) -> str:
    lower, upper = report["model_minus_source_interval"]
    lines = [
        "# Filing passage benchmark",
        "",
        (
            f"The pilot reviewed {report['total_passages']} excerpts from {report['issuers']} issuers. "
            f"The test uses {report['test_passages']} excerpts from {report['test_issuers']} held-out issuers. "
            f"{report['test_issuers_with_evidence']} of those issuers have eligible evidence in the available excerpts."
        ),
        "",
        "| Ranking | First hit | First hit when evidence exists | Average precision |",
        "| --- | ---: | ---: | ---: |",
    ]
    for name, row in report["results"].items():
        lines.append(
            f"| {METHODS[name]} | {row['first_hits']}/{report['test_issuers']} "
            f"({row['first_hit_rate']:.1%}) | {row['first_hit_rate_when_evidence_exists']:.1%} "
            f"| {row['average_precision']:.3f} |"
        )
    lines.extend(
        [
            "",
            (
                f"The model changed the first-hit rate versus source order by "
                f"{report['model_minus_source_first_hit'] * 100:+.1f} percentage points. "
                f"The paired issuer bootstrap interval runs from {lower * 100:+.1f} to {upper * 100:+.1f} points."
            ),
            "",
            "## Held-out label counts",
            "",
        ]
    )
    for label, description in LABELS.items():
        lines.append(f"- {description} — {report['test_labels'].get(label, 0)}")
    lines.extend(
        ["", "## First-result misses where eligible evidence was available", ""]
    )
    for row in report["misses_with_evidence"]:
        lines.append(
            f"- {row['ticker']} — {row['reason']}. [SEC filing]({row['source_url']})"
        )
    lines.extend(
        [
            "",
            (
                "The labels are a single AI review of short, keyword-selected excerpts. "
                "The pilot measures triage within those excerpts. Whole-filing recall, reviewer agreement, "
                "and time savings require separate evaluation."
            ),
            "",
            "[Sampling and labels](../docs/VALIDATION_PROTOCOL.md#passage-triage-pilot)",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    root = project_root()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--bundle", type=Path, default=root / "reports/research_bundle.json"
    )
    parser.add_argument(
        "--sample", type=Path, help="Write unlabelled candidate passages to this CSV."
    )
    args = parser.parse_args()
    bundle = json.loads(args.bundle.read_text(encoding="utf-8"))
    if args.sample:
        sample_passages(bundle).to_csv(args.sample, index=False)
        return
    passages = labelled_passages(bundle, root / "data/passage_labels.csv")
    report = evaluate(passages, load_config()["nlp"]["ai_keywords"])
    (root / "reports/passage_benchmark.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    markdown = report_markdown(report)
    (root / "reports/passage_benchmark.md").write_text(markdown, encoding="utf-8")
    print(markdown)


if __name__ == "__main__":
    main()
