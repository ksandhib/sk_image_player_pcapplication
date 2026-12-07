"""Application metadata, paths, and supported image format definitions for SKI App."""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "SKI App"
APP_FULL_NAME = "SK Image App"
APP_ID = "SKIApp.ImageViewer.1"
APP_VERSION = "1.0.0"
IPC_SERVER_NAME = "SKIApp_SingleInstance_IPC_v1"


def get_base_dir() -> Path:
    """Return application root directory (works in source and PyInstaller frozen builds)."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent


def get_executable_dir() -> Path:
    """Return directory containing the running executable or main.py."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def get_app_data_dir() -> Path:
    """Return persistent user data directory (portable-mode aware)."""
    exe_dir = get_executable_dir()
    if (exe_dir / "portable.flag").exists():
        data_dir = exe_dir / "data"
    else:
        local_app_data = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        data_dir = Path(local_app_data) / "SKIApp"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


def get_branding_dir() -> Path:
    exe_branding = get_executable_dir() / "assets" / "branding"
    if exe_branding.exists():
        return exe_branding
    return get_base_dir() / "assets" / "branding"


def get_settings_path() -> Path:
    return get_app_data_dir() / "settings.json"


STANDARD_IMAGE_EXTENSIONS: frozenset[str] = frozenset({
    ".jpg", ".jpeg", ".png", ".bmp", ".gif", ".webp",
    ".tiff", ".tif", ".ico",
})

MODERN_IMAGE_EXTENSIONS: frozenset[str] = frozenset({
    ".avif", ".heic", ".heif", ".svg",
})

RAW_IMAGE_EXTENSIONS: frozenset[str] = frozenset({
    ".cr2", ".cr3", ".nef", ".arw", ".dng", ".raf", ".rw2", ".orf", ".srw",
})

IMAGE_EXTENSIONS: frozenset[str] = (
    STANDARD_IMAGE_EXTENSIONS | MODERN_IMAGE_EXTENSIONS | RAW_IMAGE_EXTENSIONS
)


def is_supported_image(path: str | Path) -> bool:
    return Path(str(path)).suffix.lower() in IMAGE_EXTENSIONS


def is_raw_image(path: str | Path) -> bool:
    return Path(str(path)).suffix.lower() in RAW_IMAGE_EXTENSIONS


def build_image_dialog_filter() -> str:
    all_ext = " ".join(f"*{e}" for e in sorted(IMAGE_EXTENSIONS))
    std_ext = " ".join(f"*{e}" for e in sorted(STANDARD_IMAGE_EXTENSIONS))
    mod_ext = " ".join(f"*{e}" for e in sorted(MODERN_IMAGE_EXTENSIONS))
    raw_ext = " ".join(f"*{e}" for e in sorted(RAW_IMAGE_EXTENSIONS))
    return (
        f"All Supported Images ({all_ext});;"
        f"Standard Images ({std_ext});;"
        f"Modern Images ({mod_ext});;"
        f"Camera RAW ({raw_ext});;"
        f"All Files (*.*)"
    )
