PYTHON ?= python
export PYTHONPATH := src

.PHONY: setup universe data features train validate report summarize research all app test lint format clean

setup:
	$(PYTHON) -m pip install -e ".[dev]"

universe:
	$(PYTHON) scripts/build_universe.py

data:
	$(PYTHON) scripts/download_data.py --config configs/base.yaml

features:
	$(PYTHON) scripts/build_features.py --config configs/base.yaml

train:
	$(PYTHON) scripts/train_model.py --config configs/base.yaml

validate:
	$(PYTHON) scripts/validate.py --config configs/base.yaml

report:
	$(PYTHON) scripts/make_report.py --config configs/base.yaml

summarize:
	$(PYTHON) scripts/summarize.py

research:
	$(PYTHON) scripts/build_research.py

all: data features train validate report research

app:
	$(PYTHON) -m streamlit run src/nexus/dashboard/app.py

test:
	$(PYTHON) -m pytest -q

lint:
	$(PYTHON) -m ruff check src tests scripts

format:
	$(PYTHON) -m ruff format src tests scripts

clean:
	rm -rf reports/*.csv reports/*.parquet reports/figures/*.png
