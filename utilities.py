"""
Backward compatibility wrapper for utilities module.
This module imports from the new src/bluestacks_macro package structure.
All utility classes have been reorganized into the tools submodule.
"""

from src.bluestacks_macro.tools import (
    TemplateManager,
    MacroBuilder,
    MacroOptimizer,
    CoordinateHelper,
    ScreenAnalyzer,
)

__all__ = [
    "TemplateManager",
    "MacroBuilder",
    "MacroOptimizer",
    "CoordinateHelper",
    "ScreenAnalyzer",
]
