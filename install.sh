#!/bin/sh
set -eu
cd "$(dirname "$0")"
[ "$(uname -s)" = Darwin ] || { echo "macOS is required" >&2; exit 1; }
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
npm ci
node node_modules/electron/install.js
