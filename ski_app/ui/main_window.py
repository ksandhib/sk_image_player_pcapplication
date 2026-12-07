"""Windows 11 Photos-inspired clean main window for SKI App (SK Image App)."""

from __future__ import annotations

import random
from pathlib import Path

from PySide6.QtCore import QPoint, QSize, Qt, QTimer
from PySide6.QtGui import (
    QCloseEvent,
    QDragEnterEvent,
    QDropEvent,
    QIcon,
    QKeyEvent,
    QMouseEvent,
    QPixmap,
)
from PySide6.QtWidgets import (
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListView,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSlider,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ski_app.app_info import (
    APP_FULL_NAME,
    APP_NAME,
    build_image_dialog_filter,
    is_supported_image,
)
from ski_app.config.settings import SettingsManager
from ski_app.engines.image_engine import ImageEngine, ImageMetadata, LoadedImage
from ski_app.engines.image_processor import ImageAdjustments, export_image, process_qimage
from ski_app.ui.dialogs import ExportImageDialog, SettingsAndAssociationsDialog
from ski_app.ui.image_canvas import ImageCanvas
from ski_app.ui.theme import SKI_STYLESHEET, load_app_icon, load_brand_pixmap, make_icon
from ski_app.windows.shell_utils import (
    copy_image_to_clipboard,
    enable_dark_titlebar,
    open_in_file_explorer,
    print_qimage,
    safe_move_file,
    safe_rename_file,
    safe_trash_file,
    set_as_wallpaper,
)


def _fmt_bytes(size: int) -> str:
    val = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if val < 1024.0:
            return f"{val:.1f} {unit}" if unit != "B" else f"{int(val)} B"
        val /= 1024.0
    return f"{val:.1f} TB"


class TopTitleToolbar(QFrame):
    """Unified top bar combining Windows 11 Photos actions, centered filename, and window controls."""

    def __init__(self, window: "MainWindow") -> None:
        super().__init__(window)
        self.win = window
        self.setObjectName("TopBar")
        self.setFixedHeight(46)
        self._drag_pos: QPoint | None = None

        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 4, 6, 4)
        lay.setSpacing(4)

        # App logo mark
        self.lbl_logo = QLabel()
        self.lbl_logo.setPixmap(load_brand_pixmap(22))
        self.lbl_logo.setFixedSize(26, 26)
        self.lbl_logo.setToolTip(f"{APP_NAME} ({APP_FULL_NAME})")
        lay.addWidget(self.lbl_logo)

        # Left action buttons (matching screenshot: Edit, Rotate, Delete, Print, Share/Export, ...)
        self.btn_edit = QPushButton(" Edit")
        self.btn_edit.setProperty("tbBtn", True)
        self.btn_edit.setCheckable(True)
        self.btn_edit.setIcon(make_icon("edit", "#EAEAEA", 16))
        self.btn_edit.setToolTip("Edit & Adjust Image")
        self.btn_edit.toggled.connect(self.win.toggle_edit_drawer)
        lay.addWidget(self.btn_edit)

        self.btn_rotate = QPushButton()
        self.btn_rotate.setProperty("tbBtn", True)
        self.btn_rotate.setIcon(make_icon("rotate", "#EAEAEA", 16))
        self.btn_rotate.setToolTip("Rotate Right (R)")
        self.btn_rotate.clicked.connect(self.win.rotate_right)
        lay.addWidget(self.btn_rotate)

        self.btn_delete = QPushButton()
        self.btn_delete.setProperty("tbBtn", True)
        self.btn_delete.setIcon(make_icon("trash", "#EAEAEA", 16))
        self.btn_delete.setToolTip("Delete to Recycle Bin (Del)")
        self.btn_delete.clicked.connect(self.win.delete_current_image)
        lay.addWidget(self.btn_delete)

        self.btn_print = QPushButton()
        self.btn_print.setProperty("tbBtn", True)
        self.btn_print.setIcon(make_icon("print", "#EAEAEA", 16))
        self.btn_print.setToolTip("Print Image (Ctrl+P)")
        self.btn_print.clicked.connect(self.win.print_current_image)
        lay.addWidget(self.btn_print)

        self.btn_share = QPushButton()
        self.btn_share.setProperty("tbBtn", True)
        self.btn_share.setIcon(make_icon("share", "#EAEAEA", 16))
        self.btn_share.setToolTip("Save Copy / Export (Ctrl+E)")
        self.btn_share.clicked.connect(self.win.export_current_image)
        lay.addWidget(self.btn_share)

        self.btn_more = QPushButton()
        self.btn_more.setProperty("tbBtn", True)
        self.btn_more.setIcon(make_icon("more", "#EAEAEA", 16))
        self.btn_more.setToolTip("More Actions")
        self.btn_more.clicked.connect(self.win.show_more_menu)
        lay.addWidget(self.btn_more)

        lay.addStretch(1)

        # Centered filename
        self.lbl_filename = QLabel(f"{APP_NAME}")
        self.lbl_filename.setStyleSheet("font-size: 13px; font-weight: 500; color: #EAEAEA;")
        self.lbl_filename.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.lbl_filename)

        lay.addStretch(1)

        # Right: Open with dropdown + Minimize / Maximize / Close
        self.btn_open_with = QPushButton("Open with  ▾")
        self.btn_open_with.setProperty("pillBtn", True)
        self.btn_open_with.clicked.connect(self.win.show_open_with_menu)
        lay.addWidget(self.btn_open_with)

        lay.addSpacing(6)

        self.btn_min = QPushButton("—")
        self.btn_min.setProperty("tbBtn", True)
        self.btn_min.setFixedSize(36, 32)
        self.btn_min.clicked.connect(self.win.showMinimized)

        self.btn_max = QPushButton("□")
        self.btn_max.setProperty("tbBtn", True)
        self.btn_max.setFixedSize(36, 32)
        self.btn_max.clicked.connect(self.win.toggle_maximize_restore)

        self.btn_close = QPushButton("✕")
        self.btn_close.setProperty("tbBtn", True)
        self.btn_close.setFixedSize(38, 32)
        self.btn_close.setStyleSheet(
            "QPushButton { background: transparent; border: none; border-radius: 5px; }"
            "QPushButton:hover { background-color: #C42B1C; color: #FFFFFF; }"
        )
        self.btn_close.clicked.connect(self.win.close)

        lay.addWidget(self.btn_min)
        lay.addWidget(self.btn_max)
        lay.addWidget(self.btn_close)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and not self.win.isMaximized():
            self._drag_pos = event.globalPosition().toPoint() - self.win.frameGeometry().topLeft()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_pos is not None and event.buttons() & Qt.MouseButton.LeftButton and not self.win.isMaximized():
            self.win.move(event.globalPosition().toPoint() - self._drag_pos)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._drag_pos = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.win.toggle_maximize_restore()
        super().mouseDoubleClickEvent(event)


