"""
detection/engines.py — Deep-learning inference engines.

Two pre-trained HuggingFace models:
  1. SigLIP — `prithivMLmods/deepfake-detector-model-v1`  (94.4% accuracy)
  2. ViT-v2 — `prithivMLmods/Deep-Fake-Detector-v2-Model` (92.1% accuracy)

Both return a `fake_probability` ∈ [0, 1] (higher = more likely fake).

Models are loaded **lazily** on first use, so the web app boots fast
even if the user hasn't installed torch yet — classical forensics still
work as a fallback.
"""

from __future__ import annotations

import logging
import warnings
from typing import Optional

from PIL import Image

from config import SIGLIP_MODEL, VIT_MODEL, SIGLIP_LOCAL_PATH, VIT_LOCAL_PATH

warnings.filterwarnings("ignore")
log = logging.getLogger(__name__)

# ── Capability flags (mirrors original Tkinter script) ────────────
HAS_TORCH = False
HAS_SIGLIP = False
HAS_VIT = False

# Model holders — populated lazily
_siglip_processor = None
_siglip_model     = None
_vit_processor    = None
_vit_model        = None


def _patch_config_tokens(config_path) -> bool:
    """
    Patch config.json to fix bos_token_id / eos_token_id that violate
    newer transformers vocabulary validation. Returns True if patched.
    """
    try:
        import json
        with open(config_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        changed = False
        for key in ("bos_token_id", "eos_token_id"):
            if key in data and data[key] is not None:
                val = data[key]
                # If it's out of range or non-integer, null it out
                if not isinstance(val, int):
                    data[key] = None
                    changed = True
                elif val > 32000 or val < 0:
                    data[key] = None
                    changed = True
        if changed:
            with open(config_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            print(f"    [autofix] Patched token ids in {config_path.name}")
        return changed
    except Exception as exc:
        print(f"    [autofix] Could not patch {config_path}: {exc}")
        return False


def _try_import_torch() -> None:
    """Import torch + transformers, set capability flags. Safe to call repeatedly."""
    global HAS_TORCH, HAS_SIGLIP, HAS_VIT
    global _siglip_processor, _siglip_model
    global _vit_processor, _vit_model

    if HAS_TORCH:
        return

    try:
        import torch  # noqa: F401
        HAS_TORCH = True
        print(f"[engines] ✅ PyTorch {torch.__version__}")
    except ImportError:
        print("[engines] ❌ PyTorch not installed. Run: pip install torch torchvision")
        return

    try:
        from transformers import (
            AutoImageProcessor,
            SiglipForImageClassification,
            ViTForImageClassification,
            ViTImageProcessor,
        )

        # ── SigLIP ─────────────────────────────────────────────────────────
        # Prefer local models/ folder if it exists; fall back to HuggingFace.
        siglip_src = str(SIGLIP_LOCAL_PATH) if SIGLIP_LOCAL_PATH.exists() else SIGLIP_MODEL
        siglip_local = SIGLIP_LOCAL_PATH.exists()
        print(f"[engines] ⏳ Loading SigLIP from: {siglip_src}")

        # Pre-patch config to avoid transformers 5.x vocabulary validation errors
        cfg_path = SIGLIP_LOCAL_PATH / "config.json"
        if cfg_path.exists():
            _patch_config_tokens(cfg_path)

        try:
            _siglip_processor = AutoImageProcessor.from_pretrained(siglip_src, local_files_only=siglip_local)
            _siglip_model     = SiglipForImageClassification.from_pretrained(siglip_src, local_files_only=siglip_local)
            try:
                _siglip_model.eval()
            except Exception:
                pass  # eval() is non-critical
            HAS_SIGLIP = True
            print("[engines] ✅ SigLIP engine ready.")
        except Exception as exc:
            print(f"[engines] ❌ SigLIP load failed: {type(exc).__name__}: {exc}")
            import traceback
            traceback.print_exc()
            print("[engines]    → place model files in 'models/siglip/' OR ensure internet access")

        # ── ViT-v2 ───────────────────────────────────────────────────────────
        vit_src = str(VIT_LOCAL_PATH) if VIT_LOCAL_PATH.exists() else VIT_MODEL
        vit_local = VIT_LOCAL_PATH.exists()
        print(f"[engines] ⏳ Loading ViT-v2 from: {vit_src}")

        cfg_path = VIT_LOCAL_PATH / "config.json"
        if cfg_path.exists():
            _patch_config_tokens(cfg_path)

        try:
            _vit_processor = ViTImageProcessor.from_pretrained(vit_src, local_files_only=vit_local)
            _vit_model     = ViTForImageClassification.from_pretrained(vit_src, local_files_only=vit_local)
            try:
                _vit_model.eval()
            except Exception:
                pass  # eval() is non-critical
            HAS_VIT = True
            print("[engines] ✅ ViT-v2 engine ready.")
        except Exception as exc:
            print(f"[engines] ❌ ViT-v2 load failed: {type(exc).__name__}: {exc}")
            import traceback
            traceback.print_exc()
            print("[engines]    → place model files in 'models/vit/' OR ensure internet access")

    except Exception as exc:  # pragma: no cover — depends on network / env
        print(f"[engines] ❌ Transformers import failed: {exc}")
        print("[engines]    Run: pip install transformers accelerate")


def run_siglip(pil_img: Image.Image) -> Optional[float]:
    """
    Returns fake_probability ∈ [0, 1], or None if the engine is unavailable.
    Label mapping for SigLIP: 0 → fake, 1 → real.

    Auto-loads the model on first call so the web app doesn't need to
    explicitly call _try_import_torch() at startup.
    """
    if not HAS_SIGLIP:
        _try_import_torch()
    if not HAS_SIGLIP:
        return None
    try:
        import torch
        inputs = _siglip_processor(images=pil_img, return_tensors="pt")
        with torch.no_grad():
            logits = _siglip_model(**inputs).logits
        probs = torch.nn.functional.softmax(logits, dim=1).squeeze().tolist()
        fake_prob = probs[0] if len(probs) == 2 else 0.5
        return float(fake_prob)
    except Exception as exc:
        log.exception("SigLIP error: %s", exc)
        return None


def run_vit(pil_img: Image.Image) -> Optional[float]:
    """
    Returns fake_probability ∈ [0, 1], or None if the engine is unavailable.
    Label mapping is read from id2label so we adapt to whatever the
    upstream model ships with.

    Auto-loads the model on first call so the web app doesn't need to
    explicitly call _try_import_torch() at startup.
    """
    if not HAS_VIT:
        _try_import_torch()
    if not HAS_VIT:
        return None
    try:
        import torch
        inputs = _vit_processor(images=pil_img, return_tensors="pt")
        with torch.no_grad():
            logits = _vit_model(**inputs).logits
        probs = torch.nn.functional.softmax(logits, dim=1).squeeze().tolist()

        id2label = _vit_model.config.id2label  # e.g. {0: 'Realism', 1: 'Deepfake'}
        fake_index = None
        for idx, label in id2label.items():
            if "fake" in str(label).lower() or "deepfake" in str(label).lower():
                fake_index = int(idx)
                break
        if fake_index is None:
            fake_index = 1  # fallback assumption

        fake_prob = probs[fake_index] if fake_index < len(probs) else 0.5
        return float(fake_prob)
    except Exception as exc:
        log.exception("ViT error: %s", exc)
        return None


def ensure_loaded() -> None:
    """Eager-load all DL engines — call from app startup if you want."""
    _try_import_torch()