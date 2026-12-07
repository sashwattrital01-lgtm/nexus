FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src

WORKDIR /app

COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir .

COPY .streamlit ./.streamlit
COPY configs ./configs
COPY reports ./reports
COPY data/processed/nlp_signals.parquet ./data/processed/nlp_signals.parquet

EXPOSE 8501

CMD ["streamlit", "run", "src/nexus/dashboard/app.py", "--server.port=8501", "--server.address=0.0.0.0"]
