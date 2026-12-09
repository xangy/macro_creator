# Project Summary

BlueStacks Macro Executor is a Python package for building and running ADB action sequences. It provides a Tkinter editor and an exporter for running saved macros without the GUI.

## Repository structure

```text
.
├── pyproject.toml             # Dependencies, packaging, installed commands
├── .python-version            # Python 3.11 selection for uv
├── requirements.txt           # Runtime dependency list
├── export_macro.py            # Compatibility wrapper for the exporter
├── src/bluestacks_macro/
│   ├── __init__.py            # Empty package marker
│   ├── api.py                 # Public class exports and package metadata
│   ├── __main__.py            # GUI entry point
│   ├── exporter.py            # JSON-to-script export CLI
│   ├── adb/connector.py       # Discovery, commands, screenshots, input
│   ├── core/
│   │   ├── macro.py           # Macro/action data structures, range validation
│   │   └── executor.py        # Action dispatch, cancellation, persistence
│   ├── detection/
│   │   ├── image_detector.py  # ORB/homography and template matching
│   │   └── text_reader.py     # OCR through pytesseract
│   ├── gui/
│   │   ├── main.py            # Editor, template controls, execution worker
│   │   └── dialogs.py         # Coordinate and region pickers
│   └── tools/
│       ├── macro_builder.py
│       ├── macro_optimizer.py
│       ├── template_manager.py
│       ├── coordinate_helper.py
│       └── screen_analyzer.py
├── tests/                     # Tests across the application
├── macros/                    # Local JSON macros; ignored by Git
└── templates/                 # Local image assets; ignored by Git
```

`build/`, `dist/`, and `*.egg-info/` are ignored generated artifacts. Setuptools may regenerate `.egg-info` during installation. There is no standalone macOS app build configuration in the current project.

## Execution flow

The GUI connects through `ADBConnector`, constructs or loads a `Macro`, and delegates execution to `MacroExecutor` in a worker thread. Actions dispatch to ADB input, image detection, OCR, or interruptible delays. Macros serialize to JSON with `name`, `description`, and an `actions` list containing `type` and `params`.

The nine action types are `tap`, `swipe`, `wait`, `random_wait`, `type`, `find_and_tap`, `wait_for_image`, `check_text`, and `screenshot`. Random waits store minimum and maximum seconds and sample a new uniform duration on every execution.

Stop sets a cancellation event. Waits and image retry delays wake immediately, and future actions and iterations are skipped. In-progress ADB, screenshot, image-processing, or OCR calls can delay worker shutdown. The GUI prevents overlapping execution starts while the worker is active.

Template capture and browsing preserve subfolder paths relative to `templates/`, such as `buttons/play.png`. The template list discovers nested PNGs. Capture saves PNGs; browsing also accepts JPEG images.

## Commands and dependencies

From the repository root:

```bash
uv sync
uv run -m bluestacks_macro
uv run export-macro macros/first_macro.json first_macro.py
./first_macro.py 127.0.0.1:5555
uv run python -m pytest
```

`uv sync` installs the `bluestacks-macro` and `export-macro` commands in `.venv/bin/`. The GUI entry point currently ignores command-line arguments, including `--active`.

Runtime Python dependencies are OpenCV, NumPy, Pillow, and pytesseract. Tkinter must be available in the interpreter; ADB and the optional Tesseract OCR engine are external executables. The project selects Python 3.11 while package metadata declares Python >=3.8. No cross-platform or timing guarantees are established by the current tests.

Public Python imports come from `bluestacks_macro.api` or specific submodules, not from the empty package initializer. For example:

```python
from bluestacks_macro.api import MacroBuilder

macro = (
    MacroBuilder().create("two_taps")
    .tap(500, 500).random_wait(1, 3).tap(800, 800)
    .build()
)
```

## Export behavior

The exporter accepts a saved macro name or JSON path, checks the basic data shape, and writes executable Python containing safely embedded JSON. Generated scripts use the exporting interpreter and installed application package. They retain an absolute template root with relative image paths inside it; `--templates-dir` overrides that root. They do not bundle dependencies or assets.

Tests cover all package modules, including ADB, actions and persistence, image detection, OCR handling, utilities, template management, GUI workflows and dialogs, and export. Coverage includes lines and branches, with a 95% combined minimum enforced by pytest. HTML reports are written to `htmlcov/`. Device and native GUI interactions are mocked; real game actions and visual rendering require manual verification.

## Current limits

- Image-search timeouts and screenshot failures during image search return success, allowing the macro to continue.
- Other reported failures stop a single run; loop mode continues past failed actions. ADB errors can be logged without propagating failure.
- The GUI does not provide fields for strictness or threshold; use JSON or Python. Selecting an existing action does not populate an edit form.
- Executor stdout is buffered in the GUI worker and displayed after execution finishes. GUI status messages are scheduled separately.
- Discovery and connection restart the shared ADB server. Discovery scans localhost ports 5555–6000; the connection address can also be entered manually.
- Coordinates and template images depend on the device's screen layout and resolution. Sequences have no built-in branching, variables, or recording feature.
- `MacroOptimizer` combines fixed waits and reports their durations; random waits are preserved but omitted from its duration statistics.

See [README.md](README.md) for the action reference, [QUICKSTART.md](QUICKSTART.md) for setup, and [DEBUGGING.md](DEBUGGING.md) for troubleshooting.
