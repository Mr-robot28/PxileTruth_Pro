"""
routes/api.py — JSON API endpoints.

Endpoints
---------
    GET    /api/health           → engine availability + uptime info
    POST   /api/analyse          → upload + analyse in one shot (returns full entry)
    GET    /api/history          → list all entries (newest first)
    GET    /api/history/<id>     → single entry detail
    DELETE /api/history          → wipe all entries
    GET    /api/history/<id>/image → serve the uploaded image file
"""

from __future__ import annotations

import logging
import os
import time
from pathlib import Path

from flask import Blueprint, abort, current_app, jsonify, request, send_from_directory
from werkzeug.utils import secure_filename

from config import UPLOAD_DIR
from detection import analyse_image
from detection.engines import HAS_SIGLIP, HAS_VIT
from storage import history_store
from storage.history import _sanitize
from utils.validators import ValidationError, allowed_file, safe_pil_open, secure_random_filename

log = logging.getLogger(__name__)

api_bp = Blueprint("api", __name__, url_prefix="/api")

_STARTED_AT = time.time()


# ── Health ────────────────────────────────────────────────────────

@api_bp.get("/health")
def health():
    return jsonify({
        "status": "ok",
        "uptime_sec": round(time.time() - _STARTED_AT, 1),
        "engines": {
            "siglip":    HAS_SIGLIP,
            "vit":       HAS_VIT,
            "classical": True,
        },
        "history_total": history_store.stats()["total"],
    })


# ── Analyse ───────────────────────────────────────────────────────

@api_bp.post("/analyse")
def analyse():
    """
    Accept a multipart/form-data upload under field name 'image',
    run the full ensemble, persist the result, return it as JSON.
    """
    if "image" not in request.files:
        return jsonify({"ok": False, "error": "No file part (expected 'image')."}), 400

    file = request.files["image"]
    if not file or not file.filename:
        return jsonify({"ok": False, "error": "No file selected."}), 400

    if not allowed_file(file.filename):
        return jsonify({
            "ok": False,
            "error": f"Unsupported file type. Allowed: JPG, PNG, BMP, WEBP."
        }), 400

    # ── Save upload to disk ──────────────────────────────────────
    safe_name = secure_random_filename(file.filename)
    save_path = Path(UPLOAD_DIR) / safe_name
    try:
        file.save(save_path)
    except Exception as exc:
        log.exception("Failed to save upload")
        return jsonify({"ok": False, "error": f"Could not save file: {exc}"}), 500

    # ── Verify it's actually a real image ────────────────────────
    try:
        safe_pil_open(str(save_path))
    except ValidationError as exc:
        save_path.unlink(missing_ok=True)
        return jsonify({"ok": False, "error": str(exc)}), 400

    # ── Run detection ────────────────────────────────────────────
    try:
        verdict = analyse_image(str(save_path))
    except ValidationError as exc:
        save_path.unlink(missing_ok=True)
        return jsonify({"ok": False, "error": str(exc)}), 400
    except Exception as exc:
        log.exception("Detection failure")
        save_path.unlink(missing_ok=True)
        return jsonify({"ok": False, "error": f"Detection failed: {exc}"}), 500

    # ── Build history entry ──────────────────────────────────────
    entry = {
        "filename":             secure_filename(file.filename),
        "stored_filename":      safe_name,
        "file_type":            Path(file.filename).suffix.lower().lstrip("."),
        "file_size_kb":         round(os.path.getsize(save_path) / 1024, 1),
        "processing_time_sec":  verdict["processing_time_sec"],
        "verdict":              verdict["primary"],
        "confidence":           verdict["confidence"],
        "fake_pct":             verdict["fake_pct"],
        "category_scores":      verdict["category_scores"],
        "siglip_fake":          verdict["siglip_fake"],
        "vit_fake":             verdict["vit_fake"],
        "classical_score":      verdict["classical_score"],
        "findings":             verdict["findings"],
        "classical":            verdict["classical"],
        "engines_available":    verdict["engines_available"],
        "image_url":            f"/api/history/image/{safe_name}",
    }

    # Sanitize once — kills numpy float32/int64/ndarray anywhere in the tree
    # so both json.dump() (file write) and jsonify() (HTTP response) are safe.
    entry = _sanitize(entry)

    entry_id = history_store.add(entry)
    entry["id"] = entry_id
    return jsonify({"ok": True, "entry": entry})


# ── History ───────────────────────────────────────────────────────

@api_bp.get("/history")
def history_list():
    return jsonify({
        "ok": True,
        "count": history_store.stats()["total"],
        "entries": history_store.list_all(),
    })


@api_bp.get("/history/<entry_id>")
def history_detail(entry_id: str):
    entry = history_store.get(entry_id)
    if not entry:
        abort(404, description="Entry not found.")
    return jsonify({"ok": True, "entry": entry})


@api_bp.delete("/history")
def history_clear():
    removed = history_store.clear()
    return jsonify({"ok": True, "removed": removed})


@api_bp.get("/history/image/<filename>")
def history_image(filename: str):
    """Serve an uploaded image — read-only, validated filename."""
    safe = secure_filename(filename)
    if not safe or not (Path(UPLOAD_DIR) / safe).exists():
        abort(404)
    return send_from_directory(UPLOAD_DIR, safe)


# ── Error handlers ────────────────────────────────────────────────

@api_bp.errorhandler(413)
def too_large(_):
    return jsonify({"ok": False, "error": "Upload too large."}), 413


@api_bp.errorhandler(404)
def not_found(_):
    return jsonify({"ok": False, "error": "Not found."}), 404