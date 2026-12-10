# Macro Creator

Create, save, and run action sequences against an Android device or emulator through ADB. The Tkinter GUI supports coordinate picking, template capture, image matching, OCR checks, and execution once or in a loop.

## Setup

Run commands from the repository root. Install `uv` and Android Platform Tools separately; `adb` must be available on your PATH. The project pins Python 3.12 in `.python-version`; package metadata declares Python 3.8 or newer. Your Python installation needs Tkinter for the GUI. Tesseract's executable is needed only for OCR actions; `uv sync` installs the Python OCR wrapper, not Tesseract itself.

```bash
uv sync
adb version
uv run python -c "import tkinter; print(tkinter.TkVersion)"
```

Enable ADB in your Android emulator settings and find the instance's actual address and port. Connect and check the device before launching:

```bash
adb connect 127.0.0.1:5555
adb devices
uv run -m macro_creator
```

`uv run macro-creator` launches the same GUI. The entry point currently does not parse command-line options: appending `--active` has no special effect.

For a first macro, follow [QUICKSTART.md](QUICKSTART.md). For diagnosis, see [DEBUGGING.md](DEBUGGING.md). [PROJECT_SUMMARY.md](PROJECT_SUMMARY.md) describes the code structure.

## Create and run a macro

1. Select the device and click **Connect**.
2. Click **New** in **Macro Management**; enter a name and description.
3. Choose an action in **Add Action**, fill its parameters, and click **Add Action**.
4. Use **Capture Coordinates** to select a point or, for actions with region fields, a rectangle on a screenshot.
5. Reorder actions with the arrow buttons; remove actions with **Delete** or **Clear All**.
6. Click **Save**, then **Execute Once** or **Execute Loop**.

Select a saved macro and click **Load** to open it. Selecting an action does not populate an edit form; replace the action or edit the saved JSON to change its parameters.

**Stop** signals cancellation. Fixed and random waits and image-search retry delays wake immediately; remaining actions and loop iterations are skipped. An ADB command, screenshot capture, image computation, or OCR call already in progress must return before the worker exits. Another run cannot start while that worker is active.

Device discovery scans localhost ports 5555 through 6000 inclusive, attempts `adb connect` on open ports, and reads `adb devices`. The device selector also allows typing an address. Discovery and connection start the shared ADB server if needed without restarting it, preserving other device sessions.

## Template images and paths

After connecting, click **New** in **Template Management**, select a rectangle, and use the save dialog to choose a PNG path within `templates/`. Subfolders are supported. **Preview** and **Delete** operate on the selected template; the template list includes nested PNG files.

For an image action, **Browse** selects an existing image inside `templates/` and fills the path relative to that directory. For example, selecting `templates/buttons/play.png` stores `buttons/play.png`, including in saved macro JSON. Selections outside `templates/` are rejected. Image browsing supports PNG and JPEG; the template management list shows PNG files.

Capture templates at the resolution and appearance used during execution. Pick distinctive content and restrict the search region when similar buttons appear in several places. Region values are `(x, y, width, height)` in screenshot pixels, with the origin at the top left.

## Actions

| Action | Required parameters | Optional parameters and behavior |
| --- | --- | --- |
| `tap` | `x`, `y` | `duration=100`: delay after an ADB tap, in milliseconds; it does not hold the touch down |
| `swipe` | `x1`, `y1`, `x2`, `y2` | `duration=300` milliseconds, passed to ADB; the connector also delays afterward |
| `wait` | `seconds` | Fixed delay; decimals supported |
| `random_wait` | `min_seconds`, `max_seconds` | Fresh uniform sample each execution; finite bounds satisfying `0 <= min_seconds <= max_seconds` |
| `type` | `text` | Sends text character by character through ADB input |
| `find_and_tap` | `image` | `timeout=10`, `region`, `strictness="strict"`, `threshold`, `retry_count=0`, `retry_actions=[]`; taps the match center |
| `wait_for_image` | `image` | `timeout=30`, `region`, `strictness="strict"`, `threshold` |
| `check_text` | `text` | `region`; case-insensitive substring check using OCR |
| `screenshot` | None | `filename`; saved under `macros/`, defaults to a timestamped PNG in the executor |

The GUI supplies `screenshot.png` as its initial screenshot filename. All image paths are relative to `templates/` in the normal GUI workflow. `strictness` and `threshold` can be set in the GUI, JSON, or Python.

Image search uses ORB features and homography validation, then normalized template matching as a fallback. Strictness selects fallback thresholds of 0.85 (`strict`), 0.80 (`normal`), or 0.70 (`loose`). An explicit `threshold` overrides that value. `loose` also relaxes ORB matching criteria. The fallback threshold does not filter successful ORB matches.

Current failure behavior matters when designing a sequence:

- With retries disabled, image search retains its existing permissive behavior: timeout or failed screenshot capture returns success. With `find_and_tap` retries enabled, these outcomes trigger recovery and eventually return failure if attempts are exhausted.
- Other reported action failures stop a single run. Loop execution continues past failures until stopped.
- ADB command errors are logged by the connector and may not propagate as action failures.
- `find_and_tap` supports a recovery sequence before each retry. Other conditions or branching require Python code.

### Retry a find-and-tap

In the action editor, set **Retries after first attempt** and open **Retry Actions**.
Build the recovery sequence with the usual action editor, reorder or delete steps,
then click **Save Retry Actions**. Cancel discards changes. Every supported action
is available, including `find_and_tap` with its own retry settings.

`retry_count` is the number of additional attempts: `3` means at most four searches.
Each search gets the full `timeout`. After a failed search, the recovery sequence
runs in order before searching again. Success stops retries immediately. A reported
recovery-action failure aborts the parent action; Stop cancels recovery and searches.
No recovery actions run after the final failed attempt. An empty sequence retries
immediately. The default `0` disables retries. Existing loop mode still continues
past reported action failures.

