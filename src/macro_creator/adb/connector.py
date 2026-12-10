"""ADB connector implementation."""

from ..runtime import tool_path

import subprocess
import socket
import time
from pathlib import Path
from typing import List, Tuple, Optional
import cv2
import numpy as np
from PIL import Image
import io


class ADBConnector:
    """Handles ADB connection and communication with Android devices and emulators"""
    
    def __init__(self, device_id: str = "127.0.0.1:5555"):
        """
        Initialize ADB connector
        Args:
            device_id: ADB device or emulator identifier (default port 5555)
        """
        self.device_id = device_id
        self.connected = False
        
    def connect(self) -> bool:
        """Connect to the Android device or emulator via ADB"""
        try:
            # Ensure ADB is running without interrupting other device sessions
            subprocess.run([tool_path("adb"), "start-server"], check=True, capture_output=True)
            
            # Connect to the Android device or emulator
            result = subprocess.run(
                [tool_path("adb"), "connect", self.device_id],
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if "connected" in result.stdout.lower() or "already connected" in result.stdout.lower():
                self.connected = True
                print(f"✓ Connected to the Android device or emulator at {self.device_id}")
                return True
            else:
                print(f"✗ Failed to connect: {result.stdout}")
                return False
                
        except Exception as e:
            print(f"✗ Connection error: {e}")
            return False
    
    @staticmethod
    def list_devices(
        scan_ports: bool = True,
        start_port: int = 5555,
        end_port: int = 6000,
    ) -> List[str]:
        """List all available ADB devices.

        By default this helper does two things:

        1.  Optionally scan a range of localhost ports and ``adb connect`` to each
            one.  Emulators can expose an ADB listener on ``127.0.0.1:<port>`` for
            each running instance; those endpoints may not be populated into
            ``adb devices`` until you actually connect to them.  On a multi-
            instance setup the user previously had to run ``adb connect``
            manually against every port, which is what the bug report above
            describes.  Scanning a reasonable port range (5555–6000 by default)
            covers the common cases while keeping the delay small.  Rather than
            blindly trying every port, we first probe the TCP port using a
            short socket connect; only ports that accept the handshake are
            considered for the longer ``adb connect`` call.  This makes refresh
            nearly instant even with a wide range.

        2.  Call ``adb devices`` and parse the output into a list of serials.

        The scanning behaviour can be disabled by passing ``scan_ports=False``.
        """
        try:
            # Keep the shared ADB server running without interrupting other devices
            subprocess.run([tool_path("adb"), "start-server"], check=True, capture_output=True)

            # optionally probe local Android emulator ports before asking for device list
            connected_ports: List[int] = []
            if scan_ports:
                open_ports: List[int] = []
                for port in range(start_port, end_port + 1):
                    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                        # timeout of 10ms is enough to detect listening sockets and keeps
                        # the total scan time low even for wide ranges
                        s.settimeout(0.01)
                        if s.connect_ex(("127.0.0.1", port)) == 0:
                            open_ports.append(port)
                if open_ports:
                    print(f"🔍 open localhost ports detected: {open_ports}")
                # try to connect only to ports that appeared open; drop any port
                # where adb refuses the connection or an error occurs.
                for port in open_ports:
                    addr = f"127.0.0.1:{port}"
                    try:
                        # use check=True so a non-zero return code raises
                        subprocess.run(
                            [tool_path("adb"), "connect", addr],
                            capture_output=True,
                            text=True,
                            timeout=3,
                            check=True,
                        )
                        connected_ports.append(port)
                    except subprocess.CalledProcessError as cpe:
                        # adb returned an error code; report stderr/stdout
                        msg = (cpe.stdout or "") + (cpe.stderr or "")
                        print(f"✗ adb connect to {addr} failed: {msg.strip()}")
                    except Exception as e:
                        # e.g. timeout, file not found
                        print(f"✗ adb connect to {addr} raised: {e}")
                if connected_ports and connected_ports != open_ports:
                    print(f"✅ successfully connected to ports: {connected_ports}")
                # only consider ports we successfully connected to when filtering
                open_ports = connected_ports

            result = subprocess.run(
                [tool_path("adb"), "devices"],
                capture_output=True,
                text=True,
                timeout=10,
            )

            devices: List[str] = []
            lines = result.stdout.strip().split("\n")[1:]  # Skip header
            for line in lines:
                if line.strip() and not line.startswith("*"):
                    device_id = line.split("\t")[0]
                    devices.append(device_id)

            # if we scanned for ports, only return devices whose port we actually
            # connected to; this prevents stale or unrelated entries from
            # appearing in the combobox.
            if scan_ports and connected_ports:
                allowed = {f"127.0.0.1:{p}" for p in connected_ports}
                devices = [d for d in devices if d in allowed]

            return devices
        except Exception as e:
            print(f"✗ Error listing devices: {e}")
            return []
    
    def disconnect(self):
        """Disconnect from the Android device or emulator"""
        try:
            subprocess.run([tool_path("adb"), "disconnect", self.device_id], capture_output=True)
            self.connected = False
            print("✓ Disconnected from the Android device or emulator")
        except Exception as e:
            print(f"✗ Disconnect error: {e}")
    
    def execute_command(self, command: List[str]) -> str:
        """Execute an ADB command and return output"""
        if not self.connected:
            raise ConnectionError("Not connected to the Android device or emulator. Call connect() first.")
        
        try:
            cmd = [tool_path("adb"), "-s", self.device_id] + command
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
                [tool_path("adb"), "-s", self.device_id, "exec-out", "screencap", "-p"],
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
        for digit in str(text):
            self.execute_command(["shell", "input", "text", digit])
            time.sleep(0.05)
        print(f"✓ Typed: {text}")
