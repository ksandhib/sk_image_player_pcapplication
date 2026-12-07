"""Build SKIApp.exe, SKIApp_Portable/, and SKIApp_Setup.exe."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
SPEC = ROOT / "packaging" / "SKIApp.spec"
NSI = ROOT / "packaging" / "installer.nsi"


def find_makensis() -> Path | None:
    candidates = [
        shutil.which("makensis"),
        r"C:\Program Files (x86)\NSIS\makensis.exe",
        r"C:\Program Files\NSIS\makensis.exe",
        str(ROOT / "vendor" / "nsis" / "makensis.exe"),
        str(ROOT / "vendor" / "nsis" / "nsis-3.10" / "makensis.exe"),
    ]
    for c in candidates:
        if c and Path(c).exists():
            return Path(c)
    return None


def main() -> int:
    print("[1/3] Running PyInstaller build for SKIApp...")
    subprocess.run(
        [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", str(SPEC)],
        cwd=str(ROOT),
        check=True,
    )

    app_dist = DIST / "SKIApp"
    if not (app_dist / "SKIApp.exe").exists():
        raise FileNotFoundError("PyInstaller did not produce dist/SKIApp/SKIApp.exe")
    print(f"Built executable: {app_dist / 'SKIApp.exe'}")

    print("[2/3] Creating SKIApp_Portable/...")
    portable = DIST / "SKIApp_Portable"
    if portable.exists():
        shutil.rmtree(portable)
    shutil.copytree(app_dist, portable)
    (portable / "portable.flag").write_text("SKI App Portable Mode\n", encoding="utf-8")
    (portable / "data").mkdir(exist_ok=True)
    print(f"Built portable folder: {portable}")

    print("[3/3] Building NSIS installer SKIApp_Setup.exe...")
    makensis = find_makensis()
    if makensis is None:
        print("WARNING: makensis.exe not found; skipping SKIApp_Setup.exe.")
        return 1
    subprocess.run([str(makensis), str(NSI)], cwd=str(ROOT / "packaging"), check=True)
    setup_exe = DIST / "SKIApp_Setup.exe"
    print(f"Built installer: {setup_exe} ({setup_exe.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
