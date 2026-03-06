"""
Template management for macro automation
"""

from pathlib import Path
from typing import List, Optional, Tuple
import cv2

from ..adb.connector import ADBConnector


class TemplateManager:
    """Helper for managing template images"""
    
    def __init__(self, templates_dir: str = "templates"):
        self.templates_dir = Path(templates_dir)
        self.templates_dir.mkdir(exist_ok=True)
    
    def capture_template(
        self, 
        adb: ADBConnector, 
        name: str, 
        region: Optional[Tuple[int, int, int, int]] = None
    ) -> bool:
        """
        Capture a template from current screen
        Args:
            adb: ADB connector
            name: Template filename (without .png)
            region: Optional (x, y, width, height) to crop
        """
        screenshot = adb.capture_screenshot()
        if screenshot is None:
            return False
        
        # Crop if region specified
        if region:
            x, y, w, h = region
            screenshot = screenshot[y:y+h, x:x+w]
        
        # Save template
        filepath = self.templates_dir / f"{name}.png"
        cv2.imwrite(str(filepath), screenshot)
        print(f"✓ Template saved: {filepath}")
        return True
    
    def list_templates(self) -> List[str]:
        """List all available templates"""
        return [f.stem for f in self.templates_dir.glob("*.png")]
    
    def delete_template(self, name: str) -> bool:
        """Delete a template"""
        filepath = self.templates_dir / f"{name}.png"
        if filepath.exists():
            filepath.unlink()
            print(f"✓ Template deleted: {name}")
            return True
        return False
    
    def preview_template(self, name: str):
        """Preview a template image in a small Tkinter window with close button"""
        filepath = self.templates_dir / f"{name}.png"
        if filepath.exists():
            try:
                import tkinter as tk
                from PIL import Image, ImageTk
            except ImportError:
                # fallback to cv2 window if tkinter/PIL not available
                image = cv2.imread(str(filepath))
                cv2.imshow(f"Template: {name}", image)
                cv2.waitKey(0)
                cv2.destroyAllWindows()
                return

            window = tk.Toplevel()
            window.title(f"Template: {name}")

            img = Image.open(str(filepath))
            photo = ImageTk.PhotoImage(img)
            label = tk.Label(window, image=photo)
            label.image = photo  # keep reference
            label.pack()

            btn = tk.Button(window, text="Close", command=window.destroy)
            btn.pack(pady=5)
