"""Paths and bundled tools shared by the desktop app and source installation."""

import os
import shutil
import sys
from pathlib import Path

APP_NAME = "BlueStacks Macro Creator"


def packaged():
    return bool(getattr(sys, "frozen", False))


def data_directory():
    if packaged():
        if "--self-test" in sys.argv and os.environ.get("BLUESTACKS_MACRO_SELF_TEST_DATA"):
            return Path(os.environ["BLUESTACKS_MACRO_SELF_TEST_DATA"])
        return Path.home() / "Library" / "Application Support" / APP_NAME
    return Path.cwd()


def data_path(name):
    return data_directory() / name


def tool_path(name):
    if packaged():
        path = Path(sys._MEIPASS) / "tools" / "bin" / name
        if not path.is_file():
            raise FileNotFoundError(f"The app is missing {name}. Reinstall the application.")
        return str(path)
    return name


def initialize():
    """Initialize writable storage and OCR before constructing the GUI."""
    if not packaged():
        return
    for folder in ("macros", "templates", "screenshots", "settings", "logs"):
        data_path(folder).mkdir(parents=True, exist_ok=True)
    log = (data_path("logs") / "application.log").open("a", encoding="utf-8", buffering=1)
    sys.stdout = log
    sys.stderr = log
    # OpenCV sets this for its private dylibs. Let bundled command-line tools
    # resolve their own isolated libraries instead of inheriting OpenCV's.
    os.environ.pop("DYLD_LIBRARY_PATH", None)
    os.environ.pop("DYLD_FALLBACK_LIBRARY_PATH", None)
    import pytesseract
    pytesseract.pytesseract.tesseract_cmd = tool_path("tesseract")
    tool_path("adb")
    os.environ["TESSDATA_PREFIX"] = str(Path(sys._MEIPASS) / "tools" / "tessdata")
    for name in ("eng", "osd"):
        if not (Path(os.environ["TESSDATA_PREFIX"]) / f"{name}.traineddata").is_file():
            raise FileNotFoundError(f"The app is missing OCR data: {name}. Reinstall the application.")


def import_existing_data(source):
    """Copy user-selected macros/templates without overwriting existing files."""
    source = Path(source).resolve()
    copied, skipped = 0, 0
    for folder, extensions in (("macros", {".json"}), ("templates", {".png", ".jpg", ".jpeg"})):
        origin = source / folder
        destination = data_path(folder)
        destination.mkdir(parents=True, exist_ok=True)
        for item in sorted(origin.rglob("*")):
            if not item.is_file() or item.is_symlink() or item.suffix.lower() not in extensions:
                continue
            # Do not follow symlink directories outside the selected folder.
            if source not in item.resolve().parents:
                skipped += 1
                continue
            target = destination / item.relative_to(origin)
            if data_directory().resolve() not in target.resolve().parents:
                skipped += 1
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            try:
                with item.open("rb") as input_file, target.open("xb") as output:
                    shutil.copyfileobj(input_file, output)
                copied += 1
            except FileExistsError:
                skipped += 1
    return copied, skipped



def self_test():
    """Exercise real bundled tools and Tk without connecting to any device."""
    import subprocess
    import tkinter as tk
    import pytesseract
    from PIL import Image, ImageDraw, ImageFont
    subprocess.run([tool_path("adb"), "version"], check=True, capture_output=True, timeout=15)
    subprocess.run([tool_path("tesseract"), "--version"], check=True, capture_output=True, timeout=15)
    image = Image.new("RGB", (640, 140), "white")
    ImageDraw.Draw(image).text((20, 30), "MACRO TEST 123", fill="black", font=ImageFont.load_default(size=48))
    print("Bundled ADB and Tesseract startup passed")
    result = pytesseract.image_to_string(image)
    if "MACRO TEST 123" not in result:
        raise RuntimeError(f"Bundled OCR self-test failed: {result!r}")
    print("Bundled OCR recognition passed")
    from .adb.connector import ADBConnector
    from .gui import MacroCreatorGUI
    discover = ADBConnector.list_devices
    root = tk.Tk()
    root.withdraw()
    try:
        ADBConnector.list_devices = staticmethod(lambda: [])
        app = MacroCreatorGUI(root)
        app.add_device_tab()
        app.sessions[-1].close_tab()
        root.update()
    finally:
        ADBConnector.list_devices = staticmethod(discover)
        root.destroy()
    print("Bundled tools, OCR, and device-tab GUI self-test passed")
