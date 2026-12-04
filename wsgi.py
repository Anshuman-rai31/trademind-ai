"""Production WSGI entrypoint for Gunicorn / Waitress / Cloud Run / Render."""
from __future__ import annotations

import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from backend.app import create_app

app = create_app(os.environ.get("FLASK_ENV", "production"))
