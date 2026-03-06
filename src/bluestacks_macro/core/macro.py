"""Core macro data structures."""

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
