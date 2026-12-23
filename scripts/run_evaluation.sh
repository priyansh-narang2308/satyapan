#!/usr/bin/env bash
# Reproduce the evaluation from stored evidence (no GPU). With PATRAM_URL set, `read` fills in missing documents first.
# Stops with a clear message at the first missing input. It never invents one.
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONPATH=src
PY=${PYTHON:-.venv/bin/python}
if [[ -n "${PATRAM_URL:-}" ]]; then
  $PY -m satyapan.datagen.verify
  for s in calib certify2 test_heldout stress cord_test; do $PY -m satyapan.evaluate.runner read --split "$s"; done
fi
$PY -m satyapan.evaluate.runner fit
# The first attempt (rules version 2 on `certify`) is recorded in results/certify. To repeat it: git checkout ae295c6
for s in certify2 test_heldout stress cord_test; do $PY -m satyapan.evaluate.runner evaluate --split "$s"; done
