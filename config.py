"""
config.py — Centralised configuration for PxileTruth Web App.

All tunables live here so deployment + dev environments stay in sync.
"""

import os
from pathlib import Path

# ── Paths ─────────────────────────────────────────────────────────
BASE_DIR      = Path(__file__).resolve().parent
UPLOAD_DIR    = BASE_DIR / "static" / "uploads"
DATA_DIR      = BASE_DIR / "data"
HISTORY_FILE  = DATA_DIR / "history.json"

# Ensure runtime directories exist on import
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
DATA_DIR.mkdir(parents=True, exist_ok=True)

# ── Flask ─────────────────────────────────────────────────────────
SECRET_KEY       = os.environ.get("FLASK_SECRET", "change-me-in-production-please")
DEBUG            = os.environ.get("FLASK_DEBUG", "0") == "1"
MAX_CONTENT_MB   = 25               # Upload size cap
HOST             = os.environ.get("HOST", "0.0.0.0")
PORT             = int(os.environ.get("PORT", "5000"))

# ── Upload rules ──────────────────────────────────────────────────
ALLOWED_EXTS     = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
ALLOWED_MIMES    = {"image/jpeg", "image/png", "image/bmp", "image/webp"}
MAX_IMAGE_PIXELS = 8_000_000         # 8 MP cap — protects against decompression bombs

# ── Detection ─────────────────────────────────────────────────────
# HuggingFace model IDs — first run downloads the weights
SIGLIP_MODEL = "prithivMLmods/deepfake-detector-model-v1"
VIT_MODEL    = "prithivMLmods/Deep-Fake-Detector-v2-Model"

# Local model directories — if these folders exist with the model files inside,
# the app loads them directly instead of hitting HuggingFace. Useful when
# you've pre-downloaded manually or are offline.
#
# Expected layout:
#   models/siglip/  →  config.json, model.safetensors, preprocessor_config.json
#   models/vit/     →  config.json, model.safetensors, preprocessor_config.json
#
# Override with environment variable MODELS_DIR to point elsewhere.
_LOCAL_MODELS_DIR = Path(os.environ.get("MODELS_DIR", str(BASE_DIR / "models")))
SIGLIP_LOCAL_PATH = _LOCAL_MODELS_DIR / "siglip"
VIT_LOCAL_PATH    = _LOCAL_MODELS_DIR / "vit"

# Ensemble weights — DO NOT change without re-validating accuracy
WEIGHT_SIGLIP    = 0.45
WEIGHT_VIT       = 0.35
WEIGHT_CLASSICAL = 0.20

# Verdict thresholds (kept identical to original Tkinter app)
THRESHOLD_REAL_HIGH    = 20   # < 20  → Real Photo (High)
THRESHOLD_REAL_MEDIUM  = 38   # < 38  → Likely Real (Medium)
THRESHOLD_UNCERTAIN    = 55   # < 55  → Uncertain / Edited (Low)
THRESHOLD_FAKE_MEDIUM  = 72   # < 72  → Likely Fake (Medium)
                             # >= 72 → Deepfake (High)

# ── Storage ───────────────────────────────────────────────────────
# JSON file acts as our history store. Rotation/backup is the user's
# responsibility — copy data/history.json before any bulk clear.
HISTORY_MAX_ENTRIES = 500       # soft cap — oldest entries pruned past this