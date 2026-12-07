"""Minimal Windows 11 Photos-style dark theme, icons, and SKI App branding loader."""

from __future__ import annotations

from PySide6.QtCore import QByteArray, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from ski_app.app_info import get_branding_dir


def load_brand_pixmap(size: int = 24) -> QPixmap:
    bdir = get_branding_dir()
    png = bdir / "logo.png"
    if png.exists():
        pm = QPixmap(str(png))
        if not pm.isNull():
            return pm.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    pm = QPixmap(size, size)
    pm.fill(QColor("#202020"))
    return pm


def load_app_icon() -> QIcon:
    bdir = get_branding_dir()
    ico = bdir / "app_icon.ico"
    if ico.exists():
        ic = QIcon(str(ico))
        if not ic.isNull():
            return ic
    return QIcon(load_brand_pixmap(64))


_ICONS: dict[str, str] = {
    "edit": '<path d="M12 20h9"/><path d="M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4Z"/>',
    "rotate": '<polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/>',
    "rotate_left": '<polyline points="1 4 1 10 7 10"/><path d="M3.51 15a9 9 0 1 0 2.13-9.36L1 10"/>',
    "flip_h": '<polyline points="16 3 21 8 16 13"/><polyline points="8 3 3 8 8 13"/><line x1="12" y1="2" x2="12" y2="22"/>',
    "flip_v": '<polyline points="3 8 8 3 13 8"/><polyline points="3 16 8 21 13 16"/><line x1="2" y1="12" x2="22" y2="12"/>',
    "trash": '<polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/>',
    "print": '<polyline points="6 9 6 2 18 2 18 9"/><path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/><rect x="6" y="14" width="12" height="8"/>',
    "share": '<path d="M4 12v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8"/><polyline points="16 6 12 2 8 6"/><line x1="12" y1="2" x2="12" y2="15"/>',
    "more": '<circle cx="5" cy="12" r="1.4"/><circle cx="12" cy="12" r="1.4"/><circle cx="19" cy="12" r="1.4"/>',
    "filmstrip": '<rect x="2" y="4" width="20" height="16" rx="2"/><line x1="7" y1="4" x2="7" y2="20"/><line x1="17" y1="4" x2="17" y2="20"/>',
    "slideshow": '<rect x="2" y="4" width="20" height="14" rx="2"/><polygon points="10 8 15 11 10 14 10 8"/><line x1="8" y1="21" x2="16" y2="21"/>',
    "image": '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="8.5" cy="9.5" r="1.5"/><polyline points="21 15 16 10 5 20"/>',
    "file": '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/>',
    "info": '<circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/>',
    "fullscreen": '<polyline points="15 3 21 3 21 9"/><polyline points="9 21 3 21 3 15"/><polyline points="21 15 21 21 15 21"/><polyline points="3 9 3 3 9 3"/>',
    "fit": '<rect x="4" y="4" width="16" height="16" rx="2"/><polyline points="9 9 4 9"/><polyline points="20 9 15 9"/><polyline points="9 15 4 15"/><polyline points="20 15 15 15"/>',
    "zoom_in": '<circle cx="11" cy="11" r="7"/><line x1="21" y1="21" x2="16.65" y2="16.65"/><line x1="11" y1="8" x2="11" y2="14"/><line x1="8" y1="11" x2="14" y2="11"/>',
    "zoom_out": '<circle cx="11" cy="11" r="7"/><line x1="21" y1="21" x2="16.65" y2="16.65"/><line x1="8" y1="11" x2="14" y2="11"/>',
    "prev": '<polyline points="15 18 9 12 15 6"/>',
    "next": '<polyline points="9 18 15 12 9 6"/>',
    "folder": '<path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/>',
}


def make_icon(name: str, color: str = "#EAEAEA", size: int = 18) -> QIcon:
    body = _ICONS.get(name, '<circle cx="12" cy="12" r="5"/>')
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
        f'viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.8" '
        f'stroke-linecap="round" stroke-linejoin="round">{body}</svg>'
    )
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    pm = QPixmap(QSize(size, size))
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    renderer.render(p)
    p.end()
    return QIcon(pm)


