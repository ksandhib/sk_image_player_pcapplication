"""High-precision image rendering canvas with cursor-centered zoom, clamped pan, and hover navigation."""

from __future__ import annotations

import cv2
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QMouseEvent, QPainter, QWheelEvent
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ski_app.engines.image_processor import qimage_to_rgba_numpy, rgba_numpy_to_qimage
from ski_app.ui.theme import load_brand_pixmap, make_icon


class ImageCanvas(QWidget):
    """Centered dark canvas matching the clean Windows 11 Photos viewing experience."""

    zoom_changed = Signal(float)
    navigate_requested = Signal(int)  # -1 prev, +1 next
    open_image_requested = Signal()
    open_folder_requested = Signal()
    mouse_activity = Signal()
    double_clicked = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._qimage: QImage | None = None
        self._zoom: float = 1.0
        self._fit_mode: str = "fit"  # fit, manual
        self._pan: QPointF = QPointF(0.0, 0.0)
        self._dragging = False
        self._last_pos = QPointF()
        self._scaling_algorithm: str = "lanczos"
        self._wheel_behavior: str = "zoom"
        self._bg_color = QColor("#141414")
        self._has_siblings = False
        self._lanczos_key: tuple[int, int, int] | None = None
        self._lanczos_img: QImage | None = None
        self._fade_alpha: float = 1.0
        self._fade_timer = QTimer(self)
        self._fade_timer.setInterval(16)
        self._fade_timer.timeout.connect(self._step_fade)

        # Clean empty-state prompt (shown only when no image is loaded)
        self._empty_overlay = QWidget(self)
        el = QVBoxLayout(self._empty_overlay)
        el.setAlignment(Qt.AlignmentFlag.AlignCenter)
        el.setSpacing(12)

        logo = QLabel()
        logo.setPixmap(load_brand_pixmap(96))
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title = QLabel("SKI App")
        title.setStyleSheet("font-size: 26px; font-weight: 700; color: #F2F2F2;")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub = QLabel("SK Image App  •  Drop an image or folder here to view")
        sub.setStyleSheet("font-size: 13px; color: #9A9A9A;")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        btn_row.setAlignment(Qt.AlignmentFlag.AlignCenter)
        b_open = QPushButton(" Open Image")
        b_open.setProperty("accent", True)
        b_open.setIcon(make_icon("image", "#0B0D12", 16))
        b_open.clicked.connect(self.open_image_requested.emit)
        b_dir = QPushButton(" Open Folder")
        b_dir.setIcon(make_icon("folder", "#EAEAEA", 16))
        b_dir.clicked.connect(self.open_folder_requested.emit)
        btn_row.addWidget(b_open)
        btn_row.addWidget(b_dir)

        el.addWidget(logo)
        el.addWidget(title)
        el.addWidget(sub)
        el.addLayout(btn_row)

        # Subtle left/right hover arrows
        self.btn_prev = QPushButton(self)
        self.btn_prev.setIcon(make_icon("prev", "#FFFFFF", 20))
        self.btn_prev.setFixedSize(36, 56)
        self.btn_prev.setStyleSheet(
            "QPushButton { background-color: rgba(32,32,32,180); border: 1px solid #3A3A3A; border-radius: 8px; }"
            "QPushButton:hover { background-color: rgba(56,56,56,220); }"
        )
        self.btn_prev.clicked.connect(lambda: self.navigate_requested.emit(-1))
        self.btn_prev.setVisible(False)

        self.btn_next = QPushButton(self)
        self.btn_next.setIcon(make_icon("next", "#FFFFFF", 20))
        self.btn_next.setFixedSize(36, 56)
        self.btn_next.setStyleSheet(self.btn_prev.styleSheet())
        self.btn_next.clicked.connect(lambda: self.navigate_requested.emit(1))
        self.btn_next.setVisible(False)

    def set_has_siblings(self, has_many: bool) -> None:
        self._has_siblings = has_many
        if not has_many:
            self.btn_prev.setVisible(False)
            self.btn_next.setVisible(False)

    def set_background_color(self, color_hex: str) -> None:
        c = QColor(color_hex)
        if c.isValid():
            self._bg_color = c
            self.update()

    def set_scaling_algorithm(self, algo: str) -> None:
        self._scaling_algorithm = algo
        self._lanczos_key = None
        self._lanczos_img = None
        self.update()

    def set_wheel_behavior(self, behavior: str) -> None:
        self._wheel_behavior = behavior

    def set_image(self, qimage: QImage | None, reset_view: bool = True, fade: bool = False) -> None:
        self._qimage = qimage
        self._lanczos_key = None
        self._lanczos_img = None
        self._empty_overlay.setVisible(qimage is None or qimage.isNull())
        if reset_view:
            self._pan = QPointF(0.0, 0.0)
            self.set_fit_mode("fit")
        if fade and qimage is not None:
            self._fade_alpha = 0.2
            self._fade_timer.start()
        else:
            self._fade_alpha = 1.0
            self._fade_timer.stop()
        self.update()

    def _step_fade(self) -> None:
        self._fade_alpha = min(1.0, self._fade_alpha + 0.16)
        if self._fade_alpha >= 1.0:
            self._fade_timer.stop()
        self.update()

    @property
    def zoom(self) -> float:
        return self._zoom

    def _compute_fit_zoom(self) -> float:
        if self._qimage is None or self._qimage.isNull():
            return 1.0
        pad = 16
        vw = max(1, self.width() - pad)
        vh = max(1, self.height() - pad)
        return min(vw / self._qimage.width(), vh / self._qimage.height())

    def set_fit_mode(self, mode: str = "fit") -> None:
        self._fit_mode = mode
        self._pan = QPointF(0.0, 0.0)
        if self._qimage is not None and not self._qimage.isNull():
            self._zoom = self._compute_fit_zoom()
            self.zoom_changed.emit(self._zoom)
        self.update()

    def set_zoom(self, factor: float, anchor: QPointF | None = None) -> None:
        if self._qimage is None or self._qimage.isNull():
            return
        old_zoom = self._zoom
        new_zoom = max(0.05, min(12.0, float(factor)))
        self._fit_mode = "manual"
        if anchor is not None and old_zoom > 0:
            cx = self.width() / 2.0 + self._pan.x()
            cy = self.height() / 2.0 + self._pan.y()
            dx, dy = anchor.x() - cx, anchor.y() - cy
            ratio = new_zoom / old_zoom
            self._pan = QPointF(self._pan.x() - dx * (ratio - 1.0), self._pan.y() - dy * (ratio - 1.0))
        self._zoom = new_zoom
        self._clamp_pan()
        self.zoom_changed.emit(self._zoom)
        self.update()

    def zoom_in(self, anchor: QPointF | None = None) -> None:
        self.set_zoom(self._zoom * 1.18, anchor=anchor)

    def zoom_out(self, anchor: QPointF | None = None) -> None:
        self.set_zoom(self._zoom / 1.18, anchor=anchor)

    def _clamp_pan(self) -> None:
        if self._qimage is None or self._qimage.isNull():
            self._pan = QPointF(0.0, 0.0)
            return
        dw = self._qimage.width() * self._zoom
        dh = self._qimage.height() * self._zoom
        mx = max(0.0, (dw + self.width()) / 2.0 - 80.0)
        my = max(0.0, (dh + self.height()) / 2.0 - 80.0)
        px = 0.0 if dw <= self.width() else max(-mx, min(mx, self._pan.x()))
        py = 0.0 if dh <= self.height() else max(-my, min(my, self._pan.y()))
        self._pan = QPointF(px, py)

    def resizeEvent(self, event) -> None:
        self._empty_overlay.setGeometry(self.rect())
        self.btn_prev.move(14, (self.height() - self.btn_prev.height()) // 2)
        self.btn_next.move(self.width() - self.btn_next.width() - 14, (self.height() - self.btn_next.height()) // 2)
        if self._fit_mode == "fit" and self._qimage is not None:
            self._zoom = self._compute_fit_zoom()
            self.zoom_changed.emit(self._zoom)
        self._clamp_pan()
        super().resizeEvent(event)

    def _get_scaled_image(self, tw: int, th: int) -> QImage:
        assert self._qimage is not None
        if self._scaling_algorithm in ("lanczos", "bicubic") and not self._dragging:
            key = (id(self._qimage), tw, th)
            if self._lanczos_key == key and self._lanczos_img is not None:
                return self._lanczos_img
            if 1 <= tw <= 6000 and 1 <= th <= 6000 and (tw != self._qimage.width() or th != self._qimage.height()):
                rgba = qimage_to_rgba_numpy(self._qimage)
                interp = cv2.INTER_LANCZOS4 if self._scaling_algorithm == "lanczos" else cv2.INTER_CUBIC
                res = rgba_numpy_to_qimage(cv2.resize(rgba, (tw, th), interpolation=interp))
                self._lanczos_key = key
                self._lanczos_img = res
                return res
        return self._qimage

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), self._bg_color)
        if self._qimage is None or self._qimage.isNull():
            painter.end()
            return

        painter.setOpacity(self._fade_alpha)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, self._scaling_algorithm != "nearest")

        dw = self._qimage.width() * self._zoom
        dh = self._qimage.height() * self._zoom
        left = (self.width() - dw) / 2.0 + self._pan.x()
        top = (self.height() - dh) / 2.0 + self._pan.y()
        target = QRectF(left, top, dw, dh)

        if self._qimage.hasAlphaChannel():
            painter.fillRect(target, QColor("#1C1C1C"))

        if self._scaling_algorithm == "nearest" or abs(self._zoom - 1.0) < 0.002:
            painter.drawImage(target, self._qimage)
        else:
            dpr = self.devicePixelRatioF()
            img = self._get_scaled_image(max(1, int(round(dw * dpr))), max(1, int(round(dh * dpr))))
            painter.drawImage(target, img)
        painter.end()

    def wheelEvent(self, event: QWheelEvent) -> None:
        delta = event.angleDelta().y()
        if delta == 0:
            return
        if self._wheel_behavior == "navigate" and not (event.modifiers() & Qt.KeyboardModifier.ControlModifier):
            self.navigate_requested.emit(-1 if delta > 0 else 1)
            return
        if delta > 0:
            self.zoom_in(anchor=event.position())
        else:
            self.zoom_out(anchor=event.position())

    def mousePressEvent(self, event: QMouseEvent) -> None:
        self.mouse_activity.emit()
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._last_pos = event.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        self.mouse_activity.emit()
        if self._has_siblings and self._qimage is not None:
            x = event.position().x()
            self.btn_prev.setVisible(x < 110)
            self.btn_next.setVisible(x > self.width() - 110)
        if self._dragging:
            delta = event.position() - self._last_pos
            self._last_pos = event.position()
            self._pan += delta
            self._clamp_pan()
            self.update()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:
        self.btn_prev.setVisible(False)
        self.btn_next.setVisible(False)
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
            self.update()
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.double_clicked.emit()
        super().mouseDoubleClickEvent(event)
