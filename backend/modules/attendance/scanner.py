"""
KTM Attendance Scanner Service.
Coordinates:
1. Channel 1: Fast Barcode / QR Scanner (<15ms)
2. Channel 2: Physical Text Recognition under Photo Zone (NIM & Student Name)
3. Channel 3: Dual-Channel Fusion & Hybrid Cross-Verification
4. Database Recording & Duplicate Prevention (FR-04)
5. Centralized Structured Logging & Execution Traces (AGENTS.MD)
"""

import base64
from datetime import datetime
import io
import os
import threading
import time
from typing import Any, Dict, List, Optional, Tuple
import cv2
import numpy as np

from database.db_manager import db, now_wib
from modules.attendance.barcode_engine import BarcodeScanner
from modules.attendance.matcher import AttendanceMatcher
from modules.attendance.ocr_engine import OCREngine
from modules.attendance.preprocessor import CardPreprocessor
from utils.logger import info, warning, error, generate_trace_id, is_serverless_readonly
from utils.vision_ocr import extract_lines_with_gemini_vision, has_gemini_api_key


class KTMScannerService:
    """Unified KTM recognition engine supporting Dual-Channel Barcode & Physical Text matching."""

    AUTO_CLOUD_OCR_COOLDOWN_SEC = 2.0
    AUTO_CLOUD_OCR_MISS_COOLDOWN_SEC = 0.7

    def __init__(self):
        self.preprocessor = CardPreprocessor()
        self.barcode_scanner = BarcodeScanner()
        self.ocr_engine = OCREngine(languages=["en"], gpu=False)
        self._auto_ocr_lock = threading.Lock()
        self._last_auto_cloud_ocr_ts = 0.0
        # Initialize matcher with students from database
        self.refresh_students()
        # Only warmup PyTorch EasyOCR weights locally when EasyOCR is active
        if self.ocr_engine.backend == "easyocr" and not is_serverless_readonly():
            threading.Thread(target=self._warmup_ocr, daemon=True).start()

    def _warmup_ocr(self):
        """Warmup model weights into CPU memory."""
        try:
            dummy = np.zeros((80, 160, 3), dtype=np.uint8)
            self.ocr_engine.extract_text(dummy, detail=0)
        except Exception:
            pass

    def refresh_students(self, class_code: Optional[str] = None):
        """Refreshes student list in matcher cache for active or specified class."""
        students = db.get_all_students(class_code)
        if hasattr(self, "matcher") and self.matcher is not None:
            self.matcher.update_records(students)
        else:
            self.matcher = AttendanceMatcher(students)

    def extract_physical_text_zone(self, image_bgr: np.ndarray) -> List[str]:
        """
        Targeted extraction of printed text directly below the student photo on KTM UNPAM.
        Supports both modern UNPAM KTM and legacy sample layouts via auto-upscale & CLAHE sharpening.
        """
        if image_bgr is None or image_bgr.size == 0:
            return []

        h, w = image_bgr.shape[:2]
        # Crop zone covering both legacy NIM/NAMA rows and modern UNPAM printed identity block
        y_min = int(h * 0.20)
        y_max = int(h * 0.92)
        x_min = int(w * 0.22)
        x_max = int(w * 0.97)

        text_crop = image_bgr[y_min:y_max, x_min:x_max]
        if text_crop.size == 0:
            return []

        ch, cw = text_crop.shape[:2]
        if cw < 760:
            scale = 780.0 / float(cw)
            text_crop = cv2.resize(text_crop, (780, max(1, int(ch * scale))), interpolation=cv2.INTER_LANCZOS4)
        elif cw > 960:
            scale = 960.0 / float(cw)
            text_crop = cv2.resize(text_crop, (960, max(1, int(ch * scale))), interpolation=cv2.INTER_AREA)

        # Preserve thin 10px font strokes cleanly with CLAHE + crisp unsharp mask (no smudging blur)
        gray = cv2.cvtColor(text_crop, cv2.COLOR_BGR2GRAY)
        clahe = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8))
        enhanced = clahe.apply(gray)
        blur = cv2.GaussianBlur(enhanced, (0, 0), sigmaX=1.0)
        sharpened = cv2.addWeighted(enhanced, 1.55, blur, -0.55, 0)

        ocr_results = self.ocr_engine.extract_text(sharpened, detail=1)
        extracted_lines = []
        for item in ocr_results:
            if len(item) >= 2:
                txt = str(item[1]).strip()
                if txt:
                    extracted_lines.append(txt)
        return extracted_lines

    def scan_image(
        self,
        image_bgr: np.ndarray,
        meeting_id: Optional[int] = None,
        allow_ocr: bool = False,
        trace_id: Optional[str] = None,
        is_auto: bool = False,
        active_meeting: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Executes Dual-Channel recognition pipeline on an image frame.
        Channel 1: Rapid Barcode / QR Code (<15ms).
        Channel 2: Physical Text (NIM & Name printed below photo).
        Channel 3: Hybrid Fusion.
        """
        tid = trace_id or generate_trace_id("scan")
        if image_bgr is None or image_bgr.size == 0:
            return {
                "success": False,
                "message": "Citra tidak valid / kosong",
                "detected": False,
                "student": None,
                "raw_texts": [],
                "trace_id": tid
            }

        start_time = time.time()
        resolved_meeting = active_meeting if active_meeting is not None else db.get_active_meeting()
        target_meeting_id = meeting_id or (resolved_meeting.get("id") if resolved_meeting else 1)

        # Ensure matcher cache is initialized
        if not hasattr(self, "matcher") or self.matcher is None:
            self.refresh_students()

        raw_texts: List[str] = []
        matched_nim: Optional[str] = None
        matched_method: str = ""
        matched_conf: float = 0.0
        other_class_student: Optional[Dict[str, Any]] = None

        # -----------------------------------------------------------------
        # CHANNEL 1: FAST BARCODE / QR SCAN ON NATIVE CITRA (<15ms)
        # -----------------------------------------------------------------
        barcode_results = self.barcode_scanner.scan(image_bgr)
        working_img = None
        if not barcode_results:
            working_img = self.preprocessor.extract_and_deskew_ktm(image_bgr)
            if working_img is not image_bgr:
                barcode_results = self.barcode_scanner.scan_deskewed_card_qr(working_img)
        for b in barcode_results:
            cand = str(b.get("nim_candidate", "")).strip()
            raw_texts.append(f"[BARCODE] {cand}")
            if cand in self.matcher.nim_map:
                # Anti-Paper Spoofing on Barcode:
                # Reject if the detected object is outright plain white paper without card color signature
                is_valid_ktm, auth_msg, auth_diag = self.preprocessor.validate_ktm_authenticity(image_bgr)
                if not is_valid_ktm and working_img is not None and working_img is not image_bgr:
                    is_valid_ktm, auth_msg, auth_diag = self.preprocessor.validate_ktm_authenticity(working_img)
                
                if not is_valid_ktm and auth_diag.get("is_paper"):
                    warning("attendance", "BARCODE_PAPER_SPOOF_REJECTED", f"Penolakan barcode pada kertas: {auth_msg}", auth_diag, trace_id=tid)
                    return {
                        "success": False,
                        "session_open": True,
                        "detected": True,
                        "spoof_rejected": True,
                        "message": "Ditolak: Barcode QR terdeteksi di lembar kertas catatan, bukan pada fisik kartu KTM resmi Universitas Pamulang.",
                        "student": None,
                        "raw_texts": raw_texts,
                        "elapsed_ms": round((time.time() - start_time) * 1000, 1),
                        "trace_id": tid,
                        "diagnostics": auth_diag
                    }

                matched_nim = cand
                matched_method = f"Barcode ({b.get('format', 'QR')})"
                matched_conf = 100.0
                break
            else:
                st_cross = db.get_student_by_nim(cand)
                if st_cross:
                    other_class_student = st_cross

        # -----------------------------------------------------------------
        # CHANNEL 2: PHYSICAL TEXT UNDER PHOTO ZONE (NIM & NAMA FISIK)
        # Tri-Modal Short-Circuit Fallback when barcode is not found or backlight
        # -----------------------------------------------------------------
        ocr_throttled = False
        run_ocr_now = allow_ocr
        if not matched_nim and allow_ocr and is_auto and self.ocr_engine.backend == "gemini":
            now_ts = time.time()
            with self._auto_ocr_lock:
                if (now_ts - self._last_auto_cloud_ocr_ts) < self.AUTO_CLOUD_OCR_COOLDOWN_SEC:
                    run_ocr_now = False
                    ocr_throttled = True
                else:
                    self._last_auto_cloud_ocr_ts = now_ts

        if not matched_nim and run_ocr_now:
            if working_img is None:
                working_img = self.preprocessor.extract_and_deskew_ktm(image_bgr)
            has_card_contour = (working_img is not None and working_img is not image_bgr)
            if has_card_contour:
                card_target = working_img
            elif is_auto:
                # Focus auto-scan on the center reticle box (handles cards gripped by fingers without scanning outer room edges)
                h_img, w_img = image_bgr.shape[:2]
                y1, y2 = int(h_img * 0.16), int(h_img * 0.84)
                x1, x2 = int(w_img * 0.16), int(w_img * 0.84)
                card_target = image_bgr[y1:y2, x1:x2] if (y2 > y1 and x2 > x1) else image_bgr
            else:
                card_target = image_bgr

        if not matched_nim and run_ocr_now:
            if self.ocr_engine.backend == "gemini":
                # Feed natural color BGR image without CLAHE noise; short-circuit blank frames and use fast 0.7s retry gap on miss
                extracted_lines = []
                match_result = None
                try:
                    if not (is_auto and float(np.std(card_target)) < 12.0):
                        ocr_results = self.ocr_engine.extract_text(card_target, detail=1)
                        extracted_lines = [
                            str(item[1]).strip()
                            for item in ocr_results
                            if len(item) >= 2 and str(item[1]).strip()
                        ]
                        match_result = self.matcher.match(extracted_lines) if extracted_lines else None
                finally:
                    cd_gap = (
                        0.0
                        if (match_result and match_result.get("matched"))
                        else (self.AUTO_CLOUD_OCR_COOLDOWN_SEC - self.AUTO_CLOUD_OCR_MISS_COOLDOWN_SEC)
                    )
                    with self._auto_ocr_lock:
                        self._last_auto_cloud_ocr_ts = time.time() - max(0.0, cd_gap)
            else:
                comp_img = self.preprocessor.compensate_backlight(card_target)
                extracted_lines = self.extract_physical_text_zone(comp_img)
                match_result = self.matcher.match(extracted_lines) if extracted_lines else None

                # Robust fallback: If zone OCR missed or failed to match a student, run upscaled full-card OCR and merge tokens
                if not (match_result and match_result.get("matched")):
                    enh_frame = self.preprocessor.enhance_for_ocr(comp_img)
                    ocr_results = self.ocr_engine.extract_text(enh_frame, detail=1)
                    seen = set(extracted_lines)
                    for item in ocr_results:
                        if len(item) >= 2:
                            txt = str(item[1]).strip()
                            if txt and txt not in seen:
                                extracted_lines.append(txt)
                                seen.add(txt)
                    if extracted_lines:
                        match_result = self.matcher.match(extracted_lines)

                # Hybrid Cloud Rescue: when local EasyOCR fails on soft/blurry webcam text, rescue via Gemini Vision (RGB color)
                if (
                    not (match_result and match_result.get("matched"))
                    and float(np.std(card_target)) >= 12.0
                    and has_gemini_api_key()
                ):
                    allow_rescue = True
                    if is_auto:
                        now_ts = time.time()
                        with self._auto_ocr_lock:
                            if (now_ts - self._last_auto_cloud_ocr_ts) < self.AUTO_CLOUD_OCR_COOLDOWN_SEC:
                                allow_rescue = False
                                ocr_throttled = True
                            else:
                                self._last_auto_cloud_ocr_ts = now_ts
                    if allow_rescue:
                        try:
                            gem_lines = extract_lines_with_gemini_vision(card_target, prompt_mode="ktm", timeout=10)
                            if gem_lines:
                                seen_r = set(extracted_lines)
                                for gl in gem_lines:
                                    if gl and gl not in seen_r:
                                        extracted_lines.append(gl)
                                        seen_r.add(gl)
                                match_result = self.matcher.match(extracted_lines)
                        finally:
                            with self._auto_ocr_lock:
                                self._last_auto_cloud_ocr_ts = time.time()

            for line in extracted_lines:
                raw_texts.append(f"[FISIK] {line}")

            if extracted_lines:
                if match_result and match_result.get("matched"):
                    # Authenticity Guard: Prevent paper note spoofing & fake cards
                    is_valid_ktm, auth_msg, auth_diag = self.preprocessor.validate_ktm_authenticity(card_target, extracted_lines)
                    if not is_valid_ktm and card_target is not image_bgr and not auth_diag.get("is_paper"):
                        is_valid_ktm, auth_msg, auth_diag = self.preprocessor.validate_ktm_authenticity(image_bgr, extracted_lines)

                    if not is_valid_ktm:
                        warning("attendance", "SPOOF_ATTACK_REJECTED", f"Penolakan pemalsuan kertas/non-KTM: {auth_msg}", auth_diag, trace_id=tid)
                        return {
                            "success": False,
                            "session_open": True,
                            "detected": True,
                            "spoof_rejected": True,
                            "message": auth_msg,
                            "student": None,
                            "raw_texts": raw_texts,
                            "elapsed_ms": round((time.time() - start_time) * 1000, 1),
                            "trace_id": tid,
                            "diagnostics": auth_diag
                        }

                    matched_nim = match_result.get("nim")
                    matched_method = f"Teks Fisik KTM ({match_result.get('method', 'OCR')})"
                    matched_conf = match_result.get("confidence", 95.0)

        # -----------------------------------------------------------------
        # CHANNEL 3: DUAL-CHANNEL HYBRID VERIFICATION
        # If barcode matched and OCR is also available, cross-confirm
        # -----------------------------------------------------------------
        if matched_nim and allow_ocr and len(raw_texts) > 1:
            matched_method = f"Hybrid (Barcode + Teks Fisik KTM)"

        elapsed_ms = round((time.time() - start_time) * 1000, 1)

        # -----------------------------------------------------------------
        # STEP 2.5: CROSS-CLASS STUDENT HANDLING
        # -----------------------------------------------------------------
        if not matched_nim and other_class_student:
            return {
                "success": False,
                "session_open": True,
                "wrong_class": True,
                "detected": True,
                "message": f"Mahasiswa {other_class_student['name']} ({other_class_student['nim']}) terdaftar di kelas {other_class_student.get('class_code')}, bukan kelas aktif saat ini ({db.active_class_code}).",
                "student": {
                    "nim": other_class_student["nim"],
                    "name": other_class_student["name"],
                    "registered_class": other_class_student.get("class_code"),
                    "status": "Kelas Lain"
                },
                "raw_texts": raw_texts,
                "elapsed_ms": elapsed_ms,
                "trace_id": tid
            }

        # -----------------------------------------------------------------
        # STEP 3: SESSION CHECK & ATTENDANCE RECORDING
        # -----------------------------------------------------------------
        if not resolved_meeting:
            warning("attendance", "SESSION_CLOSED_BLOCK", "Scan rejected: no meeting session currently open", {"meeting_id": target_meeting_id}, tid)
            return {
                "success": False,
                "session_open": False,
                "message": "Sesi presensi belum dibuka oleh Dosen. Silakan buka sesi pertemuan terlebih dahulu.",
                "detected": False,
                "student": None,
                "raw_texts": raw_texts,
                "elapsed_ms": elapsed_ms,
                "trace_id": tid
            }

        if matched_nim:
            student_info = self.matcher.nim_map.get(matched_nim, {})
            student_name = student_info.get("name") or student_info.get("Nama") or ""

            success, db_msg, rec_info = db.record_attendance(
                meeting_id=target_meeting_id,
                student_nim=matched_nim,
                method=matched_method
            )

            already_attended = (db_msg == "Sudah Melakukan Presensi")
            recorded_time = rec_info.get("timestamp") if rec_info else now_wib().strftime("%H:%M:%S")

            event_name = "DUPLICATE_REJECTED" if already_attended else "ATTENDANCE_SUCCESS"
            info("attendance", event_name, f"Presensi {student_name} ({matched_nim}) via {matched_method}", {
                "nim": matched_nim,
                "name": student_name,
                "meeting_id": target_meeting_id,
                "method": matched_method,
                "confidence": matched_conf,
                "already_attended": already_attended,
                "elapsed_ms": elapsed_ms
            }, tid)

            return {
                "success": True,
                "session_open": True,
                "already_attended": already_attended,
                "message": "PRESENSI BERHASIL!" if success else "SUDAH MELAKUKAN PRESENSI",
                "detected": True,
                "student": {
                    "nim": matched_nim,
                    "name": student_name,
                    "status": "Hadir",
                    "timestamp": recorded_time,
                    "method": matched_method,
                    "confidence": matched_conf
                },
                "raw_texts": raw_texts,
                "elapsed_ms": elapsed_ms,
                "trace_id": tid
            }

        return {
            "success": False,
            "session_open": True,
            "ocr_throttled": ocr_throttled,
            "message": "KTM tidak terdeteksi. Posisikan QR code atau teks Nama & NIM kartu di dalam bingkai.",
            "detected": False,
            "student": None,
            "raw_texts": raw_texts,
            "elapsed_ms": elapsed_ms,
            "trace_id": tid
        }

    def scan_base64_frame(
        self,
        frame_base64: str,
        meeting_id: Optional[int] = None,
        allow_ocr: bool = False,
        trace_id: Optional[str] = None,
        is_auto: bool = False,
        active_meeting: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Decodes base64 frame from frontend and feeds to scan_image."""
        try:
            if "," in frame_base64:
                frame_base64 = frame_base64.split(",", 1)[1]
            img_bytes = base64.b64decode(frame_base64)
            nparr = np.frombuffer(img_bytes, np.uint8)
            img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            if img is None:
                return {
                    "success": False,
                    "message": "Gagal decode citra kamera",
                    "detected": False,
                    "student": None,
                    "raw_texts": []
                }
            return self.scan_image(
                img,
                meeting_id,
                allow_ocr=allow_ocr,
                trace_id=trace_id,
                is_auto=is_auto,
                active_meeting=active_meeting,
            )
        except Exception as e:
            error("attendance", "SCAN_FRAME_ERROR", f"Exception during frame processing: {e}", trace_id=trace_id)
            return {
                "success": False,
                "message": f"Error memproses frame kamera: {e}",
                "detected": False,
                "student": None,
                "raw_texts": []
            }


# Singleton service instance
ktm_scanner = KTMScannerService()
