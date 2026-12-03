#!/bin/sh
cd "$(dirname "$0")"
for python in ".venv312/bin/python" ".venv/bin/python"; do
    if [ -x "$python" ]; then
        exec "$python" gui.py
    fi
done
if command -v python3.12 >/dev/null 2>&1; then
    exec python3.12 gui.py
fi
printf '%s\n' "Python 3.12 not found. Install it from https://www.python.org/downloads/macos/ and follow the README setup steps."
exit 1
