# BlueStacks Macro Executor

A powerful Python application for creating and executing macros for games running on BlueStacks emulator. Features include image detection, OCR text reading, automated clicking/swiping, and a user-friendly GUI.

## Features

- 🔌 **ADB Connection**: Direct connection to BlueStacks via Android Debug Bridge
- 🖼️ **Image Detection**: Find and click on specific images/buttons
- 📝 **OCR Text Reading**: Read and verify text on screen
- 🖱️ **Click & Swipe**: Automate taps and swipe gestures
- 💾 **Macro Recording**: Create and save complex macro sequences
- 🔄 **Loop Execution**: Run macros repeatedly
- 🎨 **GUI Interface**: Easy-to-use graphical interface
- 📸 **Screenshot Capture**: Capture and analyze game screens

## Requirements

- Python 3.8 or higher
- BlueStacks 5 or higher
- Android Debug Bridge (ADB)
- Tesseract OCR (optional, for text reading)

## Installation

### 1. Install uv (Recommended)

If you don't have `uv` installed, install it first:

```bash
# macOS/Linux
curl -LsSf https://astral.sh/uv/install.sh | sh

# Windows (using PowerShell)
powershell -c "irm https://astral.sh/uv/install.ps1 | iex"
```

### 2. Set Up Project with uv

```bash
# Create virtual environment and install dependencies
uv sync

# Or if you prefer pip
pip install -r requirements.txt
```

### 3. Install ADB

