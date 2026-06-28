"""
app.py — Flask application entry point.

Usage
-----
    pip install -r requirements.txt
    python app.py

Then open http://127.0.0.1:5000 in your browser.
"""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

# ── Make sibling packages importable when running via `python app.py`
sys.path.insert(0, str(Path(__file__).resolve().parent))

from flask import Flask, render_template

from config import (
    DEBUG,
    HOST,
    MAX_CONTENT_MB,
    PORT,
    SECRET_KEY,
    UPLOAD_DIR,
)
from routes import api_bp, pages_bp


def create_app() -> Flask:
    """Application factory — keeps config + extensions testable."""
    app = Flask(
        __name__,
        static_folder="static",
        template_folder="templates",
    )
    app.config.update(
        SECRET_KEY=SECRET_KEY,
        DEBUG=DEBUG,
        MAX_CONTENT_LENGTH=MAX_CONTENT_MB * 1024 * 1024,
        UPLOAD_FOLDER=str(UPLOAD_DIR),
        JSON_SORT_KEYS=False,
    )

    # ── Logging ──────────────────────────────────────────────────
    logging.basicConfig(
        level=logging.INFO if not DEBUG else logging.DEBUG,
        format="[%(asctime)s] %(levelname)s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )

    # ── Blueprints ───────────────────────────────────────────────
    app.register_blueprint(pages_bp)
    app.register_blueprint(api_bp)

    # ── Custom error pages ───────────────────────────────────────
    @app.errorhandler(404)
    def not_found(_e):
        return render_template("error.html", code=404, message="Page not found."), 404

    @app.errorhandler(413)
    def too_large(_e):
        return render_template(
            "error.html",
            code=413,
            message=f"Upload too large. Limit: {MAX_CONTENT_MB} MB.",
        ), 413

    @app.errorhandler(500)
    def server_error(_e):
        return render_template("error.html", code=500, message="Something went wrong."), 500

    # ── Lazy-load DL engines in background (non-blocking) ────────
    if os.environ.get("EAGER_LOAD_MODELS", "0") == "1":
        from detection.engines import ensure_loaded
        ensure_loaded()

    return app


# ── WSGI entry ────────────────────────────────────────────────────
app = create_app()


if __name__ == "__main__":
    banner = """
╔══════════════════════════════════════════════════════════════╗
║           PxileTruth Pro v2 — Web Edition            ║
║                  Final Year Project | 4-Member Team         ║
╚══════════════════════════════════════════════════════════════╝
"""
    print(banner)
    print(f"  Server  : http://{HOST}:{PORT}")
    print(f"  Uploads : {UPLOAD_DIR}")
    print(f"  Storage : data/history.json")
    print(f"  Mode    : {'DEBUG' if DEBUG else 'PRODUCTION'}")
    print()

    app.run(host=HOST, port=PORT, debug=DEBUG, threaded=True)