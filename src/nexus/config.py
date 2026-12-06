"""Configuration loading for Nexus."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd
import yaml


@dataclass(frozen=True)
class Company:
    ticker: str
    name: str
    country: str
    sector: str
    cik: str | None = None


def project_root() -> Path:
    """Return the repository root (the folder that contains configs/)."""
    return Path(__file__).resolve().parents[2]


def load_config(path: str | Path | None = None) -> dict[str, Any]:
    """Load the YAML config, resolving the default relative to the repo root.

    If ``companies_file`` is set and exists, its rows replace the inline
    ``companies`` list. This keeps a 171-company universe readable in CSV.
    """
    if path is None:
        path = project_root() / "configs" / "base.yaml"
    path = Path(path)
    if not path.is_absolute():
        path = project_root() / path
    with path.open("r", encoding="utf-8") as handle:
        config = yaml.safe_load(handle)

    companies_file = config.get("companies_file")
    if companies_file:
        csv_path = project_root() / companies_file
        if csv_path.exists():
            frame = pd.read_csv(csv_path)
            if "cik" in frame.columns:
                frame["cik"] = frame["cik"].apply(
                    lambda value: str(int(value)).zfill(10) if pd.notna(value) else None
                )
            config["companies"] = frame.to_dict(orient="records")

    return config
