"""
Macro optimization and analysis tools
"""

from typing import Dict

from ..core.macro import Macro, MacroAction


class MacroOptimizer:
    """Optimize macros for better performance"""
    
    @staticmethod
    def remove_redundant_waits(macro: Macro) -> Macro:
        """Combine consecutive wait actions"""
        optimized = Macro(macro.name, macro.description)
        
        i = 0
        while i < len(macro.actions):
            action = macro.actions[i]
            
            if action.action_type == "wait":
                # Combine consecutive waits
                total_wait = action.params["seconds"]
                j = i + 1
                
                while j < len(macro.actions) and macro.actions[j].action_type == "wait":
                    total_wait += macro.actions[j].params["seconds"]
                    j += 1
                
                optimized.add_action(MacroAction("wait", seconds=total_wait))
                i = j
            else:
                optimized.add_action(action)
                i += 1
        
        return optimized
    
    @staticmethod
    def analyze_macro(macro: Macro) -> Dict:
        """Analyze macro statistics"""
        stats = {
            "total_actions": len(macro.actions),
            "action_types": {},
            "total_wait_time": 0,
            "estimated_duration": 0
        }
        
        for action in macro.actions:
            action_type = action.action_type
            stats["action_types"][action_type] = stats["action_types"].get(action_type, 0) + 1
            
            if action_type == "wait":
                stats["total_wait_time"] += action.params["seconds"]
            elif action_type == "tap":
                stats["estimated_duration"] += action.params.get("duration", 100) / 1000
            elif action_type == "swipe":
                stats["estimated_duration"] += action.params.get("duration", 300) / 1000
        
        stats["estimated_duration"] += stats["total_wait_time"]
        
        return stats
