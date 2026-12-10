"""
Fluent interface for building macros
"""

from typing import Optional, Tuple

from ..core.macro import Macro, MacroAction, validate_random_wait_range, validate_retry_settings


class MacroBuilder:
    """Helper class for building common macro patterns"""
    
    def __init__(self):
        self.macro = None
    
    def create(self, name: str, description: str = "") -> 'MacroBuilder':
        """Start a new macro"""
        self.macro = Macro(name, description)
        return self
    
    def tap(self, x: int, y: int, duration: int = 100) -> 'MacroBuilder':
        """Add tap action"""
        self.macro.add_action(MacroAction("tap", x=x, y=y, duration=duration))
        return self
    
    def wait(self, seconds: float) -> 'MacroBuilder':
        """Add wait action"""
        self.macro.add_action(MacroAction("wait", seconds=seconds))
        return self
    
    def random_wait(self, min_seconds: float, max_seconds: float) -> 'MacroBuilder':
        """Wait a random number of seconds within the supplied range."""
        minimum, maximum = validate_random_wait_range(min_seconds, max_seconds)
        self.macro.add_action(MacroAction(
            "random_wait", min_seconds=minimum, max_seconds=maximum
        ))
        return self

    def swipe(self, x1: int, y1: int, x2: int, y2: int, duration: int = 300) -> 'MacroBuilder':
        """Add swipe action"""
        self.macro.add_action(MacroAction("swipe", x1=x1, y1=y1, x2=x2, y2=y2, duration=duration))
        return self
    
    def find_and_tap(
        self,
        image: str,
        region: Optional[Tuple[int, int, int, int]] = None,
        timeout: int = 10,
        retry_count: int = 0,
        retry_actions=None,
    ) -> 'MacroBuilder':
        """Add find and tap action

        Args:
            image: template filename
            region: optional (x, y, w, h) search region
            timeout: seconds to keep searching per attempt
            retry_count: additional attempts after the initial search
            retry_actions: ordered MacroAction objects or action dictionaries
        """
        params = {"image": image, "timeout": timeout}
        actions = [a.to_dict() if isinstance(a, MacroAction) else a for a in (retry_actions or [])]
        validate_retry_settings(retry_count, actions)
        if retry_count or actions:
            params.update(retry_count=retry_count, retry_actions=actions)
        if region:
            params["region"] = region
        self.macro.add_action(MacroAction("find_and_tap", **params))
        return self
    
    def wait_for_image(
        self,
        image: str,
        timeout: int = 30,
        region: Optional[Tuple[int, int, int, int]] = None,
    ) -> 'MacroBuilder':
        """Add wait for image action

        Args:
            image: template filename
            timeout: seconds to wait
            region: optional (x, y, w, h) search region
        """
        params = {"image": image, "timeout": timeout}
        if region:
            params["region"] = region
        self.macro.add_action(MacroAction("wait_for_image", **params))
        return self
    
    def repeat(self, times: int, callback) -> 'MacroBuilder':
        """Repeat a sequence of actions"""
        for _ in range(times):
            callback(self)
        return self
    
    def build(self) -> Macro:
        """Return the built macro"""
        return self.macro
