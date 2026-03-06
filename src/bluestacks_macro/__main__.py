"""Command-line entry point for BlueStacks Macro Executor GUI."""

import sys
from .gui import MacroCreatorGUI
import tkinter as tk


def main():
    """Launch the GUI application"""
    root = tk.Tk()
    app = MacroCreatorGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
