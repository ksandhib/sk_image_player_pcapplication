# SKI App (SK Image App)

**Author:** Sandhib K  
**Version:** 1.0.0  
**Platform:** Windows 10 / Windows 11 (64-bit)  
**Repository:** [ksandhib/sk_image_player_pcapplication](https://github.com/ksandhib/sk_image_player_pcapplication)

---

## Overview

**SKI App** (**SK Image App**) is a native Windows desktop image viewer designed around a clean, distraction-free dark interface inspired by the Windows 11 Photos layout. It opens images at their original quality without unnecessary compression, supports standard, modern, and Camera RAW photography formats, and provides non-destructive editing, EXIF metadata inspection, slideshow playback, and Windows Explorer integration.

---

## Author

- **Sandhib K**

---

## Key Capabilities & Architecture

### 1. Clean Windows 11 Dark Interface
- **Top Action Bar (`TopTitleToolbar`):**
  - Branded **SKI App** mark on the left.
  - **Edit** toggle button (opens the slide-over non-destructive adjustments drawer).
  - **Rotate** (90° clockwise), **Delete** (moves safely to Windows Recycle Bin with confirmation), **Print** (native Windows Print dialog), **Save Copy / Export**, and **More (`•••`)** menu (Open Image, Open Folder, Rotate Left, Flip Horizontal/Vertical, Copy Image, Copy File Path, Rename, Move, Set as Windows Wallpaper, Scaling Quality selector, Settings & File Associations).
  - Centered active filename display.
  - **Open with ▾** quick menu and custom Windows minimize / maximize / close controls with DWM dark titlebar integration.
- **Full-Bleed Image Canvas (`ImageCanvas`):**
  - Neutral dark `#141414` viewing surface that keeps colors accurate without visual clutter.
  - Subtle floating `<` and `>` edge arrows appear on hover when browsing folders with multiple images.
  - Drag-and-drop support anywhere in the window for individual images, multiple images, or folders.
- **Bottom Status & Zoom Bar:**
  - **Filmstrip** toggle (shows/hides a horizontal thumbnail strip for fast folder navigation).
  - **Slideshow** toggle (plays/pauses timed folder slideshows with configurable interval, shuffle, and fade transitions).
  - **Image Chips:** Live format + pixel dimensions (e.g., `PNG 1534 × 773`) and formatted file size.
  - **Info `(i)`** drawer toggle, **Fullscreen** toggle (auto-hides bars on inactivity and restores on mouse movement), **Fit to Window**, **Zoom `%` dropdown**, **Zoom Out / Smooth Zoom Slider / Zoom In**.

### 2. High-Quality Image Rendering Engine (`ski_app/engines/image_engine.py`)
- **Supported Image Formats:**
  - **Standard:** `.jpg`, `.jpeg`, `.png`, `.bmp`, `.gif` (including animated GIF), `.webp` (including transparent & animated WebP), `.tiff`, `.tif`, `.ico`
  - **Modern:** `.avif`, `.heic`, `.heif` (via `pillow-heif`), `.svg` (high-DPI vector rendering via `QtSvg`)
  - **Camera RAW:** `.cr2`, `.cr3`, `.nef`, `.arw`, `.dng`, `.raf`, `.rw2`, `.orf`, `.srw` (16-bit AHD demosaicing via `rawpy` / LibRaw, with options for Auto White Balance, Camera White Balance, or Embedded Preview)
- **Color & Precision:**
  - Automatic **EXIF orientation** correction (`ImageOps.exif_transpose`).
  - Embedded **ICC color profile** conversion to sRGB (`ImageCms`) for accurate colors.
  - Selectable scaling algorithms: **Lanczos** (`cv2.INTER_LANCZOS4`), **Bicubic** (`cv2.INTER_CUBIC`), **Bilinear**, and **Nearest Neighbor** (for crisp pixel art).
  - Cursor-centered mouse-wheel zoom and clamped drag-to-pan so zoomed images never disappear offscreen.
  - LRU memory cache (`768 MB` cap) so large 4K/8K images stay responsive during navigation.

### 3. Non-Destructive Editing & Export (`ski_app/engines/image_processor.py`)
- Original files are **never overwritten by default**.
- Adjustments available in the slide-over **Edit** drawer:
  - **Geometry:** Rotate Left/Right, Flip Horizontal/Vertical.
  - **Tonal & Color:** Brightness, Contrast, Saturation, Temperature, Tint, Sharpness (unsharp mask), Exposure (EV), Gamma.
  - **Before / After:** Toggle original comparison at any time, or **Reset** all sliders.
- **Save Copy / Export (`ExportImageDialog`):** Export to `PNG`, `JPEG`, `WebP`, `TIFF`, `BMP`, or `AVIF` with adjustable quality and an option to **strip EXIF / GPS / camera metadata**.

### 4. EXIF & Metadata Inspector
- Displays file name, full path, size, format, pixel dimensions, megapixel count & DPI, aspect ratio, color space, ICC profile name, bit depth, EXIF orientation, created/modified/captured timestamps, camera make & model, lens, ISO, shutter speed, aperture, focal length, and local-only GPS coordinates (never transmitted externally).

### 5. Windows Integration (`ski_app/windows/`)
- **Single-Instance IPC (`ski_app/core/single_instance.py`):** Opening additional images from Windows File Explorer forwards them directly to the active SKI App window.
- **Per-User File Associations (`file_assoc.py`):** Register or unregister supported image extensions under `HKCU` without silently hijacking existing defaults, with a shortcut to Windows 11 **Default apps** settings.
- **Shell Actions (`shell_utils.py`):** Safe delete to Recycle Bin (`Send2Trash`), Rename, Move, Open in File Explorer, Copy Image to Clipboard, Set as Desktop Wallpaper, and Native Windows Printing.

---

## Keyboard & Mouse Controls

| Input | Action |
|---|---|
| `Left Arrow` / `Right Arrow` | Previous / Next image in folder |
| `Up Arrow` / `Down Arrow` | Zoom in / Zoom out |
| `Mouse Wheel` | Zoom centered at cursor (configurable to Navigate in Settings) |
| `Left-Click + Drag` | Smooth pan when zoomed |
| `Double-Click` | Toggle between Fit to Window and 100% Actual Size |
| `0` / `1` / `2` | Fit to Window / 100% / 200% |
| `F` / `Esc` | Toggle Fullscreen / Exit Fullscreen |
| `R` / `Shift+R` | Rotate 90° Right / Rotate 90° Left |
| `H` / `V` | Flip Horizontal / Flip Vertical |
| `Space` | Start / Pause Slideshow |
| `Delete` | Move image to Recycle Bin (with confirmation) |
| `Ctrl+O` / `Ctrl+Shift+O` | Open Image / Open Folder |
| `Ctrl+I` | Toggle File Info & EXIF drawer |
| `Ctrl+E` | Save Copy / Export Image |
| `Ctrl+P` | Print Image |
| `Ctrl+C` | Copy Image to Clipboard |

---

## Project Structure

```text
├── main.py                              # Entry point, DPI setup, splash screen, single-instance IPC
├── pyproject.toml                       # Project metadata & pytest configuration
├── requirements.txt                     # Python dependencies
├── assets/
│   └── branding/                        # Replaceable logo.png, logo.svg, app_icon.ico, splash.png
├── ski_app/
│   ├── app_info.py                      # App constants, portable/AppData paths, supported extensions
│   ├── config/settings.py               # Persistent JSON settings manager
│   ├── core/single_instance.py          # QLocalServer/QLocalSocket single-instance forwarding
│   ├── engines/
│   │   ├── image_engine.py              # Image decoder (PIL, pillow-heif, rawpy, QtSvg), EXIF, ICC, cache
│   │   └── image_processor.py           # Non-destructive adjustments & export pipeline
│   ├── ui/
│   │   ├── theme.py                     # Dark theme stylesheet, SVG vector icons, branding loader
│   │   ├── image_canvas.py              # High-precision canvas, cursor zoom, pan, hover nav arrows
│   │   ├── main_window.py               # Top toolbar, canvas, slide-over Info/Edit drawers, filmstrip, bottom bar
│   │   └── dialogs.py                   # Export dialog, Settings & File Associations dialog, About
│   └── windows/
│       ├── file_assoc.py                # HKCU file association registration & Windows Default Apps launcher
│       └── shell_utils.py               # DWM dark titlebar, Recycle Bin, Explorer, wallpaper, printing
├── packaging/
│   ├── SKIApp.spec                      # PyInstaller spec
│   ├── installer.nsi                    # NSIS Windows 64-bit setup & uninstaller script
│   └── build_exe.py                     # Automated build script (EXE, Portable, Setup)
└── tests/
    ├── conftest.py
    └── test_ski_app.py                  # Automated unit & UI tests
```

---

## Running from Source

1. Create/activate a Python 3.12+ virtual environment and install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```
2. Launch SKI App:
   ```powershell
   python main.py
   ```
   Or pass an image or folder path directly:
   ```powershell
   python main.py "C:\path\to\photo.png"
   ```

## Running Tests

```powershell
pytest -v
```

## Building Windows Executables & Installer

```powershell
python packaging\build_exe.py
```

Build outputs are placed in `dist/`:
- `dist\SKIApp\SKIApp.exe` — Standalone Windows executable folder
- `dist\SKIApp_Portable\` — Portable edition storing settings locally in `data\`
- `dist\SKIApp_Setup.exe` — Windows 10/11 64-bit NSIS installer & uninstaller
