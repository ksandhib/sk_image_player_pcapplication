# SKI App (SK Image App)

**SKI App** (**SK Image App**) is a clean, high-quality Windows desktop image viewer modeled on the streamlined Windows 11 Photos viewing layout.

---

## Features

- **Clean Windows 11 Image Viewer UI**: Minimal top action bar (`Edit`, `Rotate`, `Delete`, `Print`, `Export`, `More`, centered filename, `Open with`) and bottom status/zoom bar (`Filmstrip`, `Slideshow`, format + dimensions, file size, `Info`, `Fullscreen`, `Fit`, live `%` dropdown, zoom slider).
- **High-Quality Image Engine**: Supports `JPG`, `JPEG`, `PNG`, `BMP`, `GIF`, `WebP`, `TIFF`, `TIF`, `ICO`, `AVIF`, `HEIC`/`HEIF`, `SVG`, and Camera RAW (`CR2`, `CR3`, `NEF`, `ARW`, `DNG`, `RAF`, `RW2`, `ORF`, `SRW` via `rawpy`/LibRaw).
- **Color & Precision**: EXIF orientation auto-correction, embedded ICC color profile conversion to sRGB, Lanczos / Bicubic / Bilinear / Nearest-Neighbor scaling, cursor-centered mouse-wheel zoom, clamped smooth pan, and animated GIF/WebP playback.
- **Non-Destructive Editing & File Management**: Rotate, flip, brightness, contrast, saturation, temperature, tint, sharpness, exposure, gamma, Before/After compare, Save Copy / Export (with optional metadata strip), Recycle Bin deletion (`Send2Trash`), Rename, Move, Wallpaper setter, Print, and HKCU Windows File Associations.

---

## Running from Source

```powershell
.venv\Scripts\python.exe main.py
```

## Building Installer & Executables

```powershell
.venv\Scripts\python.exe packaging\build_exe.py
```

Outputs:
- `dist\SKIApp\SKIApp.exe`
- `dist\SKIApp_Portable\`
- `dist\SKIApp_Setup.exe`
