# Debugging Guide

Run commands from the repository root so the GUI and executor use the intended `macros/` and `templates/` directories. Start with a short macro and a single device.

## Environment and imports

```bash
uv sync
uv run python -c "import bluestacks_macro; print(bluestacks_macro.__file__)"
uv run python -c "import tkinter; print(tkinter.TkVersion)"
adb version
```

A missing `tkinter` module requires a Python installation with Tk support. It is not an ordinary pip dependency. A missing `adb` command requires Android Platform Tools on PATH.

Use imports such as `from bluestacks_macro.api import MacroAction` or `from bluestacks_macro.core.macro import MacroAction`. Root-level compatibility modules have been removed. Do not prefix imports with `src.`. The package's top-level `__init__.py` is intentionally empty.

Launch with `uv run -m bluestacks_macro` or `uv run bluestacks-macro`. The GUI entry point has no argument parser; `--active` currently does not select a mode or device.

## Connection and discovery

Enable ADB in BlueStacks and check the actual instance address and port:

```bash
adb connect 127.0.0.1:5555
adb devices
```

Replace `5555` with your instance port. A device must be connected and authorized, rather than offline, for input and screenshots to work.

The GUI's **Refresh** calls `ADBConnector.list_devices()`. It scans localhost ports 5555 through 6000 inclusive, attempts ADB connections on open ports, and reads the device list. Logs include `open localhost ports detected` and `device refresh returned`. If discovery finds nothing, the selector falls back to `127.0.0.1:5555`; this fallback is not proof that a device exists.

You can type the address into the device selector and click **Connect**. For programmatic discovery, `list_devices(start_port=..., end_port=...)` changes the range, and `scan_ports=False` skips the port scan. Discovery and connection restart the shared ADB server, so they can interrupt other ADB sessions. Discovery is synchronous and may temporarily block the GUI.

If the server needs restarting, run these commands sequentially, then reconnect:

```bash
adb kill-server
adb start-server
adb connect 127.0.0.1:5555
adb devices
```

## Screenshots and template paths

Test the device directly:

```bash
adb -s 127.0.0.1:5555 exec-out screencap -p > test_screenshot.png
```

The GUI's **Test Screenshot** also writes `test_screenshot.png`. `ADBConnector.capture_screenshot()` returns a BGR NumPy array or `None`; callers must explicitly save the array to create a local image file.

For missing templates:

1. Check the image under `templates/`, including subfolders and exact spelling.
2. Inspect the saved action's `params.image`. For `templates/buttons/play.png`, it should be `buttons/play.png`.
3. Use **Browse** to refill the field, then add the action and save the macro.
4. Use **Preview** to inspect a listed PNG. JPEGs can be browsed for actions but do not appear in the PNG template list.

Spaces in filenames are supported; quote paths passed as shell arguments. Browse and capture reject files outside `templates/`. To recapture, click **New** in Template Management, select a rectangle, and save a PNG in the intended subfolder. The save dialog handles overwriting an existing image.

Exported scripts remember the absolute template directory used during export. If assets move, pass `--templates-dir /new/templates` when running the script.

## Image matching

The detector tries ORB feature matching with homography validation, then normalized template matching if the ORB route does not return a match. Low feature counts can be normal for simple buttons. A successful fallback match is usable even after an ORB warning.

| Setting | Fallback threshold | ORB behavior |
| --- | --- | --- |
| `strict` (default) | 0.85 | Stricter ratio test; at least six good matches |
| `normal` | 0.80 | Same strict ORB criteria |
| `loose` | 0.70 | Relaxed ratio test; at least four good matches |

An explicit `threshold` overrides the fallback threshold. It does not impose a confidence cutoff on successful ORB matches. The homography validator rejects excessive scaling and shear; loosening strictness does not change its default limits.

Set `strictness` or `threshold` in JSON or Python; the GUI does not expose fields for these options:

```json
{
  "type": "find_and_tap",
  "params": {
    "image": "buttons/play.png",
    "timeout": 10,
    "region": [100, 200, 500, 400],
    "strictness": "normal",
    "threshold": 0.78
  }
}
```

For missing matches, first check the path, screen resolution, region, target visibility, and template appearance. Recapture distinctive content if needed. For false matches, restrict the region and use a more distinctive template before reducing the threshold. Plain or repetitive images can give misleading correlation results.

A region is `(x, y, width, height)` in screenshot pixels. Keep it within the screenshot and large enough to contain the template. Returned match coordinates refer to the full screenshot.

