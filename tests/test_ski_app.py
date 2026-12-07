"""Comprehensive tests for SKI App (SK Image App)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

from ski_app.app_info import is_raw_image, is_supported_image
from ski_app.config.settings import SettingsManager
from ski_app.engines.image_engine import ImageEngine
from ski_app.engines.image_processor import ImageAdjustments, export_image, process_qimage
from ski_app.ui.main_window import MainWindow


def test_supported_image_extensions():
    assert is_supported_image("photo.png")
    assert is_supported_image("shot.avif")
    assert is_supported_image("iphone.heic")
    assert is_supported_image("vector.svg")
    assert is_supported_image("raw.cr3")
    assert is_raw_image("raw.NEF")
    assert not is_supported_image("movie.mp4")


def test_image_engine_formats_and_exif(tmp_path: Path, qapp):
    engine = ImageEngine()
    caps = engine.capabilities()
    assert caps["standard"] and caps["avif"] and caps["heic"] and caps["svg"] and caps["raw"]

    # 4K transparent PNG
    arr = np.zeros((2160, 3840, 4), dtype=np.uint8)
    arr[:, :, 0] = 56
    arr[:, :, 1] = 189
    arr[:, :, 2] = 248
    arr[:, :, 3] = 220
    png_p = tmp_path / "4k.png"
    Image.fromarray(arr, mode="RGBA").save(png_p)
    loaded = engine.load(png_p)
    assert (loaded.metadata.width, loaded.metadata.height) == (3840, 2160)
    assert loaded.qimage.hasAlphaChannel()

    # EXIF orientation 6 (rotate 90 CW)
    jpg_img = Image.new("RGB", (200, 100), (120, 80, 40))
    exif = jpg_img.getexif()
    exif[274] = 6
    jpg_p = tmp_path / "orient.jpg"
    jpg_img.save(jpg_p, exif=exif)
    assert (engine.load(jpg_p).metadata.width, engine.load(jpg_p).metadata.height) == (100, 200)

    # WebP, AVIF, HEIC, SVG
    sm = Image.new("RGBA", (128, 96), (20, 180, 220, 200))
    sm.save(tmp_path / "a.webp", "WEBP")
    sm.save(tmp_path / "a.avif", "AVIF")
    sm.convert("RGB").save(tmp_path / "a.heic", "HEIF")
    (tmp_path / "a.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="120" height="120"><rect width="120" height="120" fill="#38BDF8"/></svg>',
        encoding="utf-8",
    )
    assert engine.load(tmp_path / "a.webp").metadata.width == 128
    assert engine.load(tmp_path / "a.avif").metadata.width == 128
    assert engine.load(tmp_path / "a.heic").metadata.width == 128
    assert engine.load(tmp_path / "a.svg").metadata.width >= 2048


def test_non_destructive_adjustments_and_export(tmp_path: Path, qapp):
    engine = ImageEngine()
    src = tmp_path / "src.png"
    Image.new("RGB", (80, 60), (90, 120, 150)).save(src)
    loaded = engine.load(src)

    adj = ImageAdjustments(brightness=15, contrast=10, rotation_deg=90, flip_h=True)
    out_q = process_qimage(loaded.qimage, adj)
    assert (out_q.width(), out_q.height()) == (60, 80)

    dest = tmp_path / "copy.webp"
    export_image(loaded.qimage, dest, adj, quality=92, strip_metadata=True, source_path=src)
    assert dest.exists()
    assert (engine.load(dest).metadata.width, engine.load(dest).metadata.height) == (60, 80)


def test_ski_main_window_ui_and_navigation(tmp_path: Path, qapp):
    settings = SettingsManager(tmp_path / "settings.json")
    win = MainWindow(settings)
    win.show()

    p1 = tmp_path / "1.png"
    p2 = tmp_path / "2.png"
    Image.new("RGB", (1534, 773), (30, 40, 50)).save(p1)
    Image.new("RGB", (800, 600), (80, 90, 100)).save(p2)

    win.open_paths([str(p1)])
    assert win.top_bar.lbl_filename.text() == "1.png"
    assert "1534" in win.lbl_dims.text()

    win.next_image()
    assert win.top_bar.lbl_filename.text() == "2.png"

    win.top_bar.btn_edit.setChecked(True)
    assert win.drawer.isVisible()
    win.btn_info.setChecked(True)
    assert win.drawer.isVisible()
    win.btn_info.setChecked(False)
    assert not win.drawer.isVisible()

    win.btn_filmstrip.setChecked(True)
    assert win.filmstrip.isVisible()
    assert win.filmstrip.count() == 2

    win.close()
