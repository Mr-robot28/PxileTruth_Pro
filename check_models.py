"""
check_models.py — Quick diagnostic to see if the DL models are loaded.

Run this BEFORE starting the app if you want to verify everything's set up:

    python check_models.py

It will tell you:
    - Whether torch + transformers are installed
    - Whether the local models/ folder has the right files
    - Whether each model loads successfully
"""

from __future__ import annotations

import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

def check(label: str, ok: bool, hint: str = "") -> None:
    icon = "✅" if ok else "❌"
    print(f"  {icon} {label}")
    if hint:
        print(f"      → {hint}")

def main() -> int:
    print("=" * 60)
    print(" Deepfake Detector — Model Diagnostics")
    print("=" * 60)

    # ── Python deps ────────────────────────────────────────────
    print("\n[1] Python dependencies")
    try:
        import torch
        check(f"PyTorch {torch.__version__}", True)
    except ImportError:
        check("PyTorch", False, "Run: pip install torch torchvision")

    try:
        import transformers
        check(f"Transformers {transformers.__version__}", True)
    except ImportError:
        check("Transformers", False, "Run: pip install transformers accelerate")

    # ── Local model folders ────────────────────────────────────
    print("\n[2] Local model folders (./models/)")
    siglip_dir = BASE_DIR / "models" / "siglip"
    vit_dir    = BASE_DIR / "models" / "vit"

    siglip_files = list(siglip_dir.glob("*")) if siglip_dir.exists() else []
    vit_files    = list(vit_dir.glob("*"))    if vit_dir.exists()    else []

    check(
        f"models/siglip/ ({len(siglip_files)} files)",
        siglip_dir.exists() and len(siglip_files) >= 2,
        "Need: config.json + model.safetensors + preprocessor_config.json"
    )
    check(
        f"models/vit/ ({len(vit_files)} files)",
        vit_dir.exists() and len(vit_files) >= 2,
        "Need: config.json + model.safetensors + preprocessor_config.json"
    )

    # ── Try loading ─────────────────────────────────────────────
    print("\n[3] Engine load test")
    try:
        # Import the MODULE (not the names) so we read live attribute values.
        # `from X import Y` snapshots Y at import time and ignores later mutations.
        from detection import engines
        engines._try_import_torch()

        siglip_loaded = engines.HAS_SIGLIP
        vit_loaded    = engines.HAS_VIT

        check("SigLIP loaded", siglip_loaded, "Check errors below" if not siglip_loaded else "")
        check("ViT-v2 loaded",  vit_loaded,   "Check errors below" if not vit_loaded  else "")

        if not siglip_loaded or not vit_loaded:
            print("\n[4] Detailed load attempt (full traceback)")

            # Auto-fix common config issues (transformers 5.x stricter validation)
            for name, path in [("SigLIP", siglip_dir), ("ViT-v2", vit_dir)]:
                cfg = path / "config.json"
                if cfg.exists():
                    try:
                        import json
                        with open(cfg) as f:
                            data = json.load(f)
                        changed = False
                        for key in ("bos_token_id", "eos_token_id"):
                            if key in data and not isinstance(data[key], (type(None), int)):
                                data[key] = None
                                changed = True
                            elif key in data and isinstance(data[key], int) and data[key] > 32000:
                                data[key] = None
                                changed = True
                        if changed:
                            with open(cfg, "w") as f:
                                json.dump(data, f, indent=2)
                            print(f"  🔧 Patched {name} config.json (fixed token ids)")
                    except Exception as exc:
                        print(f"  ⚠️ Could not auto-patch {name} config: {exc}")

            import traceback
            try:
                from transformers import AutoImageProcessor, SiglipForImageClassification
                from config import SIGLIP_LOCAL_PATH
                print(f"\n  Trying SigLIP from: {SIGLIP_LOCAL_PATH}")
                AutoImageProcessor.from_pretrained(str(SIGLIP_LOCAL_PATH), local_files_only=True)
                SiglipForImageClassification.from_pretrained(str(SIGLIP_LOCAL_PATH), local_files_only=True)
                print("  ✅ SigLIP loads OK after patching")
            except Exception as exc:
                print(f"  ❌ SigLIP load failed with:")
                traceback.print_exc()

            try:
                from transformers import ViTImageProcessor, ViTForImageClassification
                from config import VIT_LOCAL_PATH
                print(f"\n  Trying ViT from: {VIT_LOCAL_PATH}")
                ViTImageProcessor.from_pretrained(str(VIT_LOCAL_PATH), local_files_only=True)
                ViTForImageClassification.from_pretrained(str(VIT_LOCAL_PATH), local_files_only=True)
                print("  ✅ ViT loads OK after patching")
            except Exception as exc:
                print(f"  ❌ ViT load failed with:")
                traceback.print_exc()

    except Exception as exc:
        import traceback
        check(f"Engine load error: {exc}", False)
        traceback.print_exc()

    # ── Summary ─────────────────────────────────────────────────
    # Read flags through the module so we see current values, not import-time snapshots.
    from detection import engines
    print("\n" + "=" * 60)
    print(" Summary")
    print("=" * 60)
    if engines.HAS_SIGLIP and engines.HAS_VIT:
        print("  🎉 Both DL engines ready — full 3-engine mode active.")
    elif engines.HAS_SIGLIP or engines.HAS_VIT:
        print("  ⚠️  Only one DL engine loaded — accuracy will be reduced.")
        print("      App still works, but ensemble redistributes the missing weight.")
    else:
        print("  ❌ No DL engines loaded — running in classical-only mode.")
        print("      Accuracy will be much lower.")
        print()
        print("  Fix options:")
        print("    A) Run app once with stable internet — auto-downloads models")
        print("    B) Manually download model files into models/siglip/ and models/vit/")
        print("       See README.md → 'Manual model download' section")

    print()
    return 0 if (engines.HAS_SIGLIP and engines.HAS_VIT) else 1


if __name__ == "__main__":
    sys.exit(main())