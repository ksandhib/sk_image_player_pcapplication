"""Clean dialogs for SKI App (Export Image, Settings & File Associations, About)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ski_app.app_info import APP_FULL_NAME, APP_NAME, APP_VERSION
from ski_app.config.settings import SettingsManager
from ski_app.engines.image_engine import ImageEngine
from ski_app.ui.theme import load_brand_pixmap
from ski_app.windows.file_assoc import (
    get_associable_extensions,
    is_extension_registered,
    open_windows_default_apps_settings,
    register_file_associations,
    unregister_file_associations,
)


class ExportImageDialog(QDialog):
    """Save edited/converted image copy without overwriting original."""

    def __init__(self, source_path: Path, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Save Copy / Export Image")
        self.setMinimumWidth(460)
        self.source_path = source_path

        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setSpacing(10)

        self.dest_edit = QLineEdit(str(source_path.with_name(f"{source_path.stem}_edited.png")))
        browse_btn = QPushButton("Browse...")
        browse_btn.clicked.connect(self._browse)
        row = QHBoxLayout()
        row.addWidget(self.dest_edit, 1)
        row.addWidget(browse_btn)
        form.addRow("Save To:", row)

        self.format_combo = QComboBox()
        self.format_combo.addItems(["PNG", "JPEG", "WebP", "TIFF", "BMP", "AVIF"])
        self.format_combo.currentTextChanged.connect(self._sync_ext)
        form.addRow("Format:", self.format_combo)

        q_row = QHBoxLayout()
        self.quality_slider = QSlider(Qt.Orientation.Horizontal)
        self.quality_slider.setRange(50, 100)
        self.quality_slider.setValue(95)
        self.quality_lbl = QLabel("95%")
        self.quality_slider.valueChanged.connect(lambda v: self.quality_lbl.setText(f"{v}%"))
        q_row.addWidget(self.quality_slider, 1)
        q_row.addWidget(self.quality_lbl)
        form.addRow("Quality:", q_row)

        self.strip_chk = QCheckBox("Strip EXIF / GPS / camera metadata on export")
        form.addRow("", self.strip_chk)
        layout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._validate)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _sync_ext(self, fmt: str) -> None:
        ext_map = {"PNG": ".png", "JPEG": ".jpg", "WebP": ".webp", "TIFF": ".tiff", "BMP": ".bmp", "AVIF": ".avif"}
        cur = Path(self.dest_edit.text().strip() or str(self.source_path))
        self.dest_edit.setText(str(cur.with_suffix(ext_map.get(fmt, ".png"))))

    def _browse(self) -> None:
        dest, _ = QFileDialog.getSaveFileName(
            self, "Save Copy", self.dest_edit.text(),
            "PNG (*.png);;JPEG (*.jpg *.jpeg);;WebP (*.webp);;TIFF (*.tiff);;BMP (*.bmp);;AVIF (*.avif)",
        )
        if dest:
            self.dest_edit.setText(dest)

    def _validate(self) -> None:
        if Path(self.dest_edit.text().strip()).resolve() == self.source_path.resolve():
            QMessageBox.warning(self, "Protect Original", "Choose a different filename to preserve the original image.")
            return
        self.accept()

    @property
    def destination(self) -> Path:
        return Path(self.dest_edit.text().strip())

    @property
    def quality(self) -> int:
        return self.quality_slider.value()

    @property
    def strip_metadata(self) -> bool:
        return self.strip_chk.isChecked()


class SettingsAndAssociationsDialog(QDialog):
    """Focused settings + Windows image file associations dialog for SKI App."""

    def __init__(self, settings: SettingsManager, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.settings = settings
        self.setWindowTitle(f"{APP_NAME} — Settings & File Associations")
        self.resize(620, 500)
        self._assoc_checks: dict[str, QCheckBox] = {}

        layout = QVBoxLayout(self)
        tabs = QTabWidget()

        # Tab 1: Viewer Settings
        v_tab = QWidget()
        vf = QFormLayout(v_tab)
        vf.setContentsMargins(16, 16, 16, 16)
        vf.setSpacing(12)

        cb_zoom = QComboBox()
        cb_zoom.addItems(["fit", "actual"])
        cb_zoom.setCurrentText(str(settings.get("viewer.default_zoom", "fit")))
        cb_zoom.currentTextChanged.connect(lambda v: settings.set("viewer.default_zoom", v))
        vf.addRow("Default Zoom:", cb_zoom)

        cb_algo = QComboBox()
        cb_algo.addItems(["lanczos", "bicubic", "bilinear", "nearest"])
        cb_algo.setCurrentText(str(settings.get("viewer.scaling_algorithm", "lanczos")))
        cb_algo.currentTextChanged.connect(lambda v: settings.set("viewer.scaling_algorithm", v))
        vf.addRow("Scaling Algorithm:", cb_algo)

        cb_wheel = QComboBox()
        cb_wheel.addItems(["zoom", "navigate"])
        cb_wheel.setCurrentText(str(settings.get("viewer.mouse_wheel_behavior", "zoom")))
        cb_wheel.currentTextChanged.connect(lambda v: settings.set("viewer.mouse_wheel_behavior", v))
        vf.addRow("Mouse Wheel Action:", cb_wheel)

        sp_iv = QSpinBox()
        sp_iv.setRange(1, 3600)
        sp_iv.setSuffix(" sec")
        sp_iv.setValue(int(settings.get("viewer.slideshow_interval", 5)))
        sp_iv.valueChanged.connect(lambda v: settings.set("viewer.slideshow_interval", v))
        vf.addRow("Slideshow Interval:", sp_iv)

        cb_tr = QComboBox()
        cb_tr.addItems(["fade", "none"])
        cb_tr.setCurrentText(str(settings.get("viewer.slideshow_transition", "fade")))
        cb_tr.currentTextChanged.connect(lambda v: settings.set("viewer.slideshow_transition", v))
        vf.addRow("Slideshow Transition:", cb_tr)

        cb_raw = QComboBox()
        cb_raw.addItems(["auto_wb_16bit", "camera_wb", "embedded_preview"])
        cb_raw.setCurrentText(str(settings.get("viewer.raw_processing", "auto_wb_16bit")))
        cb_raw.currentTextChanged.connect(lambda v: settings.set("viewer.raw_processing", v))
        vf.addRow("Camera RAW Mode:", cb_raw)

        btn_bg = QPushButton("Choose Canvas Background...")
        btn_bg.clicked.connect(self._pick_bg)
        vf.addRow("Canvas Color:", btn_bg)

        caps = ImageEngine.capabilities()
        cap_lbl = QLabel(
            f"Decoders Active: Standard, WebP, AVIF={'Yes' if caps['avif'] else 'No'}, "
            f"HEIC/HEIF={'Yes' if caps['heic'] else 'No'}, SVG, RAW (LibRaw)={'Yes' if caps['raw'] else 'No'}"
        )
        cap_lbl.setWordWrap(True)
        cap_lbl.setStyleSheet("color: #4CC2FF; font-size: 12px;")
        vf.addRow("Supported Decoders:", cap_lbl)
        tabs.addTab(v_tab, "Image Viewer")

        # Tab 2: Windows File Associations
        a_tab = QWidget()
        al = QVBoxLayout(a_tab)
        al.setContentsMargins(16, 16, 16, 16)
        al.setSpacing(10)

        desc = QLabel(
            f"Register {APP_NAME} ({APP_FULL_NAME}) in Windows for double-clicking image files. "
            "After registering, click 'Open Windows Default Apps' to make SKI App your default viewer."
        )
        desc.setWordWrap(True)
        desc.setStyleSheet("color: #A8A8A8;")
        al.addWidget(desc)

        brow = QHBoxLayout()
        b_all = QPushButton("Select All")
        b_all.clicked.connect(lambda: [c.setChecked(True) for c in self._assoc_checks.values()])
        b_none = QPushButton("Select None")
        b_none.clicked.connect(lambda: [c.setChecked(False) for c in self._assoc_checks.values()])
        b_reg = QPushButton("Register Selected")
        b_reg.setProperty("accent", True)
        b_reg.clicked.connect(self._register)
        b_unreg = QPushButton("Unregister")
        b_unreg.clicked.connect(self._unregister)
        b_win = QPushButton("Open Windows Default Apps")
        b_win.clicked.connect(open_windows_default_apps_settings)
        for b in (b_all, b_none, b_reg, b_unreg, b_win):
            brow.addWidget(b)
        al.addLayout(brow)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        grid_host = QWidget()
        grid = QGridLayout(grid_host)
        for i, ext in enumerate(get_associable_extensions()):
            chk = QCheckBox(ext)
            chk.setChecked(is_extension_registered(ext))
            self._assoc_checks[ext] = chk
            grid.addWidget(chk, i // 5, i % 5)
        scroll.setWidget(grid_host)
        al.addWidget(scroll, 1)
        tabs.addTab(a_tab, "File Associations")

        # Tab 3: About
        ab_tab = QWidget()
        abl = QVBoxLayout(ab_tab)
        abl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        abl.setSpacing(10)
        logo = QLabel()
        logo.setPixmap(load_brand_pixmap(88))
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        t_lbl = QLabel(f"{APP_NAME}  —  {APP_FULL_NAME} v{APP_VERSION}")
        t_lbl.setStyleSheet("font-size: 16px; font-weight: 700;")
        s_lbl = QLabel("High-quality local Windows image viewer (RAW, AVIF, HEIC, SVG, WebP, PNG, JPEG, TIFF).")
        s_lbl.setStyleSheet("color: #A8A8A8;")
        s_lbl.setWordWrap(True)
        s_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        abl.addWidget(logo)
        abl.addWidget(t_lbl)
        abl.addWidget(s_lbl)
        tabs.addTab(ab_tab, "About")

        layout.addWidget(tabs, 1)

        close_btn = QPushButton("Done")
        close_btn.setProperty("accent", True)
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignRight)

    def _pick_bg(self) -> None:
        cur = QColor(str(self.settings.get("viewer.background_color", "#141414")))
        c = QColorDialog.getColor(cur, self, "Select Background Color")
        if c.isValid():
            self.settings.set("viewer.background_color", c.name())

    def _register(self) -> None:
        exts = [e for e, c in self._assoc_checks.items() if c.isChecked()]
        if not exts:
            return
        res = register_file_associations(exts)
        QMessageBox.information(
            self, "Registered",
            f"Registered {len(res)} image formats for {APP_NAME}.\n\n"
            f"Open Windows Settings > Apps > Default apps > {APP_NAME} to set as default.",
        )

    def _unregister(self) -> None:
        exts = [e for e, c in self._assoc_checks.items() if c.isChecked()]
        if not exts:
            return
        res = unregister_file_associations(exts)
        for e in res:
            self._assoc_checks[e].setChecked(False)
        QMessageBox.information(self, "Unregistered", f"Unregistered {len(res)} formats.")
