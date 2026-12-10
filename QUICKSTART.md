# Quick Start

Run all commands from the repository root. You need `uv`, a Python installation with Tkinter, and `adb` on your PATH. The project selects Python 3.11. OCR additionally needs the Tesseract executable; other actions do not.

## Install and connect

```bash
uv sync
adb version
```

Start your Android emulator, enable ADB in its settings, and note the actual instance port. Replace `5555` below if necessary:

```bash
adb connect 127.0.0.1:5555
adb devices
uv run -m macro_creator
```

`uv run macro-creator` is equivalent. The entry point does not parse options; `--active` currently has no special effect.

## Create a macro

1. Select or type the device address and click **Connect**.
2. Click **New** in **Macro Management**, then fill the name and description fields.
3. Select `tap` in **Add Action**. Click **Capture Coordinates** and select a point on the screenshot.
4. Click **Add Action**.
5. Select `random_wait`, enter minimum and maximum seconds (for example, `1.5` and `3`), and click **Add Action**. Bounds must be finite and satisfy `0 <= minimum <= maximum`.
6. Add another tap, then click **Save**.
7. Click **Execute Once**. Use **Execute Loop** for repeated execution.

**Stop** interrupts waits and image-search retry delays, then skips remaining actions. An ADB command or computation already in progress may finish before the worker exits.

To reopen a macro, select it in **Saved Macros** and click **Load**. To change an existing action, replace it or edit the JSON; selecting an action does not open an edit form.

## Use template images

1. While connected, click **New** under **Template Management**.
2. Drag a rectangle around the target on the screenshot.
3. In the save dialog, choose a PNG path within `templates/`, for example `templates/buttons/play.png`.
4. Add a `find_and_tap` action and click **Browse** to select that image.
5. Check that the field contains `buttons/play.png`, then click **Add Action** and save the macro.

The macro stores the relative path, including its subfolder. Browse and capture reject paths outside `templates/`. Use **Preview** to check a saved PNG. Keep the same screen resolution and appearance when running the macro.

Image actions accept a timeout and optional region. **Capture Coordinates** uses a rectangle picker when region fields are present. A region is `(x, y, width, height)` in screenshot pixels.

Currently, image timeouts and screenshot failures during image search do not fail the action, so subsequent actions may still run. See [README.md](README.md) for complete action and failure behavior.

## Export and run without the GUI

For a macro saved as `macros/first_macro.json`:

```bash
uv run export-macro macros/first_macro.json first_macro.py
./first_macro.py 127.0.0.1:5555
```

A saved name also works: `uv run export-macro first_macro first_macro.py`.

The installed command is `.venv/bin/export-macro`. With the virtual environment activated, use `export-macro` directly. Generated scripts still require the app's Python environment, ADB, and template images. They remember the template directory from export time; override it with `--templates-dir /path/to/templates` when exporting or running.

## Check problems

```bash
adb devices
adb -s 127.0.0.1:5555 exec-out screencap -p > test_screenshot.png
uv run python -c "import tkinter; print(tkinter.TkVersion)"
uv run python -m pytest
```

Use the instance's actual address for the screenshot command. The GUI's **Test Screenshot** button also saves `test_screenshot.png`. Calling `capture_screenshot()` in Python returns an image array; it does not save a local file automatically.

See [DEBUGGING.md](DEBUGGING.md) for device discovery, OCR, image matching, logging, and export troubleshooting. Back up `macros/` and `templates/` separately; Git ignores both directories.
