"""Vercel serverless entry for LogosWorldAPI.

Thin adapter only — no business logic here. The whole app lives in
``logosworld/app.py`` (``app = FastAPI()``); Vercel's Python runtime looks
for an ``app`` variable in this file and serves every request through it.

The app puts its SQLite cache under ``data/`` by default, honouring
``LOGOSWORLD_DATA_DIR`` and falling back to /tmp when the default is not
writable (Vercel's function filesystem), so import works there too.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from logosworld.app import app  # noqa: E402,F401  (Vercel looks for ``app`` here)
