"""
Core macro execution and data structures
"""

from .macro import Macro, MacroAction
from .executor import MacroExecutor

__all__ = [
    "Macro",
    "MacroAction",
    "MacroExecutor",
]
