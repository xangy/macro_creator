"""
Macro executor for running automated action sequences
"""

import time
import json
from pathlib import Path
from typing import Optional, List
import cv2

from .macro import Macro, MacroAction
from ..detection.image_detector import ImageDetector
from ..detection.text_reader import TextReader
from ..adb.connector import ADBConnector


class MacroExecutor:
    """Main class for executing macros"""
    
    def __init__(self, adb_connector: ADBConnector):
        self.adb = adb_connector
        self.image_detector = ImageDetector()
        self.text_reader = TextReader()
        self.macros_dir = Path("macros")
        self.templates_dir = Path("templates")
        
        # Create directories if they don't exist
        self.macros_dir.mkdir(exist_ok=True)
        self.templates_dir.mkdir(exist_ok=True)
    
    def _find_image_with_timeout(self, image_filename: str, timeout: float, region=None, should_tap=False) -> bool:
        """
        Helper to find image with timeout, optionally tapping it.
        Returns: True if found, False if timeout/error
        """
        template_path = str(self.templates_dir / image_filename)
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            screenshot = self.adb.capture_screenshot()
            if screenshot is None:
                return False
            
            result = self.image_detector.find_image(screenshot, template_path, region)
            if result:
                x, y, confidence = result
                if should_tap:
                    self.adb.tap(x, y)
                    print(f"✓ Found and tapped {image_filename} at ({x}, {y})")
                return True
            
            time.sleep(1)
        
        print(f"✗ Timeout waiting for image: {image_filename}")
        return False
    
    def execute_action(self, action: MacroAction) -> bool:
        """
        Execute a single macro action
        Returns: True if successful, False otherwise
        """
        try:
            action_type = action.action_type
            params = action.params
            
            if action_type == "tap":
                self.adb.tap(params["x"], params["y"], params.get("duration", 100))
                
            elif action_type == "swipe":
                self.adb.swipe(
                    params["x1"], params["y1"],
                    params["x2"], params["y2"],
                    params.get("duration", 300)
                )
                
            elif action_type == "wait":
                time.sleep(params["seconds"])
                print(f"✓ Waited {params['seconds']} seconds")
                
            elif action_type == "type":
                self.adb.type_text(params["text"])
                
            elif action_type == "find_and_tap":
                timeout = params.get("timeout", 10)
                region = params.get("region")
                return self._find_image_with_timeout(params["image"], timeout, region, should_tap=True)
                    
            elif action_type == "wait_for_image":
                timeout = params.get("timeout", 30)
                region = params.get("region")
                return self._find_image_with_timeout(params["image"], timeout, region, should_tap=False)
                
            elif action_type == "check_text":
                screenshot = self.adb.capture_screenshot()
                if screenshot is None:
                    return False
                
                region = params.get("region")
                found = self.text_reader.find_text(screenshot, params["text"], region)
                
                if found:
                    print(f"✓ Text found: {params['text']}")
                    return True
                else:
                    print(f"✗ Text not found: {params['text']}")
                    return False
            
            elif action_type == "screenshot":
                screenshot = self.adb.capture_screenshot()
                if screenshot is not None:
                    filename = params.get("filename", f"screenshot_{int(time.time())}.png")
                    cv2.imwrite(str(self.macros_dir / filename), screenshot)
                    print(f"✓ Screenshot saved: {filename}")
                    return True
                return False
            
            else:
                print(f"✗ Unknown action type: {action_type}")
                return False
            
            return True
            
        except Exception as e:
            print(f"✗ Action execution error: {e}")
            return False
    
    def execute_macro(self, macro: Macro, loop: bool = False) -> bool:
        """
        Execute a complete macro
        Args:
            macro: Macro to execute
            loop: If True, loop the macro indefinitely
        Returns: True if all actions succeeded
        """
        print(f"\n▶ Executing macro: {macro.name}")
        print(f"  Description: {macro.description}")
        print(f"  Actions: {len(macro.actions)}")
        
        iteration = 0
        while True:
            if loop:
                iteration += 1
                print(f"\n🔄 Loop iteration {iteration}")
            
            for i, action in enumerate(macro.actions, 1):
                print(f"\n[{i}/{len(macro.actions)}] {action.action_type}")
                success = self.execute_action(action)
                
                if not success and not loop:
                    print(f"\n✗ Macro execution failed at action {i}")
                    return False
            
            if not loop:
                break
            
            print("\n✓ Loop iteration completed")
        
        print(f"\n✓ Macro '{macro.name}' completed successfully!")
        return True
    
    def save_macro(self, macro: Macro):
        """Save macro to JSON file"""
        filepath = self.macros_dir / f"{macro.name}.json"
        with open(filepath, 'w') as f:
            json.dump(macro.to_dict(), f, indent=2)
        print(f"✓ Macro saved: {filepath}")
    
    def load_macro(self, name: str) -> Optional[Macro]:
        """Load macro from JSON file"""
        filepath = self.macros_dir / f"{name}.json"
        if not filepath.exists():
            print(f"✗ Macro not found: {name}")
            return None
        
        with open(filepath, 'r') as f:
            data = json.load(f)
        
        macro = Macro.from_dict(data)
        print(f"✓ Macro loaded: {name}")
        return macro
    
    def list_macros(self) -> List[str]:
        """List all saved macros"""
        macros = [f.stem for f in self.macros_dir.glob("*.json")]
        return sorted(macros)
