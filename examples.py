"""
Example Usage Script
Demonstrates various ways to create and use macros with the BlueStacks Macro Executor
"""

from macro_executor import (
    ADBConnector, MacroExecutor, Macro, MacroAction, 
    ImageDetector, TextReader
)
import time


def example_1_simple_macro():
    """Example 1: Simple macro with basic actions"""
    print("\n" + "="*60)
    print("Example 1: Simple Macro")
    print("="*60)
    
    # Connect to BlueStacks
    adb = ADBConnector("127.0.0.1:5555")
    if not adb.connect():
        print("Failed to connect to BlueStacks")
        return
    
    # Create executor
    executor = MacroExecutor(adb)
    
    # Create a simple macro
    macro = Macro(
        name="simple_example",
        description="A simple macro demonstrating basic actions"
    )
    
    # Add actions
    macro.add_action(MacroAction("wait", seconds=1))
    macro.add_action(MacroAction("tap", x=960, y=540))  # Center tap
    macro.add_action(MacroAction("wait", seconds=0.5))
    macro.add_action(MacroAction("swipe", x1=500, y1=800, x2=500, y2=400, duration=300))
    
    # Save and execute
    executor.save_macro(macro)
    executor.execute_macro(macro)
    
    adb.disconnect()


def example_2_image_detection():
    """Example 2: Using image detection"""
    print("\n" + "="*60)
    print("Example 2: Image Detection")
    print("="*60)
    
    adb = ADBConnector("127.0.0.1:5555")
    if not adb.connect():
        return
    
    executor = MacroExecutor(adb)
    
    # Create macro with image detection
    macro = Macro(
        name="image_detection_example",
        description="Find and tap specific buttons using images"
    )
    
    # Wait for main menu
    macro.add_action(MacroAction("wait_for_image", image="main_menu.png", timeout=30))
    
    # Find and tap specific buttons (limit search area to upper half)
    macro.add_action(
        MacroAction(
            "find_and_tap",
            image="play_button.png",
            region=(0, 0, 1920, 540),
            timeout=15,
        )
    )
    macro.add_action(MacroAction("wait", seconds=2))
    
    macro.add_action(
        MacroAction(
            "find_and_tap",
            image="start_button.png",
            region=(0, 0, 1920, 540),
        )
    )
    
    # Wait for battle to complete (check only bottom half)
    macro.add_action(
        MacroAction(
            "wait_for_image",
            image="victory.png",
            timeout=180,
            region=(0, 540, 1920, 540),
        )
    )
    
    executor.save_macro(macro)
    executor.execute_macro(macro)
    
    adb.disconnect()


def example_3_game_automation():
    """Example 3: Complete game automation workflow"""
    print("\n" + "="*60)
    print("Example 3: Game Automation")
    print("="*60)
    
    adb = ADBConnector("127.0.0.1:5555")
    if not adb.connect():
        return
    
    executor = MacroExecutor(adb)
    
    # Daily quest macro
    daily_quests = Macro(
        name="daily_quests",
        description="Complete all daily quests automatically"
    )
    
    # Open quest menu
    daily_quests.add_action(MacroAction("find_and_tap", image="quest_button.png"))
    daily_quests.add_action(MacroAction("wait", seconds=2))
    
    # Claim all rewards (repeat 5 times)
    for i in range(5):
        daily_quests.add_action(MacroAction("find_and_tap", image="claim_button.png"))
        daily_quests.add_action(MacroAction("wait", seconds=1))
    
    # Close menu
    daily_quests.add_action(MacroAction("tap", x=100, y=100))
    
    executor.save_macro(daily_quests)
    
    # Resource farming macro
    farming = Macro(
        name="resource_farming",
        description="Automated resource farming loop"
    )
    
    # Start battle
    farming.add_action(MacroAction("find_and_tap", image="battle_button.png"))
    farming.add_action(MacroAction("wait", seconds=3))
    
    # Select stage
    farming.add_action(MacroAction("tap", x=960, y=500))
    farming.add_action(MacroAction("wait", seconds=2))
    
    # Confirm
    farming.add_action(MacroAction("find_and_tap", image="confirm_button.png"))
    farming.add_action(MacroAction("wait", seconds=5))
    
    # Enable auto-battle
    farming.add_action(MacroAction("find_and_tap", image="auto_button.png"))
    
    # Wait for completion
    farming.add_action(MacroAction("wait_for_image", image="victory.png", timeout=300))
    
    # Collect rewards
    farming.add_action(MacroAction("tap", x=960, y=800))
    farming.add_action(MacroAction("wait", seconds=2))
    farming.add_action(MacroAction("tap", x=960, y=800))
    farming.add_action(MacroAction("wait", seconds=2))
    
    executor.save_macro(farming)
    
    # Execute farming in loop
    print("\nStarting farming loop (will run indefinitely)...")
    print("Press Ctrl+C to stop")
    
    try:
        executor.execute_macro(farming, loop=True)
    except KeyboardInterrupt:
        print("\nStopped by user")
    
    adb.disconnect()


