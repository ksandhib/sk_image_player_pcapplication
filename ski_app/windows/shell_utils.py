"""Windows shell utilities for SKI App."""

from __future__ import annotations

import ctypes
import shutil
import subprocess
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtPrintSupport import QPrintDialog, QPrinter
from PySide6.QtWidgets import QWidget


def enable_dark_titlebar(widget: QWidget) -> None:
    try:
        hwnd = int(widget.winId())
        val = ctypes.c_int(1)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(val), ctypes.sizeof(val))
    except Exception:
        pass


def open_in_file_explorer(path: str | Path) -> None:
    p = Path(path)
    if p.exists():
        subprocess.Popen(["explorer", "/select,", str(p.resolve())])
    elif p.parent.exists():
        subprocess.Popen(["explorer", str(p.parent.resolve())])


def set_as_wallpaper(image_path: str | Path) -> bool:
    p = Path(image_path)
    if not p.exists():
        return False
    target = p
    if p.suffix.lower() not in (".jpg", ".jpeg", ".png", ".bmp"):
        from PIL import Image
        from ski_app.app_info import get_app_data_dir

        wp = get_app_data_dir() / "ski_wallpaper.png"
        with Image.open(p) as im:
            im.convert("RGB").save(wp, "PNG")
        target = wp
    return bool(ctypes.windll.user32.SystemParametersInfoW(20, 0, str(target.resolve()), 0x03))


def copy_image_to_clipboard(qimg: QImage | None, path: str | Path) -> None:
    cb = QGuiApplication.clipboard()
    if qimg is not None and not qimg.isNull():
        cb.setImage(qimg)
    else:
        cb.setText(str(path))


def safe_trash_file(path: str | Path) -> None:
    from send2trash import send2trash

    send2trash(str(Path(path).resolve()))


def safe_rename_file(path: str | Path, new_name: str) -> Path:
    src = Path(path)
    if not src.exists():
        raise FileNotFoundError(f"File not found: {src}")
    dest = src.with_name(new_name)
    if dest.exists():
        raise FileExistsError(f"'{dest.name}' already exists.")
    src.rename(dest)
    return dest


def safe_move_file(path: str | Path, dest_folder: str | Path) -> Path:
    src = Path(path)
    folder = Path(dest_folder)
    if not src.exists() or not folder.is_dir():
        raise FileNotFoundError("Source file or destination folder missing.")
    dest = folder / src.name
    if dest.exists():
        raise FileExistsError(f"'{src.name}' already exists in {folder}.")
    shutil.move(str(src), str(dest))
    return dest


def print_qimage(qimg: QImage, parent: QWidget | None = None, doc_name: str = "SKI App Image") -> bool:
    if qimg.isNull():
        return False
    printer = QPrinter(QPrinter.PrinterMode.HighResolution)
    printer.setDocName(doc_name)
    dlg = QPrintDialog(printer, parent)
    if dlg.exec() != QPrintDialog.DialogCode.Accepted:
        return False
    painter = QPainter(printer)
    rect = painter.viewport()
    size = qimg.size()
    size.scale(rect.size(), Qt.AspectRatioMode.KeepAspectRatio)
    painter.setViewport(rect.x(), rect.y(), size.width(), size.height())
    painter.setWindow(qimg.rect())
    painter.drawImage(0, 0, qimg)
    painter.end()
    return True