**Windows:**
- Download Android Platform Tools from [Google](https://developer.android.com/studio/releases/platform-tools)
- Extract to a folder (e.g., `C:\adb`)
- Add the folder to your system PATH

**Linux:**
```bash
sudo apt-get install android-tools-adb
```

**macOS:**
```bash
brew install android-platform-tools
```

### 4. Install Tesseract OCR (Optional)

**Windows:**
- Download installer from [GitHub](https://github.com/UB-Mannheim/tesseract/wiki)
- Install and add to PATH

**Linux:**
```bash
sudo apt-get install tesseract-ocr
```

**macOS:**
```bash
brew install tesseract
```

### 4. Enable ADB in BlueStacks

1. Open BlueStacks
2. Go to **Settings** → **Advanced**
3. Enable **Android Debug Bridge (ADB)**
4. Note the port number (usually 5555)

## Project Structure

The application is organized as a modular Python package in `src/bluestacks_macro/`:

```
src/bluestacks_macro/
├── adb/              # Android Debug Bridge connectivity
│   └── connector.py
├── detection/        # Image and text detection
│   ├── image_detector.py   # ORB-based template matching
│   └── text_reader.py      # OCR via pytesseract
├── core/             # Core macro execution
│   ├── actions.py
│   ├── executor.py   # Main macro executor
│   └── macro.py      # Macro definition
├── gui/              # GUI components
│   ├── main.py       # MacroCreatorGUI main window
│   └── dialogs.py    # CoordinatePicker, RegionPicker
├── tools/            # Helper utilities
│   ├── builder.py
│   ├── optimizer.py
│   ├── template_manager.py
│   ├── coordinate_helper.py
│   └── screen_analyzer.py
└── __main__.py       # CLI entry point
```

### Backward Compatibility

For existing code, import classes directly from root-level wrapper modules:

```python
# Old import style (still works via compatibility wrappers)
from macro_executor import ADBConnector, MacroExecutor, Macro, MacroAction
from macro_gui import MacroCreatorGUI, CoordinatePicker, RegionPicker
from utilities import TemplateManager, MacroBuilder, MacroOptimizer
```

### Modern Modular Imports

For new code, import directly from the modular package:

```python
# New modular import style (recommended)
from src.bluestacks_macro.adb import ADBConnector
from src.bluestacks_macro.core import MacroExecutor, Macro, MacroAction
from src.bluestacks_macro.detection import ImageDetector, TextReader
from src.bluestacks_macro.gui import MacroCreatorGUI, CoordinatePicker, RegionPicker
from src.bluestacks_macro.tools import (
    TemplateManager, MacroBuilder, MacroOptimizer, 
    CoordinateHelper, ScreenAnalyzer
)
```

## Usage

### GUI Application (Recommended)

```bash
uv run -m bluestacks_macro

# Or with Python directly
python macro_gui.py
```

#### Getting Started:

1. **Connect to BlueStacks**
   - Enter device address (default: `127.0.0.1:5555`)
   - Click "Connect"
   - Status should show "Connected" in green

2. **Create a New Macro**
   - Click "New" in Macro Management
   - Enter a name and description
   - Add actions using the Action Editor

3. **Add Actions**
   - Select action type from dropdown
   - Fill in parameters
   - Use "Capture Coordinates" to click on screen for coordinates
   - Click "Add Action"

4. **Save and Execute**
   - Click "Save" to save your macro
   - Click "▶ Execute Once" to run once
   - Click "🔄 Execute Loop" to run repeatedly
   - Click "⏹ Stop" to stop execution

### Command Line Usage

```python
from macro_executor import ADBConnector, MacroExecutor, Macro, MacroAction

# Connect to BlueStacks
adb = ADBConnector("127.0.0.1:5555")
adb.connect()

# Create executor
executor = MacroExecutor(adb)

# Create a macro
macro = Macro("my_game_macro", "Automated farming routine")

# Add actions
macro.add_action(MacroAction("wait", seconds=2))
macro.add_action(MacroAction("tap", x=500, y=800))
macro.add_action(MacroAction("find_and_tap", image="start_button.png"))
macro.add_action(MacroAction("swipe", x1=500, y1=1000, x2=500, y2=400, duration=500))

# Save macro
executor.save_macro(macro)

# Execute macro
executor.execute_macro(macro)

# Execute in loop
executor.execute_macro(macro, loop=True)
```

## Action Types

### 1. Tap
Click at specific coordinates.

```python
MacroAction("tap", x=500, y=800, duration=100)
```

**Parameters:**
- `x`: X coordinate
- `y`: Y coordinate
- `duration`: Tap duration in milliseconds (optional, default: 100)

### 2. Swipe
Swipe from one point to another.

```python
MacroAction("swipe", x1=500, y1=1000, x2=500, y2=400, duration=300)
```

**Parameters:**
- `x1`, `y1`: Start coordinates
- `x2`, `y2`: End coordinates
- `duration`: Swipe duration in milliseconds (optional, default: 300)

### 3. Wait
Pause execution for a specified time.

```python
MacroAction("wait", seconds=2.5)
```

**Parameters:**
- `seconds`: Time to wait in seconds (can be decimal)

### 4. Type
Type text on the device.

```python
MacroAction("type", text="Hello World")
```

**Parameters:**
- `text`: Text to type

### 5. Find and Tap
Find an image on screen and tap it. You can optionally restrict the search to a region of the screen
and set a timeout.

```python
# basic usage
MacroAction("find_and_tap", image="button.png")

# with region and custom timeout
MacroAction(
    "find_and_tap",
    image="button.png",
    region=(0, 0, 800, 600),  # x, y, width, height
    timeout=15,
)
```

**Parameters:**
- `image`: Image filename (must be in `templates/` folder)
- `region`: Optional tuple `(x, y, width, height)` limiting where to search
- `timeout`: Maximum number of seconds to search (default: 10)

### 6. Wait for Image
Wait until an image appears on screen. You can also restrict the search to a specific region.

```python
# wait anywhere
MacroAction("wait_for_image", image="loading_complete.png", timeout=30)

# wait only in bottom half of the screen
MacroAction(
    "wait_for_image",
    image="loading_complete.png",
    timeout=30,
    region=(0, 540, 1920, 540),
)
```

**Parameters:**
- `image`: Image filename (must be in `templates/` folder)
- `timeout`: Maximum wait time in seconds (optional, default: 30)
- `region`: Optional tuple `(x, y, width, height)` limiting where to look

### 7. Check Text
Verify if specific text exists on screen.

```python
MacroAction("check_text", text="Victory")
```

**Parameters:**
- `text`: Text to search for
- `region`: Optional tuple (x, y, width, height) to search in specific area

### 8. Screenshot
Capture and save a screenshot.

```python
MacroAction("screenshot", filename="result.png")
```

**Parameters:**
- `filename`: Output filename (optional, auto-generated if not specified)

## Workspace Directory Structure

```
.
├── pyproject.toml                 # Project configuration (uv/setuptools)
├── requirements.txt               # Dependencies list
├── macro_executor.py              # Backward compat wrapper
├── macro_gui.py                   # Backward compat wrapper  
├── utilities.py                   # Backward compat wrapper
├── examples.py                    # Example usage
├── macros/                        # Saved macro files (JSON)
├── templates/                     # Template images for detection
└── src/bluestacks_macro/          # Main package (modular)
    ├── __init__.py                # Package exports
    ├── __main__.py                # CLI entry point
    ├── adb/                       # ADB connectivity module
    ├── detection/                 # Image/text detection module
    ├── core/                      # Core macro execution module
    ├── gui/                       # GUI components module
    └── tools/                     # Utility helpers module
```

## Creating Template Images

You can manage templates directly from the GUI or manually drop files into the `templates/` folder.

### Using the GUI
1. Click **New** in the **Template Management** panel
2. A screenshot will be taken and displayed
3. Drag a rectangle around the area you want to save as a template
4. Enter a name for the template (no extension)
5. The image is stored in `templates/` and listed in the panel

### Manually
1. Run the game in BlueStacks
2. Capture screenshots using "Test Screenshot" button
3. Crop the specific button/element you want to detect
4. Save it in the `templates/` folder
5. Reference it in your macro by filename

**Tips for good templates:**
- Use clear, high-quality images
- Capture buttons in their default state
- Avoid images with frequently changing content
- Make templates as small as possible while remaining unique

## Example Macros

### Daily Login Macro

```python
macro = Macro("daily_login", "Complete daily login rewards")

# Wait for game to load
macro.add_action(MacroAction("wait_for_image", image="main_menu.png", timeout=30))

# Click on events
macro.add_action(MacroAction("find_and_tap", image="events_button.png"))
macro.add_action(MacroAction("wait", seconds=2))

# Claim daily reward
macro.add_action(MacroAction("find_and_tap", image="claim_button.png"))
macro.add_action(MacroAction("wait", seconds=1))

# Close
macro.add_action(MacroAction("tap", x=960, y=100))
```

### Farming Macro

```python
macro = Macro("auto_farm", "Automated resource farming")

# Start battle
macro.add_action(MacroAction("find_and_tap", image="battle_button.png"))
macro.add_action(MacroAction("wait", seconds=3))

# Select auto battle
macro.add_action(MacroAction("tap", x=1700, y=900))

# Wait for battle to complete
macro.add_action(MacroAction("wait_for_image", image="victory.png", timeout=300))

# Collect rewards
macro.add_action(MacroAction("tap", x=960, y=800))
macro.add_action(MacroAction("wait", seconds=2))

# Return to menu
macro.add_action(MacroAction("tap", x=960, y=900))
```

## Troubleshooting

### Connection Issues

**Problem**: Can't connect to BlueStacks

**Solutions**:
1. Make sure BlueStacks is running
2. Enable ADB in BlueStacks settings
3. Check if the port is correct (default: 5555)
4. Try running: `adb devices` to see if device is detected
5. Restart ADB: `adb kill-server` then `adb start-server`

### Image Detection Not Working

**Problem**: Images not being detected

**Solutions**:
1. Verify template image exists in `templates/` folder
2. Lower detection threshold (default: 0.8)
3. Capture a new template in the same resolution
4. Make sure the button/element is fully visible
5. Check BlueStacks resolution matches template
6. Use a simple solid-color or low-feature template? The executor now falls back to basic `matchTemplate` if feature matching fails, so very plain templates should still work.

### OCR Not Reading Text

**Problem**: Text recognition failing

**Solutions**:
1. Install Tesseract OCR
2. Add Tesseract to system PATH
3. Use clearer text regions
4. Preprocess images (increase contrast, remove noise)

### Macro Executing Too Fast

**Problem**: Actions happening too quickly

**Solutions**:
1. Add `wait` actions between steps
2. Increase tap/swipe durations
3. Use `wait_for_image` instead of fixed waits

## Advanced Features

### Custom Image Threshold

```python
detector = ImageDetector(threshold=0.7)  # Lower = more lenient
```

### Region-Based OCR

```python
# Read text from specific area
text = text_reader.read_text(screenshot, region=(100, 100, 300, 50))
```

### Finding Multiple Images

```python
matches = detector.find_all_images(screenshot, "coin.png")
for x, y, confidence in matches:
    print(f"Found coin at ({x}, {y}) with {confidence:.2%} confidence")
```

### Conditional Actions

```python
screenshot = adb.capture_screenshot()
if detector.find_image(screenshot, "error.png"):
    # Handle error
    adb.tap(960, 800)  # Click OK
else:
    # Continue normal flow
    adb.tap(500, 500)
```

## Best Practices

1. **Always add waits**: Games need time to load/transition
2. **Use image detection**: More reliable than fixed coordinates
3. **Test in stages**: Build macros incrementally
4. **Save frequently**: Don't lose your work
5. **Use descriptive names**: Make macros easy to identify
6. **Handle errors**: Add checks for unexpected states
7. **Loop responsibly**: Include exit conditions
8. **Backup templates**: Keep your template images organized

## Common Patterns

### Wait and Retry Pattern

```python
for attempt in range(3):
    screenshot = adb.capture_screenshot()
    result = detector.find_image(screenshot, "button.png")
    if result:
        x, y, _ = result
        adb.tap(x, y)
        break
    time.sleep(1)
```

### Battle Loop Pattern

```python
macro = Macro("battle_loop", "Continuous battle grinding")
macro.add_action(MacroAction("find_and_tap", image="battle.png"))
macro.add_action(MacroAction("wait", seconds=5))
macro.add_action(MacroAction("find_and_tap", image="auto.png"))
macro.add_action(MacroAction("wait_for_image", image="victory.png", timeout=300))
macro.add_action(MacroAction("tap", x=960, y=800))  # Collect rewards
macro.add_action(MacroAction("wait", seconds=3))

# Execute in loop
executor.execute_macro(macro, loop=True)
```

## Safety and Ethics

- Use macros responsibly
- Check game ToS regarding automation
- Don't use macros to gain unfair advantages
- Be considerate of other players
- Use at your own risk

## License

MIT License - Feel free to modify and distribute

## Support

For issues or questions:
1. Check the troubleshooting section
2. Review example macros
3. Test with simple macros first
4. Verify ADB connection is stable

## Contributing

Contributions are welcome! Areas for improvement:
- Additional action types
- Better error handling
- UI improvements
- More example macros
- Performance optimizations

## Changelog

### Version 1.0.0
- Initial release
- Basic macro execution
- Image detection
- OCR support
- GUI interface
- Loop execution
