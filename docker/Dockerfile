FROM python:3.14-slim AS dependencies
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_DISABLE_PIP_VERSION_CHECK=1 MLFLOW_DISABLE_AGENT_HINT=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && useradd --create-home --uid 10001 parkcampus \
    && chown parkcampus:parkcampus /app

FROM dependencies AS tracking
RUN mkdir /state && chown parkcampus:parkcampus /state
USER 10001
EXPOSE 5000
CMD ["mlflow", "server", "--host", "0.0.0.0", "--port", "5000", "--workers", "1", "--backend-store-uri", "sqlite:////state/mlflow.db", "--serve-artifacts", "--artifacts-destination", "/state/artifacts", "--allowed-hosts", "mlflow:5000,127.0.0.1:*,localhost:*"]

FROM dependencies AS bootstrap
COPY data/ data/
COPY training/ training/
COPY registry/ registry/
COPY docker/bootstrap_registry.py bootstrap_registry.py
USER 10001
CMD ["python", "bootstrap_registry.py"]

FROM bootstrap AS ci-env
USER root
COPY requirements-dev.txt .
RUN pip install --no-cache-dir -r requirements-dev.txt && install -d -o parkcampus -g parkcampus /app/api
COPY api/app.py api/app.py
COPY ci/prepare_model.sh ci/prepare_model.sh
COPY tests/ tests/
USER 10001

FROM dependencies AS online
COPY api/app.py api/app.py
USER 10001
EXPOSE 8000
HEALTHCHECK --interval=5s --timeout=3s --start-period=30s --retries=6 CMD ["python", "-c", "from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/health', timeout=2).close()"]
CMD ["python", "-m", "uvicorn", "api.app:app", "--host", "0.0.0.0", "--port", "8000"]

FROM online AS standalone
ENV PARKCAMPUS_MODEL_DIR=/app/api/model
COPY api/model/ api/model/
