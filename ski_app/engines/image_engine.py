"""High-quality image loading, ICC color management, EXIF extraction, and LRU caching for SKI App."""

from __future__ import annotations

import io
import threading
from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
from PIL import ExifTags, Image, ImageCms, ImageOps
from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QColorSpace, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

from ski_app.app_info import RAW_IMAGE_EXTENSIONS

try:
    import pillow_heif

    pillow_heif.register_heif_opener()
    HEIF_AVAILABLE = True
except Exception:
    HEIF_AVAILABLE = False

try:
    import rawpy

    RAW_AVAILABLE = True
except Exception:
    RAW_AVAILABLE = False

_EXIF_TAGS = {v: k for k, v in ExifTags.TAGS.items()}


def _rational_to_float(val: Any) -> float | None:
    try:
        if hasattr(val, "numerator") and hasattr(val, "denominator"):
            return float(val.numerator) / float(val.denominator) if val.denominator else None
        if isinstance(val, tuple) and len(val) == 2:
            return float(val[0]) / float(val[1]) if val[1] else None
        return float(val)
    except Exception:
        return None


def _format_dms(dms: Any, ref: str) -> str:
    try:
        vals = [_rational_to_float(x) for x in dms]
        if any(v is None for v in vals) or len(vals) < 3:
            return ""
        deg, mins, secs = vals[0], vals[1], vals[2]
        decimal = deg + mins / 60.0 + secs / 3600.0
        if ref in ("S", "W"):
            decimal = -decimal
        return f"{decimal:.6f}° ({int(deg)}° {int(mins)}' {secs:.2f}\" {ref})"
    except Exception:
        return ""


@dataclass
class ImageMetadata:
    file_name: str
    file_path: str
    file_size: int
    file_type: str
    width: int
    height: int
    dpi: tuple[float, float] | None = None
    color_space: str = "sRGB"
    icc_profile_name: str = ""
    orientation: str = "Normal (1)"
    bit_depth: str = "8-bit"
    date_created: str = ""
    date_modified: str = ""
    date_captured: str = ""
    camera_make: str = ""
    camera_model: str = ""
    lens_model: str = ""
    iso: str = ""
    shutter_speed: str = ""
    aperture: str = ""
    focal_length: str = ""
    gps_coordinates: str = ""
    is_animated: bool = False
    frame_count: int = 1

    @property
    def aspect_ratio(self) -> str:
        if self.width <= 0 or self.height <= 0:
            return "—"
        from math import gcd

        g = gcd(self.width, self.height)
        rw, rh = self.width // g, self.height // g
        ratio = self.width / self.height
        if rw <= 32 and rh <= 32:
            return f"{rw}:{rh} ({ratio:.2f}:1)"
        return f"{ratio:.2f}:1"

    @property
    def resolution_text(self) -> str:
        mp = (self.width * self.height) / 1_000_000.0
        dpi_str = f" @ {self.dpi[0]:.0f}×{self.dpi[1]:.0f} DPI" if self.dpi else ""
        return f"{self.width} × {self.height} ({mp:.2f} MP){dpi_str}"


@dataclass
class LoadedImage:
    path: Path
    qimage: QImage
    pil_image: Image.Image | None
    metadata: ImageMetadata
    frames: list[QImage] = field(default_factory=list)
    frame_delays_ms: list[int] = field(default_factory=list)


