"""Build the portable research bundle from cached annual filings."""

import json
import os
from tempfile import NamedTemporaryFile

from nexus.config import load_config, project_root
from nexus.research import build_research


def main() -> None:
    root = project_root()
    bundle = build_research(root, load_config())
    target = root / "reports/research_bundle.json"
    # A failed or interrupted build leaves the previous complete bundle intact.
    with NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=target.parent, delete=False
    ) as handle:
        json.dump(
            bundle, handle, ensure_ascii=False, allow_nan=False, separators=(",", ":")
        )
        temporary = handle.name
    os.replace(temporary, target)
    print(f"Built research bundle for {len(bundle['filings'])} filings.")


if __name__ == "__main__":
    main()
