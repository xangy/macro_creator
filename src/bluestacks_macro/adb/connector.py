"""ADB connector implementation."""

import subprocess
import time
from pathlib import Path
from typing import List, Tuple, Optional
import cv2
import numpy as np
from PIL import Image
import io


class ADBConnector:
    """Handles ADB connection and communication with BlueStacks"""
    
    def __init__(self, device_id: str = "127.0.0.1:5555"):
        """
        Initialize ADB connector
        Args:
            device_id: BlueStacks ADB device identifier (default port 5555)
        """
        self.device_id = device_id
        self.connected = False
        
    def connect(self) -> bool:
        """Connect to BlueStacks via ADB"""
        try:
            # Start ADB server
            subprocess.run(["adb", "start-server"], check=True, capture_output=True)
            
            # Connect to BlueStacks
            result = subprocess.run(
                ["adb", "connect", self.device_id],
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if "connected" in result.stdout.lower() or "already connected" in result.stdout.lower():
                self.connected = True
                print(f"✓ Connected to BlueStacks at {self.device_id}")
                return True
            else:
                print(f"✗ Failed to connect: {result.stdout}")
                return False
                
        except Exception as e:
            print(f"✗ Connection error: {e}")
            return False
    
    def disconnect(self):
        """Disconnect from BlueStacks"""
        try:
            subprocess.run(["adb", "disconnect", self.device_id], capture_output=True)
            self.connected = False
            print("✓ Disconnected from BlueStacks")
        except Exception as e:
            print(f"✗ Disconnect error: {e}")
    
    def execute_command(self, command: List[str]) -> str:
        """Execute an ADB command and return output"""
        if not self.connected:
            raise ConnectionError("Not connected to BlueStacks. Call connect() first.")
        
        try:
            cmd = ["adb", "-s", self.device_id] + command
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            return result.stdout
        except Exception as e:
            print(f"✗ Command execution error: {e}")
            return ""
    
    def get_screen_size(self) -> Tuple[int, int]:
        """Get screen resolution"""
        output = self.execute_command(["shell", "wm", "size"])
        # Parse output like "Physical size: 1920x1080"
        try:
            size_str = output.split(":")[-1].strip()
            width, height = map(int, size_str.split("x"))
            return width, height
        except:
            return 1920, 1080  # Default resolution
    
    def capture_screenshot(self) -> Optional[np.ndarray]:
        """Capture screenshot from device and return as OpenCV image"""
        try:
            # Capture screenshot to device
            self.execute_command(["shell", "screencap", "-p", "/sdcard/screenshot.png"])
            
            # Pull screenshot from device
            result = subprocess.run(
                ["adb", "-s", self.device_id, "exec-out", "screencap", "-p"],
                capture_output=True,
                timeout=10
            )
            
            if result.returncode == 0:
                # Convert bytes to image
                image = Image.open(io.BytesIO(result.stdout))
                # Convert to OpenCV format (BGR)
                return cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
            else:
                print("✗ Failed to capture screenshot")
                return None
                
        except Exception as e:
            print(f"✗ Screenshot error: {e}")
            return None
    
    def tap(self, x: int, y: int, duration: int = 100):
        """Tap at coordinates (x, y)"""
        self.execute_command(["shell", "input", "tap", str(x), str(y)])
        print(f"✓ Tapped at ({x}, {y})")
        time.sleep(duration / 1000.0)
    
    def swipe(self, x1: int, y1: int, x2: int, y2: int, duration: int = 300):
        """Swipe from (x1, y1) to (x2, y2) over duration milliseconds"""
        self.execute_command([
            "shell", "input", "swipe",
            str(x1), str(y1), str(x2), str(y2), str(duration)
        ])
        print(f"✓ Swiped from ({x1}, {y1}) to ({x2}, {y2})")
        time.sleep(duration / 1000.0)
    
    def type_text(self, text: str):
        """Type text on device"""
        # Replace spaces with %s for ADB
        text = text.replace(" ", "%s")
        self.execute_command(["shell", "input", "text", text])
        print(f"✓ Typed: {text}")
