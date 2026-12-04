"""TradeMind Main Routing Blueprint.

Serves the modern React Single Page Application (SPA) as the primary frontend
of the platform, with fallback to compiled static assets and legacy views.
"""
from __future__ import annotations

import os
from pathlib import Path
from flask import Blueprint, abort, current_app, render_template, send_from_directory

from ..config import PROJECT_ROOT

main_bp = Blueprint("main", __name__)

DIST_DIR = PROJECT_ROOT / "static" / "dist"
ASSETS_DIR = DIST_DIR / "assets"


def _is_within_directory(base_dir: Path, target: Path) -> bool:
    """Verify resolved target stays strictly inside resolved base_dir."""
    try:
        base_resolved = str(base_dir.resolve())
        target_resolved = str(target.resolve())
        return os.path.commonpath([base_resolved, target_resolved]) == base_resolved
    except (OSError, ValueError):
        return False


@main_bp.route("/assets/<path:filename>", methods=["GET"])
def serve_dist_assets(filename: str):
    """Serve compiled Vite assets (JS, CSS, images, fonts)."""
    candidate = ASSETS_DIR / filename
    if _is_within_directory(ASSETS_DIR, candidate) and candidate.is_file():
        return send_from_directory(str(ASSETS_DIR), filename)
    abort(404)


@main_bp.route("/", methods=["GET"])
def index():
    """Renders the primary React application frontend, or Jinja template during tests/fallback."""
    # When not in testing mode, serve compiled Vite React SPA if present
    if not current_app.config.get("TESTING"):
        index_file = DIST_DIR / "index.html"
        if index_file.is_file():
            return send_from_directory(str(DIST_DIR), "index.html")

    # Fallback / testing Jinja2 template
    context = {
        "app_name": current_app.config.get("APP_NAME", "TradeMind"),
        "version": current_app.config.get("APP_VERSION", "0.1.0"),
        "phase": current_app.config.get("PHASE", "Phase 1: Project Setup"),
        "env": current_app.config.get("ENV", "development"),
    }
    return render_template("index.html", **context)


@main_bp.route("/legacy", methods=["GET"])
def legacy_index():
    """Renders the legacy Jinja2 HTML5 landing page."""
    context = {
        "app_name": current_app.config.get("APP_NAME", "TradeMind"),
        "version": current_app.config.get("APP_VERSION", "0.1.0"),
        "phase": current_app.config.get("PHASE", "Phase 1: Project Setup"),
        "env": current_app.config.get("ENV", "development"),
    }
    return render_template("index.html", **context)


@main_bp.route("/<path:path>", methods=["GET"])
def spa_fallback(path: str):
    """SPA fallback routing for React client-side paths."""
    # In testing environment, non-existent routes must return 404
    if current_app.config.get("TESTING"):
        abort(404)

    # Never intercept API, health, or static routes
    if path.startswith("api/") or path.startswith("static/") or path == "health" or path == "api/health":
        abort(404)

    # Check if direct file exists safely inside dist
    candidate = DIST_DIR / path
    if _is_within_directory(DIST_DIR, candidate) and candidate.is_file():
        return send_from_directory(str(DIST_DIR), path)

    # Serve React SPA index.html
    index_file = DIST_DIR / "index.html"
    if index_file.is_file():
        return send_from_directory(str(DIST_DIR), "index.html")

    abort(404)
