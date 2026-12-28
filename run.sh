#!/usr/bin/env bash
# Convenience launcher for Linux: uses the venv if present, else the system Python.
# Passes any arguments straight to the scanner, e.g.  ./run.sh --fast
cd "$(dirname "$0")"
if [ -x "./venv/bin/python" ]; then
    PY="./venv/bin/python"
else
    PY="python3"
fi
exec sudo "$PY" nmap_pro.py "$@"