def example_4_conditional_logic():
    """Example 4: Implementing conditional logic"""
    print("\n" + "="*60)
    print("Example 4: Conditional Logic")
    print("="*60)
    
    adb = ADBConnector("127.0.0.1:5555")
    if not adb.connect():
        return
    
    executor = MacroExecutor(adb)
    detector = ImageDetector(threshold=0.8)
    
    print("Checking game state...")
    
    # Capture current screen
    screenshot = adb.capture_screenshot()
    
    if screenshot is None:
        print("Failed to capture screenshot")
        adb.disconnect()
        return
    
    # Check for different game states
    if detector.find_image(screenshot, "templates/main_menu.png"):
        print("✓ Game is at main menu")
        adb.tap(960, 540)  # Start game
        
    elif detector.find_image(screenshot, "templates/loading.png"):
        print("⏳ Game is loading, waiting...")
        time.sleep(5)
        
    elif detector.find_image(screenshot, "templates/error.png"):
        print("⚠ Error detected, attempting to recover...")
        adb.tap(960, 800)  # Click OK button
        time.sleep(2)
        
    else:
        print("? Unknown game state")
    
    adb.disconnect()


def example_5_text_verification():
    """Example 5: Using OCR for text verification"""
    print("\n" + "="*60)
    print("Example 5: Text Verification")
    print("="*60)
    
    adb = ADBConnector("127.0.0.1:5555")
    if not adb.connect():
        return
    
    executor = MacroExecutor(adb)
    text_reader = TextReader()
    
    if not text_reader.available:
        print("OCR not available. Install pytesseract.")
        adb.disconnect()
        return
    
    # Capture screenshot
    screenshot = adb.capture_screenshot()
    
    if screenshot:
        # Read all text
        full_text = text_reader.read_text(screenshot)
        print(f"Detected text: {full_text}")
        
        # Check for specific text
        if "Victory" in full_text:
            print("✓ Battle won!")
        elif "Defeat" in full_text:
            print("✗ Battle lost")
        
        # Read from specific region (top-right corner for resources)
        region_text = text_reader.read_text(screenshot, region=(1500, 50, 400, 100))
        print(f"Resource area text: {region_text}")
    
    adb.disconnect()


def example_6_coordinate_based():
    """Example 6: Coordinate-based macro (fastest)"""
    print("\n" + "="*60)
    print("Example 6: Coordinate-Based Macro")
    print("="*60)
    
    adb = ADBConnector("127.0.0.1:5555")
    if not adb.connect():
        return
    
    executor = MacroExecutor(adb)
    
    # Fast coordinate-based macro (no image detection overhead)
    speed_macro = Macro(
        name="speed_farming",
        description="Fast farming using coordinates only"
    )
    
    # Sequence of taps and waits
    actions = [
        ("tap", {"x": 1700, "y": 900}),  # Battle button
        ("wait", {"seconds": 3}),
        ("tap", {"x": 960, "y": 540}),   # Select stage
        ("wait", {"seconds": 2}),
        ("tap", {"x": 1600, "y": 900}),  # Confirm
        ("wait", {"seconds": 5}),
        ("tap", {"x": 1700, "y": 100}),  # Auto button
        ("wait", {"seconds": 180}),       # Wait for battle
        ("tap", {"x": 960, "y": 800}),   # Collect
        ("wait", {"seconds": 2}),
        ("tap", {"x": 960, "y": 800}),   # Close
        ("wait", {"seconds": 2}),
    ]
    
    for action_type, params in actions:
        speed_macro.add_action(MacroAction(action_type, **params))
    
    executor.save_macro(speed_macro)
    
    # Time execution
    start_time = time.time()
    executor.execute_macro(speed_macro)
    end_time = time.time()
    
    print(f"\nExecution time: {end_time - start_time:.2f} seconds")
    
    adb.disconnect()


