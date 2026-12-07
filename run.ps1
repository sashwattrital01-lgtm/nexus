param(
    [Parameter(Position = 0)]
    [ValidateSet("universe", "data", "features", "train", "validate", "report", "summarize", "research", "all", "app", "test", "lint")]
    [string]$Command = "all"
)

$env:PYTHONPATH = "src"

switch ($Command) {
    "universe" { python scripts/build_universe.py }
    "data"     { python scripts/download_data.py --config configs/base.yaml }
    "features" { python scripts/build_features.py --config configs/base.yaml }
    "train"    { python scripts/train_model.py --config configs/base.yaml }
    "validate" { python scripts/validate.py --config configs/base.yaml }
    "report"   { python scripts/make_report.py --config configs/base.yaml }
    "summarize" { python scripts/summarize.py }
    "research" { python scripts/build_research.py }
    "all"      {
        python scripts/download_data.py --config configs/base.yaml
        python scripts/build_features.py --config configs/base.yaml
        python scripts/train_model.py --config configs/base.yaml
        python scripts/validate.py --config configs/base.yaml
        python scripts/make_report.py --config configs/base.yaml
        python scripts/summarize.py
        python scripts/build_research.py
    }
    "app"      { python -m streamlit run src/nexus/dashboard/app.py }
    "test"     { python -m pytest -q }
    "lint"     { python -m ruff check src tests scripts }
}
