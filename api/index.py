"""Vercel serverless entry for LogosWorldAPI.

Thin adapter only — no business logic here. The whole app lives in
``logosworld/app.py`` (``app = FastAPI()``); Vercel's Python runtime looks
for an ``app`` variable in this file and serves every request through it.

NOTE (read before deploying): the app creates its SQLite cache at
``data/cache.sqlite3`` at import time (hardcoded path, no env override).
Vercel's function filesystem is read-only outside /tmp, so the import
fails there until the app learns to put the cache under /tmp. The adapter
itself changes nothing about that — see the report for the one-line fix.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from logosworld.app import app  # noqa: E402,F401  (Vercel looks for ``app`` here)
