"""
detection/forensics.py — Classical forensic signals.

These five modules give us hand-crafted features that complement the
deep-learning engines:

    • ELA      — Error Level Analysis       (re-compression artifacts)
    • Noise    — Per-scale + per-block std  (sensor/PRNU consistency)
    • Metadata — EXIF + file size sanity    (provenance clues)
    • FFT      — Frequency-domain peaks     (GAN up-sampling artefacts)
    • Texture  — LBP uniformity             (over-smooth surfaces)

Each function returns a dict:
    {
      'suspicion': float ∈ [0, 1],
      'findings' : list[str]   (human-readable explanations)
    }
"""

from __future__ import annotations

import os
import tempfile
from typing import Dict, List

import cv2
import numpy as np
from PIL import Image, ImageChops
from scipy import ndimage
from scipy.signal import find_peaks
from skimage.feature import local_binary_pattern
from skimage.filters import gaussian


# ── I/O helpers ───────────────────────────────────────────────────

def load_image(path: str):
    """Returns (PIL.Image in RGB, OpenCV BGR ndarray)."""
    pil_img = Image.open(path).convert("RGB")
    cv_img  = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
    return pil_img, cv_img


# ── ELA ───────────────────────────────────────────────────────────

def analyze_ela(pil_img: Image.Image) -> Dict:
    """Error Level Analysis — re-saves at multiple JPEG qualities,
    diffs against the original, looks for unnaturally low variation."""
    try:
        qualities = [95, 90, 85, 80, 75]
        errors = []
        for quality in qualities:
            tmp_path = None
            try:
                with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
                    tmp_path = tmp.name
                pil_img.save(tmp_path, "JPEG", quality=quality)
                resaved = Image.open(tmp_path)
                diff    = ImageChops.difference(pil_img, resaved.convert("RGB"))
                errors.append(np.mean(np.array(diff)))
            finally:
                if tmp_path and os.path.exists(tmp_path):
                    os.unlink(tmp_path)

        avg_error   = np.mean(errors)
        error_trend = np.polyfit(range(len(errors)), errors, 1)[0]
        suspicion = 0
        findings: List[str] = []

        if avg_error < 3:
            suspicion += 0.6
            findings.append("Very low ELA — AI-generated or heavily post-processed")
        elif avg_error < 8:
            suspicion += 0.3
            findings.append("Below-normal ELA — possible AI generation")
        elif avg_error > 20:
            suspicion += 0.2
            findings.append("High ELA — possible splicing")
        else:
            findings.append("ELA within normal range")

        if abs(error_trend) < 0.1:
            suspicion += 0.15
            findings.append("Flat ELA trend — unnatural compression history")

        return {"suspicion": min(suspicion, 1.0), "findings": findings, "error_level": avg_error}

    except Exception as exc:
        return {"suspicion": 0.3, "findings": [f"ELA error: {exc}"], "error_level": 0}


# ── Noise ─────────────────────────────────────────────────────────

