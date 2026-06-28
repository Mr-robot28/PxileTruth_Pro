"""
routes package — Flask blueprints for pages and JSON APIs.
"""

from .pages import pages_bp
from .api import api_bp

__all__ = ["pages_bp", "api_bp"]