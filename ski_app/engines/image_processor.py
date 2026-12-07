"""Non-destructive image adjustments and export pipeline for SKI App."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from PySide6.QtGui import QColorSpace, QImage

try:
    import pillow_heif

    pillow_heif.register_heif_opener()
except Exception:
    pass


@dataclass
class ImageAdjustments:
    brightness: float = 0.0
    contrast: float = 0.0
    saturation: float = 0.0
    temperature: float = 0.0
    tint: float = 0.0
    sharpness: float = 0.0
    exposure: float = 0.0
    gamma: float = 1.0
    rotation_deg: int = 0
    flip_h: bool = False
    flip_v: bool = False

    def is_identity(self) -> bool:
        return (
            abs(self.brightness) < 1e-4
            and abs(self.contrast) < 1e-4
            and abs(self.saturation) < 1e-4
            and abs(self.temperature) < 1e-4
            and abs(self.tint) < 1e-4
            and abs(self.sharpness) < 1e-4
            and abs(self.exposure) < 1e-4
            and abs(self.gamma - 1.0) < 1e-4
            and (self.rotation_deg % 360) == 0
            and not self.flip_h
            and not self.flip_v
        )


def qimage_to_rgba_numpy(qimg: QImage) -> np.ndarray:
    converted = qimg.convertToFormat(QImage.Format.Format_RGBA8888)
    w, h = converted.width(), converted.height()
    ptr = converted.constBits()
    return np.frombuffer(ptr, dtype=np.uint8, count=w * h * 4).reshape((h, w, 4)).copy()


def rgba_numpy_to_qimage(arr: np.ndarray) -> QImage:
    h, w, _ = arr.shape
    c_arr = np.ascontiguousarray(arr)
    qimg = QImage(c_arr.data, w, h, w * 4, QImage.Format.Format_RGBA8888).copy()
    qimg.setColorSpace(QColorSpace(QColorSpace.NamedColorSpace.SRgb))
    return qimg


def apply_adjustments_to_rgba(rgba: np.ndarray, adj: ImageAdjustments) -> np.ndarray:
    out = rgba
    rot = adj.rotation_deg % 360
    if rot == 90:
        out = np.rot90(out, k=3)
    elif rot == 180:
        out = np.rot90(out, k=2)
    elif rot == 270:
        out = np.rot90(out, k=1)
    if adj.flip_h:
        out = np.fliplr(out)
    if adj.flip_v:
        out = np.flipud(out)

    needs_color = (
        abs(adj.brightness) > 1e-4
        or abs(adj.contrast) > 1e-4
        or abs(adj.saturation) > 1e-4
        or abs(adj.temperature) > 1e-4
        or abs(adj.tint) > 1e-4
        or abs(adj.sharpness) > 1e-4
        or abs(adj.exposure) > 1e-4
        or abs(adj.gamma - 1.0) > 1e-4
    )
    if not needs_color:
        return np.ascontiguousarray(out)

    rgb = out[:, :, :3].astype(np.float32) / 255.0
    alpha = out[:, :, 3:4]

    if abs(adj.exposure) > 1e-4:
        rgb *= float(2.0 ** adj.exposure)
    if abs(adj.brightness) > 1e-4:
        rgb += adj.brightness / 200.0
    if abs(adj.contrast) > 1e-4:
        rgb = (rgb - 0.5) * ((100.0 + adj.contrast) / 100.0) + 0.5
    if abs(adj.gamma - 1.0) > 1e-4 and adj.gamma > 0.05:
        rgb = np.clip(rgb, 0.0, 1.0) ** (1.0 / adj.gamma)
    if abs(adj.temperature) > 1e-4:
        t = adj.temperature / 400.0
        rgb[:, :, 0] += t
        rgb[:, :, 2] -= t
    if abs(adj.tint) > 1e-4:
        g = adj.tint / 400.0
        rgb[:, :, 1] -= g
        rgb[:, :, 0] += g * 0.5
        rgb[:, :, 2] += g * 0.5
    if abs(adj.saturation) > 1e-4:
        sat = max(0.0, 1.0 + adj.saturation / 100.0)
        luma = (0.2126 * rgb[:, :, 0] + 0.7152 * rgb[:, :, 1] + 0.0722 * rgb[:, :, 2])[:, :, np.newaxis]
        rgb = luma + (rgb - luma) * sat

    rgb_u8 = (np.clip(rgb, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)
    if adj.sharpness > 1e-4:
        amt = adj.sharpness / 50.0
        blurred = cv2.GaussianBlur(rgb_u8, (0, 0), sigmaX=1.2)
        rgb_u8 = cv2.addWeighted(rgb_u8, 1.0 + amt, blurred, -amt, 0)

    return np.ascontiguousarray(np.concatenate([rgb_u8, alpha], axis=2))


def process_qimage(qimg: QImage, adj: ImageAdjustments) -> QImage:
    if adj.is_identity():
        return qimg
    return rgba_numpy_to_qimage(apply_adjustments_to_rgba(qimage_to_rgba_numpy(qimg), adj))


def export_image(
    source_qimage: QImage,
    dest_path: str | Path,
    adj: ImageAdjustments | None = None,
    *,
    quality: int = 95,
    strip_metadata: bool = False,
    source_path: str | Path | None = None,
) -> Path:
    dest = Path(dest_path)
    if source_path and Path(source_path).resolve() == dest.resolve():
        raise ValueError("Refusing to overwrite original image directly; choose a new file name.")

    qimg = process_qimage(source_qimage, adj) if adj and not adj.is_identity() else source_qimage
    pil_out = Image.fromarray(qimage_to_rgba_numpy(qimg), mode="RGBA")
    ext = dest.suffix.lower()
    kw: dict = {}
    if ext in (".jpg", ".jpeg", ".bmp"):
        pil_out = pil_out.convert("RGB")
        if ext in (".jpg", ".jpeg"):
            kw["quality"] = quality
            kw["subsampling"] = 0
    elif ext == ".webp":
        kw["quality"] = quality
        kw["lossless"] = quality >= 100
    elif ext == ".avif":
        kw["quality"] = quality
    elif ext in (".heic", ".heif"):
        pil_out = pil_out.convert("RGB")
        kw["quality"] = quality
    elif ext == ".png":
        kw["compress_level"] = 4

    if not strip_metadata and source_path:
        try:
            with Image.open(source_path) as src:
                for k in ("exif", "icc_profile"):
                    if src.info.get(k) and ext in (".jpg", ".jpeg", ".webp", ".tiff", ".tif", ".png"):
                        kw[k] = src.info[k]
        except Exception:
            pass

    dest.parent.mkdir(parents=True, exist_ok=True)
    pil_out.save(str(dest), **kw)
    return dest
