"""
Image detection and template matching for macro automation
"""

from typing import List, Tuple, Optional
import cv2
import numpy as np


class ImageDetector:
    """Handles image detection and template matching"""

    def __init__(self, threshold: float = 0.85, strict_mode: bool = True):
        """
        Initialize image detector
        Args:
            threshold: Template matching confidence threshold (0-1). Default 0.85 for strict mode.
            strict_mode: If True, use stricter matching criteria to avoid UI overlay false positives
        """
        self.threshold = threshold
        self.strict_mode = strict_mode
        # Stricter Lowe's ratio test for feature matching (0.7 instead of 0.75)
        self.lowe_ratio = 0.70 if strict_mode else 0.75
        # Minimum inliers required for homography (increased from 4 to 6 for stricter validation)
        self.min_matches = 6 if strict_mode else 4

    def find_image(
        self,
        screenshot: np.ndarray,
        template_path: str,
        region: Optional[Tuple[int, int, int, int]] = None,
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

            if screenshot is None or screenshot.size == 0:
                return None
            if template.shape[0] > screenshot.shape[0] or template.shape[1] > screenshot.shape[1]:
                return None

            # convert to grayscale
            gray_screenshot = cv2.cvtColor(screenshot, cv2.COLOR_BGR2GRAY)
            gray_template = cv2.cvtColor(template, cv2.COLOR_BGR2GRAY)

            # ORB detector + descriptors
            orb = cv2.ORB_create()
            kp1, des1 = orb.detectAndCompute(gray_template, None)
            kp2, des2 = orb.detectAndCompute(gray_screenshot, None)

            good_matches = []
            knn_matches = []
            if des1 is not None and des2 is not None:
                # matcher and Lowe's ratio test (stricter in strict_mode)
                matcher = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=False)
                knn_matches = matcher.knnMatch(des1, des2, k=2)
                for neighbors in knn_matches:
                    if len(neighbors) < 2:
                        continue
                    m, n = neighbors
                    if m.distance < self.lowe_ratio * n.distance:
                        good_matches.append(m)

            # If enough ORB matches, use homography with strict validation
            if len(good_matches) >= self.min_matches:
                src_pts = np.asarray(
                    [kp1[m.queryIdx].pt for m in good_matches], dtype=np.float32
                ).reshape(-1, 1, 2)
                dst_pts = np.asarray(
                    [kp2[m.trainIdx].pt for m in good_matches], dtype=np.float32
                ).reshape(-1, 1, 2)
                M, mask = cv2.findHomography(src_pts, dst_pts, cv2.RANSAC, 5.0)

                if M is not None and self._validate_homography(M):
                    h_t, w_t = gray_template.shape
                    corners = np.asarray(
                        [[0, 0], [w_t, 0], [w_t, h_t], [0, h_t]], dtype=np.float32
                    ).reshape(-1, 1, 2)
                    transformed = cv2.perspectiveTransform(corners, M)
                    center = transformed.mean(axis=0)[0]
                    center_x = int(center[0] + x_off)
                    center_y = int(center[1] + y_off)
                    confidence = len(good_matches) / max(len(knn_matches), 1)
                    print(
                        f"✓ Image found at ({center_x}, {center_y}) "
                        f"with confidence {confidence:.2f} (ORB + homography)"
                    )
                    return center_x, center_y, confidence
                elif M is None:
                    print(f"⚠ Homography computation failed with {len(good_matches)} matches")
                else:
                    print("⚠ Homography validation failed (unrealistic transformation)")

            # Fallback to template matching if ORB insufficient
            if len(good_matches) < self.min_matches:
                print(
                    f"⚠ Insufficient ORB matches ({len(good_matches)}/{self.min_matches}); "
                    "using fallback template matching"
                )

            try:
                result = cv2.matchTemplate(gray_screenshot, gray_template, cv2.TM_CCOEFF_NORMED)
                min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(result)
                if max_val >= self.threshold:
                    h_t, w_t = gray_template.shape
                    center_x = int(max_loc[0] + w_t // 2 + x_off)
                    center_y = int(max_loc[1] + h_t // 2 + y_off)
                    print(
                        f"✓ Fallback matched at ({center_x}, {center_y}) "
                        f"confidence {max_val:.2f} (template matching)"
                    )
                    return center_x, center_y, max_val
                else:
                    print(
                        f"✗ Fallback match failed (best confidence {max_val:.2f}, "
                        f"threshold {self.threshold:.2f})"
                    )
                    return None
            except Exception as e:
                print(f"✗ Fallback matching error: {e}")
                return None

        except Exception as e:
            print(f"✗ Image detection error: {e}")
            return None

    def _validate_homography(
        self, M: np.ndarray, max_scale_deviation: float = 0.3, max_shear: float = 0.2
    ) -> bool:
        """
        Validate that a homography matrix represents a reasonable transformation.
        Rejects transformations with excessive scaling, rotation, or shear that suggest
        the match is a false positive due to UI overlays or clutter.

        Args:
            M: Homography matrix (3x3)
            max_scale_deviation: Max allowed scaling deviation from 1.0 (0.3 = ±30%)
            max_shear: Max allowed shear component (0.2 = 20%)

        Returns: True if transformation is reasonable, False if suspicious
        """
        try:
            if M is None or M.shape != (3, 3) or not np.isfinite(M).all():
                return False
            if M[2, 2] == 0:
                return False
            # Homographies are equivalent up to a nonzero scale factor.
            M = M / M[2, 2]
            if not np.isfinite(M).all():
                return False
            # Extract components from homography matrix
            # M = [[a, b, tx], [c, d, ty], [e, f, 1]]
            a, b = M[0, 0], M[0, 1]
            c, d = M[1, 0], M[1, 1]

            # Calculate scale factors
            scale_x = np.sqrt(a**2 + c**2)
            scale_y = np.sqrt(b**2 + d**2)

            # Check for extreme scaling (template much larger/smaller than expected)
            if scale_x < (1.0 - max_scale_deviation) or scale_x > (1.0 + max_scale_deviation):
                print(f"  ✗ Homography rejected: X-scale {scale_x:.2f} exceeds bounds")
                return False
            if scale_y < (1.0 - max_scale_deviation) or scale_y > (1.0 + max_scale_deviation):
                print(f"  ✗ Homography rejected: Y-scale {scale_y:.2f} exceeds bounds")
                return False

            # Check for excessive shear
            shear = abs(b) + abs(c)
            if shear > max_shear:
                print(f"  ✗ Homography rejected: Shear {shear:.2f} exceeds maximum {max_shear}")
                return False

            return True
        except Exception as e:
            print(f"  ✗ Homography validation error: {e}")
            return False

    def find_all_images(
        self, screenshot: np.ndarray, template_path: str
    ) -> List[Tuple[int, int, float]]:
        """Find all occurrences of template image in screenshot"""
        try:
            template = cv2.imread(template_path)
            if template is None:
                return []

            if screenshot is None or screenshot.size == 0:
                return []
            if template.shape[0] > screenshot.shape[0] or template.shape[1] > screenshot.shape[1]:
                return []

            screenshot_gray = cv2.cvtColor(screenshot, cv2.COLOR_BGR2GRAY)
            template_gray = cv2.cvtColor(template, cv2.COLOR_BGR2GRAY)

            result = cv2.matchTemplate(screenshot_gray, template_gray, cv2.TM_CCOEFF_NORMED)
            h, w = template_gray.shape

            # Find all locations above threshold
            locations = np.where(result >= self.threshold)
            matches = []

            for pt in zip(*locations[::-1]):
                center_x = int(pt[0] + w // 2)
                center_y = int(pt[1] + h // 2)
                confidence = float(result[pt[1], pt[0]])
                matches.append((center_x, center_y, confidence))

            print(f"✓ Found {len(matches)} matches")
            return matches

        except Exception as e:
            print(f"✗ Image detection error: {e}")
            return []
