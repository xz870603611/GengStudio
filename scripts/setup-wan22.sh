#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
base="$HOME/Library/Application Support/GengStudio"
python="$base/venv/bin/python"
if [[ ! -x "$python" ]]; then
  echo '请先运行 bash scripts/setup.sh' >&2
  exit 1
fi
"$python" -m pip install --no-deps 'git+https://github.com/sarthakrawool/shuttrr.git@22a8b6c0a2577c2caa465790b948eb7c74da76d6'
"$python" scripts/download-wan22.py
