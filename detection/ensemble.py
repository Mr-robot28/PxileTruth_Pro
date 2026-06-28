"""
detection/ensemble.py — The verdict engine.

Combines the two DL engines + five classical forensics modules into a
single fake-score, then maps that to a human-readable label.

This function preserves the exact math from the original Tkinter project.
The only thing that changed is the input source (image_path string instead
of a Tk variable) and the output structure (dict serialisable to JSON).
"""

from __future__ import annotations

import logging
import time
from typing import Dict

from PIL import Image

from config import (
    THRESHOLD_REAL_HIGH,
    THRESHOLD_REAL_MEDIUM,
    THRESHOLD_UNCERTAIN,
    THRESHOLD_FAKE_MEDIUM,
    WEIGHT_SIGLIP,
    WEIGHT_VIT,
    WEIGHT_CLASSICAL,
)

from .engines import HAS_SIGLIP, HAS_VIT, run_siglip, run_vit
from .forensics import (
    analyze_ela,
    analyze_frequency,
    analyze_metadata,
    analyze_noise,
    analyze_texture,
    load_image,
)

log = logging.getLogger(__name__)


def compute_verdict(pil_img: Image.Image, image_path: str, cv_img) -> Dict:
    """
    Weighted ensemble:
        SigLIP     — 45 %   (highest accuracy model)
        ViT-v2     — 35 %   (second DL model)
        Classical  — 20 %   (forensic support signals)

    If a DL engine is unavailable its weight is redistributed to classical
    so the score remains bounded in [0, 100].
    """

    # ── DL scores ────────────────────────────────────────────────
    siglip_fake = run_siglip(pil_img)   # None if unavailable
    vit_fake    = run_vit(pil_img)

    # ── Classical forensics ───────────────────────────────────────
    classical = {
        "ela":       analyze_ela(pil_img),
        "noise":     analyze_noise(cv_img),
        "metadata":  analyze_metadata(image_path),
        "frequency": analyze_frequency(cv_img),
        "texture":   analyze_texture(cv_img),
    }
    classical_weights = {"ela": 0.20, "noise": 0.25, "metadata": 0.15,
                         "frequency": 0.20, "texture": 0.20}
    classical_score = sum(
        classical[k]["suspicion"] * classical_weights[k]
        for k in classical_weights
    )  # 0–1

    # ── Weighted ensemble ─────────────────────────────────────────
    total_w    = 0.0
    fake_score = 0.0

    if siglip_fake is not None:
        fake_score += siglip_fake * WEIGHT_SIGLIP
        total_w    += WEIGHT_SIGLIP
    if vit_fake is not None:
        fake_score += vit_fake * WEIGHT_VIT
        total_w    += WEIGHT_VIT

    classical_w = 1.0 - total_w             # whatever weight is left (always >= 0.20)
    fake_score += classical_score * classical_w
    fake_pct    = fake_score * 100            # 0–100

    # ── Verdict label ─────────────────────────────────────────────
    if fake_pct < THRESHOLD_REAL_HIGH:
        primary = "✅ Real Photo"
        confidence = "High"
    elif fake_pct < THRESHOLD_REAL_MEDIUM:
        primary = "🟢 Likely Real"
        confidence = "Medium"
    elif fake_pct < THRESHOLD_UNCERTAIN:
        primary = "🟡 Uncertain / Edited"
        confidence = "Low"
    elif fake_pct < THRESHOLD_FAKE_MEDIUM:
        primary = "🟠 Likely Fake / AI"
        confidence = "Medium"
    else:
        primary = "🔴 Deepfake / AI-Generated"
        confidence = "High"

    # ── Category breakdown (sums to 100 %) ────────────────────────
    real_s = max(0.0, 100 - fake_pct * 1.15)
    df_s   = fake_pct * 0.55
    ai_s   = fake_pct * 0.35
    ed_s   = fake_pct * 0.10
    total  = real_s + df_s + ai_s + ed_s
    if total > 0:
        real_s, df_s, ai_s, ed_s = [v / total * 100 for v in (real_s, df_s, ai_s, ed_s)]

    rounded = [round(real_s), round(df_s), round(ai_s), round(ed_s)]
    diff    = 100 - sum(rounded)
    if diff:
        rounded[[real_s, df_s, ai_s, ed_s].index(max(real_s, df_s, ai_s, ed_s))] += diff

    # ── Findings roll-up ──────────────────────────────────────────
    all_findings = []
    for v in classical.values():
        all_findings.extend(v.get("findings", []))

    return {
        "fake_pct":        round(fake_pct, 1),
        "primary":         primary,
        "confidence":      confidence,
        "findings":        all_findings[:12],
        "siglip_fake":     siglip_fake,
        "vit_fake":        vit_fake,
        "classical_score": round(classical_score * 100, 1),
        "category_scores": {
            "real":     rounded[0],
            "deepfake": rounded[1],
            "aigen":    rounded[2],
            "edited":   rounded[3],
        },
        "classical": classical,
    }


def analyse_image(image_path: str) -> Dict:
    """
    Top-level convenience: load → analyse → package with timing + meta.

    Returns a fully JSON-serialisable dict that the API layer can return
    directly to the frontend.
    """
    started = time.perf_counter()
    pil_img, cv_img = load_image(image_path)
    verdict = compute_verdict(pil_img, image_path, cv_img)
    elapsed = round(time.perf_counter() - started, 3)

    verdict["processing_time_sec"] = elapsed
    verdict["image_path"]          = image_path
    verdict["engines_available"]   = {
        "siglip": HAS_SIGLIP,
        "vit":    HAS_VIT,
    }

    # Round DL scores for clean JSON
    if verdict["siglip_fake"] is not None:
        verdict["siglip_fake"] = round(verdict["siglip_fake"], 4)
    if verdict["vit_fake"] is not None:
        verdict["vit_fake"] = round(verdict["vit_fake"], 4)

    log.info("Analyse complete in %.2fs — verdict=%s fake=%.1f%%",
             elapsed, verdict["primary"], verdict["fake_pct"])
    return verdict