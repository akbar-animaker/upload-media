#!/usr/bin/env bash
# Run the video downloader from the project root (creates venv on first use).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

pick_python() {
  for cmd in python3.12 python3.11 python3.10 python3; do
    if "$cmd" --version &>/dev/null; then
      echo "$cmd"
      return 0
    fi
  done
  echo "No working Python 3 found. Install Python 3.9+ or run: pyenv local 3.10.12" >&2
  return 1
}

PYTHON="$(pick_python)" || exit 1

if [[ ! -d .venv ]]; then
  echo "→ Creating virtual environment ($("$PYTHON" --version))..."
  "$PYTHON" -m venv .venv
  .venv/bin/pip install -q -r requirements.txt
  echo "→ Dependencies installed."
elif ! .venv/bin/python -c "import requests, yt_dlp" 2>/dev/null; then
  .venv/bin/pip install -q -r requirements.txt
fi

# No args → web UI (download in Python, play in browser)
if [[ $# -eq 0 ]]; then
  exec .venv/bin/python server.py
fi

exec .venv/bin/python download_video.py "$@"
