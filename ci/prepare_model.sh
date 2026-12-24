#!/bin/sh
set -eu

export MLFLOW_TRACKING_URI=http://127.0.0.1:5000
mlflow server --host 127.0.0.1 --port 5000 --workers 1 \
  --backend-store-uri sqlite:///mlflow.db --serve-artifacts \
  --artifacts-destination ./mlartifacts > /tmp/parkcampus-mlflow.log 2>&1 &
mlflow_pid=$!

cleanup() {
  status=$?
  if [ "$status" -ne 0 ]; then
    cat /tmp/parkcampus-mlflow.log
  fi
  kill "$mlflow_pid" 2>/dev/null || true
}
trap cleanup EXIT

python - <<'PY'
from time import monotonic, sleep
from urllib.error import URLError
from urllib.request import urlopen

deadline = monotonic() + 60
while True:
    try:
        with urlopen("http://127.0.0.1:5000/health", timeout=3):
            break
    except (URLError, OSError):
        if monotonic() >= deadline:
            raise
        sleep(1)
PY

python bootstrap_registry.py
python -m registry.export_model
