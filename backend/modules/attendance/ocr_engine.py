"""
OCR Engine Module for AutoAttendance KTM Scanner.
Supports Dual-Mode OCR: local EasyOCR (CPU inference) and cloud Gemini Vision API.
"""

import threading
from typing import Any, List, Tuple
import numpy as np

from utils.vision_ocr import extract_lines_with_gemini_vision, resolve_ocr_backend


class OCREngine:
    """Wrapper supporting local EasyOCR and lightweight serverless Gemini Vision OCR."""

    def __init__(self, languages: List[str] = None, gpu: bool = False):
        if languages is None:
            # English model contains all standard Latin characters A-Z, 0-9 and runs 10x faster on CPU
            languages = ["en"]
        self.languages = languages
        self.gpu = gpu
        self.backend = resolve_ocr_backend()
        self._reader = None
        self._reader_lock = threading.Lock()

    def get_backend_name(self) -> str:
        return self.backend

    @property
    def reader(self):
        """Lazy-loads the EasyOCR Reader instance in a thread-safe singleton lock."""
        if self._reader is None:
            with self._reader_lock:
                if self._reader is None:
                    import os
                    import warnings
                    warnings.filterwarnings("ignore", category=UserWarning)
                    warnings.filterwarnings("ignore", category=FutureWarning)
                    os.environ["PYTHONIOENCODING"] = "utf-8"
                    os.environ["PYTHONUTF8"] = "1"
                    import easyocr
                    print("[OCR] Menginisialisasi EasyOCR Reader (CPU mode)...")
                    self._reader = easyocr.Reader(self.languages, gpu=self.gpu, verbose=False)
                    print("[OCR] EasyOCR Reader siap digunakan.")
        return self._reader

    def extract_text(self, image: np.ndarray, detail: int = 1) -> List[Any]:
        """
        Extracts text from an image (BGR or Grayscale).
        Uses Gemini Vision API when backend=='gemini' or EasyOCR locally.
        """
        if image is None or image.size == 0:
            return []

        if self.backend == "gemini":
            lines = extract_lines_with_gemini_vision(image, prompt_mode="ktm")
            if detail == 0:
                return lines
            return [([], ln, 0.96) for ln in lines]

        try:
            # mag_ratio=1.0 and batch_size=6 significantly accelerate CPU inference
            results = self.reader.readtext(
                image,
                detail=detail,
                mag_ratio=1.0,
                batch_size=6,
                text_threshold=0.35,
                low_text=0.25,
                paragraph=False
            )
            return results
        except ImportError:
            self.backend = "gemini"
            lines = extract_lines_with_gemini_vision(image, prompt_mode="ktm")
            return lines if detail == 0 else [([], ln, 0.96) for ln in lines]
        except Exception as e:
            print(f"[OCR] Error during text recognition: {e}")
            return []

    def extract_clean_lines(self, image: np.ndarray, min_conf: float = 0.08) -> Tuple[List[str], List[Any]]:
        """
        Convenience method returning filtered clean text lines above minimum confidence.
        
        Returns:
            (clean_text_lines, raw_detections)
        """
        detections = self.extract_text(image, detail=1)
        clean_lines = []
        for item in detections:
            # EasyOCR detail=1 returns (bbox, text, prob)
            if len(item) >= 3:
                bbox, text, prob = item[0], item[1], item[2]
                text_str = str(text).strip()
                if prob >= min_conf and len(text_str) > 0:
                    clean_lines.append(text_str)
            elif len(item) == 2:
                text_str = str(item[0]).strip()
                if len(text_str) > 0:
                    clean_lines.append(text_str)

        return clean_lines, detections
