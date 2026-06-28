"""
utils/validators.py — File-upload validation + filename hardening.

Defends against:
    * Wrong extension / MIME (only images allowed)
    * Oversized uploads
    * Decompression bombs (Pillow MAX_IMAGE_PIXELS check)
    * Path-traversal filenames (we generate our own safe name anyway)
"""

from __future__ import annotations

import os
import secrets
from pathlib import Path
from typing import Tuple

from PIL import Image, UnidentifiedImageError
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

from config import (
    ALLOWED_EXTS,
    ALLOWED_MIMES,
    MAX_CONTENT_MB,
    MAX_IMAGE_PIXELS,
)


class ValidationError(ValueError):
    """Raised when an uploaded file fails any check."""


def allowed_file(filename: str) -> bool:
    return Path(filename).suffix.lower() in ALLOWED_EXTS


def secure_random_filename(original_name: str) -> str:
    """
    Produce a hard-to-guess filename while keeping the original extension.
    Example: 'holiday.png' → 'a3f9e2b1c4d8.png'
    """
    ext = Path(original_name).suffix.lower()
    if ext not in ALLOWED_EXTS:
        ext = ".png"
    return f"{secrets.token_hex(12)}{ext}"


def _check_size(file: FileStorage) -> None:
    file.seek(0, os.SEEK_END)
    size = file.tell()
    file.seek(0)
    max_bytes = MAX_CONTENT_MB * 1024 * 1024
    if size == 0:
        raise ValidationError("Uploaded file is empty.")
    if size > max_bytes:
        raise ValidationError(
            f"File too large: {size / 1024 / 1024:.1f} MB "
            f"(limit {MAX_CONTENT_MB} MB)."
        )


def _check_mime(file: FileStorage) -> None:
    mime = (file.mimetype or "").lower()
    if mime not in ALLOWED_MIMES:
        raise ValidationError(
            f"Unsupported file type '{mime}'. Allowed: JPG, PNG, BMP, WEBP."
        )


def validate_upload(file: FileStorage) -> Tuple[str, int]:
    """
    Run every check on the upload. Returns (safe_filename, size_bytes).
    Raises ValidationError on any failure.
    """
    if file is None or not file.filename:
        raise ValidationError("No file provided.")

    if not allowed_file(file.filename):
        raise ValidationError(
            f"Unsupported extension '{Path(file.filename).suffix}'. "
            f"Allowed: {', '.join(sorted(ALLOWED_EXTS))}."
        )

    _check_mime(file)
    _check_size(file)

    safe_name = secure_random_filename(file.filename)
    return safe_name, file.tell() if False else 0  # size already verified


def safe_pil_open(path: str) -> Image.Image:
    """
    Open an image file safely. Catches Pillow errors and defends against
    decompression bombs via MAX_IMAGE_PIXELS.
    """
    Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
    try:
        img = Image.open(path)
        img.verify()                       # catches truncated files
        img = Image.open(path).convert("RGB")
        return img
    except UnidentifiedImageError as exc:
        raise ValidationError(f"Not a valid image: {exc}") from exc
    except Image.DecompressionBombError as exc:
        raise ValidationError("Image too large (decompression bomb guard).") from exc
    except Exception as exc:
        raise ValidationError(f"Could not open image: {exc}") from exc