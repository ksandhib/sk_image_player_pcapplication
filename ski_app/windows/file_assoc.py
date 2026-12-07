"""Per-user Windows file association registration for SKI App (SK Image App)."""

from __future__ import annotations

import ctypes
import os
import sys
import winreg
from pathlib import Path
from typing import Iterable

from ski_app.app_info import (
    APP_FULL_NAME,
    APP_NAME,
    IMAGE_EXTENSIONS,
    get_branding_dir,
    get_executable_dir,
)

PROG_ID_PREFIX = "SKIApp.Image"
APP_REG_PATH = r"Software\Classes\Applications\SKIApp.exe"
CAPABILITIES_PATH = r"Software\SKIApp\Capabilities"
REGISTERED_APPS_PATH = r"Software\RegisteredApplications"


def _get_launch_command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{Path(sys.executable).resolve()}" "%1"'
    return f'"{Path(sys.executable).resolve()}" "{(get_executable_dir() / "main.py").resolve()}" "%1"'


def _get_icon_path() -> str:
    ico = get_branding_dir() / "app_icon.ico"
    if ico.exists():
        return str(ico.resolve())
    if getattr(sys, "frozen", False):
        return f"{Path(sys.executable).resolve()},0"
    return ""


def _notify_shell() -> None:
    try:
        ctypes.windll.shell32.SHChangeNotify(0x08000000, 0x0000, None, None)
    except Exception:
        pass


def get_associable_extensions() -> list[str]:
    return sorted(IMAGE_EXTENSIONS)


def is_extension_registered(ext: str) -> bool:
    ext = ext.lower() if ext.startswith(".") else f".{ext.lower()}"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{ext}\OpenWithProgids") as k:
            winreg.QueryValueEx(k, f"{PROG_ID_PREFIX}{ext}")
            return True
    except OSError:
        return False


def register_file_associations(extensions: Iterable[str]) -> list[str]:
    cmd = _get_launch_command()
    icon = _get_icon_path()
    registered: list[str] = []

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, CAPABILITIES_PATH) as ck:
        winreg.SetValueEx(ck, "ApplicationName", 0, winreg.REG_SZ, APP_NAME)
        winreg.SetValueEx(ck, "ApplicationDescription", 0, winreg.REG_SZ, f"{APP_FULL_NAME} — High-Quality Image Viewer")
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, REGISTERED_APPS_PATH) as ra:
        winreg.SetValueEx(ra, APP_NAME, 0, winreg.REG_SZ, CAPABILITIES_PATH)

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"{APP_REG_PATH}\shell\open\command") as ac:
        winreg.SetValueEx(ac, "", 0, winreg.REG_SZ, cmd)
    if icon:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"{APP_REG_PATH}\DefaultIcon") as ai:
            winreg.SetValueEx(ai, "", 0, winreg.REG_SZ, icon)

    for raw_ext in extensions:
        ext = raw_ext.lower() if raw_ext.startswith(".") else f".{raw_ext.lower()}"
        prog_id = f"{PROG_ID_PREFIX}{ext}"
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{prog_id}") as pk:
            winreg.SetValueEx(pk, "", 0, winreg.REG_SZ, f"{APP_NAME} Image ({ext})")
        if icon:
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{prog_id}\DefaultIcon") as ik:
                winreg.SetValueEx(ik, "", 0, winreg.REG_SZ, icon)
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{prog_id}\shell\open\command") as ck:
            winreg.SetValueEx(ck, "", 0, winreg.REG_SZ, cmd)
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{ext}\OpenWithProgids") as owk:
            winreg.SetValueEx(owk, prog_id, 0, winreg.REG_NONE, b"")
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"{CAPABILITIES_PATH}\FileAssociations") as fak:
            winreg.SetValueEx(fak, ext, 0, winreg.REG_SZ, prog_id)
        registered.append(ext)

    _notify_shell()
    return registered


def unregister_file_associations(extensions: Iterable[str]) -> list[str]:
    removed: list[str] = []
    for raw_ext in extensions:
        ext = raw_ext.lower() if raw_ext.startswith(".") else f".{raw_ext.lower()}"
        prog_id = f"{PROG_ID_PREFIX}{ext}"
        for sub in (rf"Software\Classes\{ext}\OpenWithProgids", rf"{CAPABILITIES_PATH}\FileAssociations"):
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, sub, 0, winreg.KEY_SET_VALUE) as k:
                    winreg.DeleteValue(k, prog_id if "OpenWith" in sub else ext)
            except OSError:
                pass
        _delete_tree_if_exists(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{prog_id}")
        removed.append(ext)
    _notify_shell()
    return removed


def _delete_tree_if_exists(root: int, subkey: str) -> None:
    try:
        with winreg.OpenKey(root, subkey, 0, winreg.KEY_ALL_ACCESS) as key:
            while True:
                try:
                    _delete_tree_if_exists(root, f"{subkey}\\{winreg.EnumKey(key, 0)}")
                except OSError:
                    break
        winreg.DeleteKey(root, subkey)
    except OSError:
        pass


def open_windows_default_apps_settings() -> None:
    os.startfile("ms-settings:defaultapps")  # type: ignore[attr-defined]