def analyze_noise(cv_img) -> Dict:
    """Multi-scale + per-block noise std — AI generators often produce
    suspiciously consistent noise patterns."""
    try:
        gray = cv2.cvtColor(cv_img, cv2.COLOR_BGR2GRAY).astype(np.float32)
        noise_levels = [
            np.std(gray - cv2.GaussianBlur(gray, ks, 0))
            for ks in [(3, 3), (5, 5), (7, 7)]
        ]
        noise_consistency = np.std(noise_levels) / (np.mean(noise_levels) + 1e-8)

        h, w = gray.shape
        block_size = 64
        block_noises = [
            np.std(
                gray[y:y + block_size, x:x + block_size]
                - cv2.GaussianBlur(gray[y:y + block_size, x:x + block_size], (5, 5), 0)
            )
            for y in range(0, h - block_size, block_size // 2)
            for x in range(0, w - block_size, block_size // 2)
        ]
        noise_uniformity = np.std(block_noises) / (np.mean(block_noises) + 1e-8)

        avg_noise = np.mean(noise_levels)
        suspicion = 0
        findings: List[str] = []

        if avg_noise < 1.0:
            suspicion += 0.5
            findings.append("Very low noise — AI or heavy processing")
        elif avg_noise > 8:
            suspicion += 0.15
            findings.append("High noise — low-light or compressed image")

        if noise_consistency < 0.1:
            suspicion += 0.3
            findings.append("Noise too consistent across scales — AI artifact")
        elif noise_consistency > 0.5:
            suspicion += 0.15
            findings.append("Inconsistent noise — possible splice")

        if noise_uniformity < 0.2:
            suspicion += 0.15
            findings.append("Uniform noise pattern — typical of AI generation")
        elif noise_uniformity > 0.8:
            suspicion += 0.25
            findings.append("Non-uniform noise — possible spliced regions")

        if not findings:
            findings.append("Natural noise pattern")

        return {"suspicion": min(suspicion, 1.0), "findings": findings, "noise_level": avg_noise}

    except Exception as exc:
        return {"suspicion": 0.2, "findings": [f"Noise error: {exc}"], "noise_level": 0}


# ── Metadata ──────────────────────────────────────────────────────

def analyze_metadata(image_path: str) -> Dict:
    """EXIF probe + file-size sanity check."""
    try:
        img = Image.open(image_path)
        try:
            exif_data = dict(img.getexif())
        except Exception:
            exif_data = {}

        suspicion = 0
        findings: List[str] = []
        if exif_data:
            findings.append("EXIF present — likely camera origin")
            for tag_id, value in exif_data.items():
                if not isinstance(value, (str, bytes)):
                    continue
                try:
                    vs = (
                        value.decode("utf-8", errors="ignore").lower()
                        if isinstance(value, bytes)
                        else str(value).lower()
                    )
                    if any(k in vs for k in ["photoshop", "lightroom", "gimp", "affinity"]):
                        findings.append(f"Editing software: {vs[:30]}")
                        suspicion += 0.25
                    if any(k in vs for k in ["stable diffusion", "midjourney", "dall-e", "firefly", "comfyui"]):
                        findings.append(f"AI software in EXIF: {vs[:30]}")
                        suspicion += 0.9
                except Exception:
                    pass
        else:
            findings.append("No EXIF — common in AI / web images")
            suspicion += 0.25

        file_size  = os.path.getsize(image_path) / 1024
        w, h       = img.size
        megapixels = (w * h) / 1_000_000
        if file_size < 100 and megapixels > 2:
            findings.append(f"Suspicious file size ({file_size:.0f} KB for {megapixels:.1f} MP)")
            suspicion += 0.15

        return {"suspicion": min(suspicion, 1.0), "findings": findings, "has_exif": bool(exif_data)}

    except Exception as exc:
        return {"suspicion": 0.2, "findings": [f"Metadata error: {exc}"], "has_exif": False}


# ── FFT ───────────────────────────────────────────────────────────

def analyze_frequency(cv_img) -> Dict:
    """Look for periodic peaks in the FFT magnitude — GAN upsampling leaves
    characteristic spectral spikes."""
    try:
        gray      = cv2.cvtColor(cv_img, cv2.COLOR_BGR2GRAY)
        f         = np.fft.fft2(gray)
        fshift    = np.fft.fftshift(f)
        magnitude = 20 * np.log(np.abs(fshift) + 1)
        magnitude = (magnitude - magnitude.min()) / (magnitude.max() - magnitude.min() + 1e-8)

        h, w = magnitude.shape
        cy, cx = h // 2, w // 2
        y, x   = np.ogrid[-cy:h - cy, -cx:w - cx]
        radius = np.sqrt(x * x + y * y)
        max_r  = min(cy, cx)

        rings = [
            np.mean(magnitude[(radius >= r) & (radius < r + 5)])
            for r in range(0, max_r, 5)
            if ((radius >= r) & (radius < r + 5)).any()
        ]
        peaks, _ = find_peaks(rings, height=0.1, distance=3)
        hf_energy = np.mean(magnitude[radius > max_r * 0.7])

        suspicion = 0
        findings: List[str] = []
        if len(peaks) > 8:
            suspicion += 0.6
            findings.append(f"{len(peaks)} periodic FFT peaks — GAN artifact")
        elif len(peaks) > 4:
            suspicion += 0.25
            findings.append("Periodic FFT peaks — possible AI")
        if hf_energy < 0.05:
            suspicion += 0.5
            findings.append("Very low high-frequency energy — AI generated")
        elif hf_energy < 0.1:
            suspicion += 0.15
            findings.append("Low high-frequency energy — possibly compressed")
        if not findings:
            findings.append("Normal frequency distribution")

        return {"suspicion": min(suspicion, 1.0), "findings": findings, "hf_energy": hf_energy}

    except Exception as exc:
        return {"suspicion": 0.1, "findings": [f"FFT error: {exc}"], "hf_energy": 0}


# ── Texture (LBP) ─────────────────────────────────────────────────

def analyze_texture(cv_img) -> Dict:
    """Local Binary Pattern uniformity — AI-generated images often have
    suspiciously smooth, regular textures."""
    try:
        gray     = cv2.cvtColor(cv_img, cv2.COLOR_BGR2GRAY)
        radius   = 3
        n_points = 8 * radius
        lbp      = local_binary_pattern(gray, n_points, radius, method="uniform")
        lbp_s    = local_binary_pattern(gaussian(gray, sigma=1), n_points, radius, method="uniform")
        lbp_std  = np.std(lbp)
        tex_cons = np.corrcoef(lbp.flatten(), lbp_s.flatten())[0, 1]

        suspicion = 0
        findings: List[str] = []
        if lbp_std < 5:
            suspicion += 0.5
            findings.append("Very low texture variation — AI generated")
        elif lbp_std < 10:
            suspicion += 0.2
            findings.append("Limited texture variation — possible AI")
        if tex_cons > 0.95:
            suspicion += 0.4
            findings.append("Texture too consistent across scales")
        if not findings:
            findings.append("Natural texture patterns")

        return {"suspicion": min(suspicion, 1.0), "findings": findings, "tex_variation": lbp_std}

    except Exception as exc:
        return {"suspicion": 0.2, "findings": [f"Texture error: {exc}"], "tex_variation": 0}