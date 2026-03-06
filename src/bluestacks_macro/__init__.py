"""BlueStacks Macro Executor - A Python application for creating and executing macros for BlueStacks."""

__version__ = "1.0.0"
__author__ = "BlueStacks Macro Team"

from .adb import ADBConnector
from .detection import ImageDetector, TextReader
from .core import Macro, MacroAction, MacroExecutor
from .tools import (
    TemplateManager,
    MacroBuilder,
    MacroOptimizer,
    CoordinateHelper,
    ScreenAnalyzer,
)

__all__ = [
    "ADBConnector",
    "ImageDetector",
    "TextReader",
    "Macro",
    "MacroAction",
    "MacroExecutor",
    "TemplateManager",
    "MacroBuilder",
    "MacroOptimizer",
    "CoordinateHelper",
    "ScreenAnalyzer",
]
