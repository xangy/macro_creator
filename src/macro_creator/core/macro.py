"""Core macro data structures."""

import math
from typing import Dict, List


class MacroAction:
    """Represents a single macro action"""
    
    def __init__(self, action_type: str, **kwargs):
        self.action_type = action_type
        self.params = kwargs
    
    def to_dict(self) -> Dict:
        """Convert action to dictionary for serialization"""
        return {
            "type": self.action_type,
            "params": self.params
        }
    
    @classmethod
    def from_dict(cls, data: Dict):
        """Create action from dictionary"""
        return cls(data["type"], **data["params"])
    
    def __repr__(self):
        return f"MacroAction({self.action_type}, {self.params})"


class Macro:
    """Represents a complete macro with multiple actions"""
    
    def __init__(self, name: str, description: str = ""):
        self.name = name
        self.description = description
        self.actions: List[MacroAction] = []
    
    def add_action(self, action: MacroAction):
        """Add an action to the macro"""
        self.actions.append(action)
    
    def to_dict(self) -> Dict:
        """Convert macro to dictionary for saving"""
        return {
            "name": self.name,
            "description": self.description,
            "actions": [action.to_dict() for action in self.actions]
        }
    
    @classmethod
    def from_dict(cls, data: Dict):
        """Load macro from dictionary"""
        macro = cls(data["name"], data.get("description", ""))
        macro.actions = [MacroAction.from_dict(a) for a in data["actions"]]
        return macro
    
    def __repr__(self):
        return f"Macro({self.name}, {len(self.actions)} actions)"


def validate_random_wait_range(min_seconds: float, max_seconds: float):
    """Validate and normalize the bounds of a random wait in seconds."""
    minimum, maximum = float(min_seconds), float(max_seconds)
    if not (math.isfinite(minimum) and math.isfinite(maximum)):
        raise ValueError("Wait bounds must be finite numbers.")
    if not 0 <= minimum <= maximum:
        raise ValueError("Wait bounds must satisfy 0 <= minimum <= maximum.")
    return minimum, maximum


ACTION_TYPES = {
    "tap", "swipe", "wait", "random_wait", "type", "find_and_tap",
    "wait_for_image", "check_text", "screenshot",
}


def validate_retry_settings(retry_count=0, retry_actions=None):
    """Validate additional attempts and JSON-serializable recovery actions."""
    if isinstance(retry_count, bool) or not isinstance(retry_count, int) or retry_count < 0:
        raise ValueError("Retry count must be a non-negative integer.")
    if retry_actions is None:
        retry_actions = []
    if not isinstance(retry_actions, list):
        raise ValueError("Retry actions must be a list.")
    for item in retry_actions:
        if (not isinstance(item, dict) or item.get("type") not in ACTION_TYPES
                or not isinstance(item.get("params"), dict)):
            raise ValueError("Each retry action must have a valid type and params object.")
        if item["type"] == "find_and_tap":
            validate_retry_settings(
                item["params"].get("retry_count", 0), item["params"].get("retry_actions")
            )
    return retry_count, retry_actions