Python example (recovery actions can also be serialized action dictionaries):

```python
from macro_creator.api import MacroBuilder, MacroAction

macro = (MacroBuilder().create("open_menu")
    .find_and_tap("menu.png", timeout=5, retry_count=3, retry_actions=[
        MacroAction("tap", x=100, y=200),
        MacroAction("wait", seconds=1),
        MacroAction("find_and_tap", image="dismiss.png", timeout=2),
    ]).build())
```

In JSON, use `retry_count` and `retry_actions` inside the `find_and_tap` params.
Each retry action uses the usual `{"type": "tap", "params": {"x": 100, "y": 200}}`
shape. Retry settings survive save/load and script export.

## Saved JSON

Macros are written to `macros/<name>.json`. Use a filename-safe macro name for your operating system. Example:

```json
{
  "name": "play",
  "description": "Wait briefly, then find the play button",
  "actions": [
    {
      "type": "random_wait",
      "params": {"min_seconds": 1.5, "max_seconds": 4.0}
    },
    {
      "type": "find_and_tap",
      "params": {
        "image": "buttons/play.png",
        "timeout": 10,
        "region": [0, 0, 800, 600]
      }
    }
  ]
}
```

The button image is user supplied. Back up both `macros/` and `templates/`: they are ignored by Git. In normal execution these directories are relative to the working directory, so launch from the repository root.

## Export executable scripts

```bash
uv run export-macro macros/play.json play.py
./play.py 127.0.0.1:5555
```

The exporter accepts a JSON path or a saved name, such as `play`. `uv sync` installs `.venv/bin/export-macro`; with the environment activated, use `export-macro` directly. The root `export_macro.py` remains a compatibility wrapper:

```bash
uv run python export_macro.py play play.py
```

Exported scripts embed the JSON and run without the GUI. They retain the exporting Python interpreter in their shebang and depend on the installed `macro_creator` package, its dependencies, ADB, and the image assets. They are not self-contained application bundles. Moving or deleting the virtual environment can break the executable script.

The exporter records the absolute template directory at export time, preserving paths such as `buttons/play.png` within it. Override the directory during export or execution if needed:

```bash
uv run export-macro play play.py --templates-dir /path/to/templates
./play.py 127.0.0.1:5555 --templates-dir /other/templates
```

Export validates the basic JSON structure and generated Python syntax; it does not validate every action parameter or check that every image exists. Execution returns status 0 when the executor reports success, 1 on connection or reported execution failure, and 130 for Ctrl+C during macro execution. The executor's failure behavior described above also applies to exports.

## Python API

`src/macro_creator/__init__.py` is empty. Import the public classes from `macro_creator.api`, or their specific submodules. Run your script with `uv run python your_script.py` after saving it in the repository.

```python
from macro_creator.api import ADBConnector, MacroExecutor, MacroBuilder

adb = ADBConnector("127.0.0.1:5555")
if not adb.connect():
    raise SystemExit("Could not connect to the device")

executor = MacroExecutor(adb)
macro = (
    MacroBuilder()
    .create("first_macro", "Two taps with a random pause")
    .tap(500, 500)
    .random_wait(1.0, 2.5)
    .tap(800, 800)
    .build()
)
executor.save_macro(macro)
try:
    succeeded = executor.execute_macro(macro)
except KeyboardInterrupt:
    executor.stop_execution()
    raise
```

Coordinates are illustrative; choose positions for your game. Other tools include `TemplateManager`, `CoordinateHelper`, `ScreenAnalyzer`, and `MacroOptimizer`. The optimizer combines consecutive fixed waits; it does not combine random waits or include their durations in its statistics.

## Development checks

```bash
uv run python -m pytest
```

The suite covers ADB discovery and commands, macro data and persistence, every action type, cancellation, export, image detection, OCR handling, template management, builders, optimization, coordinate utilities, screen analysis, GUI workflows, dialogs, and entry points. Tests use temporary directories and mock ADB, Tesseract, and Tk widgets; image tests also use real OpenCV operations on synthetic images.

Pytest measures line and branch coverage across the package, requires at least 95% combined coverage, and writes a browsable report to `htmlcov/index.html`. Reports are ignored by Git. Use `uv sync` to install the development dependencies before running the suite. Local macros are optional; export tests always include a generated fixture.

These tests do not verify live Android emulator interaction, OCR recognition accuracy, or visual GUI rendering. The image-timeout and ADB failure behaviors documented above are characterized without changing them.

Use **+ New Device Tab** to open another independent connection and macro editor. Select a different device in each tab, connect, and load or create its macro. Tabs can execute concurrently; each Stop button affects only its own tab. Saved macros and image templates are shared across tabs.

Click the × icon on a device tab (or middle-click the tab) to close it. Closing a tab stops its macro, disconnects its device, and discards its unsaved editor content. Devices connected in one tab are excluded from other tabs’ connection lists and become available again when that tab closes. Closing the last tab opens a fresh device tab.

## Standalone macOS app

An Apple Silicon `.app` can be built and shared through GitHub Releases. It
bundles Python, ADB, and Tesseract and stores personal data separately from the
app, so daily use needs no terminal. See [installation and build instructions](packaging/README.md).

## Renamed installations

The Python package is now `macro_creator` and the application command is
`macro-creator`. Update existing imports and regenerate previously exported scripts
with the renamed package installed. Old imports and commands are not supported.

The packaged app stores data in `~/Library/Application Support/Macro Creator/`.
Existing data is not migrated automatically. Use **Import Existing Data** to select
the previous application data folder containing `macros/` and `templates/`; existing
destination files are skipped and the source files remain untouched.
