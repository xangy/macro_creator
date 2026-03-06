"""
Backward compatibility wrapper for macro_executor module.
This module imports from the new src/bluestacks_macro package structure.
All classes have been reorganized into modular components under src/bluestacks_macro/
"""

from src.bluestacks_macro.adb import ADBConnector
from src.bluestacks_macro.detection import ImageDetector, TextReader
from src.bluestacks_macro.core import Macro, MacroAction, MacroExecutor

__all__ = [
    "ADBConnector",
    "ImageDetector",
    "TextReader",
    "Macro",
    "MacroAction",
    "MacroExecutor",
]
