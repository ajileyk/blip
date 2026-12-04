"""Bundle and data directory resolution for source checkouts and PyInstaller builds."""

from __future__ import annotations

from pathlib import Path
import sys


def get_resource_root() -> Path:
    """Return the read-only bundle root (sys._MEIPASS when frozen, else repo root)."""
    meipass = getattr(sys, "_MEIPASS", None)
    if getattr(sys, "frozen", False) and meipass:
        return Path(meipass).resolve()
    return Path(__file__).resolve().parents[2]


def get_data_root() -> Path:
    """Return the writable data root beside the executable when frozen, else repo root."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]
