"""
storage package — JSON-file-backed history log.

Why JSON?
    - No external DB server required
    - Survives restarts
    - Easy to inspect / back up (one file)
    - Perfect for a final-year project demo
"""

from .history import HistoryStore, history_store

__all__ = ["HistoryStore", "history_store"]