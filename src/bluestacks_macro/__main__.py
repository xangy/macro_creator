"""Command-line entry point for BlueStacks Macro Executor GUI."""

import sys
from pathlib import Path
from .gui import MacroCreatorGUI
import tkinter as tk


def main():
    """Entry point supporting GUI and export commands."""
    root = tk.Tk()
    app = MacroCreatorGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
