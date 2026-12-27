#!/usr/bin/env bash
set -e

cd "$(dirname "$0")"

echo "========================================================"
echo "  FitZone - Gym Management & Analytics Web Portal"
echo "  Student: V. Dharshan | Reg No: 732925ITR027"
echo "========================================================"
echo

PYTHON_CMD="python3"
if ! command -v python3 >/dev/null 2>&1; then
    PYTHON_CMD="python"
fi

if ! "$PYTHON_CMD" -c "import flask" >/dev/null 2>&1; then
    echo "Flask not found. Installing dependencies..."
    "$PYTHON_CMD" -m pip install -r "../requirements.txt"
    echo
fi

echo "Starting server for Laptop AND Mobile (same Wi-Fi)..."
echo
"$PYTHON_CMD" app.py
