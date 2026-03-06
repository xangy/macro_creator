"""
Image detection and template matching for macro automation
"""

from typing import List, Tuple, Optional
import cv2
import numpy as np


class ImageDetector:
    """Handles image detection and template matching"""
    
    def __init__(self, threshold: float = 0.7):
        """
        Initialize image detector
        Args:
            threshold: Matching confidence threshold (0-1)
        """
        self.threshold = threshold
    
    def find_image(
        self,
        screenshot: np.ndarray,
        template_path: str,
        region: Optional[Tuple[int, int, int, int]] = None
    ) -> Optional[Tuple[int, int, float]]:
        """
        Find template image in screenshot (optionally within a region of interest).
        Uses ORB feature detection, Lowe's ratio test, and homography to locate the
        template.  The region parameter should be a tuple (x, y, w, h) specifying
        the portion of the screenshot to search; coordinates are relative to the
        full screenshot.  Returns a tuple (center_x, center_y, confidence) or
        None if not found.
        """
        try:
            template = cv2.imread(template_path)
            if template is None:
                print(f"✗ Could not load template: {template_path}")
                return None

            # optionally crop screenshot to region of interest
            x_off = y_off = 0
            if region:
                x_off, y_off, w_r, h_r = region
                screenshot = screenshot[y_off : y_off + h_r, x_off : x_off + w_r]

            # convert to grayscale
            gray_screenshot = cv2.cvtColor(screenshot, cv2.COLOR_BGR2GRAY)
            gray_template = cv2.cvtColor(template, cv2.COLOR_BGR2GRAY)

            # ORB detector + descriptors
            orb = cv2.ORB_create()
            kp1, des1 = orb.detectAndCompute(gray_template, None)
            kp2, des2 = orb.detectAndCompute(gray_screenshot, None)

            good_matches = []
            if des1 is not None and des2 is not None:
                # matcher and Lowe's ratio test
                matcher = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=False)
                knn_matches = matcher.knnMatch(des1, des2, k=2)
                for m, n in knn_matches:
                    if m.distance < 0.75 * n.distance:
                        good_matches.append(m)
            
            # If enough ORB matches, use homography
            if len(good_matches) >= 4:
                src_pts = np.float32([kp1[m.queryIdx].pt for m in good_matches]).reshape(-1, 1, 2)
                dst_pts = np.float32([kp2[m.trainIdx].pt for m in good_matches]).reshape(-1, 1, 2)
                M, mask = cv2.findHomography(src_pts, dst_pts, cv2.RANSAC, 5.0)
                
                if M is not None:
                    h_t, w_t = gray_template.shape
                    corners = np.float32([[0, 0], [w_t, 0], [w_t, h_t], [0, h_t]]).reshape(-1, 1, 2)
                    transformed = cv2.perspectiveTransform(corners, M)
                    center = transformed.mean(axis=0)[0]
                    center_x = int(center[0] + x_off)
                    center_y = int(center[1] + y_off)
                    confidence = len(good_matches) / max(len(knn_matches), 1)
                    print(f"✓ Image found at ({center_x}, {center_y}) with confidence {confidence:.2f}")
                    return center_x, center_y, confidence

            # Fallback to template matching if ORB insufficient (low matches, no descriptors, or homography failed)
            if len(good_matches) < 4:
                print(f"⚠ Low ORB matches ({len(good_matches)}); using fallback template matching")
            else:
                print("⚠ Homography failed; using fallback template matching")
                
            try:
                result = cv2.matchTemplate(gray_screenshot, gray_template, cv2.TM_CCOEFF_NORMED)
                min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(result)
                if max_val >= self.threshold:
                    h_t, w_t = gray_template.shape
                    center_x = int(max_loc[0] + w_t // 2 + x_off)
                    center_y = int(max_loc[1] + h_t // 2 + y_off)
                    print(f"✓ Fallback matched at ({center_x}, {center_y}) confidence {max_val:.2f}")
                    return center_x, center_y, max_val
                else:
                    print(f"✗ Fallback match failed (best confidence {max_val:.2f})")
                    return None
            except Exception as e:
                print(f"✗ Fallback matching error: {e}")
                return None

        except Exception as e:
            print(f"✗ Image detection error: {e}")
            return None
    
    def find_all_images(self, screenshot: np.ndarray, template_path: str) -> List[Tuple[int, int, float]]:
        """Find all occurrences of template image in screenshot"""
        try:
            template = cv2.imread(template_path)
            if template is None:
                return []
            
            screenshot_gray = cv2.cvtColor(screenshot, cv2.COLOR_BGR2GRAY)
            template_gray = cv2.cvtColor(template, cv2.COLOR_BGR2GRAY)
            
            result = cv2.matchTemplate(screenshot_gray, template_gray, cv2.TM_CCOEFF_NORMED)
            h, w = template_gray.shape
            
            # Find all locations above threshold
            locations = np.where(result >= self.threshold)
            matches = []
            
            for pt in zip(*locations[::-1]):
                center_x = pt[0] + w // 2
                center_y = pt[1] + h // 2
                confidence = result[pt[1], pt[0]]
                matches.append((center_x, center_y, confidence))
            
            print(f"✓ Found {len(matches)} matches")
            return matches
            
        except Exception as e:
            print(f"✗ Image detection error: {e}")
            return []
