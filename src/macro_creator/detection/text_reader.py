"""
OCR text reading and detection for macro automation
"""

from typing import Optional, Tuple
import cv2
import numpy as np
from PIL import Image


class TextReader:
    """Handles OCR text reading from screenshots"""
    
    def __init__(self):
        """Initialize text reader with Tesseract OCR"""
        try:
            import pytesseract
            self.pytesseract = pytesseract
            self.available = True
        except ImportError:
            print("⚠ pytesseract not available. Install dependencies via `uv sync` (pytesseract will be included)")
            self.available = False
    
    def read_text(self, screenshot: np.ndarray, region: Optional[Tuple[int, int, int, int]] = None) -> str:
        """
        Read text from screenshot
        Args:
            screenshot: OpenCV image
            region: Optional (x, y, width, height) to read from specific region
        Returns:
            Detected text
        """
        if not self.available:
            return ""
        
        try:
            # Extract region if specified
            if region:
                x, y, w, h = region
                screenshot = screenshot[y:y+h, x:x+w]
            
            # Convert to PIL Image
            image = Image.fromarray(cv2.cvtColor(screenshot, cv2.COLOR_BGR2RGB))
            
            # Perform OCR
            text = self.pytesseract.image_to_string(image)
            print(f"✓ Text detected: {text.strip()}")
            return text.strip()
            
        except Exception as e:
            print(f"✗ OCR error: {e}")
            return ""
    
    def find_text(
        self,
        screenshot: np.ndarray,
        search_text: str,
        region: Optional[Tuple[int, int, int, int]] = None,
    ) -> bool:
        """Check if specific text exists in screenshot (optionally within region)"""
        detected_text = self.read_text(screenshot, region)
        return search_text.lower() in detected_text.lower()
