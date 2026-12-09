"""
Dialog classes for GUI interactions - Coordinate and Region pickers
"""

import tkinter as tk
from tkinter import ttk


class CoordinatePicker:
    """Window for picking coordinates from screenshot"""
    
    def __init__(self, parent, screenshot, callback):
        self.callback = callback
        self.window = tk.Toplevel(parent)
        self.window.title("Select Coordinates")
        
        import cv2
        from PIL import Image, ImageTk
        
        # Resize screenshot if too large
        height, width = screenshot.shape[:2]
        max_size = 800
        if width > max_size or height > max_size:
            scale = max_size / max(width, height)
            new_width = int(width * scale)
            new_height = int(height * scale)
            screenshot = cv2.resize(screenshot, (new_width, new_height))
            self.scale = 1 / scale
        else:
            self.scale = 1.0
        
        # Convert to PhotoImage
        image = cv2.cvtColor(screenshot, cv2.COLOR_BGR2RGB)
        image = Image.fromarray(image)
        self.photo = ImageTk.PhotoImage(image)
        
        # Create canvas
        self.canvas = tk.Canvas(self.window, width=image.width, height=image.height)
        self.canvas.pack()
        self.canvas.create_image(0, 0, anchor=tk.NW, image=self.photo)
        
        # Bind click event
        self.canvas.bind("<Button-1>", self.on_click)
        
        # Instructions
        self.instructions = ttk.Label(self.window, text="Click on the desired location")
        self.instructions.pack(pady=5)
    
    def on_click(self, event):
        """Handle click event"""
        # Adjust coordinates for scaling
        x = int(event.x * self.scale)
        y = int(event.y * self.scale)
        
        self.callback(x, y)
        self.window.destroy()


class SwipePicker(CoordinatePicker):
    """Pick and confirm an ordered pair of swipe coordinates."""

    def __init__(self, parent, screenshot, callback):
        self.start = None
        self.end = None
        self.display_start = None
        super().__init__(parent, screenshot, callback)
        self.window.title("Select Swipe Coordinates")
        self.instructions.config(text="Click the swipe start point")
        buttons = ttk.Frame(self.window)
        buttons.pack(pady=5)
        self.confirm_btn = ttk.Button(buttons, text="Confirm", command=self.on_confirm,
                                      state=tk.DISABLED)
        self.confirm_btn.pack(side=tk.LEFT, padx=5)
        ttk.Button(buttons, text="Cancel", command=self.window.destroy).pack(side=tk.LEFT, padx=5)

    def on_click(self, event):
        point = (int(event.x * self.scale), int(event.y * self.scale))
        if self.start is None or self.end is not None:
            self.canvas.delete("swipe_selection")
            self.start = point
            self.end = None
            self.display_start = (event.x, event.y)
            self.confirm_btn.config(state=tk.DISABLED)
            self.canvas.create_oval(event.x - 4, event.y - 4,
                                    event.x + 4, event.y + 4,
                                    outline="red", width=2, tags="swipe_selection")
            self.instructions.config(text="Click the swipe end point")
            return
        self.end = point
        self.canvas.create_line(*self.display_start, event.x, event.y,
                                fill="red", width=2, arrow=tk.LAST, tags="swipe_selection")
        self.confirm_btn.config(state=tk.NORMAL)
        self.instructions.config(text=f"Swipe {self.start} → {self.end}. Confirm or click to reselect.")

    def on_confirm(self):
        if self.start is not None and self.end is not None:
            self.callback(*self.start, *self.end)
            self.window.destroy()


class RegionPicker:
    """Window for picking a rectangular region by clicking two corners or dragging.

    After the user draws a rectangle it remains on screen with Confirm/Cancel
    buttons. The rectangle can be re‑drawn until confirmed.
    """

    def __init__(self, parent, screenshot, callback):
        self.callback = callback
        self.window = tk.Toplevel(parent)
        self.window.title("Select Region")

        import cv2
        from PIL import Image, ImageTk

        # Resize screenshot if too large
        height, width = screenshot.shape[:2]
        max_size = 800
        if width > max_size or height > max_size:
            scale = max_size / max(width, height)
            new_width = int(width * scale)
            new_height = int(height * scale)
            screenshot = cv2.resize(screenshot, (new_width, new_height))
            self.scale = 1 / scale
        else:
            self.scale = 1.0

        # Convert to PhotoImage
        image = cv2.cvtColor(screenshot, cv2.COLOR_BGR2RGB)
        image = Image.fromarray(image)
        self.photo = ImageTk.PhotoImage(image)

        # Create canvas
        self.canvas = tk.Canvas(self.window, width=image.width, height=image.height)
        self.canvas.pack()
        self.canvas.create_image(0, 0, anchor=tk.NW, image=self.photo)

        # Variables to track selection
        self.start_x = None
        self.start_y = None
        self.rect_id = None
        self.current_coords = None  # (x, y, w, h) after drawing

        # Bind mouse events
        self.canvas.bind("<Button-1>", self.on_button_press)
        self.canvas.bind("<B1-Motion>", self.on_move)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)

        ttk.Label(self.window, text="Click two corners or drag to select region").pack(pady=5)

        # confirm/cancel buttons hidden until region drawn
        btn_frame = ttk.Frame(self.window)
        btn_frame.pack(pady=5)
        self.confirm_btn = ttk.Button(btn_frame, text="Confirm", command=self.on_confirm)
        self.cancel_btn = ttk.Button(btn_frame, text="Cancel", command=self.on_cancel)
        self.confirm_btn.pack(side=tk.LEFT, padx=5)
        self.cancel_btn.pack(side=tk.LEFT, padx=5)
        self.confirm_btn.config(state=tk.DISABLED)
        self.cancel_btn.config(state=tk.DISABLED)

    def reset_selection(self):
        """Reset the current selection"""
        if self.rect_id:
            self.canvas.delete(self.rect_id)
        self.start_x = None
        self.start_y = None
        self.current_coords = None
        self.confirm_btn.config(state=tk.DISABLED)
        self.cancel_btn.config(state=tk.DISABLED)

    def on_button_press(self, event):
        """Handle button press event"""
        # begin defining rectangle
        self.reset_selection()
        self.start_x = event.x
        self.start_y = event.y

    def on_move(self, event):
        """Handle mouse move event while dragging"""
        # update rectangle drawing
        if self.start_x is None or self.start_y is None:
            return
        if self.rect_id:
            self.canvas.delete(self.rect_id)
        self.rect_id = self.canvas.create_rectangle(
            self.start_x, self.start_y, event.x, event.y, outline="red"
        )

    def on_release(self, event):
        """Handle button release event"""
        # finalize coords and enable buttons
        if self.start_x is None or self.start_y is None:
            return
        x1 = int(self.start_x * self.scale)
        y1 = int(self.start_y * self.scale)
        x2 = int(event.x * self.scale)
        y2 = int(event.y * self.scale)
        x = min(x1, x2)
        y = min(y1, y2)
        w = abs(x2 - x1)
        h = abs(y2 - y1)
        self.current_coords = (x, y, w, h)
        self.confirm_btn.config(state=tk.NORMAL)
        self.cancel_btn.config(state=tk.NORMAL)

    def on_confirm(self):
        """Handle confirm button click"""
        if self.current_coords:
            self.callback(*self.current_coords)
        self.window.destroy()

    def on_cancel(self):
        """Handle cancel button click"""
        self.reset_selection()
