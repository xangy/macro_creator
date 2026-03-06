"""
Backward compatibility wrapper for macro_gui module.
This module imports from the new src/bluestacks_macro package structure.
All GUI classes have been moved to src/bluestacks_macro.gui
"""

from src.bluestacks_macro.gui import MacroCreatorGUI, CoordinatePicker, RegionPicker
from src.bluestacks_macro.tools import TemplateManager

__all__ = [
    "MacroCreatorGUI",
    "CoordinatePicker",
    "RegionPicker",
    "TemplateManager",
]