SKI_STYLESHEET = """
QMainWindow, QDialog {
    background-color: #141414;
    color: #F2F2F2;
    font-family: "Segoe UI Variable", "Segoe UI", Arial, sans-serif;
    font-size: 13px;
}
QWidget {
    color: #F2F2F2;
    font-family: "Segoe UI Variable", "Segoe UI", Arial, sans-serif;
    font-size: 13px;
}
#TopBar {
    background-color: #202020;
    border-bottom: 1px solid #2D2D2D;
}
#BottomBar {
    background-color: #202020;
    border-top: 1px solid #2D2D2D;
}
#SideDrawer {
    background-color: #1D1D1D;
    border-left: 1px solid #2D2D2D;
}
#FilmstripBar {
    background-color: #191919;
    border-top: 1px solid #2A2A2A;
}
QPushButton {
    background-color: #2C2C2C;
    color: #F2F2F2;
    border: 1px solid #383838;
    border-radius: 6px;
    padding: 5px 12px;
}
QPushButton:hover {
    background-color: #363636;
}
QPushButton:pressed {
    background-color: #262626;
}
QPushButton[accent="true"] {
    background-color: #38BDF8;
    color: #0B0D12;
    border: none;
    font-weight: 700;
}
QPushButton[accent="true"]:hover {
    background-color: #60CEFA;
}
QPushButton[tbBtn="true"] {
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 5px;
    padding: 5px 8px;
}
QPushButton[tbBtn="true"]:hover {
    background-color: #2E2E2E;
}
QPushButton[tbBtn="true"]:checked {
    background-color: #333333;
    border: 1px solid #454545;
}
QPushButton[pillBtn="true"] {
    background-color: #2B2B2B;
    border: 1px solid #3C3C3C;
    border-radius: 6px;
    padding: 5px 12px;
}
QPushButton[pillBtn="true"]:hover {
    background-color: #353535;
}
QComboBox, QLineEdit, QSpinBox {
    background-color: #282828;
    color: #F2F2F2;
    border: 1px solid #3A3A3A;
    border-radius: 5px;
    padding: 4px 8px;
}
QComboBox::drop-down {
    border: none;
    width: 20px;
}
QComboBox QAbstractItemView {
    background-color: #242424;
    color: #F2F2F2;
    border: 1px solid #3A3A3A;
    selection-background-color: #383838;
}
QSlider::groove:horizontal {
    height: 4px;
    background: #3A3A3A;
    border-radius: 2px;
}
QSlider::sub-page:horizontal {
    background: #4CC2FF;
    border-radius: 2px;
}
QSlider::handle:horizontal {
    background: #4CC2FF;
    border: 2px solid #202020;
    width: 14px;
    height: 14px;
    margin: -5px 0;
    border-radius: 8px;
}
QMenu {
    background-color: #252525;
    color: #F2F2F2;
    border: 1px solid #3A3A3A;
    border-radius: 8px;
    padding: 4px;
}
QMenu::item {
    padding: 7px 18px;
    border-radius: 5px;
}
QMenu::item:selected {
    background-color: #353535;
}
QScrollArea {
    border: none;
    background-color: transparent;
}
QScrollBar:vertical {
    background: transparent;
    width: 7px;
}
QScrollBar::handle:vertical {
    background: #3B3B3B;
    border-radius: 3px;
}
QScrollBar:horizontal {
    background: transparent;
    height: 7px;
}
QScrollBar::handle:horizontal {
    background: #3B3B3B;
    border-radius: 3px;
}
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid #4A4A4A;
    background: #282828;
}
QCheckBox::indicator:checked {
    background: #4CC2FF;
    border-color: #4CC2FF;
}
QToolTip {
    background-color: #282828;
    color: #F2F2F2;
    border: 1px solid #3D3D3D;
    border-radius: 5px;
    padding: 4px 8px;
}
"""
