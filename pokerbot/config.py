"""Runtime config: point pytesseract at the Tesseract binary if needed.

On Windows, Tesseract is usually installed to:
    C:\\Program Files\\Tesseract-OCR\\tesseract.exe
If it's on PATH this does nothing. Otherwise we set the path explicitly.
"""
from __future__ import annotations

import os
import shutil

import pytesseract

_DEFAULT_WIN = r"C:\Program Files\Tesseract-OCR\tesseract.exe"


def configure_tesseract() -> bool:
    """Make sure pytesseract can find the binary. Returns True if found."""
    # honor an explicit env override first
    env = os.environ.get("TESSERACT_CMD")
    if env and os.path.exists(env):
        pytesseract.pytesseract.tesseract_cmd = env
        return True
    if shutil.which("tesseract"):
        return True
    if os.path.exists(_DEFAULT_WIN):
        pytesseract.pytesseract.tesseract_cmd = _DEFAULT_WIN
        return True
    return False


configure_tesseract()
