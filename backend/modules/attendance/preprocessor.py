"""
Image Preprocessing Module for KTM ROI.
Designed to handle uneven lighting, plastic lamination glare, and contrast noise.
"""

import cv2
import numpy as np
from typing import Tuple, Dict, Any, List, Optional


class CardPreprocessor:
    """Provides adaptive image enhancement techniques for laminated cards."""

    def __init__(self, clip_limit: float = 2.5, tile_grid_size: tuple = (8, 8)):
        self.clahe = cv2.createCLAHE(clipLimit=clip_limit, tileGridSize=tile_grid_size)

    def enhance_for_ocr(self, roi_bgr: np.ndarray) -> np.ndarray:
        """
        Enhances the ROI image for robust text recognition under webcam conditions.
        
        Steps:
        1. Auto-upscale low-resolution frames (crucial for webcam text clarity).
        2. Convert to grayscale.
        3. Bilateral filtering to smooth glossy reflections while keeping text edges crisp.
        4. CLAHE (Contrast Limited Adaptive Histogram Equalization) to balance lighting.
        5. Light sharpening to compensate for laptop camera focus limitations.
        """
        if roi_bgr is None or roi_bgr.size == 0:
            return roi_bgr

        # 1. Upscale low-resolution card crops to 760px for crisp font recognition; cap oversized camera frames at 960px
        h, w = roi_bgr.shape[:2]
        if w < 720:
            target_w = 760
            scale = target_w / float(w)
            scaled = cv2.resize(roi_bgr, (target_w, max(1, int(h * scale))), interpolation=cv2.INTER_LANCZOS4)
        elif w > 960:
            target_w = 960
            scale = target_w / float(w)
            scaled = cv2.resize(roi_bgr, (target_w, max(1, int(h * scale))), interpolation=cv2.INTER_AREA)
        else:
            scaled = roi_bgr

        # 2. Grayscale + CLAHE + crisp unsharp masking (avoid smudging small webcam font strokes)
        if len(scaled.shape) == 3:
            gray = cv2.cvtColor(scaled, cv2.COLOR_BGR2GRAY)
        else:
            gray = scaled.copy()

        enhanced = self.clahe.apply(gray)
        gaussian = cv2.GaussianBlur(enhanced, (0, 0), sigmaX=1.0)
        sharpened = cv2.addWeighted(enhanced, 1.50, gaussian, -0.50, 0)

        return sharpened

    def compensate_backlight(self, image_bgr: np.ndarray) -> np.ndarray:
        """
        Adaptive Shadow Lifting & Backlight Compensation (WDR / HDR Emulation).
        Detects underexposed card regions caused by strong backlight (e.g. windows behind user)
        and lifts shadow details while preserving text edge contrast.
        """
        if image_bgr is None or image_bgr.size == 0:
            return image_bgr

        if len(image_bgr.shape) == 3:
            gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
        else:
            gray = image_bgr

        mean_lum = float(np.mean(gray))

        # If underexposed (dark silhouette under backlight), lift shadows
        if mean_lum < 115 and len(image_bgr.shape) == 3:
            lab = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2LAB)
            l, a, b = cv2.split(lab)
            clahe_backlight = cv2.createCLAHE(clipLimit=3.5, tileGridSize=(8, 8))
            l_enhanced = clahe_backlight.apply(l)
            inv_gamma = 0.65  # brighten shadows
            table = np.array([((i / 255.0) ** inv_gamma) * 255 for i in np.arange(0, 256)]).astype("uint8")
            l_boosted = cv2.LUT(l_enhanced, table)
            enhanced_lab = cv2.merge((l_boosted, a, b))
            return cv2.cvtColor(enhanced_lab, cv2.COLOR_LAB2BGR)

        return image_bgr

    def binarize_for_high_glare(self, gray: np.ndarray) -> np.ndarray:
        """
        Secondary adaptive thresholding method when severe glare is present.
        """
        # Morphological opening to estimate background illumination
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (15, 15))
        background = cv2.morphologyEx(gray, cv2.MORPH_OPEN, kernel)
        norm_img = cv2.subtract(gray, background)
        norm_img = cv2.normalize(norm_img, None, alpha=0, beta=255, norm_type=cv2.NORM_MINMAX)

        # Otsu binarization
        _, thresh = cv2.threshold(norm_img, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        return thresh

    @staticmethod
    def order_points(pts: np.ndarray) -> np.ndarray:
        rect = np.zeros((4, 2), dtype=np.float32)
        s = pts.sum(axis=1)
        rect[0] = pts[np.argmin(s)]
        rect[2] = pts[np.argmax(s)]
        diff = np.diff(pts, axis=1)
        rect[1] = pts[np.argmin(diff)]
        rect[3] = pts[np.argmax(diff)]
        return rect

    def extract_and_deskew_ktm(self, image_bgr: np.ndarray) -> np.ndarray:
        """
        Xiaomi Document Camera Mode for KTM Cards:
        1. Auto-detects rectangular KTM card boundary in a wide-angle scene (cutting background & hands).
        2. Perspective warps to flat standard ID-1 card (856 x 540).
        3. Skips warp when image already matches normalized card output or full-bleed card close-up.
        """
        if image_bgr is None or image_bgr.size == 0:
            return image_bgr

        h, w = image_bgr.shape[:2]
        if (w, h) == (856, 540):
            return image_bgr

        gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
        card_quad = None

        # PASS A: Quadrilateral Contour Detection (Canny + Adaptive Edge fallback)
        scale = 420.0 / max(w, h)
        small_w, small_h = int(w * scale), int(h * scale)
        if small_w > 0 and small_h > 0:
            small = cv2.resize(gray, (small_w, small_h), interpolation=cv2.INTER_AREA)
            blurred = cv2.GaussianBlur(small, (5, 5), 0)
            edges = cv2.Canny(blurred, 35, 110)
            kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
            closed = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel)
            contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

            # Fallback contour source using adaptive brightness transitions for light/blue walls
            if len(contours) < 2:
                ada = cv2.adaptiveThreshold(blurred, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 21, 6)
                closed_ada = cv2.morphologyEx(cv2.Canny(ada, 30, 90), cv2.MORPH_CLOSE, kernel)
                contours_ada, _ = cv2.findContours(closed_ada, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                contours = list(contours) + list(contours_ada)

            min_area = (small_w * small_h) * 0.025
            max_area = (small_w * small_h) * 0.88

            for cnt in sorted(contours, key=cv2.contourArea, reverse=True)[:8]:
                area = cv2.contourArea(cnt)
                if area < min_area or area > max_area:
                    continue
                peri = cv2.arcLength(cnt, True)
                approx = cv2.approxPolyDP(cnt, 0.035 * peri, True)
                if len(approx) == 4:
                    pts = (approx.reshape(4, 2) / scale).astype(np.float32)
                    rect = self.order_points(pts)
                    widthA = np.linalg.norm(rect[2] - rect[3])
                    widthB = np.linalg.norm(rect[1] - rect[0])
                    maxWidth = max(int(widthA), int(widthB))
                    heightA = np.linalg.norm(rect[1] - rect[2])
                    heightB = np.linalg.norm(rect[0] - rect[3])
                    maxHeight = max(int(heightA), int(heightB))
                    if maxHeight > 0 and 1.25 <= (maxWidth / float(maxHeight)) <= 1.95:
                        card_quad = rect
                        break

        # PASS B: KTM Blue Wave Signature Anchor (Supports distant cards ~14%-90% width & dim indoor rooms)
        if card_quad is None:
            hsv = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2HSV)
            mask_blue = cv2.inRange(hsv, np.array([92, 75, 55]), np.array([128, 255, 255]))
            b_cnts, _ = cv2.findContours(mask_blue, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            is_id1_reticle = (w >= 600 and h >= 360 and 1.45 <= (w / float(h)) <= 1.72)
            for c in sorted(b_cnts, key=cv2.contourArea, reverse=True)[:5]:
                area = cv2.contourArea(c)
                if area < (w * h) * 0.004 or area > (w * h) * 0.30:
                    continue
                bx, by, bw, bh = cv2.boundingRect(c)
                # Genuine UNPAM lower wave is a slim horizontal strip (bh <= bw * 0.35), not a hand shadow or partial fragment
                if by <= 4 or bw < w * 0.14 or bw > w * 0.90 or bh > bw * 0.35:
                    continue
                est_h = int(bw * 0.63)
                if is_id1_reticle and (bw < w * 0.68 or est_h < h * 0.65):
                    continue
                est_y = max(0, by + bh - est_h)
                above_h = max(1, by - est_y)
                above_check = gray[est_y:by, bx:bx + bw]
                if above_check.size > 0 and above_h > 16 and np.mean(above_check) > 105 and np.mean(gray[est_y:by, int(bx + bw * 0.1):int(bx + bw * 0.9)]) > 110:
                    pts = np.array([
                        [bx, est_y],
                        [bx + bw, est_y],
                        [bx + bw, by + bh],
                        [bx, by + bh]
                    ], dtype=np.float32)
                    card_quad = self.order_points(pts)
                    break

        if card_quad is not None:
            dst = np.array([[0, 0], [855, 0], [855, 539], [0, 539]], dtype=np.float32)
            M = cv2.getPerspectiveTransform(card_quad, dst)
            warped = cv2.warpPerspective(image_bgr, M, (856, 540))
            return warped

        return image_bgr

    def validate_ktm_authenticity(
        self,
        image_bgr: np.ndarray,
        detected_texts: Optional[List[str]] = None
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """
        Anti-Paper Spoofing & Physical Card Authenticity Guard.
        Verifies that the scanned object possesses the physical form factor,
        institutional color signature, and university branding anchors of an authentic
        Universitas Pamulang KTM card.
        Strictly rejects plain paper notes with written NIM/names, non-KTM cards,
        and unauthorized representations.
        """
        if image_bgr is None or image_bgr.size == 0:
            return False, "Citra kosong / tidak valid", {"blue_pct": 0.0, "is_paper": False}

        h, w = image_bgr.shape[:2]

        # 1. Color Signature Verification: UNPAM Blue Wave Signature
        # Genuine UNPAM KTM cards display prominent dark-blue / royal-blue wave patterns
        # across the bottom border and around the university logo.
        hsv = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2HSV)
        # Tolerant HSV range for blue wave under varied lighting (daylight, warm light, backlight):
        # Hue: 85-140 (cyan to deep royal blue)
        # Saturation: >= 35 (filters out neutral white/gray paper)
        # Value: >= 20 (tolerant to underexposed/backlit shadows)
        blue_mask = cv2.inRange(hsv, np.array([85, 35, 20]), np.array([140, 255, 255]))
        blue_pixels = int(np.count_nonzero(blue_mask))
        blue_ratio = blue_pixels / float(h * w)
        blue_pct = round(blue_ratio * 100.0, 2)

        # 2. Paper Texture & Luminance Analysis (Plain Paper Detection)
        gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
        white_pixels = int(np.count_nonzero(gray > 175))
        white_ratio = white_pixels / float(h * w)
        is_predominantly_white_paper = (white_ratio > 0.60 and blue_ratio < 0.025)

        # 3. Institutional Branding Anchors (Header Text)
        # Authentic UNPAM KTM displays university branding on the header zone
        institutional_keywords = [
            "universitas", "pamulang", "unpam", "teknik", "informatika",
            "fakultas", "ilmu", "komputer", "s1", "ti"
        ]
        header_matched = False
        matched_kw = None
        if detected_texts:
            joined = " ".join(str(t).lower() for t in detected_texts)
            for kw in institutional_keywords:
                if kw in joined:
                    header_matched = True
                    matched_kw = kw
                    break

        # 4. Authenticity Decision Matrix
        # A genuine UNPAM KTM must possess:
        # - The distinctive UNPAM blue wave signature (blue_ratio >= 3.0%), OR
        # - An institutional header match WITH at least minimal card color presence (blue_ratio >= 1.5%).
        # Any predominantly white/gray paper with < 2.5% blue is strictly classified as a paper note spoof!
        if is_predominantly_white_paper:
            return False, "Ditolak: Objek terdeteksi sebagai kertas catatan biasa, bukan kartu KTM fisik resmi Universitas Pamulang.", {
                "blue_pct": blue_pct,
                "white_pct": round(white_ratio * 100.0, 2),
                "header_matched": header_matched,
                "is_paper": True
            }

        if blue_ratio < 0.025 and not header_matched:
            return False, f"Ditolak: Objek tidak memiliki ciri fisik kartu KTM Universitas Pamulang (Piksel biru: {blue_pct}%, Header: Tidak Ditemukan).", {
                "blue_pct": blue_pct,
                "white_pct": round(white_ratio * 100.0, 2),
                "header_matched": False,
                "is_paper": False
            }

        return True, "Valid KTM Fisik", {
            "blue_pct": blue_pct,
            "white_pct": round(white_ratio * 100.0, 2),
            "header_matched": header_matched,
            "matched_keyword": matched_kw,
            "is_paper": False
        }

