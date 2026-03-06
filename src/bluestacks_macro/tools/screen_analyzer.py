"""
Screen analysis and image processing tools
"""

from typing import List, Tuple
import cv2
import numpy as np


class ScreenAnalyzer:
    """Analyze screenshots for optimal automation"""
    
    @staticmethod
    def find_edges(image: np.ndarray, threshold1: int = 50, threshold2: int = 150) -> np.ndarray:
        """Detect edges in image"""
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(gray, threshold1, threshold2)
        return edges
    
    @staticmethod
    def find_buttons(image: np.ndarray) -> List[Tuple[int, int, int, int]]:
        """Attempt to find button-like rectangles"""
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(gray, 50, 150)
        
        # Find contours
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        buttons = []
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            
            # Filter by size and aspect ratio (typical button dimensions)
            if 50 < w < 400 and 30 < h < 150:
                aspect_ratio = w / h
                if 1.5 < aspect_ratio < 6:  # Typical button proportions
                    buttons.append((x, y, w, h))
        
        return buttons
    
    @staticmethod
    def get_dominant_colors(image: np.ndarray, k: int = 5) -> List[Tuple[int, int, int]]:
        """Get dominant colors in image using k-means"""
        # Reshape image to list of pixels
        pixels = image.reshape(-1, 3).astype(np.float32)
        
        # K-means clustering
        criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 100, 0.2)
        _, labels, centers = cv2.kmeans(pixels, k, None, criteria, 10, cv2.KMEANS_PP_CENTERS)
        
        # Convert centers to integers
        colors = centers.astype(int).tolist()
        return [tuple(color) for color in colors]
