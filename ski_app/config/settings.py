"""JSON configuration manager for SKI App."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, Signal

from ski_app.app_info import get_settings_path

DEFAULT_SETTINGS: dict[str, Any] = {
    "window": {
        "width": 1280,
        "height": 800,
        "x": None,
        "y": None,
        "maximized": False,
        "always_on_top": False,
    },
    "viewer": {
        "default_zoom": "fit",  # fit, actual
        "scaling_algorithm": "lanczos",  # lanczos, bicubic, bilinear, nearest
        "mouse_wheel_behavior": "zoom",  # zoom, navigate
        "background_color": "#141414",
        "show_filmstrip": False,
        "show_info_on_open": False,
        "slideshow_interval": 5,
        "slideshow_transition": "fade",  # fade, none
        "slideshow_shuffle": False,
        "slideshow_repeat": True,
        "raw_processing": "auto_wb_16bit",  # auto_wb_16bit, camera_wb, embedded_preview
    },
}


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = copy.deepcopy(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(merged.get(k), dict):
            merged[k] = _deep_merge(merged[k], v)
        else:
            merged[k] = copy.deepcopy(v)
    return merged


class SettingsManager(QObject):
    setting_changed = Signal(str, object)

    def __init__(self, path: Path | None = None, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.path = path or get_settings_path()
        self._data: dict[str, Any] = copy.deepcopy(DEFAULT_SETTINGS)
        self.load()

    def load(self) -> None:
        if self.path.exists():
            try:
                raw = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    self._data = _deep_merge(DEFAULT_SETTINGS, raw)
                    return
            except Exception:
                pass
        self._data = copy.deepcopy(DEFAULT_SETTINGS)
        self.save()

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._data, indent=2), encoding="utf-8")
        tmp.replace(self.path)

    def get(self, dotted_key: str, default: Any = None) -> Any:
        node: Any = self._data
        for part in dotted_key.split("."):
            if isinstance(node, dict) and part in node:
                node = node[part]
            else:
                return default
        return node

    def set(self, dotted_key: str, value: Any, save_now: bool = True) -> None:
        parts = dotted_key.split(".")
        node = self._data
        for part in parts[:-1]:
            if part not in node or not isinstance(node[part], dict):
                node[part] = {}
            node = node[part]
        node[parts[-1]] = value
        if save_now:
            self.save()
        self.setting_changed.emit(dotted_key, value)