class MainWindow(QMainWindow):
    """SKI App (SK Image App) — Clean Windows 11 Photos-style image viewer."""

    def __init__(self, settings: SettingsManager, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.settings = settings
        self.image_engine = ImageEngine()

        self._image_list: list[Path] = []
        self._current_index: int = -1
        self._loaded: LoadedImage | None = None
        self._adjustments = ImageAdjustments()
        self._showing_original = False
        self._is_fullscreen = False
        self._slideshow_active = False
        self._syncing_slider = False

        self._anim_timer = QTimer(self)
        self._anim_timer.timeout.connect(self._advance_anim_frame)
        self._anim_frame_idx = 0

        self._slideshow_timer = QTimer(self)
        self._slideshow_timer.timeout.connect(self._slideshow_step)

        self._fs_hide_timer = QTimer(self)
        self._fs_hide_timer.setSingleShot(True)
        self._fs_hide_timer.setInterval(2400)
        self._fs_hide_timer.timeout.connect(self._auto_hide_fs_bars)

        self.setWindowTitle(f"{APP_NAME} — {APP_FULL_NAME}")
        self.setWindowIcon(load_app_icon())
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
        self.setAcceptDrops(True)
        self.setMinimumSize(860, 560)
        self.setStyleSheet(SKI_STYLESHEET)

        self._restore_geometry()
        self._build_ui()
        self.apply_settings()

    def showEvent(self, event) -> None:
        enable_dark_titlebar(self)
        super().showEvent(event)

    def _restore_geometry(self) -> None:
        self.resize(
            int(self.settings.get("window.width", 1280)),
            int(self.settings.get("window.height", 800)),
        )
        x = self.settings.get("window.x")
        y = self.settings.get("window.y")
        if x is not None and y is not None:
            self.move(int(x), int(y))

    def _build_ui(self) -> None:
        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self.setCentralWidget(central)

        # Top Bar
        self.top_bar = TopTitleToolbar(self)
        root.addWidget(self.top_bar)

        # Middle: Canvas + Slide-over Drawer (Info or Edit)
        mid = QHBoxLayout()
        mid.setContentsMargins(0, 0, 0, 0)
        mid.setSpacing(0)

        self.canvas = ImageCanvas()
        self.canvas.zoom_changed.connect(self._on_zoom_changed)
        self.canvas.navigate_requested.connect(lambda d: self.next_image() if d > 0 else self.prev_image())
        self.canvas.open_image_requested.connect(self.open_image_dialog)
        self.canvas.open_folder_requested.connect(self.open_folder_dialog)
        self.canvas.mouse_activity.connect(self._on_canvas_activity)
        self.canvas.double_clicked.connect(self.toggle_fit_actual)
        mid.addWidget(self.canvas, 1)

        # Slide-over Drawer (hidden by default)
        self.drawer = QFrame()
        self.drawer.setObjectName("SideDrawer")
        self.drawer.setFixedWidth(316)
        self.drawer.setVisible(False)
        dl = QVBoxLayout(self.drawer)
        dl.setContentsMargins(10, 10, 10, 10)
        self.drawer_stack = QStackedWidget()
        dl.addWidget(self.drawer_stack)

        # Drawer Page 0: Info & EXIF
        info_scroll = QScrollArea()
        info_scroll.setWidgetResizable(True)
        info_inner = QWidget()
        info_v = QVBoxLayout(info_inner)
        info_v.setSpacing(10)
        info_hdr = QLabel("File Info")
        info_hdr.setStyleSheet("font-size: 16px; font-weight: 700;")
        info_v.addWidget(info_hdr)
        info_form = QFormLayout()
        info_form.setSpacing(8)
        self._info_labels: dict[str, QLabel] = {}
        for field in (
            "File Name", "Path", "Size", "Format", "Dimensions", "Resolution",
            "Aspect Ratio", "Color Space", "ICC Profile", "Bit Depth", "Orientation",
            "Created", "Modified", "Captured", "Camera", "Lens",
            "ISO", "Shutter", "Aperture", "Focal Length", "GPS (Local)",
        ):
            k = QLabel(field)
            k.setStyleSheet("color: #8E8E8E; font-size: 12px;")
            v = QLabel("—")
            v.setWordWrap(True)
            v.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            v.setStyleSheet("color: #EAEAEA; font-size: 12px;")
            self._info_labels[field] = v
            info_form.addRow(k, v)
        info_v.addLayout(info_form)
        info_v.addStretch(1)
        info_scroll.setWidget(info_inner)
        self.drawer_stack.addWidget(info_scroll)

        # Drawer Page 1: Edit / Adjustments
        edit_scroll = QScrollArea()
        edit_scroll.setWidgetResizable(True)
        edit_inner = QWidget()
        edit_v = QVBoxLayout(edit_inner)
        edit_v.setSpacing(10)
        edit_hdr = QLabel("Edit Image")
        edit_hdr.setStyleSheet("font-size: 16px; font-weight: 700;")
        edit_v.addWidget(edit_hdr)

        geom_row = QHBoxLayout()
        b_rl = QPushButton()
        b_rl.setIcon(make_icon("rotate_left"))
        b_rl.setToolTip("Rotate Left (Shift+R)")
        b_rl.clicked.connect(self.rotate_left)
        b_rr = QPushButton()
        b_rr.setIcon(make_icon("rotate"))
        b_rr.setToolTip("Rotate Right (R)")
        b_rr.clicked.connect(self.rotate_right)
        b_fh = QPushButton()
        b_fh.setIcon(make_icon("flip_h"))
        b_fh.setToolTip("Flip Horizontal (H)")
        b_fh.clicked.connect(self.flip_horizontal)
        b_fv = QPushButton()
        b_fv.setIcon(make_icon("flip_v"))
        b_fv.setToolTip("Flip Vertical (V)")
        b_fv.clicked.connect(self.flip_vertical)
        for b in (b_rl, b_rr, b_fh, b_fv):
            geom_row.addWidget(b)
        edit_v.addLayout(geom_row)

        self._adj_sliders: dict[str, tuple[QSlider, QLabel, float]] = {}
        for attr, title, mn, mx, default, scale in (
            ("brightness", "Brightness", -100, 100, 0, 1.0),
            ("contrast", "Contrast", -100, 100, 0, 1.0),
            ("saturation", "Saturation", -100, 100, 0, 1.0),
            ("temperature", "Temperature", -100, 100, 0, 1.0),
            ("tint", "Tint", -100, 100, 0, 1.0),
            ("sharpness", "Sharpness", 0, 100, 0, 1.0),
            ("exposure", "Exposure (EV)", -20, 20, 0, 0.1),
            ("gamma", "Gamma", 20, 300, 100, 0.01),
        ):
            r = QHBoxLayout()
            lbl = QLabel(title)
            val_lbl = QLabel(f"{default * scale:.2f}" if scale < 1.0 else f"{default}")
            val_lbl.setStyleSheet("color: #4CC2FF; font-weight: 600;")
            r.addWidget(lbl)
            r.addStretch(1)
            r.addWidget(val_lbl)
            edit_v.addLayout(r)

            sl = QSlider(Qt.Orientation.Horizontal)
            sl.setRange(mn, mx)
            sl.setValue(default)
            sl.valueChanged.connect(lambda v, a=attr, vl=val_lbl, sc=scale: self._on_adj_slider(a, v, vl, sc))
            edit_v.addWidget(sl)
            self._adj_sliders[attr] = (sl, val_lbl, scale)

        self.btn_before_after = QPushButton("Compare Original (Before / After)")
        self.btn_before_after.setCheckable(True)
        self.btn_before_after.toggled.connect(self._toggle_before_after)
        edit_v.addWidget(self.btn_before_after)

        ebtns = QHBoxLayout()
        b_rst = QPushButton("Reset")
        b_rst.clicked.connect(self.reset_adjustments)
        b_save = QPushButton("Save Copy...")
        b_save.setProperty("accent", True)
        b_save.clicked.connect(self.export_current_image)
        ebtns.addWidget(b_rst)
        ebtns.addWidget(b_save)
        edit_v.addLayout(ebtns)
        edit_v.addStretch(1)
        edit_scroll.setWidget(edit_inner)
        self.drawer_stack.addWidget(edit_scroll)

        mid.addWidget(self.drawer)
        root.addLayout(mid, 1)

        # Optional Filmstrip thumbnail bar (hidden by default)
        self.filmstrip = QListWidget()
        self.filmstrip.setObjectName("FilmstripBar")
        self.filmstrip.setFlow(QListView.Flow.LeftToRight)
        self.filmstrip.setWrapping(False)
        self.filmstrip.setIconSize(QSize(72, 54))
        self.filmstrip.setFixedHeight(78)
        self.filmstrip.setHorizontalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self.filmstrip.itemClicked.connect(self._on_filmstrip_click)
        self.filmstrip.setVisible(False)
        root.addWidget(self.filmstrip)

        # Bottom Status & Zoom Bar (matching screenshot exactly)
        self.bottom_bar = QFrame()
        self.bottom_bar.setObjectName("BottomBar")
        self.bottom_bar.setFixedHeight(42)
        bl = QHBoxLayout(self.bottom_bar)
        bl.setContentsMargins(10, 2, 10, 2)
        bl.setSpacing(6)

        self.btn_filmstrip = QPushButton()
        self.btn_filmstrip.setProperty("tbBtn", True)
        self.btn_filmstrip.setCheckable(True)
        self.btn_filmstrip.setIcon(make_icon("filmstrip", "#EAEAEA", 16))
        self.btn_filmstrip.setToolTip("Toggle Filmstrip")
        self.btn_filmstrip.toggled.connect(self._toggle_filmstrip)
        bl.addWidget(self.btn_filmstrip)

        self.btn_slideshow = QPushButton()
        self.btn_slideshow.setProperty("tbBtn", True)
        self.btn_slideshow.setCheckable(True)
        self.btn_slideshow.setIcon(make_icon("slideshow", "#EAEAEA", 16))
        self.btn_slideshow.setToolTip("Start / Pause Slideshow (Space)")
        self.btn_slideshow.clicked.connect(self.toggle_slideshow)
        bl.addWidget(self.btn_slideshow)

        bl.addWidget(self._make_vsep())

        # Format + Dimensions chip
        self.lbl_fmt_icon = QLabel()
        self.lbl_fmt_icon.setPixmap(make_icon("image", "#A8A8A8", 15).pixmap(15, 15))
        self.lbl_dims = QLabel("—")
        self.lbl_dims.setStyleSheet("color: #CCCCCC; font-size: 12px;")
        bl.addWidget(self.lbl_fmt_icon)
        bl.addWidget(self.lbl_dims)

        bl.addSpacing(8)

        # File Size chip
        self.lbl_size_icon = QLabel()
        self.lbl_size_icon.setPixmap(make_icon("file", "#A8A8A8", 15).pixmap(15, 15))
        self.lbl_filesize = QLabel("—")
        self.lbl_filesize.setStyleSheet("color: #CCCCCC; font-size: 12px;")
        bl.addWidget(self.lbl_size_icon)
        bl.addWidget(self.lbl_filesize)

        bl.addStretch(1)

        # Right side of bottom bar: Info (i), Fullscreen, Fit, |, Zoom % dropdown, Zoom Out, Slider, Zoom In
        self.btn_info = QPushButton()
        self.btn_info.setProperty("tbBtn", True)
        self.btn_info.setCheckable(True)
        self.btn_info.setIcon(make_icon("info", "#EAEAEA", 16))
        self.btn_info.setToolTip("File Info & EXIF (Ctrl+I)")
        self.btn_info.toggled.connect(self.toggle_info_drawer)
        bl.addWidget(self.btn_info)

        self.btn_fullscreen = QPushButton()
        self.btn_fullscreen.setProperty("tbBtn", True)
        self.btn_fullscreen.setIcon(make_icon("fullscreen", "#EAEAEA", 16))
        self.btn_fullscreen.setToolTip("Fullscreen (F)")
        self.btn_fullscreen.clicked.connect(self.toggle_fullscreen)
        bl.addWidget(self.btn_fullscreen)

        self.btn_fit = QPushButton()
        self.btn_fit.setProperty("tbBtn", True)
        self.btn_fit.setIcon(make_icon("fit", "#EAEAEA", 16))
        self.btn_fit.setToolTip("Fit to Screen (0)")
        self.btn_fit.clicked.connect(lambda: self.canvas.set_fit_mode("fit"))
        bl.addWidget(self.btn_fit)

        bl.addWidget(self._make_vsep())

        self.btn_zoom_pct = QPushButton("100%  ▾")
        self.btn_zoom_pct.setProperty("pillBtn", True)
        self.btn_zoom_pct.setFixedWidth(78)
        self.btn_zoom_pct.clicked.connect(self._show_zoom_menu)
        bl.addWidget(self.btn_zoom_pct)

        btn_zout = QPushButton()
        btn_zout.setProperty("tbBtn", True)
        btn_zout.setIcon(make_icon("zoom_out", "#EAEAEA", 16))
        btn_zout.setToolTip("Zoom Out")
        btn_zout.clicked.connect(lambda: self.canvas.zoom_out())
        bl.addWidget(btn_zout)

        self.zoom_slider = QSlider(Qt.Orientation.Horizontal)
        self.zoom_slider.setRange(10, 600)
        self.zoom_slider.setValue(100)
        self.zoom_slider.setFixedWidth(130)
        self.zoom_slider.valueChanged.connect(self._on_zoom_slider_moved)
        bl.addWidget(self.zoom_slider)

        btn_zin = QPushButton()
        btn_zin.setProperty("tbBtn", True)
        btn_zin.setIcon(make_icon("zoom_in", "#EAEAEA", 16))
        btn_zin.setToolTip("Zoom In")
        btn_zin.clicked.connect(lambda: self.canvas.zoom_in())
        bl.addWidget(btn_zin)

        root.addWidget(self.bottom_bar)

    @staticmethod
    def _make_vsep() -> QFrame:
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.VLine)
        sep.setStyleSheet("color: #363636;")
        sep.setFixedHeight(18)
        return sep

    def apply_settings(self) -> None:
        self.canvas.set_scaling_algorithm(str(self.settings.get("viewer.scaling_algorithm", "lanczos")))
        self.canvas.set_wheel_behavior(str(self.settings.get("viewer.mouse_wheel_behavior", "zoom")))
        self.canvas.set_background_color(str(self.settings.get("viewer.background_color", "#141414")))

    def toggle_maximize_restore(self) -> None:
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()

    # Opening images
    def open_image_dialog(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(self, "Open Image", "", build_image_dialog_filter())
        if files:
            self.open_paths(files)

    def open_folder_dialog(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Open Image Folder")
        if folder:
            self.open_paths([folder])

    def open_paths(self, raw_paths: list[str]) -> None:
        imgs: list[Path] = []
        for raw in raw_paths:
            p = Path(raw)
            if not p.exists():
                continue
            if p.is_dir():
                imgs.extend(sorted(c for c in p.iterdir() if c.is_file() and is_supported_image(c)))
            elif p.is_file() and is_supported_image(p):
                imgs.append(p)
        if not imgs:
            return

        if len(imgs) == 1:
            target = imgs[0]
            self._image_list = sorted(
                [c for c in target.parent.iterdir() if c.is_file() and is_supported_image(c)],
                key=lambda x: x.name.lower(),
            )
            res = target.resolve()
            self._current_index = next((i for i, x in enumerate(self._image_list) if x.resolve() == res), 0)
        else:
            self._image_list = imgs
            self._current_index = 0

        self.canvas.set_has_siblings(len(self._image_list) > 1)
        self._load_current_image(fade=False)
        self._populate_filmstrip()

    def _load_current_image(self, fade: bool = False) -> None:
        if not (0 <= self._current_index < len(self._image_list)):
            return
        p = self._image_list[self._current_index]
        raw_mode = str(self.settings.get("viewer.raw_processing", "auto_wb_16bit"))
        try:
            loaded = self.image_engine.load(p, raw_mode=raw_mode)
        except Exception as exc:
            QMessageBox.critical(self, APP_NAME, f"Failed to load {p.name}:\n{exc}")
            return

        self._loaded = loaded
        self._anim_timer.stop()
        self._anim_frame_idx = 0
        self.reset_adjustments(apply_now=False)

        self.canvas.set_image(loaded.qimage, reset_view=True, fade=fade)
        if self.settings.get("viewer.default_zoom", "fit") == "actual":
            self.canvas.set_zoom(1.0)

        if loaded.metadata.is_animated and len(loaded.frames) > 1:
            self._anim_timer.start(loaded.frame_delays_ms[0] if loaded.frame_delays_ms else 100)

        m = loaded.metadata
        self.top_bar.lbl_filename.setText(m.file_name)
        self.lbl_dims.setText(f"{m.file_type}   {m.width} × {m.height}")
        self.lbl_filesize.setText(_fmt_bytes(m.file_size))
        self._update_info_panel(m)
        if self.filmstrip.isVisible() and 0 <= self._current_index < self.filmstrip.count():
            self.filmstrip.setCurrentRow(self._current_index)

    def _advance_anim_frame(self) -> None:
        if self._loaded is None or not self._loaded.frames:
            self._anim_timer.stop()
            return
        self._anim_frame_idx = (self._anim_frame_idx + 1) % len(self._loaded.frames)
        self.canvas.set_image(self._loaded.frames[self._anim_frame_idx], reset_view=False, fade=False)
        delay = (
            self._loaded.frame_delays_ms[self._anim_frame_idx]
            if self._anim_frame_idx < len(self._loaded.frame_delays_ms)
            else 100
        )
        self._anim_timer.setInterval(delay)

    def _update_info_panel(self, m: ImageMetadata) -> None:
        cam = " ".join(x for x in (m.camera_make, m.camera_model) if x) or "—"
        vals = {
            "File Name": m.file_name,
            "Path": m.file_path,
            "Size": _fmt_bytes(m.file_size),
            "Format": m.file_type,
            "Dimensions": f"{m.width} × {m.height} px",
            "Resolution": m.resolution_text,
            "Aspect Ratio": m.aspect_ratio,
            "Color Space": m.color_space or "—",
            "ICC Profile": m.icc_profile_name or "None (sRGB)",
            "Bit Depth": m.bit_depth,
            "Orientation": m.orientation,
            "Created": m.date_created or "—",
            "Modified": m.date_modified or "—",
            "Captured": m.date_captured or "—",
            "Camera": cam,
            "Lens": m.lens_model or "—",
            "ISO": m.iso or "—",
            "Shutter": m.shutter_speed or "—",
            "Aperture": m.aperture or "—",
            "Focal Length": m.focal_length or "—",
            "GPS (Local)": m.gps_coordinates or "—",
        }
        for k, v in vals.items():
            if k in self._info_labels:
                self._info_labels[k].setText(v)

    # Navigation
    def prev_image(self) -> None:
        if not self._image_list:
            return
        self._current_index = (self._current_index - 1) % len(self._image_list)
        self._load_current_image(fade=True)

    def next_image(self) -> None:
        if not self._image_list:
            return
        self._current_index = (self._current_index + 1) % len(self._image_list)
        self._load_current_image(fade=True)

    # Filmstrip
    def _toggle_filmstrip(self, visible: bool) -> None:
        self.filmstrip.setVisible(visible)
        if visible:
            self._populate_filmstrip()

    def _populate_filmstrip(self) -> None:
        if not self.filmstrip.isVisible():
            return
        self.filmstrip.clear()
        for p in self._image_list[:150]:
            item = QListWidgetItem()
            item.setToolTip(p.name)
            item.setData(Qt.ItemDataRole.UserRole, p)
            pm = QPixmap(str(p))
            if not pm.isNull():
                item.setIcon(QIcon(pm.scaled(72, 54, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.FastTransformation)))
            else:
                item.setIcon(make_icon("image", "#9A9A9A", 28))
            self.filmstrip.addItem(item)
        if 0 <= self._current_index < self.filmstrip.count():
            self.filmstrip.setCurrentRow(self._current_index)

    def _on_filmstrip_click(self, item: QListWidgetItem) -> None:
        row = self.filmstrip.row(item)
        if 0 <= row < len(self._image_list):
            self._current_index = row
            self._load_current_image()

    # Zoom controls
    def _on_zoom_changed(self, factor: float) -> None:
        pct = int(round(factor * 100))
        self.btn_zoom_pct.setText(f"{pct}%  ▾")
        self._syncing_slider = True
        self.zoom_slider.setValue(max(10, min(600, pct)))
        self._syncing_slider = False

    def _on_zoom_slider_moved(self, val: int) -> None:
        if not self._syncing_slider:
            self.canvas.set_zoom(val / 100.0)

    def toggle_fit_actual(self) -> None:
        if abs(self.canvas.zoom - 1.0) < 0.03:
            self.canvas.set_fit_mode("fit")
        else:
            self.canvas.set_zoom(1.0)

    def _show_zoom_menu(self) -> None:
        m = QMenu(self)
        m.addAction("Fit to Window (0)", lambda: self.canvas.set_fit_mode("fit"))
        m.addSeparator()
        for pct in (50, 100, 150, 200, 300, 400):
            m.addAction(f"{pct}%", lambda _c=False, p=pct: self.canvas.set_zoom(p / 100.0))
        m.exec(self.btn_zoom_pct.mapToGlobal(QPoint(0, -180)))

    # Drawers
    def toggle_info_drawer(self, checked: bool) -> None:
        if checked:
            self.top_bar.btn_edit.blockSignals(True)
            self.top_bar.btn_edit.setChecked(False)
            self.top_bar.btn_edit.blockSignals(False)
            self.drawer_stack.setCurrentIndex(0)
            self.drawer.setVisible(True)
        else:
            self.drawer.setVisible(False)

    def toggle_edit_drawer(self, checked: bool) -> None:
        if checked:
            self.btn_info.blockSignals(True)
            self.btn_info.setChecked(False)
            self.btn_info.blockSignals(False)
            self.drawer_stack.setCurrentIndex(1)
            self.drawer.setVisible(True)
        else:
            self.drawer.setVisible(False)

    # Rotate / Flip / Adjustments
    def rotate_right(self) -> None:
        self._adjustments.rotation_deg = (self._adjustments.rotation_deg + 90) % 360
        self._apply_adjustments()

    def rotate_left(self) -> None:
        self._adjustments.rotation_deg = (self._adjustments.rotation_deg - 90) % 360
        self._apply_adjustments()

    def flip_horizontal(self) -> None:
        self._adjustments.flip_h = not self._adjustments.flip_h
        self._apply_adjustments()

    def flip_vertical(self) -> None:
        self._adjustments.flip_v = not self._adjustments.flip_v
        self._apply_adjustments()

    def _on_adj_slider(self, attr: str, raw: int, lbl: QLabel, scale: float) -> None:
        val = raw * scale
        setattr(self._adjustments, attr, val)
        lbl.setText(f"{val:.2f}" if scale < 1.0 else f"{int(val)}")
        self._apply_adjustments()

    def _toggle_before_after(self, orig: bool) -> None:
        self._showing_original = orig
        self._apply_adjustments()

    def reset_adjustments(self, apply_now: bool = True) -> None:
        self._adjustments = ImageAdjustments()
        self._showing_original = False
        self.btn_before_after.blockSignals(True)
        self.btn_before_after.setChecked(False)
        self.btn_before_after.blockSignals(False)
        defaults = {"brightness": 0, "contrast": 0, "saturation": 0, "temperature": 0, "tint": 0, "sharpness": 0, "exposure": 0, "gamma": 100}
        for attr, (sl, lbl, sc) in self._adj_sliders.items():
            sl.blockSignals(True)
            sl.setValue(defaults[attr])
            sl.blockSignals(False)
            v = defaults[attr] * sc
            lbl.setText(f"{v:.2f}" if sc < 1.0 else f"{int(v)}")
        if apply_now:
            self._apply_adjustments()

    def _apply_adjustments(self) -> None:
        if self._loaded is None:
            return
        if self._showing_original or self._adjustments.is_identity():
            self.canvas.set_image(self._loaded.qimage, reset_view=False, fade=False)
        else:
            self.canvas.set_image(process_qimage(self._loaded.qimage, self._adjustments), reset_view=False, fade=False)

    # Slideshow
    def toggle_slideshow(self) -> None:
        if self._slideshow_active:
            self._slideshow_active = False
            self._slideshow_timer.stop()
            self.btn_slideshow.setChecked(False)
        else:
            if not self._image_list:
                return
            iv = max(1000, int(self.settings.get("viewer.slideshow_interval", 5)) * 1000)
            self._slideshow_active = True
            self.btn_slideshow.setChecked(True)
            self._slideshow_timer.start(iv)

    def _slideshow_step(self) -> None:
        if not self._image_list:
            self.toggle_slideshow()
            return
        if self.settings.get("viewer.slideshow_shuffle", False) and len(self._image_list) > 1:
            choices = [i for i in range(len(self._image_list)) if i != self._current_index]
            self._current_index = random.choice(choices)
        else:
            self._current_index = (self._current_index + 1) % len(self._image_list)
        use_fade = self.settings.get("viewer.slideshow_transition", "fade") == "fade"
        self._load_current_image(fade=use_fade)

    # Fullscreen
    def toggle_fullscreen(self) -> None:
        self.set_fullscreen(not self._is_fullscreen)

    def set_fullscreen(self, enabled: bool) -> None:
        self._is_fullscreen = enabled
        if enabled:
            self.showFullScreen()
            self._fs_hide_timer.start()
        else:
            self._fs_hide_timer.stop()
            self.top_bar.setVisible(True)
            self.bottom_bar.setVisible(True)
            self.showNormal()

    def _on_canvas_activity(self) -> None:
        if self._is_fullscreen:
            self.top_bar.setVisible(True)
            self.bottom_bar.setVisible(True)
            self._fs_hide_timer.start()

    def _auto_hide_fs_bars(self) -> None:
        if self._is_fullscreen:
            self.top_bar.setVisible(False)
            self.bottom_bar.setVisible(False)

    # Menus & File actions
    def show_open_with_menu(self) -> None:
        m = QMenu(self)
        m.addAction("Open Image... (Ctrl+O)", self.open_image_dialog)
        m.addAction("Open Folder... (Ctrl+Shift+O)", self.open_folder_dialog)
        m.addSeparator()
        m.addAction("Settings & Windows File Associations...", self.open_settings_dialog)
        if self._loaded:
            m.addAction("Open Location in File Explorer", lambda: open_in_file_explorer(self._loaded.path))
        m.exec(self.top_bar.btn_open_with.mapToGlobal(QPoint(0, self.top_bar.btn_open_with.height())))

    def show_more_menu(self) -> None:
        m = QMenu(self)
        m.addAction("Open Image... (Ctrl+O)", self.open_image_dialog)
        m.addAction("Open Folder... (Ctrl+Shift+O)", self.open_folder_dialog)
        m.addSeparator()
        m.addAction("Rotate Left (Shift+R)", self.rotate_left)
        m.addAction("Flip Horizontal (H)", self.flip_horizontal)
        m.addAction("Flip Vertical (V)", self.flip_vertical)
        m.addSeparator()
        if self._loaded:
            p = self._loaded.path
            m.addAction("Copy Image (Ctrl+C)", lambda: copy_image_to_clipboard(process_qimage(self._loaded.qimage, self._adjustments), p))
            m.addAction("Copy File Path", lambda: self._copy_path(p))
            m.addAction("Rename File...", self._rename_current)
            m.addAction("Move File...", self._move_current)
            m.addAction("Set as Windows Wallpaper", lambda: self._set_wallpaper(p))
            m.addAction("Open Location in File Explorer", lambda: open_in_file_explorer(p))
            m.addSeparator()
        scale_menu = m.addMenu("Scaling Quality")
        cur_algo = str(self.settings.get("viewer.scaling_algorithm", "lanczos"))
        for key, label in (("lanczos", "Lanczos (Sharp Photo)"), ("bicubic", "Bicubic"), ("bilinear", "Bilinear"), ("nearest", "Nearest Neighbor (Pixel Art)")):
            act = scale_menu.addAction(label)
            act.setCheckable(True)
            act.setChecked(cur_algo == key)
            act.triggered.connect(lambda _c=False, k=key: (self.settings.set("viewer.scaling_algorithm", k), self.apply_settings()))
        m.addAction("Settings & File Associations...", self.open_settings_dialog)
        m.exec(self.top_bar.btn_more.mapToGlobal(QPoint(0, self.top_bar.btn_more.height())))

    def open_settings_dialog(self) -> None:
        dlg = SettingsAndAssociationsDialog(self.settings, self)
        dlg.exec()
        self.apply_settings()

    def _copy_path(self, p: Path) -> None:
        from PySide6.QtGui import QGuiApplication

        QGuiApplication.clipboard().setText(str(p.resolve()))

    def _rename_current(self) -> None:
        if not self._loaded:
            return
        p = self._loaded.path
        new_name, ok = QInputDialog.getText(self, "Rename File", "New filename:", text=p.name)
        if ok and new_name.strip() and new_name.strip() != p.name:
            try:
                new_p = safe_rename_file(p, new_name.strip())
                self._image_list[self._current_index] = new_p
                self._load_current_image()
            except Exception as exc:
                QMessageBox.critical(self, "Rename Failed", str(exc))

    def _move_current(self) -> None:
        if not self._loaded:
            return
        p = self._loaded.path
        folder = QFileDialog.getExistingDirectory(self, "Move Image To", str(p.parent))
        if folder:
            try:
                new_p = safe_move_file(p, folder)
                self._image_list[self._current_index] = new_p
                self._load_current_image()
            except Exception as exc:
                QMessageBox.critical(self, "Move Failed", str(exc))

    def _set_wallpaper(self, p: Path) -> None:
        if set_as_wallpaper(p):
            QMessageBox.information(self, APP_NAME, "Desktop wallpaper updated.")

    def export_current_image(self) -> None:
        if not self._loaded:
            return
        dlg = ExportImageDialog(self._loaded.path, self)
        if dlg.exec() == ExportImageDialog.DialogCode.Accepted:
            try:
                out = export_image(
                    self._loaded.qimage, dlg.destination, self._adjustments,
                    quality=dlg.quality, strip_metadata=dlg.strip_metadata, source_path=self._loaded.path,
                )
                QMessageBox.information(self, "Saved", f"Saved copy to:\n{out}")
            except Exception as exc:
                QMessageBox.critical(self, "Export Failed", str(exc))

    def delete_current_image(self) -> None:
        if not self._loaded:
            return
        p = self._loaded.path
        if QMessageBox.question(
            self, "Delete Image", f"Move '{p.name}' to the Windows Recycle Bin?\n\n{p}",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No,
        ) != QMessageBox.StandardButton.Yes:
            return
        try:
            self.image_engine.invalidate(p)
            safe_trash_file(p)
            self._image_list.pop(self._current_index)
            if self._image_list:
                self._current_index = min(self._current_index, len(self._image_list) - 1)
                self._load_current_image()
            else:
                self._loaded = None
                self.canvas.set_image(None)
                self.top_bar.lbl_filename.setText(APP_NAME)
                self.lbl_dims.setText("—")
                self.lbl_filesize.setText("—")
        except Exception as exc:
            QMessageBox.critical(self, "Delete Failed", str(exc))

    def print_current_image(self) -> None:
        if not self._loaded:
            return
        print_qimage(process_qimage(self._loaded.qimage, self._adjustments), self, self._loaded.metadata.file_name)

    # Drag & Drop
    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:
        if event.mimeData().hasUrls():
            paths = [u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()]
            if paths:
                self.open_paths(paths)
            event.acceptProposedAction()

    # Keyboard Shortcuts
    def keyPressEvent(self, event: QKeyEvent) -> None:
        k = event.key()
        mods = event.modifiers()
        if k == Qt.Key.Key_Left:
            self.prev_image()
        elif k == Qt.Key.Key_Right:
            self.next_image()
        elif k == Qt.Key.Key_Up:
            self.canvas.zoom_in()
        elif k == Qt.Key.Key_Down:
            self.canvas.zoom_out()
        elif k == Qt.Key.Key_0:
            self.canvas.set_fit_mode("fit")
        elif k == Qt.Key.Key_1:
            self.canvas.set_zoom(1.0)
        elif k == Qt.Key.Key_2:
            self.canvas.set_zoom(2.0)
        elif k == Qt.Key.Key_F:
            self.toggle_fullscreen()
        elif k == Qt.Key.Key_Escape and self._is_fullscreen:
            self.set_fullscreen(False)
        elif k == Qt.Key.Key_R:
            self.rotate_left() if (mods & Qt.KeyboardModifier.ShiftModifier) else self.rotate_right()
        elif k == Qt.Key.Key_H:
            self.flip_horizontal()
        elif k == Qt.Key.Key_V:
            self.flip_vertical()
        elif k == Qt.Key.Key_Space:
            self.toggle_slideshow()
        elif k == Qt.Key.Key_Delete:
            self.delete_current_image()
        elif k == Qt.Key.Key_O and (mods & Qt.KeyboardModifier.ControlModifier):
            self.open_folder_dialog() if (mods & Qt.KeyboardModifier.ShiftModifier) else self.open_image_dialog()
        elif k == Qt.Key.Key_I and (mods & Qt.KeyboardModifier.ControlModifier):
            self.btn_info.toggle()
        elif k == Qt.Key.Key_E and (mods & Qt.KeyboardModifier.ControlModifier):
            self.export_current_image()
        elif k == Qt.Key.Key_P and (mods & Qt.KeyboardModifier.ControlModifier):
            self.print_current_image()
        elif k == Qt.Key.Key_C and (mods & Qt.KeyboardModifier.ControlModifier) and self._loaded:
            copy_image_to_clipboard(process_qimage(self._loaded.qimage, self._adjustments), self._loaded.path)
        else:
            super().keyPressEvent(event)
            return
        event.accept()

    def closeEvent(self, event: QCloseEvent) -> None:
        self._slideshow_timer.stop()
        if not self.isMaximized() and not self._is_fullscreen:
            self.settings.set("window.width", self.width(), save_now=False)
            self.settings.set("window.height", self.height(), save_now=False)
            self.settings.set("window.x", self.x(), save_now=False)
            self.settings.set("window.y", self.y(), save_now=False)
        self.settings.save()
        super().closeEvent(event)
