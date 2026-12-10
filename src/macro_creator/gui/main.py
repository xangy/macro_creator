"""
Main GUI Application for Macro Creator
Provides a user-friendly interface for creating, editing, and executing macros
"""

import copy
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, scrolledtext
import threading
import sys
import subprocess
import time
from contextlib import contextmanager
from io import StringIO
from pathlib import Path

from ..adb.connector import ADBConnector
from ..runtime import data_directory, data_path, packaged, import_existing_data
from ..core import MacroExecutor, Macro, MacroAction
from ..core.macro import validate_random_wait_range, validate_retry_settings
from ..tools import TemplateManager
from .dialogs import CoordinatePicker, RegionPicker, SwipePicker


class _ExecutionOutput:
    """Route concurrent executor output to the console of its own device tab."""

    def __init__(self, fallback):
        self.fallback = fallback
        self.buffers = {}

    def write(self, text):
        return self.buffers.get(threading.get_ident(), self.fallback).write(text)

    def flush(self):
        self.buffers.get(threading.get_ident(), self.fallback).flush()

    def __getattr__(self, name):
        return getattr(self.fallback, name)


_output_lock = threading.Lock()


@contextmanager
def capture_execution_output():
    with _output_lock:
        if not isinstance(sys.stdout, _ExecutionOutput):
            sys.stdout = _ExecutionOutput(sys.stdout)
        router = sys.stdout
        buffer = StringIO()
        router.buffers[threading.get_ident()] = buffer
    try:
        yield buffer
    finally:
        with _output_lock:
            del router.buffers[threading.get_ident()]
            if not router.buffers and sys.stdout is router:
                sys.stdout = router.fallback


class CollapsibleFrame(ttk.Frame):
    """A collapsible frame widget that can expand/collapse its content"""
    
    def __init__(self, parent, title="", **kwargs):
        super().__init__(parent, **kwargs)
        
        self.is_expanded = True
        self.title = title
        
        # Header frame with expand/collapse button
        self.header = ttk.Frame(self)
        self.header.pack(fill=tk.X, padx=0, pady=0)
        
        # Toggle button
        self.toggle_btn = ttk.Button(self.header, text="▼", width=2, 
                                     command=self.toggle)
        self.toggle_btn.pack(side=tk.LEFT, padx=5, pady=5)
        
        # Title label
        ttk.Label(self.header, text=title, font=("TkDefaultFont", 10, "bold")).pack(side=tk.LEFT, padx=5)
        
        # Content frame with padding
        self.content = ttk.Frame(self)
        self.content.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
    
    def toggle(self):
        """Toggle the visibility of the content frame"""
        self.is_expanded = not self.is_expanded
        if self.is_expanded:
            self.content.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
            self.toggle_btn.config(text="▼")
        else:
            self.content.pack_forget()
            self.toggle_btn.config(text="▶")
        self.update_idletasks()