def example_7_screenshot_analysis():
    """Example 7: Advanced screenshot analysis"""
    print("\n" + "="*60)
    print("Example 7: Screenshot Analysis")
    print("="*60)
    
    adb = ADBConnector("127.0.0.1:5555")
    if not adb.connect():
        return
    
    detector = ImageDetector(threshold=0.8)
    
    # Capture screenshot
    screenshot = adb.capture_screenshot()
    
    if screenshot:
        import cv2
        
        # Save original
        cv2.imwrite("analysis_screenshot.png", screenshot)
        print("✓ Screenshot saved")
        
        # Find multiple instances of an item
        print("\nSearching for coins...")
        coins = detector.find_all_images(screenshot, "templates/coin.png")
        
        if coins:
            print(f"✓ Found {len(coins)} coins")
            for i, (x, y, confidence) in enumerate(coins, 1):
                print(f"  Coin {i}: ({x}, {y}) - {confidence:.2%} confidence")
                
                # Tap each coin
                adb.tap(x, y)
                time.sleep(0.5)
        else:
            print("✗ No coins found")
        
        # Check screen resolution
        height, width = screenshot.shape[:2]
        print(f"\nScreen resolution: {width}x{height}")
    
    adb.disconnect()


def example_8_error_handling():
    """Example 8: Robust error handling"""
    print("\n" + "="*60)
    print("Example 8: Error Handling")
    print("="*60)
    
    adb = ADBConnector("127.0.0.1:5555")
    if not adb.connect():
        return
    
    executor = MacroExecutor(adb)
    detector = ImageDetector(threshold=0.8)
    
    # Macro with error recovery
    robust_macro = Macro(
        name="robust_farming",
        description="Farming with error handling"
    )
    
    # Try to start battle
    robust_macro.add_action(MacroAction("find_and_tap", image="battle_button.png"))
    robust_macro.add_action(MacroAction("wait", seconds=3))
    
    # Check if battle started successfully
    robust_macro.add_action(MacroAction("check_text", text="Auto"))
    
    # If not, try alternative path
    # (In practice, you'd implement this with conditional execution)
    
    executor.save_macro(robust_macro)
    
    # Execute with error handling
    max_retries = 3
    for attempt in range(max_retries):
        print(f"\nAttempt {attempt + 1}/{max_retries}")
        
        try:
            success = executor.execute_macro(robust_macro)
            if success:
                print("✓ Macro executed successfully")
                break
        except Exception as e:
            print(f"✗ Error: {e}")
            
        if attempt < max_retries - 1:
            print("Retrying in 5 seconds...")
            time.sleep(5)
    else:
        print("✗ Failed after all retries")
    
    adb.disconnect()


def main_menu():
    """Display menu of examples"""
    print("\n" + "="*60)
    print("BlueStacks Macro Executor - Examples")
    print("="*60)
    print("\nAvailable Examples:")
    print("1. Simple macro with basic actions")
    print("2. Image detection and matching")
    print("3. Complete game automation")
    print("4. Conditional logic")
    print("5. Text verification with OCR")
    print("6. Coordinate-based macro (fastest)")
    print("7. Screenshot analysis")
    print("8. Error handling")
    print("0. Exit")
    
    examples = {
        "1": example_1_simple_macro,
        "2": example_2_image_detection,
        "3": example_3_game_automation,
        "4": example_4_conditional_logic,
        "5": example_5_text_verification,
        "6": example_6_coordinate_based,
        "7": example_7_screenshot_analysis,
        "8": example_8_error_handling,
    }
    
    while True:
        choice = input("\nSelect example (0-8): ").strip()
        
        if choice == "0":
            print("Goodbye!")
            break
        
        if choice in examples:
            try:
                examples[choice]()
            except Exception as e:
                print(f"\n✗ Error running example: {e}")
                import traceback
                traceback.print_exc()
        else:
            print("Invalid choice. Please try again.")


if __name__ == "__main__":
    print("""
    ╔════════════════════════════════════════════════════════╗
    ║      BlueStacks Macro Executor - Examples              ║
    ║                                                        ║
    ║  Before running:                                       ║
    ║  1. Start BlueStacks                                   ║
    ║  2. Enable ADB in Settings > Advanced                  ║
    ║  3. Prepare template images in templates/ folder       ║
    ╚════════════════════════════════════════════════════════╝
    """)
    
    main_menu()