class ImageEngine:
    """High-quality image loader with EXIF, ICC color conversion, RAW, HEIC/AVIF, SVG, and LRU cache."""

    def __init__(self, max_cache_bytes: int = 768 * 1024 * 1024) -> None:
        self.max_cache_bytes = max_cache_bytes
        self._cache: OrderedDict[str, tuple[int, LoadedImage]] = OrderedDict()
        self._cache_bytes = 0
        self._lock = threading.RLock()
        self._srgb_profile = ImageCms.createProfile("sRGB")

    @staticmethod
    def capabilities() -> dict[str, bool]:
        return {
            "standard": True,
            "webp": True,
            "avif": True,
            "heic": HEIF_AVAILABLE,
            "svg": True,
            "raw": RAW_AVAILABLE,
        }

    def clear_cache(self) -> None:
        with self._lock:
            self._cache.clear()
            self._cache_bytes = 0

    def invalidate(self, path: str | Path) -> None:
        prefix = str(Path(path).resolve())
        with self._lock:
            to_del = [k for k in self._cache if k.startswith(prefix)]
            for k in to_del:
                sz, _ = self._cache.pop(k)
                self._cache_bytes = max(0, self._cache_bytes - sz)

    def _put_cache(self, key: str, loaded: LoadedImage) -> None:
        byte_est = max(1, loaded.qimage.sizeInBytes())
        for f in loaded.frames:
            byte_est += f.sizeInBytes()
        if byte_est > self.max_cache_bytes // 2:
            return
        with self._lock:
            if key in self._cache:
                old_sz, _ = self._cache.pop(key)
                self._cache_bytes -= old_sz
            self._cache[key] = (byte_est, loaded)
            self._cache_bytes += byte_est
            while self._cache_bytes > self.max_cache_bytes and self._cache:
                _, (ev_sz, _) = self._cache.popitem(last=False)
                self._cache_bytes = max(0, self._cache_bytes - ev_sz)

    def load(self, path: str | Path, raw_mode: str = "auto_wb_16bit") -> LoadedImage:
        p = Path(path)
        if not p.exists() or not p.is_file():
            raise FileNotFoundError(f"Image file not found: {p}")

        mtime = p.stat().st_mtime
        cache_key = f"{p.resolve()}::{mtime}::{raw_mode}"
        with self._lock:
            if cache_key in self._cache:
                self._cache.move_to_end(cache_key)
                return self._cache[cache_key][1]

        ext = p.suffix.lower()
        if ext == ".svg":
            loaded = self._load_svg(p)
        elif ext in RAW_IMAGE_EXTENSIONS:
            loaded = self._load_raw(p, raw_mode=raw_mode)
        else:
            loaded = self._load_pillow_or_qt(p)

        self._put_cache(cache_key, loaded)
        return loaded

    def _base_metadata(self, p: Path, width: int, height: int, file_type: str) -> ImageMetadata:
        st = p.stat()
        return ImageMetadata(
            file_name=p.name,
            file_path=str(p.resolve()),
            file_size=st.st_size,
            file_type=file_type,
            width=width,
            height=height,
            date_created=datetime.fromtimestamp(st.st_ctime).strftime("%Y-%m-%d %H:%M:%S"),
            date_modified=datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
        )

    def _load_svg(self, p: Path) -> LoadedImage:
        data = p.read_bytes()
        renderer = QSvgRenderer(QByteArray(data))
        if not renderer.isValid():
            raise ValueError(f"Invalid SVG file: {p.name}")
        ds = renderer.defaultSize()
        w, h = max(1, ds.width()), max(1, ds.height())
        longest = max(w, h)
        scale = 2048.0 / longest if longest < 2048 else 1.0
        rw, rh = int(round(w * scale)), int(round(h * scale))
        qimg = QImage(rw, rh, QImage.Format.Format_RGBA8888_Premultiplied)
        qimg.fill(Qt.GlobalColor.transparent)
        painter = QPainter(qimg)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        renderer.render(painter)
        painter.end()

        meta = self._base_metadata(p, rw, rh, "SVG")
        meta.color_space = "sRGB"
        meta.bit_depth = "Vector"
        return LoadedImage(path=p, qimage=qimg, pil_image=None, metadata=meta)

    def _load_raw(self, p: Path, raw_mode: str = "auto_wb_16bit") -> LoadedImage:
        if not RAW_AVAILABLE:
            raise RuntimeError(f"RAW decoder (rawpy / LibRaw) unavailable for {p.suffix.upper()}.")
        with rawpy.imread(str(p)) as raw:
            if raw_mode == "embedded_preview":
                try:
                    thumb = raw.extract_thumb()
                    if thumb.format == rawpy.ThumbFormat.JPEG:
                        pil_img = Image.open(io.BytesIO(thumb.data))
                        pil_img.load()
                        return self._finalize_pillow_image(p, pil_img, file_type=p.suffix.upper().lstrip("."))
                except Exception:
                    pass
            use_cam = raw_mode == "camera_wb"
            rgb16 = raw.postprocess(
                use_camera_wb=use_cam,
                use_auto_wb=not use_cam,
                no_auto_bright=False,
                output_bps=16,
                output_color=rawpy.ColorSpace.sRGB,
                demosaic_algorithm=rawpy.DemosaicAlgorithm.AHD,
            )

        h, w, c = rgb16.shape
        if c == 3:
            alpha = np.full((h, w, 1), 65535, dtype=np.uint16)
            rgba16 = np.concatenate([rgb16, alpha], axis=2)
        else:
            rgba16 = rgb16
        rgba16 = np.ascontiguousarray(rgba16)
        qimg = QImage(rgba16.data, w, h, w * 8, QImage.Format.Format_RGBA64).copy()
        qimg.setColorSpace(QColorSpace(QColorSpace.NamedColorSpace.SRgb))
        pil_img = Image.fromarray(np.clip(rgb16 >> 8, 0, 255).astype(np.uint8), mode="RGB")

        meta = self._base_metadata(p, w, h, f"RAW ({p.suffix.upper().lstrip('.')})")
        meta.color_space = "sRGB (Demosaiced)"
        meta.bit_depth = "16-bit"
        try:
            with Image.open(p) as probe:
                self._populate_exif(probe, meta)
        except Exception:
            pass
        return LoadedImage(path=p, qimage=qimg, pil_image=pil_img, metadata=meta)

    def _load_pillow_or_qt(self, p: Path) -> LoadedImage:
        try:
            pil_img = Image.open(p)
            pil_img.load()
            return self._finalize_pillow_image(p, pil_img)
        except Exception as pil_err:
            qimg = QImage(str(p))
            if qimg.isNull():
                raise ValueError(f"Unsupported or corrupted image '{p.name}': {pil_err}") from pil_err
            meta = self._base_metadata(p, qimg.width(), qimg.height(), p.suffix.upper().lstrip("."))
            return LoadedImage(path=p, qimage=qimg, pil_image=None, metadata=meta)

    def _finalize_pillow_image(
        self,
        p: Path,
        pil_img: Image.Image,
        file_type: str | None = None,
    ) -> LoadedImage:
        frames: list[QImage] = []
        delays: list[int] = []
        n_frames = getattr(pil_img, "n_frames", 1)
        is_animated = bool(getattr(pil_img, "is_animated", False) and n_frames > 1)

        fmt = file_type or (pil_img.format or p.suffix.upper().lstrip("."))
        meta = self._base_metadata(p, pil_img.width, pil_img.height, fmt)
        meta.is_animated = is_animated
        meta.frame_count = n_frames
        self._populate_exif(pil_img, meta)

        icc_bytes = pil_img.info.get("icc_profile")
        if icc_bytes:
            try:
                prof = ImageCms.ImageCmsProfile(io.BytesIO(icc_bytes))
                meta.icc_profile_name = ImageCms.getProfileDescription(prof).strip() or "Embedded ICC"
            except Exception:
                meta.icc_profile_name = "Embedded ICC"

        if is_animated:
            for idx in range(min(n_frames, 300)):
                pil_img.seek(idx)
                delays.append(max(20, int(pil_img.info.get("duration", 100) or 100)))
                frames.append(self._pil_to_qimage(pil_img.convert("RGBA")))
            pil_img.seek(0)

        oriented = ImageOps.exif_transpose(pil_img)
        meta.width, meta.height = oriented.size
        oriented = self._apply_icc_profile(oriented, icc_bytes)

        if oriented.mode not in ("RGB", "RGBA", "L", "LA"):
            oriented = oriented.convert("RGBA" if ("A" in oriented.getbands() or oriented.info.get("transparency") is not None) else "RGB")
        elif oriented.mode in ("L", "LA"):
            oriented = oriented.convert("RGBA" if oriented.mode == "LA" else "RGB")

        qimg = self._pil_to_qimage(oriented)
        if not frames:
            frames = [qimg]
        return LoadedImage(path=p, qimage=qimg, pil_image=oriented, metadata=meta, frames=frames, frame_delays_ms=delays)

    def _apply_icc_profile(self, img: Image.Image, icc_bytes: bytes | None) -> Image.Image:
        if not icc_bytes:
            return img
        try:
            src_prof = ImageCms.ImageCmsProfile(io.BytesIO(icc_bytes))
            if img.mode in ("RGB", "RGBA"):
                return ImageCms.profileToProfile(
                    img, src_prof, self._srgb_profile,
                    renderingIntent=ImageCms.Intent.PERCEPTUAL, outputMode=img.mode,
                )
        except Exception:
            pass
        return img

    @staticmethod
    def _pil_to_qimage(img: Image.Image) -> QImage:
        if img.mode == "RGBA":
            arr = np.ascontiguousarray(img)
            h, w, _ = arr.shape
            qimg = QImage(arr.data, w, h, w * 4, QImage.Format.Format_RGBA8888).copy()
        else:
            rgb = img.convert("RGB")
            arr = np.ascontiguousarray(rgb)
            h, w, _ = arr.shape
            qimg = QImage(arr.data, w, h, w * 3, QImage.Format.Format_RGB888).copy()
        qimg.setColorSpace(QColorSpace(QColorSpace.NamedColorSpace.SRgb))
        return qimg

    def _populate_exif(self, img: Image.Image, meta: ImageMetadata) -> None:
        dpi = img.info.get("dpi")
        if isinstance(dpi, tuple) and len(dpi) == 2:
            try:
                meta.dpi = (float(dpi[0]), float(dpi[1]))
            except Exception:
                pass
        meta.color_space = img.mode
        try:
            exif = img.getexif()
        except Exception:
            return
        if not exif:
            return

        orient_map = {
            1: "Normal (1)", 2: "Flipped Horizontal (2)", 3: "Rotated 180° (3)",
            4: "Flipped Vertical (4)", 5: "Transposed (5)", 6: "Rotated 90° CW (6)",
            7: "Transverse (7)", 8: "Rotated 270° CW (8)",
        }
        orient = exif.get(_EXIF_TAGS.get("Orientation"))
        if orient in orient_map:
            meta.orientation = orient_map[orient]

        if exif.get(_EXIF_TAGS.get("Make")):
            meta.camera_make = str(exif.get(_EXIF_TAGS.get("Make"))).strip()
        if exif.get(_EXIF_TAGS.get("Model")):
            meta.camera_model = str(exif.get(_EXIF_TAGS.get("Model"))).strip()
        dt_orig = exif.get(_EXIF_TAGS.get("DateTimeOriginal")) or exif.get(_EXIF_TAGS.get("DateTime"))
        if dt_orig:
            meta.date_captured = str(dt_orig).strip()

        try:
            exif_ifd = exif.get_ifd(ExifTags.IFD.Exif)
        except Exception:
            exif_ifd = {}
        if exif_ifd:
            if not meta.date_captured and exif_ifd.get(36867):
                meta.date_captured = str(exif_ifd.get(36867)).strip()
            if exif_ifd.get(42036):
                meta.lens_model = str(exif_ifd.get(42036)).strip()
            if exif_ifd.get(34855):
                meta.iso = f"ISO {exif_ifd.get(34855)}"
            exp = exif_ifd.get(33434)
            if exp is not None:
                v = _rational_to_float(exp)
                if v and v > 0:
                    meta.shutter_speed = f"1/{int(round(1.0 / v))} s" if v < 1.0 else f"{v:.2f} s"
            fnum = exif_ifd.get(33437)
            if fnum is not None:
                v = _rational_to_float(fnum)
                if v:
                    meta.aperture = f"f/{v:.1f}"
            fl = exif_ifd.get(37386)
            if fl is not None:
                v = _rational_to_float(fl)
                if v:
                    meta.focal_length = f"{v:.1f} mm"

        try:
            gps_ifd = exif.get_ifd(ExifTags.IFD.GPSInfo)
        except Exception:
            gps_ifd = {}
        if gps_ifd:
            lat = gps_ifd.get(2)
            lon = gps_ifd.get(4)
            if lat and lon:
                ls = _format_dms(lat, str(gps_ifd.get(1, "N")))
                los = _format_dms(lon, str(gps_ifd.get(3, "E")))
                if ls and los:
                    meta.gps_coordinates = f"{ls}, {los}"
