"""
Macro executor for running automated action sequences
"""

import time
import random
import threading
import json
from pathlib import Path
from typing import Optional, List
import cv2

from ..runtime import data_path, packaged
from .macro import Macro, MacroAction, validate_random_wait_range, validate_retry_settings
from ..detection.image_detector import ImageDetector
from ..detection.text_reader import TextReader
from ..adb.connector import ADBConnector


class MacroExecutor:
    """Main class for executing macros"""
    
    def __init__(self, adb_connector: ADBConnector):
        self._stop_event = threading.Event()
        self.adb = adb_connector
        self.image_detector = ImageDetector(threshold=0.85, strict_mode=True)  # Strict mode enabled
        self.text_reader = TextReader()
        self.macros_dir = data_path("macros")
        self.templates_dir = data_path("templates")
        
        # Create directories if they don't exist
        self.macros_dir.mkdir(exist_ok=True)
        self.templates_dir.mkdir(exist_ok=True)
    
    def _find_image_with_timeout(self, image_filename: str, timeout: float, region=None, should_tap=False, failure_is_success=True, **detection_params) -> bool:
        """
        Helper to find image with timeout, optionally tapping it.
        
        Args:
            image_filename: Name of template image in templates/ folder
            timeout: Seconds to search for the image
            region: Optional (x, y, w, h) search region
            should_tap: If True, tap the found image center
            **detection_params: Optional detection parameters:
                - strictness: 'strict', 'normal', or 'loose' (default: 'strict')
                - threshold: Custom confidence threshold 0-1 (overrides strictness)
        
        Returns: True if found, False if timeout/error
        """
        # Create detector with action-specific settings
        strictness = detection_params.get('strictness', 'strict').lower()
        threshold = detection_params.get('threshold')
        
        # Map strictness to threshold if not explicitly set
        if threshold is None:
            threshold_map = {
                'loose': 0.70,
                'normal': 0.80,
                'strict': 0.85
            }
            threshold = threshold_map.get(strictness, 0.85)
        
        strict_mode = strictness != 'loose'
        detector = ImageDetector(threshold=threshold, strict_mode=strict_mode)
        
        template_path = str(self.templates_dir / image_filename)
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            if self._stop_event.is_set():
                return False
            screenshot = self.adb.capture_screenshot()
            if screenshot is None:
                return failure_is_success
            
            if self._stop_event.is_set():
                return False
            result = detector.find_image(screenshot, template_path, region)
            if self._stop_event.is_set():
                return False
            if result:
                x, y, confidence = result
                if should_tap:
                    self.adb.tap(x, y)
                    print(f"✓ Found and tapped {image_filename} at ({x}, {y})")
                return True
            
            if self._stop_event.wait(1):
                return False
        
        print(f"✗ Timeout waiting for image: {image_filename}")
        return failure_is_success
    
    def execute_action(self, action: MacroAction) -> bool:
        """
        Execute a single macro action
        Returns: True if successful, False otherwise
        """
        if self._stop_event.is_set():
            return False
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
                if self._stop_event.wait(params["seconds"]):
                    return False
                print(f"✓ Waited {params['seconds']} seconds")
                
            elif action_type == "random_wait":
                minimum, maximum = validate_random_wait_range(
                    params["min_seconds"], params["max_seconds"]
                )
                seconds = random.uniform(minimum, maximum)
                if self._stop_event.wait(seconds):
                    return False
                print(f"✓ Waited {seconds:.3f} seconds (random)")

            elif action_type == "type":
                self.adb.type_text(params["text"])
                
            elif action_type == "find_and_tap":
                timeout = params.get("timeout", 10)
                region = params.get("region")
                # Extract optional detection parameters
                strictness = params.get("strictness", "strict")
                threshold = params.get("threshold")
                retry_count, retry_actions = validate_retry_settings(
                    params.get("retry_count", 0), params.get("retry_actions")
                )
                for attempt in range(retry_count + 1):
                    if self._stop_event.is_set():
                        return False
                    found = self._find_image_with_timeout(
                        params["image"], timeout, region, should_tap=True,
                        strictness=strictness, threshold=threshold,
                        failure_is_success=retry_count == 0,
                    )
                    if self._stop_event.is_set():
                        return False
                    if found:
                        return True
                    if attempt == retry_count:
                        return False
                    print(f"↻ Retry {attempt + 1}/{retry_count}: running retry actions")
                    for item in retry_actions:
                        if not self.execute_action(MacroAction.from_dict(item)):
                            return False
                return False

            elif action_type == "wait_for_image":
                timeout = params.get("timeout", 30)
                region = params.get("region")
                strictness = params.get("strictness", "strict")
                threshold = params.get("threshold")
                return self._find_image_with_timeout(
                    params["image"], timeout, region, 
                    should_tap=False,
                    strictness=strictness,
                    threshold=threshold
                )
                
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
                    cv2.imwrite(str((data_path("screenshots") if packaged() else self.macros_dir) / filename), screenshot)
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
    
    def stop_execution(self):
        """Cancel the current run and wake any pending waits."""
        self._stop_event.set()

    def execute_macro(self, macro: Macro, loop: bool = False, stop_event=None) -> bool:
        """
        Execute a complete macro
        Args:
            macro: Macro to execute
            loop: If True, loop the macro indefinitely
        Returns: True if all actions succeeded
        """
        self._stop_event = stop_event if stop_event is not None else threading.Event()
        print(f"\n▶ Executing macro: {macro.name}")
        print(f"  Description: {macro.description}")
        print(f"  Actions: {len(macro.actions)}")
        
        iteration = 0
        while True:
            if self._stop_event.is_set():
                return False
            if loop:
                iteration += 1
                print(f"\n🔄 Loop iteration {iteration}")
            
            for i, action in enumerate(macro.actions, 1):
                if self._stop_event.is_set():
                    return False
                print(f"\n[{i}/{len(macro.actions)}] {action.action_type}")
                success = self.execute_action(action)
                if self._stop_event.is_set():
                    return False
                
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
