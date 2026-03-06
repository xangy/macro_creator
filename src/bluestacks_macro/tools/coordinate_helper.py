"""
Coordinate transformation and grid generation utilities
"""

from typing import List, Tuple


class CoordinateHelper:
    """Helper for working with coordinates"""
    
    @staticmethod
    def get_center(region: Tuple[int, int, int, int]) -> Tuple[int, int]:
        """Get center coordinates of a region (x, y, width, height)"""
        x, y, w, h = region
        return x + w // 2, y + h // 2
    
    @staticmethod
    def get_grid_coordinates(
        start_x: int, start_y: int, 
        cols: int, rows: int, 
        spacing_x: int, spacing_y: int
    ) -> List[Tuple[int, int]]:
        """Generate grid of coordinates"""
        coords = []
        for row in range(rows):
            for col in range(cols):
                x = start_x + col * spacing_x
                y = start_y + row * spacing_y
                coords.append((x, y))
        return coords
    
    @staticmethod
    def scale_coordinates(
        x: int, y: int, 
        from_resolution: Tuple[int, int], 
        to_resolution: Tuple[int, int]
    ) -> Tuple[int, int]:
        """Scale coordinates between different resolutions"""
        from_w, from_h = from_resolution
        to_w, to_h = to_resolution
        
        scaled_x = int(x * (to_w / from_w))
        scaled_y = int(y * (to_h / from_h))
        
        return scaled_x, scaled_y
