#!/bin/sh
cd "$(dirname "$0")"
if [ -x ".venv/bin/python" ]; then
    exec ".venv/bin/python" gui.py
fi
exec python3 gui.py