class MacroCreatorGUI:
    def __init__(self, root, tab_host=None):
        self.root = root
        self.tab_host = tab_host or self
        self.closed = False
        self.wheel_bindings = []
        if tab_host is None:
            self.root.title("Macro Creator")
            self.root.geometry("850x900")
            self.root.columnconfigure(0, weight=1)
            self.root.rowconfigure(1, weight=1)
            toolbar = ttk.Frame(root)
            toolbar.grid(row=0, column=0, sticky=(tk.W, tk.E))
            ttk.Button(toolbar, text="+ New Device Tab", command=self.add_device_tab).pack(
                side=tk.LEFT, padx=5, pady=5)
            self.notebook = ttk.Notebook(root, style="DeviceTabs.TNotebook")
            self.notebook.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
            ttk.Button(toolbar, text="Import Existing Data", command=self.import_data).pack(
                side=tk.LEFT, padx=5, pady=5)
            ttk.Button(toolbar, text="Open Data Folder", command=self.open_data_folder).pack(
                side=tk.LEFT, padx=5, pady=5)
            self.root.protocol("WM_DELETE_WINDOW", self.quit_app)
            self.sessions = []
            self.device_candidates = ["127.0.0.1:5555"]
            self.close_icon = tk.PhotoImage(master=root, width=14, height=14)
            for offset in range(3, 11):
                self.close_icon.put("#888888", (offset, offset))
                self.close_icon.put("#888888", (13 - offset, offset))
            style = ttk.Style(root)
            if "DeviceTab.close" not in style.element_names():
                style.element_create("DeviceTab.close", "image", self.close_icon)
            style.layout("DeviceTabs.TNotebook.Tab", [
                ("Notebook.tab", {"sticky": "nswe", "children": [
                    ("Notebook.padding", {"side": "top", "sticky": "nswe", "children": [
                        ("Notebook.focus", {"side": "top", "sticky": "nswe", "children": [
                            ("Notebook.label", {"side": "left", "sticky": ""}),
                            ("DeviceTab.close", {"side": "left", "sticky": ""}),
                        ]}),
                    ]}),
                ]}),
            ])
            self.notebook.bind("<Button-1>", self.on_tab_click, add="+")
            self.notebook.bind("<Button-2>", self.on_tab_middle_click, add="+")
        self.tab_frame = ttk.Frame(self.tab_host.notebook)
        self.tab_host.sessions.append(self)
        self.tab_host.notebook.add(self.tab_frame, text=f"Device {len(self.tab_host.sessions)}")
        self.tab_host.notebook.select(self.tab_frame)
        
        # Initialize components
        self.adb = ADBConnector("127.0.0.1:5555")
        self.executor = None
        self.current_macro = None
        self.is_executing = False
        self.template_mgr = TemplateManager()
        
        # Setup GUI
        self.setup_ui()
        # populate template list now that widgets exist
        self.refresh_template_list()
        
    def import_data(self):
        source = filedialog.askdirectory(title="Choose a folder containing macros and templates")
        if not source:
            return
        try:
            copied, skipped = import_existing_data(source)
            for session in self.tab_host.sessions:
                session.refresh_macro_list()
                session.refresh_template_list()
            messagebox.showinfo("Import Complete", f"Imported {copied} files; skipped {skipped} existing files")
        except OSError as exc:
            messagebox.showerror("Import Failed", str(exc))

    def open_data_folder(self):
        subprocess.Popen(["open", str(data_directory())])

    def quit_app(self):
        """Request cancellation before disconnecting and destroying the window."""
        for session in self.sessions:
            session.stop_execution()
        self._finish_quit(time.monotonic() + 5)

    def _finish_quit(self, deadline):
        if any(session.is_executing for session in self.sessions) and time.monotonic() < deadline:
            self.root.after(50, self._finish_quit, deadline)
            return
        for session in self.sessions:
            session.closed = True
            if session.adb.connected:
                session.adb.disconnect()
        self.root.destroy()

    def add_device_tab(self):
        """Create an independent editor and executor for another device."""
        return MacroCreatorGUI(self.root, tab_host=self.tab_host)

    def on_tab_click(self, event):
        """Close only when the tab's close icon is clicked."""
        if self.notebook.identify(event.x, event.y) == "DeviceTab.close":
            return self.on_tab_middle_click(event)

    def on_tab_middle_click(self, event):
        try:
            index = self.notebook.index(f"@{event.x},{event.y}")
        except tk.TclError:
            return
        self.sessions[index].close_tab()
        return "break"

    def close_tab(self):
        """Remove a session and cancel only its own execution."""
        if self.closed:
            return
        self.stop_execution()
        if self.adb.connected:
            self.adb.disconnect()
        self.closed = True
        for sequence, binding_id in self.wheel_bindings:
            self.root.unbind(sequence, binding_id)
        self.tab_host.notebook.forget(self.tab_frame)
        self.tab_host.sessions.remove(self)
        self.tab_frame.destroy()
        for session in self.tab_host.sessions:
            session.update_device_choices()
        if not self.tab_host.sessions:
            self.tab_host.add_device_tab()

    def setup_ui(self):
        """Setup the main UI"""
        # Scroll the page rather than squeezing the expanded sections.
        self.page_canvas = tk.Canvas(self.tab_frame, highlightthickness=0)
        self.page_canvas.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        vertical = ttk.Scrollbar(self.tab_frame, orient=tk.VERTICAL, command=self.page_canvas.yview)
        vertical.grid(row=0, column=1, sticky=(tk.N, tk.S))
        horizontal = ttk.Scrollbar(self.tab_frame, orient=tk.HORIZONTAL, command=self.page_canvas.xview)
        horizontal.grid(row=1, column=0, sticky=(tk.W, tk.E))
        self.page_canvas.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        self.page_content = ttk.Frame(self.page_canvas, padding="10")
        self.page_window = self.page_canvas.create_window(0, 0, window=self.page_content, anchor=tk.NW)
        self.page_content.bind("<Configure>", self.update_page_scroll_region)
        self.page_canvas.bind("<Configure>", self.resize_page)
        for sequence in ("<MouseWheel>", "<Shift-MouseWheel>", "<Button-4>", "<Button-5>"):
            binding_id = self.root.bind(sequence, self.scroll_page, add="+")
            self.wheel_bindings.append((sequence, binding_id))
        main_frame = self.page_content
        
        # Configure grid weights
        self.tab_frame.columnconfigure(0, weight=1)
        self.tab_frame.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        # Keep sections at their natural height; spare window space belongs below them.
        main_frame.rowconfigure(5, weight=1)
        columns = ttk.Frame(main_frame)
        columns.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E))
        columns.columnconfigure(1, weight=1)
        left_column = ttk.Frame(columns)
        left_column.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N), padx=(0, 5))
        right_column = ttk.Frame(columns)
        right_column.grid(row=0, column=1, sticky=(tk.W, tk.E, tk.N))
        
        # Connection Frame
        self.setup_connection_frame(main_frame)
        
        # Macro Management Frame (left column)
        self.setup_macro_frame(left_column)
        
        # Template Management Frame (left column)
        self.setup_template_frame(left_column)
        
        # Actions List Frame (right column)
        self.setup_actions_frame(right_column)
        
        # Action Editor Frame (right column)
        self.setup_editor_frame(right_column)
        
        # Control Frame (row3)
        self.setup_control_frame(main_frame)
        
        # Console Frame (row4)
        self.setup_console_frame(main_frame)
        
    def update_page_scroll_region(self, event=None):
        """Refresh the scroll bounds after expanding or collapsing a section."""
        self.page_canvas.configure(scrollregion=self.page_canvas.bbox("all"))

    def resize_page(self, event):
        """Fill the viewport while preserving the controls' minimum width."""
        width = max(event.width, self.page_content.winfo_reqwidth())
        self.page_canvas.itemconfigure(self.page_window, width=width)

    def scroll_page(self, event):
        """Route wheel gestures to the page without stealing nested widget scrolling."""
        if self.tab_host.notebook.select() != str(self.tab_frame):
            return
        widget = event.widget
        if widget.winfo_toplevel() != self.root:
            return
        if widget != self.page_canvas and widget.winfo_class() in {
            "Listbox", "Text", "Treeview", "TCombobox", "Spinbox", "TSpinbox",
            "Scrollbar", "TScrollbar", "Canvas",
        }:
            return
        number = getattr(event, "num", None)
        if number in (4, 5):
            units = -1 if number == 4 else 1
        else:
            delta = event.delta
            if not delta:
                return
            if self.root.tk.call("tk", "windowingsystem") == "aqua":
                units = -int(delta)
            else:
                units = -int(delta / 120) or (-1 if delta > 0 else 1)
        if event.state & 1:  # Shift scrolls horizontally.
            self.page_canvas.xview_scroll(units, "units")
        else:
            self.page_canvas.yview_scroll(units, "units")
        return "break"

    def setup_connection_frame(self, parent):
        """Setup connection controls"""
        frame = CollapsibleFrame(parent, title="Connection")
        frame.grid(row=0, column=0, columnspan=2, sticky=(tk.W, tk.E))
        
        ttk.Label(frame.content, text="Device:").grid(row=0, column=0, padx=5)
        
        self.device_combo = ttk.Combobox(frame.content, width=20, state="readonly")
        self.device_combo.grid(row=0, column=1, padx=5)
        
        ttk.Button(frame.content, text="Refresh", command=self.refresh_devices).grid(row=0, column=2, padx=5)
        
        self.connect_btn = ttk.Button(frame.content, text="Connect", command=self.toggle_connection)
        self.connect_btn.grid(row=0, column=3, padx=5)
        
        self.status_label = ttk.Label(frame.content, text="Disconnected", foreground="red")
        self.status_label.grid(row=0, column=4, padx=5)
        
        ttk.Button(frame.content, text="Test Screenshot", command=self.test_screenshot).grid(row=0, column=5, padx=5)
        
        # Reuse discovery in new tabs so opening one does not reconnect closed devices.
        if self.tab_host is self:
            self.refresh_devices()
        else:
            self.update_device_choices()
        
    def setup_macro_frame(self, parent):
        """Setup macro management controls"""
        frame = CollapsibleFrame(parent, title="Macro Management")
        frame.pack(fill=tk.X)
        
        # Macro list
        ttk.Label(frame.content, text="Saved Macros:").grid(row=0, column=0, sticky=tk.W, pady=5)
        
        self.macro_listbox = tk.Listbox(frame.content, height=6)
        self.macro_listbox.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), pady=5)
        self.macro_listbox.bind('<<ListboxSelect>>', self.on_macro_select)
        
        scrollbar = ttk.Scrollbar(frame.content, orient=tk.VERTICAL, command=self.macro_listbox.yview)
        scrollbar.grid(row=1, column=1, sticky=(tk.N, tk.S))
        self.macro_listbox.configure(yscrollcommand=scrollbar.set)
        
        # Macro buttons
        btn_frame = ttk.Frame(frame.content)
        btn_frame.grid(row=2, column=0, columnspan=2, pady=5)
        
        ttk.Button(btn_frame, text="New", command=self.new_macro).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="Load", command=self.load_macro).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="Save", command=self.save_macro).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="Delete", command=self.delete_macro).pack(side=tk.LEFT, padx=2)
        
        # Macro info
        ttk.Label(frame.content, text="Macro Name:").grid(row=3, column=0, sticky=tk.W, pady=(5, 2))
        self.macro_name_entry = ttk.Entry(frame.content)
        self.macro_name_entry.grid(row=4, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=2)
        
        ttk.Label(frame.content, text="Description:").grid(row=5, column=0, sticky=tk.W, pady=(5, 2))
        self.macro_desc_text = tk.Text(frame.content, height=2, width=30)
        self.macro_desc_text.grid(row=6, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=2)
        
        frame.content.columnconfigure(0, weight=1)
        frame.content.rowconfigure(1, weight=1)
        
    def setup_actions_frame(self, parent):
        """Setup actions list"""
        frame = CollapsibleFrame(parent, title="Macro Actions")
        frame.pack(fill=tk.X)
        
        # Actions list
        self.actions_listbox = tk.Listbox(frame.content, height=15)
        self.actions_listbox.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), pady=5)
        self.actions_listbox.bind('<<ListboxSelect>>', self.on_action_select)
        
        scrollbar = ttk.Scrollbar(frame.content, orient=tk.VERTICAL, command=self.actions_listbox.yview)
        scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        self.actions_listbox.configure(yscrollcommand=scrollbar.set)
        
        # Action buttons
        btn_frame = ttk.Frame(frame.content)
        btn_frame.grid(row=1, column=0, columnspan=2, pady=5)
        
        ttk.Button(btn_frame, text="↑", command=self.move_action_up, width=3).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="↓", command=self.move_action_down, width=3).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="Delete", command=self.delete_action).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="Clear All", command=self.clear_actions).pack(side=tk.LEFT, padx=2)
        
        frame.content.columnconfigure(0, weight=1)
        frame.content.rowconfigure(0, weight=1)
        
    def setup_editor_frame(self, parent):
        """Setup action editor"""
        frame = CollapsibleFrame(parent, title="Add Action")
        frame.pack(fill=tk.X)
        
        # Action type selector
        ttk.Label(frame.content, text="Action Type:").grid(row=0, column=0, sticky=tk.W, padx=5, pady=5)
        
        self.action_type = ttk.Combobox(frame.content, width=20, state='readonly')
        self.action_type['values'] = [
            'tap', 'swipe', 'wait', 'random_wait', 'type', 'find_and_tap',
            'wait_for_image', 'check_text', 'screenshot'
        ]
        self.action_type.current(0)
        self.action_type.grid(row=0, column=1, padx=5, pady=5)
        self.action_type.bind('<<ComboboxSelected>>', self.on_action_type_change)
        
        # Dynamic parameter frame
        self.param_frame = ttk.Frame(frame.content)
        self.param_frame.grid(row=1, column=0, columnspan=4, sticky=(tk.W, tk.E), padx=5, pady=5)
        
        # Add button
        ttk.Button(frame.content, text="Add Action", command=self.add_action).grid(row=2, column=0, columnspan=2, pady=5)
        
        # Capture coordinates button
        ttk.Button(frame.content, text="Capture Coordinates", command=self.capture_coordinates).grid(row=2, column=2, pady=5, padx=5)
        
        # Initialize parameter fields
        self.param_widgets = {}
        self.on_action_type_change(None)
        
    def setup_control_frame(self, parent):
        """Setup execution controls"""
        frame = CollapsibleFrame(parent, title="Execution")
        frame.grid(row=3, column=0, columnspan=2, sticky=(tk.W, tk.E))
        
        ttk.Button(frame.content, text="▶ Execute Once", command=self.execute_macro, width=15).pack(side=tk.LEFT, padx=5)
        ttk.Button(frame.content, text="🔄 Execute Loop", command=self.execute_macro_loop, width=15).pack(side=tk.LEFT, padx=5)
        ttk.Button(frame.content, text="⏹ Stop", command=self.stop_execution, width=15).pack(side=tk.LEFT, padx=5)
        
        self.loop_var = tk.BooleanVar()
        ttk.Checkbutton(frame.content, text="Loop Mode", variable=self.loop_var).pack(side=tk.LEFT, padx=5)
        
    def setup_console_frame(self, parent):
        """Setup console output"""
        frame = CollapsibleFrame(parent, title="Console")
        frame.grid(row=4, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        self.console = scrolledtext.ScrolledText(frame.content, height=8, state='disabled')
        self.console.pack(fill=tk.BOTH, expand=True)
        
        ttk.Button(frame.content, text="Clear Console", command=self.clear_console).pack(pady=5)
        
        
    def setup_template_frame(self, parent):
        """Setup template management controls"""
        frame = CollapsibleFrame(parent, title="Template Management")
        frame.pack(fill=tk.X)

        ttk.Label(frame.content, text="Templates:").grid(row=0, column=0, sticky=tk.W, pady=5)
        self.template_listbox = tk.Listbox(frame.content, height=6)
        self.template_listbox.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), pady=5)
        scrollbar = ttk.Scrollbar(frame.content, orient=tk.VERTICAL, command=self.template_listbox.yview)
        scrollbar.grid(row=1, column=1, sticky=(tk.N, tk.S))
        self.template_listbox.configure(yscrollcommand=scrollbar.set)

        btn_frame = ttk.Frame(frame.content)
        btn_frame.grid(row=2, column=0, columnspan=2, pady=5)
        ttk.Button(btn_frame, text="New", command=self.capture_template).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="Preview", command=self.preview_template).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="Delete", command=self.delete_template).pack(side=tk.LEFT, padx=2)

        frame.content.columnconfigure(0, weight=1)
        frame.content.rowconfigure(1, weight=1)

    def on_action_type_change(self, event):
        """Update parameter fields based on action type"""
        # Clear existing widgets
        for widget in self.param_frame.winfo_children():
            widget.destroy()
        self.param_widgets.clear()
        self.retry_actions = []
        
        action_type = self.action_type.get()
        
        if action_type == 'tap':
            self.add_param_field("x", "X coordinate:", 0)
            self.add_param_field("y", "Y coordinate:", 1)
            self.add_param_field("duration", "Duration (ms):", 2, default="100")
            
        elif action_type == 'swipe':
            self.add_param_field("x1", "Start X:", 0)
            self.add_param_field("y1", "Start Y:", 1)
            self.add_param_field("x2", "End X:", 2)
            self.add_param_field("y2", "End Y:", 3)
            self.add_param_field("duration", "Duration (ms):", 4, default="300")
            
        elif action_type == 'wait':
            self.add_param_field("seconds", "Seconds:", 0, default="1")
            
        elif action_type == 'random_wait':
            self.add_param_field("min_seconds", "Minimum seconds:", 0, default="1")
            self.add_param_field("max_seconds", "Maximum seconds:", 1, default="3")

        elif action_type == 'type':
            self.add_param_field("text", "Text:", 0, widget_type="entry")
            
        elif action_type == 'find_and_tap':
            self.add_param_field("image", "Image filename:", 0, widget_type="entry")
            self.add_param_field("timeout", "Timeout (s):", 1, default="10")
            # region fields
            self.add_param_field("region_x", "Region X:", 2)
            self.add_param_field("region_y", "Region Y:", 3)
            self.add_param_field("region_w", "Region width:", 4)
            self.add_param_field("region_h", "Region height:", 5)
            self.add_param_field("strictness", "Strictness:", 6, default="strict",
                                 widget_type="select_list")
            self.add_param_field("threshold", "Threshold (0–1, optional override):", 7)
            ttk.Button(self.param_frame, text="Browse", 
                      command=lambda: self.browse_image("image")).grid(row=0, column=4, padx=5)
            
            self.add_param_field("retry_count", "Retries after first attempt (0 = off):", 8, default="0")
            self.retry_actions_button = ttk.Button(
                self.param_frame, text="Retry Actions (0)…", command=self.edit_retry_actions)
            self.retry_actions_button.grid(row=9, column=0, columnspan=2, pady=5)

        elif action_type == 'wait_for_image':
            self.add_param_field("image", "Image filename:", 0, widget_type="entry")
            self.add_param_field("timeout", "Timeout (s):", 1, default="30")
            # same region options
            self.add_param_field("region_x", "Region X:", 2)
            self.add_param_field("region_y", "Region Y:", 3)
            self.add_param_field("region_w", "Region width:", 4)
            self.add_param_field("region_h", "Region height:", 5)
            self.add_param_field("strictness", "Strictness:", 6, default="strict",
                                 widget_type="select_list")
            self.add_param_field("threshold", "Threshold (0–1, optional override):", 7)
            ttk.Button(self.param_frame, text="Browse", 
                      command=lambda: self.browse_image("image")).grid(row=0, column=4, padx=5)
            
        elif action_type == 'check_text':
            self.add_param_field("text", "Text to find:", 0, widget_type="entry")
            # allow region search
            self.add_param_field("region_x", "Region X:", 1)
            self.add_param_field("region_y", "Region Y:", 2)
            self.add_param_field("region_w", "Region width:", 3)
            self.add_param_field("region_h", "Region height:", 4)
            
        elif action_type == 'screenshot':
            self.add_param_field("filename", "Filename:", 0, widget_type="entry", default="screenshot.png")
    
    def add_param_field(self, name, label, row, default="", widget_type="entry"):
        """Add a parameter input field"""
        ttk.Label(self.param_frame, text=label).grid(row=row, column=0, sticky=tk.W, padx=5, pady=2)
        
        if widget_type == "select_list":
            widget = ttk.Combobox(self.param_frame, width=30, state="readonly",
                                  values=("strict", "normal", "loose"))
            widget.set(default)
        else:
            widget = ttk.Entry(self.param_frame, width=30)
            widget.insert(0, default)
        widget.grid(row=row, column=1, padx=5, pady=2, sticky=(tk.W, tk.E))
        self.param_widgets[name] = widget
        
        self.param_frame.columnconfigure(1, weight=1)
    
    def browse_image(self, param_name):
        """Browse for image file"""
        filename = filedialog.askopenfilename(
            title="Select Image",
            filetypes=[("Image files", "*.png *.jpg *.jpeg"), ("All files", "*.*")],
            initialdir=str(self.template_mgr.templates_dir.resolve())
        )
        if filename:
            try:
                filename = self.template_mgr.relative_path(filename)
            except ValueError as exc:
                messagebox.showerror("Invalid Template Path", str(exc))
                return
            self.param_widgets[param_name].delete(0, tk.END)
            self.param_widgets[param_name].insert(0, filename)
    
    def toggle_connection(self):
        """Use the connection button to connect or disconnect this tab."""
        if self.adb.connected:
            self.disconnect_device()
        else:
            self.connect_device()

    def disconnect_device(self):
        """Stop this tab's macro and release its device."""
        self.stop_execution()
        if self.adb.connected:
            self.adb.disconnect()
            if self.adb.connected:
                self.connect_btn.config(text="Disconnect")
                messagebox.showerror("Disconnection Failed", "Could not disconnect this device")
                return
        self.executor = None
        self.connect_btn.config(text="Connect")
        self.status_label.config(text="Disconnected", foreground="gray")
        self.log("Disconnected from device")
        for session in self.tab_host.sessions:
            session.update_device_choices()

    def connect_device(self):
        """Connect to the Android device or emulator"""
        if self.is_executing:
            messagebox.showwarning("Macro Running", "Stop this tab's macro before changing its connection")
            return
        device = self.device_combo.get().strip()
        if not device:
            messagebox.showwarning("No Device", "Select an available device first")
            return
        if device in self.connected_devices_elsewhere():
            messagebox.showwarning("Device In Use", "This device is already connected in another tab")
            self.update_device_choices()
            return
        if self.adb.connected:
            if self.adb.device_id == device:
                self.connect_btn.config(text="Disconnect")
                return
            self.adb.disconnect()
        self.executor = None
        self.adb = ADBConnector(device)
        
        self.log("Connecting to the Android device or emulator...")
        if self.adb.connect():
            self.executor = MacroExecutor(self.adb)
            self.connect_btn.config(text="Disconnect")
            self.status_label.config(text="Connected", foreground="green")
            self.tab_host.notebook.tab(self.tab_frame, text=device)
            self.log("✓ Connected successfully")
            self.refresh_macro_list()
            self.refresh_template_list()
        else:
            self.connect_btn.config(text="Connect")
            self.status_label.config(text="Connection Failed", foreground="red")
            self.log("✗ Connection failed")
            messagebox.showerror("Connection Error", 
                               "Failed to connect to the Android device or emulator.\n\n"
                               "Make sure:\n"
                               "1. The Android device or emulator is running\n"
                               "2. ADB is enabled in Settings > Advanced")
        for session in self.tab_host.sessions:
            session.update_device_choices()
    
    def refresh_devices(self):
        """Refresh the list of available devices.

        This method now triggers a quick scan of the configured localhost ADB port range so
        that devices appear in the combobox without needing a manual ``adb
        connect``.  The underlying helper still returns the normal device list
        once scanning is complete.
        """
        devices = ADBConnector.list_devices()
        self.log(f"device refresh returned: {devices}")
        self.tab_host.device_candidates = devices or ["127.0.0.1:5555"]
        for session in self.tab_host.sessions:
            session.update_device_choices()

    def connected_devices_elsewhere(self):
        """Return device IDs reserved by other open tabs."""
        return {session.adb.device_id for session in self.tab_host.sessions
                if session is not self and session.adb.connected}

    def update_device_choices(self):
        """Keep this tab's selection valid as other tabs connect and close."""
        reserved = self.connected_devices_elsewhere()
        devices = [device for device in self.tab_host.device_candidates if device not in reserved]
        if self.adb.connected and self.adb.device_id not in devices:
            devices.append(self.adb.device_id)
        self.device_combo['values'] = devices
        if self.device_combo.get() not in devices:
            self.device_combo.set(devices[0] if devices else "")

    def test_screenshot(self):
        """Test screenshot capture"""
        if not self.adb.connected:
            messagebox.showwarning("Not Connected", "Please connect to the Android device or emulator first")
            return
        
        self.log("Capturing screenshot...")
        screenshot = self.adb.capture_screenshot()
        if screenshot is not None:
            import cv2
            filename = data_path("screenshots/test_screenshot.png") if packaged() else Path("test_screenshot.png")
            cv2.imwrite(str(filename), screenshot)
            self.log(f"✓ Screenshot saved as {filename}")
            messagebox.showinfo("Success", f"Screenshot saved as {filename}")
        else:
            self.log("✗ Failed to capture screenshot")
    
    def new_macro(self):
        """Create new macro"""
        self.current_macro = Macro("new_macro", "")
        self.macro_name_entry.delete(0, tk.END)
        self.macro_name_entry.insert(0, "new_macro")
        self.macro_desc_text.delete(1.0, tk.END)
        self.actions_listbox.delete(0, tk.END)
        self.log("✓ New macro created")
    
    def save_macro(self):
        """Save current macro"""
        if self.current_macro is None:
            messagebox.showwarning("No Macro", "Please create or load a macro first")
            return
        
        if not self.executor:
            messagebox.showwarning("Not Connected", "Please connect to the Android device or emulator first")
            return
        
        # Update macro info
        self.current_macro.name = self.macro_name_entry.get()
        self.current_macro.description = self.macro_desc_text.get(1.0, tk.END).strip()
        
        if not self.current_macro.name:
            messagebox.showwarning("Invalid Name", "Please enter a macro name")
            return
        
        self.executor.save_macro(self.current_macro)
        self.log(f"✓ Macro saved: {self.current_macro.name}")
        self.refresh_macro_list()
        messagebox.showinfo("Success", f"Macro '{self.current_macro.name}' saved successfully")

    
    def load_macro(self):
        """Load selected macro"""
        selection = self.macro_listbox.curselection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a macro to load")
            return
        
        if not self.executor:
            messagebox.showwarning("Not Connected", "Please connect to the Android device or emulator first")
            return
        
        macro_name = self.macro_listbox.get(selection[0])
        self.current_macro = self.executor.load_macro(macro_name)
        
        if self.current_macro:
            # Update UI
            self.macro_name_entry.delete(0, tk.END)
            self.macro_name_entry.insert(0, self.current_macro.name)
            
            self.macro_desc_text.delete(1.0, tk.END)
            self.macro_desc_text.insert(1.0, self.current_macro.description)
            
            # Update actions list
            self.actions_listbox.delete(0, tk.END)
            for action in self.current_macro.actions:
                self.actions_listbox.insert(tk.END, self.format_action(action))
            
            self.log(f"✓ Macro loaded: {macro_name}")
    
    def delete_macro(self):
        """Delete selected macro"""
        selection = self.macro_listbox.curselection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a macro to delete")
            return
        
        macro_name = self.macro_listbox.get(selection[0])
        
        if messagebox.askyesno("Confirm Delete", f"Delete macro '{macro_name}'?"):
            filepath = data_path("macros") / f"{macro_name}.json"
            if filepath.exists():
                filepath.unlink()
                self.log(f"✓ Macro deleted: {macro_name}")
                self.refresh_macro_list()

    def refresh_template_list(self):
        """Refresh list of saved templates"""
        self.template_listbox.delete(0, tk.END)
        for name in self.template_mgr.list_templates():
            self.template_listbox.insert(tk.END, name)

    def capture_template(self):
        """Capture a new template image from the screen"""
        if not self.adb.connected:
            messagebox.showwarning("Not Connected", "Please connect to the Android device or emulator first")
            return

        self.log("Capturing screenshot for template selection...")
        screenshot = self.adb.capture_screenshot()
        if screenshot is None:
            messagebox.showerror("Error", "Failed to capture screenshot")
            return

        # Use region picker to select area for template
        def region_callback(x, y, w, h):
            filename = filedialog.asksaveasfilename(
                title="Save Template",
                initialdir=str(self.template_mgr.templates_dir.resolve()),
                defaultextension=".png",
                filetypes=[("PNG image", "*.png")],
            )
            if not filename:
                self.log("⚠ Template creation cancelled")
                return
            try:
                relative_path = self.template_mgr.relative_path(filename)
                if Path(relative_path).suffix.lower() != ".png":
                    raise ValueError("Save templates as PNG images.")
                name = relative_path[:-4]
                success = self.template_mgr.capture_template(self.adb, name, (x, y, w, h))
            except (ValueError, OSError) as exc:
                messagebox.showerror("Template Save Failed", str(exc))
                return
            if success:
                self.log(f"✓ Template '{name}' created")
                self.refresh_template_list()
            else:
                messagebox.showerror("Template Save Failed", "Could not save the template image.")
        RegionPicker(self.root, screenshot, region_callback)

    def preview_template(self):
        """Preview selected template image"""
        selection = self.template_listbox.curselection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a template to preview")
            return
        name = self.template_listbox.get(selection[0])
        self.template_mgr.preview_template(name)

    def delete_template(self):
        """Delete selected template"""
        selection = self.template_listbox.curselection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a template to delete")
            return
        name = self.template_listbox.get(selection[0])
        if messagebox.askyesno("Confirm Delete", f"Delete template '{name}'?"):
            if self.template_mgr.delete_template(name):
                self.log(f"✓ Template deleted: {name}")
                self.refresh_template_list()
    
    def on_macro_select(self, event):
        """Handle macro selection"""
        pass  # Can be extended
    
    def add_action(self):
        """Add action to current macro"""
        if self.current_macro is None:
            messagebox.showwarning("No Macro", "Please create or load a macro first")
            return
        
        action_type = self.action_type.get()
        params = {}
        
        # Collect parameters
        region_vals = {}
        for name, widget in self.param_widgets.items():
            value = widget.get()
            if name == "threshold":
                if not value.strip():
                    continue
                try:
                    value = float(value)
                    if not 0 <= value <= 1:
                        raise ValueError
                except ValueError:
                    messagebox.showwarning("Invalid Value", "Threshold must be a number between 0 and 1")
                    return
            # region components can be empty
            if name.startswith("region_") and not value:
                continue
            if not value and name not in ["duration", "timeout", "filename", "threshold"]:
                messagebox.showwarning("Missing Parameter", f"Please enter {name}")
                return
            
            # Convert numeric values
            if name in ["x", "y", "x1", "y1", "x2", "y2", "duration", "timeout", 
                        "region_x", "region_y", "region_w", "region_h", "retry_count"]:
                try:
                    value = int(value) if value else (100 if name == "duration" else 30)
                except ValueError:
                    messagebox.showwarning("Invalid Value", f"{name} must be a number")
                    return
            elif name in ("seconds", "min_seconds", "max_seconds"):
                try:
                    value = float(value)
                except ValueError:
                    messagebox.showwarning("Invalid Value", "Seconds must be a number")
                    return
            
            if name.startswith("region_"):
                region_vals[name] = value
            else:
                params[name] = value
        # if all four region components present, pack into tuple
        if all(k in region_vals for k in ("region_x", "region_y", "region_w", "region_h")):
            params["region"] = (
                region_vals["region_x"],
                region_vals["region_y"],
                region_vals["region_w"],
                region_vals["region_h"],
            )
        
        if action_type == "random_wait":
            try:
                validate_random_wait_range(params["min_seconds"], params["max_seconds"])
            except ValueError as exc:
                messagebox.showwarning("Invalid Wait Range", str(exc))
                return

        if action_type == "find_and_tap":
            count = params.get("retry_count", 0)
            actions = copy.deepcopy(self.retry_actions)
            try:
                validate_retry_settings(count, actions)
            except ValueError as exc:
                messagebox.showwarning("Invalid Retry Settings", str(exc))
                return
            if count or actions:
                params.update(retry_count=count, retry_actions=actions)

        # Create and add action
        action = MacroAction(action_type, **params)
        self.current_macro.add_action(action)
        self.actions_listbox.insert(tk.END, self.format_action(action))
        
        self.log(f"✓ Action added: {action_type}")
    
    def edit_retry_actions(self):
        """Edit recovery steps using the same action editor as the main macro."""
        def apply(actions):
            self.retry_actions = actions
            self.retry_actions_button.config(text=f"Retry Actions ({len(actions)})…")
        RetryActionsEditor(self, self.retry_actions, apply)

    def delete_action(self):
        """Delete selected action"""
        selection = self.actions_listbox.curselection()
        if not selection:
            return
        
        index = selection[0]
        if self.current_macro and 0 <= index < len(self.current_macro.actions):
            del self.current_macro.actions[index]
            self.actions_listbox.delete(index)
            self.log("✓ Action deleted")
    
    def clear_actions(self):
        """Clear all actions"""
        if self.current_macro:
            if messagebox.askyesno("Confirm Clear", "Clear all actions?"):
                self.current_macro.actions.clear()
                self.actions_listbox.delete(0, tk.END)
                self.log("✓ All actions cleared")
    
    def move_action_up(self):
        """Move selected action up"""
        selection = self.actions_listbox.curselection()
        if not selection or selection[0] == 0:
            return
        
        index = selection[0]
        if self.current_macro:
            # Swap actions
            self.current_macro.actions[index], self.current_macro.actions[index-1] = \
                self.current_macro.actions[index-1], self.current_macro.actions[index]
            
            # Update listbox
            self.refresh_actions_list()
            self.actions_listbox.selection_set(index-1)
    
    def move_action_down(self):
        """Move selected action down"""
        selection = self.actions_listbox.curselection()
        if not selection:
            return
        
        index = selection[0]
        if self.current_macro and index < len(self.current_macro.actions) - 1:
            # Swap actions
            self.current_macro.actions[index], self.current_macro.actions[index+1] = \
                self.current_macro.actions[index+1], self.current_macro.actions[index]
            
            # Update listbox
            self.refresh_actions_list()
            self.actions_listbox.selection_set(index+1)
    
    def on_action_select(self, event):
        """Handle action selection"""
        pass  # Can be extended
    
    def capture_coordinates(self):
        """Capture mouse coordinates or region from screenshot"""
        if not self.adb.connected:
            messagebox.showwarning("Not Connected", "Please connect to the Android device or emulator first")
            return
        
        self.log("Capturing screenshot for coordinate selection...")
        screenshot = self.adb.capture_screenshot()
        
        if screenshot is None:
            messagebox.showerror("Error", "Failed to capture screenshot")
            return
        
        # decide whether to pick a point or a region based on current parameter fields
        if all(name in self.param_widgets for name in ("x1", "y1", "x2", "y2")):
            SwipePicker(self.root, screenshot, self.on_swipe_coordinates_selected)
        elif any(name.startswith("region_") for name in self.param_widgets):
            RegionPicker(self.root, screenshot, self.on_coordinates_selected)
        else:
            CoordinatePicker(self.root, screenshot, self.on_coordinates_selected)
    
    def on_swipe_coordinates_selected(self, x1, y1, x2, y2):
        """Fill swipe start and end fields using the selected points."""
        for name, value in zip(("x1", "y1", "x2", "y2"), (x1, y1, x2, y2)):
            if name in self.param_widgets:
                self.param_widgets[name].delete(0, tk.END)
                self.param_widgets[name].insert(0, str(value))
        self.log(f"✓ Swipe captured: ({x1}, {y1}) → ({x2}, {y2})")

    def on_coordinates_selected(self, *coords):
        """Callback when coordinates or region are selected"""
        if len(coords) == 2:
            x, y = coords
            # Update coordinate fields if they exist
            if "x" in self.param_widgets:
                self.param_widgets["x"].delete(0, tk.END)
                self.param_widgets["x"].insert(0, str(x))
            if "y" in self.param_widgets:
                self.param_widgets["y"].delete(0, tk.END)
                self.param_widgets["y"].insert(0, str(y))
            self.log(f"✓ Coordinates captured: ({x}, {y})")
        elif len(coords) == 4:
            x, y, w, h = coords
            # Update region fields if they exist
            for key, val in (("region_x", x), ("region_y", y), ("region_w", w), ("region_h", h)):
                if key in self.param_widgets:
                    self.param_widgets[key].delete(0, tk.END)
                    self.param_widgets[key].insert(0, str(val))
            self.log(f"✓ Region captured: x={x}, y={y}, w={w}, h={h}")
        else:
            self.log(f"⚠ Unexpected coordinates: {coords}")
    
    def execute_macro(self):
        """Execute current macro once"""
        if self.is_executing:
            return

        if not self.current_macro or not self.current_macro.actions:
            messagebox.showwarning("No Actions", "Macro has no actions to execute")
            return
        
        if not self.adb.connected:
            messagebox.showwarning("Not Connected", "Please connect to the Android device or emulator first")
            return
        
        self.execution_stop_event = threading.Event()
        self.is_executing = True
        thread = threading.Thread(target=self._execute_macro_thread, args=(False,))
        thread.daemon = True
        thread.start()
    
    def execute_macro_loop(self):
        """Execute current macro in loop"""
        if self.is_executing:
            return

        if not self.current_macro or not self.current_macro.actions:
            messagebox.showwarning("No Actions", "Macro has no actions to execute")
            return
        
        if not self.adb.connected:
            messagebox.showwarning("Not Connected", "Please connect to the Android device or emulator first")
            return
        
        self.execution_stop_event = threading.Event()
        self.is_executing = True
        thread = threading.Thread(target=self._execute_macro_thread, args=(True,))
        thread.daemon = True
        thread.start()
    
    def _execute_macro_thread(self, loop):
        """Execute macro in separate thread"""
        try:
            with capture_execution_output() as output:
                self.log("▶ Starting loop execution..." if loop else "▶ Executing macro...")
                success = self.executor.execute_macro(
                    self.current_macro, loop=loop, stop_event=self.execution_stop_event
                )
                if self.execution_stop_event.is_set():
                    self.log("⏹ Execution stopped")
                elif success:
                    self.log("✓ Execution completed")
                else:
                    self.log("✗ Execution failed")
                if output.getvalue():
                    self.log(output.getvalue())
        except Exception as e:
            self.log(f"✗ Execution error: {str(e)}")
            import traceback
            self.log(traceback.format_exc())
        finally:
            self.is_executing = False

    def stop_execution(self):
        """Stop macro execution"""
        if self.is_executing:
            self.execution_stop_event.set()
            self.log("⏹ Stopping execution...")
    
    def refresh_macro_list(self):
        """Refresh list of saved macros"""
        if not self.executor:
            return
        
        self.macro_listbox.delete(0, tk.END)
        for macro_name in self.executor.list_macros():
            self.macro_listbox.insert(tk.END, macro_name)
    
    def refresh_actions_list(self):
        """Refresh actions list display"""
        self.actions_listbox.delete(0, tk.END)
        if self.current_macro:
            for action in self.current_macro.actions:
                self.actions_listbox.insert(tk.END, self.format_action(action))
    
    def format_action(self, action: MacroAction) -> str:
        """Format action for display"""
        # display region as readable tuple if present
        params = action.params.copy()
        if "region" in params and isinstance(params["region"], (list, tuple)):
            params["region"] = tuple(params["region"])
        params_str = ", ".join(f"{k}={v}" for k, v in params.items())
        return f"{action.action_type}({params_str})"
    
    def log(self, message):
        """Log message to console (thread-safe)"""
        if self.closed:
            return
        def _log():
            if self.closed:
                return
            self.console.configure(state='normal')
            self.console.insert(tk.END, message + "\n")
            self.console.see(tk.END)
            self.console.configure(state='disabled')
        
        # Schedule on main thread if not already on it
        try:
            self.root.after(0, _log)
        except:
            # Fallback if root is not available
            _log()
    
    def clear_console(self):
        """Clear console output"""
        self.console.configure(state='normal')
        self.console.delete(1.0, tk.END)
        self.console.configure(state='disabled')


class RetryActionsEditor(MacroCreatorGUI):
    """An isolated action editor sharing the parent device and templates."""

    def __init__(self, parent, actions, on_save):
        self.root = tk.Toplevel(parent.root)
        self.root.title("Retry Actions — run before each retry")
        self.root.geometry("760x900")
        self.root.transient(parent.root)
        self.adb = parent.adb
        self.template_mgr = parent.template_mgr
        self.log = parent.log
        self.current_macro = Macro("Retry actions")
        self.current_macro.actions = [MacroAction.from_dict(copy.deepcopy(a)) for a in actions]
        self.setup_actions_frame(self.root)
        self.actions_listbox.config(height=5)
        self.refresh_actions_list()
        self.setup_editor_frame(self.root)
        buttons = ttk.Frame(self.root)
        buttons.pack(fill=tk.X)

        def save():
            on_save([action.to_dict() for action in self.current_macro.actions])
            self.root.destroy()

        ttk.Button(buttons, text="Save Retry Actions", command=save).pack(side=tk.LEFT, padx=5, pady=5)
        ttk.Button(buttons, text="Cancel", command=self.root.destroy).pack(side=tk.LEFT, padx=5)
