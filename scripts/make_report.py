"""Build the five-page executive PDF brief."""

from __future__ import annotations

import argparse

from nexus.config import load_config, project_root
from nexus.reporting.pdf import build_pdf


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default=None)
    args = parser.parse_args()

    config = load_config(args.config)
    out_path = build_pdf(project_root(), config)
    print(f"Saved brief -> {out_path}")


if __name__ == "__main__":
    main()
