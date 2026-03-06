# Quick Start Guide

Get up and running with BlueStacks Macro Executor in 5 minutes!

## Step 1: Install Dependencies (2 minutes)

Using **uv** (recommended):
```bash
uv sync
```

Or using pip:
```bash
pip install -r requirements.txt
```

## Step 2: Enable ADB in BlueStacks (1 minute)

1. Open BlueStacks
2. Click the hamburger menu (☰) in the top-right
3. Go to **Settings**
4. Click **Advanced**
5. Enable **Android Debug Bridge (ADB)**
6. Note the port (usually 5555)
7. Restart BlueStacks if prompted

## Step 3: Test Connection (1 minute)

```bash
# Test if ADB can see BlueStacks
adb devices

# Should show something like:
# 127.0.0.1:5555   device
```

If you see "device" next to the IP address, you're good to go!

## Step 4: Launch the GUI (30 seconds)

Using **uv** (recommended):
```bash
uv run -m bluestacks_macro
```

Or with Python directly:
```bash
python macro_gui.py
```

**Note:** The project uses a modular structure. The legacy files (`macro_gui.py`, `macro_executor.py`, `utilities.py`) are compatibility wrappers that import from the new `src/bluestacks_macro/` package.

## Step 5: Create Your First Macro (1 minute)

### (Optional) Create a Template
- In the GUI, use the **New** button under **Template Management** to select a region and name it.  This makes future `find_and_tap` actions easier.


### Method 1: Using the GUI

1. Click **Connect** (should show "Connected" in green)
2. Click **New** to create a macro
3. Enter name: `test_macro`
4. Select action: `tap`
5. Click **Capture Coordinates** 
6. Click on your game screen where you want to tap
7. Click **Add Action**
8. Add a `wait` action with 2 seconds
9. Add another `tap` at different coordinates
10. Click **Save**
11. Click **▶ Execute Once**

### Method 2: Using Code

Create a file `my_first_macro.py`:

```python
from macro_executor import ADBConnector, MacroExecutor, Macro, MacroAction

# Connect
adb = ADBConnector("127.0.0.1:5555")
adb.connect()

# Create macro
macro = Macro("my_first_macro", "My first automation")
macro.add_action(MacroAction("tap", x=500, y=500))
macro.add_action(MacroAction("wait", seconds=1))
macro.add_action(MacroAction("tap", x=800, y=800))

# Execute
executor = MacroExecutor(adb)
executor.execute_macro(macro)
executor.save_macro(macro)

adb.disconnect()
```

Run it:
```bash
python my_first_macro.py
```

### Finding Coordinates and Regions

### Method 1: In GUI
- Click "Capture Coordinates"
- For point actions, simply click once on the game screen and the X/Y fields will populate
- If region fields are present, drag a rectangle instead to fill X, Y, width and height automatically

### Method 2: Screenshot + Image Editor
```python
# Take a screenshot first
adb.capture_screenshot()
# Opens as test_screenshot.png
# Open in any image editor to see coordinates on hover
```

## Creating Template Images

For image detection (find and click buttons):

1. Take a screenshot of your game
2. Crop the button/icon you want to detect
3. Save it in the `templates/` folder
4. Use filename in your macro

Example:
```python
# Save a button as templates/start_button.png
macro.add_action(MacroAction("find_and_tap", image="start_button.png"))

# or search within a limited region of the screen
macro.add_action(
    MacroAction(
        "find_and_tap",
        image="start_button.png",
        region=(0, 0, 800, 600),
        timeout=15,
    )
)
```

## Common First Macros

### Auto-Clicker
```python
macro = Macro("clicker", "Click same spot repeatedly")
for i in range(10):
    macro.add_action(MacroAction("tap", x=960, y=540))
    macro.add_action(MacroAction("wait", seconds=0.5))
```

### Swipe Collector
```python
macro = Macro("swipe", "Swipe to collect items")
for i in range(5):
    macro.add_action(MacroAction("swipe", 
        x1=300, y1=540, x2=1500, y2=540, duration=300))
    macro.add_action(MacroAction("wait", seconds=1))
```

### Daily Login
```python
macro = Macro("login", "Collect daily rewards")
macro.add_action(MacroAction("wait", seconds=3))
macro.add_action(MacroAction("tap", x=960, y=700))  # Login button
macro.add_action(MacroAction("wait", seconds=2))
macro.add_action(MacroAction("tap", x=960, y=800))  # Claim
macro.add_action(MacroAction("wait", seconds=1))
macro.add_action(MacroAction("tap", x=100, y=100))  # Close
```

## Troubleshooting

### Can't Connect
```bash
# Kill and restart ADB
adb kill-server
adb start-server
adb connect 127.0.0.1:5555
```

### Wrong Port
Check BlueStacks settings for the actual port:
- Default: 5555
- Multiple instances: 5555, 5565, 5575, etc.

### Screenshot Not Working
```bash
# Test manually
adb -s 127.0.0.1:5555 shell screencap -p > test.png
```

### Image Not Detected
- Make sure template is in `templates/` folder
- Try lowering threshold: `ImageDetector(threshold=0.7)`
- Recapture template at same resolution

## Next Steps

1. ✅ **Run examples**: `uv run examples.py` or `python examples.py`
2. ✅ **Create templates** for your game buttons
3. ✅ **Build a farming macro** for resource collection
4. ✅ **Add error handling** with wait_for_image
5. ✅ **Loop your macro** for automation

## Pro Tips

- **Start simple**: Begin with coordinate-based taps
- **Add waits**: Games need time to load
- **Use templates**: More reliable than coordinates
- **Test incrementally**: Build and test step by step
- **Save often**: Don't lose your work
- **Loop responsibly**: Add stop conditions

## Need Help?

1. Check `README.md` for full documentation
2. Run `python examples.py` for working examples
3. Read error messages carefully
4. Test connection with `adb devices`

## Quick Command Reference

```bash
# Using uv (recommended)
uv sync                          # Install dependencies
uv run macro_gui.py              # Run GUI
uv run examples.py               # Run examples

# Using Python directly
python macro_gui.py              # Run GUI
python examples.py               # Run examples

# ADB commands
adb devices                      # Test connection
adb -s 127.0.0.1:5555 shell screencap -p > screenshot.png  # Take screenshot
adb kill-server                  # Restart ADB
adb start-server
```

---

**You're ready to automate! 🚀**

Start with the GUI, experiment with different actions, and build up to complex macros.