### Test a template directly

Save this as `test_template.py` in the repository and run `uv run python test_template.py`. Supply your actual device and template path:

```python
import cv2
from bluestacks_macro.adb.connector import ADBConnector
from bluestacks_macro.detection.image_detector import ImageDetector

adb = ADBConnector("127.0.0.1:5555")
if not adb.connect():
    raise SystemExit("Device connection failed")
screenshot = adb.capture_screenshot()
if screenshot is None:
    raise SystemExit("Screenshot capture failed")

detector = ImageDetector(threshold=0.85, strict_mode=True)
result = detector.find_image(screenshot, "templates/buttons/play.png")
print("Match:", result)
if result:
    x, y, confidence = result
    cv2.circle(screenshot, (x, y), 20, (0, 255, 0), 2)
    cv2.imwrite("debug_match.png", screenshot)
```

## Execution continues after an image timeout

This is current executor behavior: `_find_image_with_timeout()` returns success on timeout and on failed screenshot capture. A timeout message therefore does not stop the macro. `wait_for_image` is not a reliable prerequisite gate in this implementation. Test sequences accordingly.

Other reported action failures stop a single run. Loop mode continues past failed actions until cancellation. ADB command errors can be logged by the connector without causing the action to fail. An overall success message or exit status does not prove that every intended device interaction occurred.

## Stop and random waits

**Stop** sets the worker's cancellation event. Fixed waits, random waits, and image retry delays are interruptible; remaining actions and iterations are skipped. A screenshot, ADB command, detector call, or OCR operation already in progress must return first. Some ADB commands can wait for their subprocess timeout, so shutdown can remain pending during an unresponsive device call.

The GUI blocks another execution start until the worker exits. If stopping seems slow, check the current action and device responsiveness rather than clicking Execute again.

For `random_wait`, both bounds are seconds and may be decimal. They must be finite and satisfy `0 <= min_seconds <= max_seconds`. Equal bounds are allowed. A fresh uniform duration is sampled on each execution.

## OCR

```bash
uv run python -c "import pytesseract; print(pytesseract.get_tesseract_version())"
```

`uv sync` installs pytesseract, but OCR also needs the external Tesseract executable on PATH. `TextReader.available` only checks whether the Python wrapper imports; it does not verify the engine installation. OCR errors are logged and return empty text. `check_text` performs a case-insensitive substring search; use a nonempty target and a clear text region.

## Logs

GUI status messages are scheduled through `root.after()`. During macro execution, the worker redirects executor stdout into an in-memory buffer and displays that buffer after the run ends. Detection output is therefore not streamed live in the GUI, and a looping run may accumulate output until stopped. The stdout redirection is process-wide, so terminal redirection of the GUI is not a complete live action trace.

For direct terminal output, export a short macro and run it unbuffered:

```bash
uv run export-macro macros/first_macro.json first_macro.py
uv run python -u first_macro.py 127.0.0.1:5555 > macro_debug.log 2>&1
```

Look for `Could not load template`, `Fallback match failed`, `Homography validation failed`, `Timeout waiting for image`, `OCR error`, and `Command execution error`.

## Export command and generated scripts

```bash
uv sync
.venv/bin/export-macro --help
uv run export-macro macros/first_macro.json first_macro.py
./first_macro.py --help
```

Use an existing macro path or a saved name. Quote names containing spaces. Export reports invalid JSON, missing inputs, malformed basic action structure, and write failures. It does not validate every action parameter or image asset.

Generated scripts embed the JSON, including booleans and null values, and use the interpreter that ran the exporter. They require the installed application and its dependencies. If the virtual environment moves, export again or run the script using another environment with the app installed. Override moved template assets with `--templates-dir`.

Connection or reported macro failure returns status 1; reported success returns 0. Ctrl+C during macro execution returns 130. The image-timeout and ADB failure limitations above still apply.

## Automated checks

```bash
uv run python -m pytest
```

The suite covers all package modules: ADB discovery and commands, actions and persistence, cancellation, random waits, export, image detection, OCR handling, template management, utilities, GUI workflows, dialogs, and entry points. ADB, OCR engine calls, and native Tk widgets are mocked. Tests use temporary working directories; optional local saved macros are read only for conversion checks.

Pytest reports line and branch coverage, enforces a 95% combined minimum, and writes `htmlcov/index.html` for inspecting uncovered paths. Live-device accuracy, visual GUI rendering, and external executable setup still need manual verification.
