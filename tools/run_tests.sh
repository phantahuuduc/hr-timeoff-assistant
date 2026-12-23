#!/bin/sh
# HTA-60: chạy kiểm tra của module trên macOS/Linux. Tham số giống tools/run_tests.py.
#   sh tools/run_tests.sh --setup   (lần đầu)      sh tools/run_tests.sh --fast   (không cần Docker)
cd "$(dirname "$0")/.." || exit 1
PY=python3.12
command -v "$PY" >/dev/null 2>&1 || PY=python3
exec "$PY" tools/run_tests.py "$@"
