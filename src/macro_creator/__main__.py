"""Launch the GUI from source or the packaged macOS application."""

import traceback
import sys
import tkinter as tk
from tkinter import messagebox
from .runtime import initialize, packaged, data_path, self_test
from .gui import MacroCreatorGUI


def main():
    root = None
    try:
        initialize()
        if "--self-test" in sys.argv:
            self_test()
            return
        root = tk.Tk()
        app = MacroCreatorGUI(root)
        root.mainloop()
    except Exception as exc:
        if not packaged():
            raise
        traceback.print_exc()
        if "--self-test" in sys.argv:
            raise SystemExit(1)
        messagebox.showerror("Unable to Start", f"{exc}\n\nLog: {data_path('logs/application.log')}", parent=root)


if __name__ == "__main__":
    main()
