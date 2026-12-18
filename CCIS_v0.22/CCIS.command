#!/bin/zsh
set -eu
cd -- "${0:A:h}"
if [[ ! -x .venv/bin/python ]]; then
  python3 -m venv .venv
fi
if ! .venv/bin/python -c 'import fastapi, uvicorn; from pydantic import ConfigDict' 2>/dev/null; then
  .venv/bin/python -m pip install -r requirements.txt
fi
if .venv/bin/python - <<'PY'
from urllib.request import urlopen
try:
    with urlopen('http://127.0.0.1:8001/',timeout=1) as response:
        page=response.read().decode()
except OSError:
    raise SystemExit(1)
raise SystemExit(0 if '<title>CCIS v0.22 기업신용정보</title>' in page else 1)
PY
then
  open 'http://127.0.0.1:8001/'
else
  exec .venv/bin/python launch.py
fi
