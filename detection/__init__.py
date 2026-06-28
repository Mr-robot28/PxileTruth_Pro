"""
detection package — image authenticity analysis engines.

Public API:
    analyse_image(path)  →  dict with verdict, scores, findings

The detection logic mirrors the original Tkinter project exactly.
Only the I/O surface (file paths instead of Tk variables) has changed.
"""

from .ensemble import analyse_image

__all__ = ["analyse_image"]