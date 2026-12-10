# macOS application

The release targets Apple Silicon Macs running macOS 15.8.2 or newer. It includes
Python 3.12, Tkinter, Python packages, ADB, Tesseract, and English/orientation OCR
data. An Android emulator must be installed separately and ADB access enabled in
its settings. Normal use requires neither Python, Homebrew, nor a terminal.

## Install and use

1. Download `Macro-Creator-macOS-arm64.zip` from GitHub Releases.
2. Extract it and drag **Macro Creator.app** into Applications.
3. Open the app from Finder or Launchpad. The app is ad-hoc signed, not Apple
   notarized. If macOS blocks it, use **System Settings → Privacy & Security →
   Open Anyway**, then confirm opening the app. Do not disable Gatekeeper.
4. Use **Import Existing Data** to choose the old project folder containing
   `macros/` and `templates/`. Nested files are preserved; existing destination
   files are skipped. The app reports copied and skipped counts.

App data lives in
`~/Library/Application Support/Macro Creator/`.
**Open Data Folder** opens this location in Finder. Updates replace only the app;
macros and templates remain. Screenshots are in `screenshots/`; startup and
external-tool output is in `logs/application.log`. Device-tab consoles retain
separate execution output. Settings have a reserved `settings/` directory.

Do not delete the data folder when replacing the app. Back it up to preserve
personal macros and templates. User files are never included in release builds.

## Build

On an Apple Silicon Mac running macOS 15.8.2 or newer with Xcode Command Line Tools:

```sh
uv sync --locked --group build
uv run --locked --group build pytest -q
uv run --locked --group build python scripts/build_macos.py
```

Outputs are in `dist/`. Build artifacts and downloads are in ignored `build/`.
The first build downloads the native tools specified by
`packaging/tools.lock.json`, verifies SHA-256 hashes, stages native libraries,
and rewrites their Homebrew paths to app-relative paths. Homebrew itself is
not required. Updating the native artifact lock is an explicit maintainer task:

```sh
uv run python scripts/bundle_tools.py --lock
```

Review that lock change before release. The lock pins Homebrew bottle contents,
ADB 35.0.2, and Tesseract `tessdata_fast` 4.1.0 English/orientation models. License
notices for native tools and Python distributions are retained in the bundle.

The build checks architecture and native library references, verifies ad-hoc
code signatures, and runs the bundled executable with a minimal PATH from `/`.
Its `--self-test` executes bundled ADB and Tesseract, recognizes a generated OCR
image, and starts Tkinter without contacting an Android device or emulator. A failed
self-test exits nonzero and writes details to the application log.

Before sharing a release, also launch it from Finder and verify connection,
concurrent macros, stop/disconnect, tab closure, screenshots, template matching,
OCR, scrolling, and persistence after relaunch on a Mac without developer tools.
Automated checks do not replace live-device or visual verification.

## GitHub Releases

The **macOS application** Actions workflow supports manual builds and `v*` tags.
It uploads the ZIP and SHA-256 sidecar as workflow artifacts. Tag builds create a
**draft** GitHub Release; review it and complete the manual checks before
publishing. No Apple Developer account or signing secrets are needed. The
workflow uses the `macos-15` Apple Silicon runner.

Set the version in `pyproject.toml`, then refresh and verify the lockfile:

```sh
uv lock
uv sync --locked --group build
```

Commit both `pyproject.toml` and `uv.lock` before creating the corresponding tag.
The lockfile records the project's version even when dependencies are unchanged;
CI rejects a stale lockfile because it uses `--locked`. Published releases should
use matching tags, for example version `1.0.1` and tag `v1.0.1`.

If a tag already points to a commit with a stale lockfile, rerunning that tag's
workflow will still use the old files. Verify the fix with a manual workflow run
on the corrected branch, then release a new version/tag with both files updated.
Friends on Intel Macs or older macOS versions cannot run this build.

The locked Tesseract binary requires macOS 15.8.2, which sets this release’s minimum OS version. Earlier macOS 15 patches are not supported by this artifact.
