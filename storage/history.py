"""
storage/history.py — Append-only history log persisted as JSON.

Design notes
------------
* Single JSON file at data/history.json, schema:
    {
      "version": 1,
      "entries": [
        { id, timestamp, filename, file_type, file_size_kb,
          processing_time_sec, verdict, confidence, fake_pct,
          category_scores, siglip_fake, vit_fake, classical_score,
          image_url, findings, engines_available },
        ...
      ]
    }
* Thread-safe writes via threading.Lock — Flask under threaded WSGI can
  have multiple workers writing at the same time.
* Atomic write pattern: write to a temp file then os.replace().
"""

from __future__ import annotations

import json
import logging
import os
import threading
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from config import HISTORY_FILE, HISTORY_MAX_ENTRIES

log = logging.getLogger(__name__)

SCHEMA_VERSION = 1


def _sanitize(obj: Any) -> Any:
    """
    Recursively convert numpy / non-JSON-native values into plain Python
    so json.dump never explodes on float32 / int64 / ndarray values
    leaking up from the detection pipeline.
    """
    # numpy scalars (float32, float64, int32, int64, bool_, …)
    try:
        shape = getattr(obj, "shape", None)
        if callable(getattr(obj, "item", None)) and shape is not None and len(shape) == 0:
            return obj.item()
    except Exception:
        pass
    # numpy ndarray → list
    if callable(getattr(obj, "tolist", None)):
        try:
            return obj.tolist()
        except Exception:
            pass
    # dict / list — recurse
    if isinstance(obj, dict):
        return {k: _sanitize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, set)):
        return [_sanitize(v) for v in obj]
    # bytes → str (avoid binary blobs in JSON)
    if isinstance(obj, (bytes, bytearray)):
        try:
            return obj.decode("utf-8", errors="replace")
        except Exception:
            return str(obj)
    return obj


class HistoryStore:
    """JSON-file-backed history store with thread-safe writes."""

    def __init__(self, path=HISTORY_FILE):
        self.path = path
        self._lock = threading.Lock()
        self._ensure_file()

    # ── internals ───────────────────────────────────────────────

    def _ensure_file(self) -> None:
        if not self.path.exists():
            self._write_atomic({"version": SCHEMA_VERSION, "entries": []})

    def _read(self) -> Dict:
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if "entries" not in data:
                data["entries"] = []
            return data
        except (FileNotFoundError, json.JSONDecodeError):
            return {"version": SCHEMA_VERSION, "entries": []}

    def _write_atomic(self, data: Dict) -> None:
        """Write JSON to a tmp file then atomically replace — survives crashes."""
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(_sanitize(data), fh, indent=2, ensure_ascii=False)
        os.replace(tmp, self.path)

    # ── public API ──────────────────────────────────────────────

    def add(self, entry: Dict) -> str:
        """Append an entry; returns the new entry's id."""
        with self._lock:
            data = self._read()
            entry_id = uuid.uuid4().hex[:12]
            entry["id"] = entry_id
            entry.setdefault("timestamp", datetime.utcnow().isoformat(timespec="seconds") + "Z")
            data["entries"].append(entry)

            # Rotate if we exceed the soft cap — keep newest
            if len(data["entries"]) > HISTORY_MAX_ENTRIES:
                data["entries"] = data["entries"][-HISTORY_MAX_ENTRIES:]

            self._write_atomic(data)
            log.info("History entry %s stored — total=%d", entry_id, len(data["entries"]))
            return entry_id

    def list_all(self) -> List[Dict]:
        """Return entries sorted newest-first."""
        with self._lock:
            data = self._read()
        return sorted(data["entries"], key=lambda e: e["timestamp"], reverse=True)

    def get(self, entry_id: str) -> Optional[Dict]:
        with self._lock:
            data = self._read()
        for entry in data["entries"]:
            if entry["id"] == entry_id:
                return entry
        return None

    def clear(self) -> int:
        """Wipe all entries. Returns the number of entries removed."""
        with self._lock:
            data = self._read()
            count = len(data["entries"])
            data["entries"] = []
            self._write_atomic(data)
            log.info("History cleared — removed %d entries", count)
            return count

    def stats(self) -> Dict:
        """Quick aggregate counts for the dashboard / health check."""
        with self._lock:
            data = self._read()
        entries = data["entries"]
        return {
            "total":     len(entries),
            "real":      sum(1 for e in entries if (e.get("fake_pct") or 0) < 38),
            "uncertain": sum(1 for e in entries if 38 <= (e.get("fake_pct") or 0) < 55),
            "fake":      sum(1 for e in entries if (e.get("fake_pct") or 0) >= 55),
        }


# Module-level singleton — imported by routes
history_store = HistoryStore()