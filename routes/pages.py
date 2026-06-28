"""
routes/pages.py — Server-rendered HTML routes.

Routes
------
    GET  /                     → home page
    GET  /analysis             → analysis page (upload + run detection)
    GET  /history              → history log page
    GET  /report/<analysis_id> → detailed report for a single analysis
"""

from __future__ import annotations

import logging

from flask import Blueprint, abort, render_template

from storage import history_store

log = logging.getLogger(__name__)

pages_bp = Blueprint("pages", __name__)


@pages_bp.get("/")
def home():
    """Landing page — overview, engine status, call-to-action."""
    stats = history_store.stats()
    return render_template("home.html", stats=stats)


@pages_bp.get("/analysis")
def analysis():
    """The main work page — upload image, run detection."""
    return render_template("analysis.html")


@pages_bp.get("/history")
def history():
    """Paginated-ish history of all past analyses."""
    entries = history_store.list_all()
    return render_template("history.html", entries=entries)


@pages_bp.get("/report/<analysis_id>")
def report(analysis_id: str):
    """Detailed breakdown for a single analysis."""
    entry = history_store.get(analysis_id)
    if not entry:
        abort(404, description=f"Analysis '{analysis_id}' not found.")
    return render_template("report.html", entry=entry)


@pages_bp.get("/about")
def about():
    """Project / team credits page."""
    return render_template("about.html")