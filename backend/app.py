import re
"""
ACAD Assistant - FastAPI Application Backend.
Academic AI Assistant for University Lecturers.
Implements:
1. Dashboard & Class Analytics (KPIs, Attendance trends, Heatmaps, Early Alerts)
2. Accessibility Scan Text to Speech (Document OCR + Web Speech)
3. AutoQuiz & Topic Mastery Detector (Difficulty Index P, Discrimination Index D, K-Means Clustering)
4. Chat AI Bot (RAG with Google Gemini)
5. Scan KTM Attendance (EasyOCR + ZXing Barcode + RapidFuzz + Anti-glare + Audio Feedback)
"""

import html as html_lib
import io
import json
import os
import time
import secrets
from typing import Any, Dict, List, Optional
import cv2
import numpy as np
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from database.db_manager import db, now_wib
from modules.accessibility.doc_ocr import doc_ocr
from modules.admin import (
    admin_router,
    bind_admin_runtime,
    extract_portal_token,
    get_portal_session,
    issue_portal_token,
    register_portal_session,
    require_admin_session,
    require_portal_session,
    revoke_portal_session,
)
from modules.attendance.scanner import ktm_scanner
from modules.chatbot.rag_engine import rag_engine
from modules.data_mining.psychometrics import PsychometricsEngine
from modules.tunnel.cloudflared_manager import tunnel_manager
from utils.logger import info, warning, error, debug, generate_trace_id
try:
    from utils.security import (
        MAX_UPLOAD_BYTES,
        enforce_rate_limit,
        get_client_ip,
        read_limited_upload,
        safe_error_detail,
    )
except ImportError:
    from backend.utils.security import (
        MAX_UPLOAD_BYTES,
        enforce_rate_limit,
        get_client_ip,
        read_limited_upload,
        safe_error_detail,
    )

# Initialize FastAPI app
app = FastAPI(
    title="ACAD Assistant API",
    description="Portal Akademik Dosen & Administrator Universitas Pamulang",
    version="1.0.0"
)
bind_admin_runtime(scanner=ktm_scanner, tunnel=tunnel_manager)
app.include_router(admin_router)

# Restrict CORS to explicit allowlist / local dev / Vercel preview & production domains
_env_origins = [o.strip() for o in os.environ.get("ACAD_ALLOWED_ORIGINS", "").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_env_origins,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$|^https://[a-zA-Z0-9-]+\.vercel\.app$",
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Portal-Token"],
)

@app.middleware("http")
async def audit_logging_middleware(request, call_next):
    """Universal Logging & Security Headers Middleware (AGENTS.MD)."""
    tid = generate_trace_id("req")
    start_time = time.time()
    path = request.url.path
    method = request.method
    is_asset = path.startswith("/static") or path == "/favicon.ico"

    try:
        response = await call_next(request)
        elapsed_ms = round((time.time() - start_time) * 1000, 2)
        if not is_asset:
            info("http", "REQUEST_COMPLETED", f"{method} {path} -> {response.status_code} ({elapsed_ms}ms)", {
                "method": method,
                "path": path,
                "status_code": response.status_code,
                "latency_ms": elapsed_ms
            }, tid)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(self), geolocation=(self), microphone=()")
        response.headers.setdefault("X-Permitted-Cross-Domain-Policies", "none")
        if is_asset or path == "/":
            response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
            response.headers["Pragma"] = "no-cache"
            response.headers["Expires"] = "0"
        return response
    except Exception as exc:
        elapsed_ms = round((time.time() - start_time) * 1000, 2)
        error("http", "UNHANDLED_EXCEPTION", f"{method} {path} threw exception: {exc}", {
            "method": method,
            "path": path,
            "latency_ms": elapsed_ms
        }, tid)
        raise exc

STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")
if not os.path.isdir(STATIC_DIR):
    try:
        os.makedirs(STATIC_DIR, exist_ok=True)
    except OSError:
        pass


# --- Pydantic Request Models ---
class ChatRequest(BaseModel):
    message: str
    history: Optional[List[Dict[str, str]]] = []

class GenerateQuizRequest(BaseModel):
    topic: str
    material_text: Optional[str] = ""
    meeting_id: Optional[int] = 8
    count: Optional[int] = 10
    quiz_type: Optional[str] = "mixed"
    pg_count: Optional[int] = 5
    essay_count: Optional[int] = 2

class UpdateMeetingRequest(BaseModel):
    topic: str = ""
    date_str: Optional[str] = None
    status: Optional[str] = None
    sub_cpmk: Optional[str] = None
    metode: Optional[str] = None
    ringkasan_materi: Optional[str] = None

class ManualQuizGradeRequest(BaseModel):
    meeting_id: int
    title: str
    scores: Dict[str, float]

class UpdateSyllabusMeetingRequest(BaseModel):
    sub_cpmk: Optional[str] = None
    metode: Optional[str] = None
    ringkasan_materi: Optional[str] = None
    indikator: Optional[str] = None
    status: Optional[str] = None

class LecturerRegisterRequest(BaseModel):
    nidn: str
    name: str
    title: Optional[str] = ""
    email: str
    password: str
    prodi: Optional[str] = "Teknik Informatika S-1"
    course_name: str
    class_code: str
    sks: Optional[int] = 2
class LecturerChangePasswordRequest(BaseModel):
    nidn: str
    old_password: str
    new_password: str
class LecturerLoginRequest(BaseModel):
    nidn_or_email: str
    password: str
class LecturerAvatarUpdateRequest(BaseModel):
    nidn: str
    avatar_url: Optional[str] = ""

class StudentQrAttendanceRequest(BaseModel):
    meeting_id: Optional[int] = None
    token: Optional[str] = None
    student_nim: str

class ManualAttendanceUpdateRequest(BaseModel):
    meeting_id: int
    student_nim: str
    status: str

class CreateQuizRequest(BaseModel):
    meeting_id: int
    title: str
    topic: str
    questions: List[Dict[str, Any]]
    quiz_type: Optional[str] = "pg"
    question_count: Optional[int] = None
    quiz_code: Optional[str] = None
    duration_minutes: Optional[int] = 30
    access_close_time: Optional[str] = None

class QuizLoginRequest(BaseModel):
    quiz_code: str
    student_nim: str
    device_info: Optional[str] = "Web Browser"
    session_token: Optional[str] = None
    session_pin: Optional[str] = None

class QuizPortalSubmitRequest(BaseModel):
    quiz_code: str
    student_nim: str
    session_token: str
    answers: Dict[str, str]
    duration_seconds: Optional[int] = None
    essay_photo_data: Optional[str] = None

class GradeEssayRequest(BaseModel):
    student_nim: str
    score_essay: float
    essay_feedback: Optional[str] = ""

class SubmitQuizRequest(BaseModel):
    student_nim: str
    answers: Dict[str, str]
    duration_seconds: Optional[int] = None

class ScanFrameRequest(BaseModel):
    frame_base64: str
    meeting_id: Optional[int] = None
    allow_ocr: Optional[bool] = False
    is_auto: Optional[bool] = False

class MarkNimRequest(BaseModel):
    nim: str
    meeting_id: Optional[int] = None
    method: Optional[str] = "Barcode (QR Code)"

class SelectClassRequest(BaseModel):
    class_code: str

class MeetingGpsConfigRequest(BaseModel):
    gps_required: bool = True
    gps_lat: Optional[float] = None
    gps_lng: Optional[float] = None
    gps_radius_m: int = 150
    gps_label: Optional[str] = ""

class ToggleMeetingQrRequest(BaseModel):
    qr_open: Optional[bool] = None


class ToggleAttendanceRequest(BaseModel):
    meeting_id: int
    student_nim: str
    status: str # 'Hadir', 'Belum Hadir', 'Izin', 'Sakit'


# ==========================================
# 0. MULTI-CLASS MANAGEMENT ENDPOINTS
# ==========================================

@app.get("/api/classes")
def get_classes(
    lecturer_nidn: Optional[str] = Query(default=None),
    session: Dict[str, Any] = Depends(require_portal_session),
):
    """Returns classes managed by the logged-in lecturer (or all classes for admin)."""
    filter_nidn: Optional[str] = None
    if str(session.get("role") or "lecturer").strip().lower() != "admin":
        filter_nidn = str(session.get("nidn") or "").strip() or None
    elif lecturer_nidn:
        filter_nidn = str(lecturer_nidn).strip() or None

    classes = db.get_all_classes(lecturer_nidn=filter_nidn)
    active_code = db.get_active_class_code()
    if classes and not any(c.get("class_code") == active_code for c in classes):
        preferred = next((c for c in classes if c.get("class_code") == "07TPLP003"), classes[0])
        active_code = preferred.get("class_code") or active_code
    return {"success": True, "classes": classes, "active_class_code": active_code}

@app.get("/api/classes/active", dependencies=[Depends(require_portal_session)])
def get_active_class():
    """Returns currently active class details."""
    active_class = db.get_class_by_code()
    return {"success": True, "class": active_class}

@app.post("/api/classes/select", dependencies=[Depends(require_portal_session)])
def select_active_class(req: SelectClassRequest):
    """Switches active class session, reloads student scanner cache and active meeting."""
    if db.is_postgres:
        from concurrent.futures import ThreadPoolExecutor

        with ThreadPoolExecutor(max_workers=3) as pool:
            f_cls = pool.submit(db.get_class_by_code, req.class_code)
            f_mtg = pool.submit(db.get_all_meetings, req.class_code)
            f_stu = pool.submit(db.get_all_students, req.class_code)
            active_class = f_cls.result()
            meetings = f_mtg.result()
            students = f_stu.result()
    else:
        active_class = db.get_class_by_code(req.class_code)
        meetings = db.get_all_meetings(req.class_code)
        students = db.get_all_students(req.class_code)

    if not active_class:
        raise HTTPException(status_code=404, detail="Kode kelas tidak ditemukan")

    db.active_class_code = req.class_code
    db.invalidate_active_meeting_cache()

    if hasattr(ktm_scanner, "matcher") and ktm_scanner.matcher is not None:
        ktm_scanner.matcher.update_records(students)
    else:
        from modules.attendance.matcher import AttendanceMatcher
        ktm_scanner.matcher = AttendanceMatcher(students)

    active_m = next((m for m in meetings if m.get("status") == "active"), None)
    student_count = len(students)

    return {
        "success": True,
        "message": f"Berhasil beralih ke {active_class.get('name', req.class_code)}",
        "class": active_class,
        "active_meeting": active_m,
        "meetings": meetings,
        "student_count": student_count
    }



# ==========================================
# CLOUDFLARE TUNNEL ENDPOINTS (FITUR OPSI 3)
# ==========================================

@app.get("/api/tunnel/status", dependencies=[Depends(require_admin_session)])
def get_tunnel_status_api():
    """Returns live Cloudflare Tunnel status, public HTTPS URL, and local LAN IP."""
    return {"success": True, "data": tunnel_manager.get_status()}

@app.post("/api/tunnel/start", dependencies=[Depends(require_admin_session)])
def start_tunnel_api():
    """Starts Cloudflare quick tunnel to expose port 8000 over a public HTTPS URL."""
    status = tunnel_manager.start_tunnel(port=8000, timeout=25.0)
    return {"success": True, "message": "Cloudflare Tunnel berhasil diaktifkan", "data": status}

@app.post("/api/tunnel/stop", dependencies=[Depends(require_admin_session)])
def stop_tunnel_api():
    """Terminates active Cloudflare quick tunnel."""
    status = tunnel_manager.stop_tunnel()
    return {"success": True, "message": "Cloudflare Tunnel dinonaktifkan", "data": status}


# ==========================================
# SUPABASE DATABASE STATUS ENDPOINT
# ==========================================

@app.get("/api/supabase/status", dependencies=[Depends(require_admin_session)])
def get_supabase_status_api():
    """Verifies live Supabase PostgreSQL connectivity and returns table summary for Admin."""
    from database.db_compat import resolve_supabase_dsn
    tables_order = [
        "courses", "classes", "lecturers", "students", "meetings",
        "attendance", "quizzes", "quiz_submissions",
        "quiz_active_sessions", "topic_mastery", "chat_messages"
    ]
    url = resolve_supabase_dsn()
    if not url:
        return {
            "success": False,
            "connected": False,
            "active_runtime_backend": db.backend,
            "message": "Basis data eksternal belum dikonfigurasi pada environment server."
        }
    try:
        import psycopg2
        conn = psycopg2.connect(url, connect_timeout=5)
        cur = conn.cursor()
        cur.execute("SELECT version();")
        version_str = cur.fetchone()[0].split(",")[0]

        table_stats = {}
        total_rows = 0
        for tbl in tables_order:
            try:
                cur.execute(f'SELECT count(*) FROM "{tbl}"')
                cnt = cur.fetchone()[0]
                table_stats[tbl] = cnt
                total_rows += cnt
            except Exception:
                conn.rollback()
                table_stats[tbl] = 0

        cur.close()
        conn.close()
        return {
            "success": True,
            "connected": True,
            "active_runtime_backend": db.backend,
            "server": version_str,
            "total_rows": total_rows,
            "tables": table_stats
        }
    except Exception:
        return {
            "success": False,
            "connected": False,
            "active_runtime_backend": db.backend,
            "error": "Koneksi ke basis data gagal diverifikasi."
        }



# 1. DASHBOARD & MONITORING ENDPOINTS (Fitur 1)
# ==========================================

@app.get("/api/dashboard", dependencies=[Depends(require_portal_session)])
def get_dashboard(include_students: bool = False):
    """Returns complete KPI cards, attendance trends, quiz mastery, and early alert banners."""
    try:
        data = PsychometricsEngine.get_dashboard_summary(include_clusters=include_students)
        active_m_id = data.pop("active_meeting_id", None)
        if not active_m_id:
            active_m = db.get_active_meeting()
            meetings_list = db.get_all_meetings()
            fallback_m_id = meetings_list[0].get("id", 1) if meetings_list else 1
            active_m_id = active_m.get("id") if active_m else fallback_m_id
        data["specific_meeting"] = db.get_meeting_detailed_stats(active_m_id)
        return {"success": True, "data": data}
    except Exception as e:
        raise HTTPException(status_code=500, detail=safe_error_detail(e))

@app.get("/api/course", dependencies=[Depends(require_portal_session)])
def get_course():
    """Returns course metadata and meetings list."""
    course = db.get_course_info()
    meetings = db.get_all_meetings()
    active_m = db.get_active_meeting()
    return {
        "success": True,
        "course": course,
        "meetings": meetings,
        "active_meeting": active_m
    }

@app.post("/api/meetings/{meeting_id}/set-active", dependencies=[Depends(require_portal_session)])
def set_active_meeting(meeting_id: int):
    """Sets a specific meeting session as currently active."""
    active = db.open_meeting_session(meeting_id)
    return {"success": active is not None, "active_meeting": active}

@app.post("/api/meetings/{meeting_id}/open", dependencies=[Depends(require_portal_session)])
def open_meeting(meeting_id: int):
    """Dosen membuka sesi presensi pertemuan tertentu."""
    active = db.open_meeting_session(meeting_id)
    return {"success": active is not None, "active_meeting": active, "message": f"Sesi Pertemuan {active.get('meeting_no', meeting_id)} berhasil dibuka."}

@app.post("/api/meetings/close-session", dependencies=[Depends(require_portal_session)])
def close_meeting():
    """Dosen menutup sesi presensi aktif."""
    success = db.close_meeting_session()
    return {"success": success, "active_meeting": None, "message": "Sesi presensi perkuliahan telah ditutup."}

@app.get("/api/meetings/active", dependencies=[Depends(require_portal_session)])
def get_current_active_meeting():
    """Mengambil status sesi perkuliahan aktif saat ini."""
    active = db.get_active_meeting()
    return {"success": True, "active_meeting": active, "is_open": active is not None}

@app.post("/api/meetings/{meeting_id}/update", dependencies=[Depends(require_portal_session)])
def update_meeting_api(meeting_id: int, req: UpdateMeetingRequest):
    """Lecturer inputs/updates topic, date, status, and summary for a meeting session."""
    updated = db.update_meeting(
        meeting_id=meeting_id,
        topic=req.topic,
        date_str=req.date_str,
        status=req.status,
        sub_cpmk=req.sub_cpmk,
        metode=req.metode,
        ringkasan_materi=req.ringkasan_materi
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Pertemuan tidak ditemukan")
    return {"success": True, "message": "Materi dan status pertemuan berhasil disimpan", "meeting": updated}

@app.post("/api/quizzes/manual-grade", dependencies=[Depends(require_portal_session)])
def save_manual_quiz_grades(req: ManualQuizGradeRequest):
    """Saves grades for a manual paper or dictated quiz conducted by lecturer."""
    result = db.input_manual_quiz(
        meeting_id=req.meeting_id,
        title=req.title,
        scores=req.scores
    )
    return {"success": True, "message": f"Nilai kuis manual untuk {result['submitted_count']} mahasiswa berhasil disimpan", "result": result}

@app.get("/api/export/attendance-excel", dependencies=[Depends(require_portal_session)])
def export_attendance_excel(class_code: Optional[str] = None):
    """Exports full semester attendance and quiz breakdown to official UNPAM Excel sheet."""
    try:
        from modules.export.excel_generator import generate_attendance_and_grades_excel
    except ImportError:
        from backend.modules.export.excel_generator import generate_attendance_and_grades_excel
    excel_stream = generate_attendance_and_grades_excel(class_code)
    cc = class_code or db.get_active_class_code()
    filename = f"Rekap_Presensi_Nilai_UNPAM_{cc}.xlsx"
    return StreamingResponse(
        excel_stream,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'}
    )


# ==========================================
# 2. STUDENTS & CLUSTERING ENDPOINTS
# ==========================================

@app.get("/api/students", dependencies=[Depends(require_portal_session)])
def get_students(meeting_no: Optional[int] = None):
    """Returns students in active class with cumulative stats or filtered by meeting_no."""
    clusters_info = PsychometricsEngine.get_student_risk_clusters()
    if meeting_no is None:
        return {"success": True, "data": clusters_info}

    cc = db.get_active_class_code()
    meetings = db.get_all_meetings(cc)
    target_m = next((m for m in meetings if int(m.get("meeting_no") or 0) == int(meeting_no)), None)
    if not target_m:
        raise HTTPException(status_code=404, detail=f"Pertemuan {meeting_no} tidak ditemukan pada kelas {cc}")

    m_id = int(target_m["id"])
    att_rows = db.get_meeting_attendance(m_id)
    att_by_nim = {str(r["nim"]): r for r in att_rows}

    with db._db_lock():
        conn = db.get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT id, quiz_code, title, topic, question_count, quiz_type
                FROM quizzes
                WHERE meeting_id = ?
                ORDER BY id DESC
                """,
                (m_id,),
            )
            meeting_quizzes = [dict(q) for q in cur.fetchall()]
            sub_by_nim: Dict[str, Dict[str, Any]] = {}
            if meeting_quizzes:
                q_ids = [int(q["id"]) for q in meeting_quizzes]
                q_map = {int(q["id"]): q for q in meeting_quizzes}
                placeholders = ",".join(["?"] * len(q_ids))
                cur.execute(
                    f"""
                    SELECT student_nim, quiz_id, score, submitted_at
                    FROM quiz_submissions
                    WHERE quiz_id IN ({placeholders})
                    ORDER BY id ASC
                    """,
                    tuple(q_ids),
                )
                for sr in cur.fetchall():
                    qm = q_map.get(int(sr["quiz_id"]), {})
                    sub_by_nim[str(sr["student_nim"])] = {
                        "score": round(float(sr["score"] or 0.0), 1),
                        "quiz_id": int(sr["quiz_id"]),
                        "quiz_code": qm.get("quiz_code") or f"QZ-{sr['quiz_id']}",
                        "quiz_title": qm.get("title") or "",
                        "submitted_at": sr["submitted_at"] or "",
                    }
        finally:
            conn.close()

    default_quiz = meeting_quizzes[0] if meeting_quizzes else None
    m_counts = {"hadir": 0, "izin": 0, "sakit": 0, "belum_hadir": 0, "quiz_submitted": 0, "quiz_pending": 0}
    for st in clusters_info.get("students", []):
        nim = str(st["nim"])
        att = att_by_nim.get(nim, {})
        att_status = att.get("status") or "Belum Hadir"
        if att_status == "Hadir":
            m_counts["hadir"] += 1
        elif att_status == "Izin":
            m_counts["izin"] += 1
        elif att_status == "Sakit":
            m_counts["sakit"] += 1
        else:
            m_counts["belum_hadir"] += 1

        sub = sub_by_nim.get(nim)
        st["meeting_attendance_status"] = att_status
        st["meeting_attendance_timestamp"] = att.get("timestamp") or ""
        st["meeting_attendance_method"] = att.get("method") or ""
        if default_quiz is None:
            st["meeting_quiz_score"] = None
            st["meeting_quiz_code"] = ""
            st["meeting_quiz_title"] = ""
            st["meeting_quiz_status"] = "Belum Ada Kuis"
        elif sub is not None:
            st["meeting_quiz_score"] = sub["score"]
            st["meeting_quiz_code"] = sub["quiz_code"]
            st["meeting_quiz_title"] = sub["quiz_title"]
            st["meeting_quiz_status"] = "Sudah Mengerjakan"
            m_counts["quiz_submitted"] += 1
        else:
            st["meeting_quiz_score"] = None
            st["meeting_quiz_code"] = default_quiz.get("quiz_code") or f"QZ-{default_quiz['id']}"
            st["meeting_quiz_title"] = default_quiz.get("title") or ""
            st["meeting_quiz_status"] = "Belum Mengerjakan"
            m_counts["quiz_pending"] += 1

    clusters_info["meeting_filter"] = {
        "class_code": cc,
        "meeting_no": int(meeting_no),
        "meeting_id": m_id,
        "topic": target_m.get("topic") or "",
        "date_str": target_m.get("date_str") or "",
        "status": target_m.get("status") or "",
        "quizzes": meeting_quizzes,
        "counts": m_counts,
    }
    return {"success": True, "data": clusters_info}


# ==========================================
# 3. SCAN KTM & PRESENSI ENDPOINTS (Fitur 5)
# ==========================================

@app.get("/api/attendance", dependencies=[Depends(require_portal_session)])
@app.get("/api/attendance/{meeting_id}", dependencies=[Depends(require_portal_session)])
def get_attendance(meeting_id: Optional[int] = None):
    """Returns current attendance status for all students in a meeting."""
    target_id = meeting_id
    if target_id is None:
        active_m = db.get_active_meeting() or (db.get_all_meetings() or [{"id": 1}])[0]
        target_id = active_m.get("id", 1)
    records = db.get_meeting_attendance(target_id)
    hadir_count = sum(1 for r in records if r["status"] == "Hadir")
    return {
        "success": True,
        "meeting_id": target_id,
        "hadir_count": hadir_count,
        "total_count": len(records),
        "attendance": records,
        "records": records
    }

@app.post("/api/attendance/scan-frame", dependencies=[Depends(require_portal_session)])
def scan_webcam_frame(req: ScanFrameRequest):
    """
    Receives base64 camera frame snapshot from browser.
    Fast path: Barcode (<15ms). Fallback: EasyOCR only if allow_ocr=True.
    Enforces active meeting session.
    """
    active_m = db.get_active_meeting()
    if not active_m:
        return {
            "success": True,
            "result": {
                "success": False,
                "session_open": False,
                "detected": False,
                "message": "Sesi presensi belum dibuka oleh Dosen. Silakan buka sesi pertemuan terlebih dahulu.",
                "student": None,
                "raw_texts": [],
                "elapsed_ms": 1.0
            }
        }
    result = ktm_scanner.scan_base64_frame(
        req.frame_base64,
        req.meeting_id or active_m.get("id"),
        allow_ocr=req.allow_ocr if req.allow_ocr is not None else True,
        is_auto=bool(req.is_auto),
        active_meeting=active_m,
    )
    return {"success": True, "result": result}

@app.post("/api/attendance/mark-nim", dependencies=[Depends(require_portal_session)])
def mark_attendance_by_nim(req: MarkNimRequest):
    """
    Direct ultra-fast attendance by NIM decoded directly by client-side BarcodeDetector or hardware scanner (<10ms).
    Enforces that lecturer has explicitly opened a meeting session.
    """
    active_m = db.get_active_meeting()
    if not active_m:
        return {
            "success": False,
            "session_open": False,
            "detected": False,
            "message": "Sesi presensi belum dibuka oleh Dosen. Silakan buka sesi pertemuan terlebih dahulu.",
            "student": None,
            "raw_texts": [f"[BARCODE NIM] {req.nim}"],
            "elapsed_ms": 1.0
        }
    target_id = req.meeting_id or active_m.get("id")
    
    digits = re.findall(r"\d{6,14}", req.nim)
    clean_nim = digits[0] if digits else req.nim.strip()

    if not hasattr(ktm_scanner, "matcher") or ktm_scanner.matcher is None:
        ktm_scanner.refresh_students()
    student = ktm_scanner.matcher.nim_map.get(clean_nim)

    if not student:
        other_st = db.get_student_by_nim(clean_nim)
        if other_st:
            return {
                "success": False,
                "detected": True,
                "wrong_class": True,
                "message": f"Mahasiswa {other_st['name']} ({clean_nim}) terdaftar di kelas {other_st.get('class_code')}, bukan kelas aktif saat ini ({db.active_class_code}).",
                "student": {
                    "nim": clean_nim,
                    "name": other_st["name"],
                    "registered_class": other_st.get("class_code"),
                    "status": "Kelas Lain"
                },
                "raw_texts": [f"[BARCODE NIM] {clean_nim}"],
                "elapsed_ms": 2.5
            }
        return {
            "success": False,
            "detected": False,
            "message": f"NIM {clean_nim} tidak terdaftar di sistem universitas.",
            "student": None,
            "raw_texts": [f"[BARCODE NIM] {clean_nim}"],
            "elapsed_ms": 1.0
        }

    student_name = student.get("Nama") or student.get("name") or "Mahasiswa"
    
    success, db_msg, rec_info = db.record_attendance(
        meeting_id=target_id,
        student_nim=clean_nim,
        method=req.method or "Barcode (QR Code)"
    )
    already_attended = (db_msg == "Sudah Melakukan Presensi")
    status_text = "Hadir" if (success or already_attended) else "Belum Hadir"
    recorded_time = rec_info.get("timestamp") if rec_info else now_wib().strftime("%H:%M:%S")
    
    info("attendance", "DUPLICATE_REJECTED" if already_attended else "ATTENDANCE_SUCCESS",
         f"Presensi {student_name} ({clean_nim}) via {req.method or 'Barcode (QR Code)'}", {
             "nim": clean_nim,
             "name": student_name,
             "meeting_id": target_id,
             "method": req.method or "Barcode (QR Code)",
             "already_attended": already_attended
         })

    return {
        "success": True,
        "detected": True,
        "already_attended": already_attended,
        "message": "PRESENSI BERHASIL!" if success else "SUDAH MELAKUKAN PRESENSI",
        "student": {
            "nim": clean_nim,
            "name": student_name,
            "status": status_text,
            "timestamp": recorded_time,
            "method": req.method or "Barcode (QR Code)",
            "confidence": 100.0
        },
        "raw_texts": [f"[BARCODE NIM] {clean_nim}"],
        "elapsed_ms": 2.5
    }

@app.post("/api/attendance/upload-image", dependencies=[Depends(require_portal_session)])
async def scan_uploaded_image(file: UploadFile = File(...), meeting_id: Optional[int] = Form(None)):
    """Uploads a KTM photo or test sample image."""
    try:
        contents = await read_limited_upload(file, MAX_UPLOAD_BYTES)
        nparr = np.frombuffer(contents, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if img is None:
            raise HTTPException(status_code=400, detail="Citra tidak dapat dibaca")
        result = ktm_scanner.scan_image(img, meeting_id, allow_ocr=True)
        return {"success": True, "result": result}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=safe_error_detail(e))

@app.post("/api/attendance/toggle", dependencies=[Depends(require_portal_session)])
def toggle_attendance(req: ToggleAttendanceRequest):
    """Manually toggles student attendance status."""
    success = db.toggle_manual_attendance(req.meeting_id, req.student_nim, req.status)
    return {"success": success}

class ResetStudentRequest(BaseModel):
    meeting_id: int
    student_nim: str

@app.post("/api/attendance/reset-student", dependencies=[Depends(require_portal_session)])
def reset_student_attendance(req: ResetStudentRequest):
    """Resets attendance for a specific student back to Tidak Hadir for re-testing."""
    success = db.reset_student_attendance(req.meeting_id, req.student_nim)
    return {"success": success, "message": f"Status {req.student_nim} berhasil direset"}

@app.post("/api/attendance/reset-meeting", dependencies=[Depends(require_portal_session)])
def reset_meeting_attendance(meeting_id: int = Query(...)):
    """Resets all attendance records in a meeting back to Tidak Hadir."""
    success = db.reset_meeting_attendance(meeting_id)
    return {"success": success, "message": f"Presensi pertemuan {meeting_id} berhasil direset"}

@app.get("/api/attendance/sample-scan/{sample_name}", dependencies=[Depends(require_portal_session)])
def scan_sample(sample_name: str, meeting_id: Optional[int] = None):
    """Utility endpoint to test built-in sample cards (e.g. sample_unpam_aditya.jpg)."""
    samples_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "data", "samples"))
    safe_name = os.path.basename(sample_name)
    if not safe_name or safe_name != sample_name:
        raise HTTPException(status_code=400, detail="Nama file sampel tidak valid")
    sample_path = os.path.abspath(os.path.join(samples_dir, safe_name))
    if not sample_path.startswith(samples_dir + os.sep):
        raise HTTPException(status_code=400, detail="Akses path sampel ditolak")
    if not os.path.exists(sample_path):
        raise HTTPException(status_code=404, detail="File sample tidak ditemukan")

    img = cv2.imread(sample_path)
    result = ktm_scanner.scan_image(img, meeting_id, allow_ocr=True)
    return {"success": True, "result": result}


# ==========================================
# 4. ACCESSIBILITY & TEXT-TO-SPEECH (Fitur 2)
# ==========================================

@app.post("/api/accessibility/ocr")
async def ocr_document(
    request: Request,
    file: UploadFile = File(...),
    session: Dict[str, Any] = Depends(require_portal_session),
):
    """
    Extracts text from uploaded PDF document or photo for Text-to-Speech reading.
    Supports Bahasa Indonesia and English.
    """
    enforce_rate_limit("ai_ocr", f"{session.get('nidn')}:{get_client_ip(request)}", limit=20, window_seconds=60)
    try:
        contents = await read_limited_upload(file, MAX_UPLOAD_BYTES)
        res = doc_ocr.extract_from_bytes(contents, file.filename or "file.pdf")
        return {"success": res.get("success", False), "data": res}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=safe_error_detail(e))


# ==========================================
# 5. AUTOQUIZ & DATA MINING (Fitur 3)
# ==========================================

@app.get("/api/quizzes", dependencies=[Depends(require_portal_session)])
def get_all_quizzes():
    """Returns all created quizzes with submission statistics."""
    quizzes = db.get_all_quizzes()
    return {"success": True, "quizzes": quizzes}

@app.get("/api/quizzes/history", dependencies=[Depends(require_portal_session)])
def get_quiz_history_api():
    """Returns history of all past and current quizzes with participant count and winners."""
    history = db.get_quiz_history()
    return {"success": True, "history": history, "count": len(history)}

@app.get("/api/quizzes/{quiz_id}", dependencies=[Depends(require_portal_session)])
def get_quiz_details(quiz_id: int):
    """Returns quiz questions and student submissions."""
    quiz = db.get_quiz_by_id(quiz_id)
    if not quiz:
        raise HTTPException(status_code=404, detail="Kuis tidak ditemukan")
    analysis = PsychometricsEngine.analyze_quiz(quiz_id)
    return {"success": True, "quiz": quiz, "analytics": analysis}

@app.post("/api/quizzes/generate")
def generate_quiz(
    req: GenerateQuizRequest,
    request: Request,
    session: Dict[str, Any] = Depends(require_portal_session),
):
    """
    Generates configurable quiz questions based on topic or material text with exact PG & Essay counts.
    """
    enforce_rate_limit("ai_quiz", f"{session.get('nidn')}:{get_client_ip(request)}", limit=20, window_seconds=60)
    try:
        questions = rag_engine.generate_quiz(
            topic=req.topic,
            content_text=req.material_text or "",
            count=req.count or 10,
            quiz_type=req.quiz_type or "mixed",
            pg_count=req.pg_count,
            essay_count=req.essay_count
        )
        return {"success": True, "questions": questions}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=safe_error_detail(e))

@app.post("/api/quizzes/extract-document-material", dependencies=[Depends(require_portal_session)])
async def extract_document_material(file: UploadFile = File(...)):
    """
    Extracts text and metadata from uploaded lecture document (PDF, PPTX, PPT, DOCX, DOC).
    Returns filename, topic guess, text snippet, word count, and slide/page count.
    """
    try:
        contents = await read_limited_upload(file, MAX_UPLOAD_BYTES)
        res = doc_ocr.extract_from_bytes(contents, file.filename or "materi.pdf")
        if not res.get("success", False) or not res.get("text", "").strip():
            raise HTTPException(status_code=400, detail=res.get("error") or "Tidak dapat mengekstrak teks materi dari berkas.")
        topic_guess = os.path.splitext(file.filename or "Materi Perkuliahan")[0]
        topic_guess = topic_guess.replace("_", " ").replace("-", " ")
        return {
            "success": True,
            "filename": file.filename,
            "topic": topic_guess,
            "material_text": res.get("text", ""),
            "word_count": res.get("word_count", 0),
            "page_count": res.get("page_count", 1),
            "source_type": res.get("source_type", "Dokumen")
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=safe_error_detail(e))

@app.post("/api/quizzes/generate-from-document")
@app.post("/api/quizzes/generate-from-pdf")
async def generate_quiz_from_document(
    request: Request,
    file: Optional[UploadFile] = File(None),
    files: List[UploadFile] = File(default=[]),
    meeting_id: int = Form(1),
    count: int = Form(10),
    quiz_type: str = Form("pg"),
    pg_count: Optional[int] = Form(None),
    essay_count: Optional[int] = Form(None),
    topic: Optional[str] = Form(None),
    session: Dict[str, Any] = Depends(require_portal_session),
):
    """
    Generates configurable quiz questions (1-50 items: PG, Essay, or Mixed) from up to 7 uploaded
    lecture documents (PDF, PPTX, PPT, DOCX, DOC, TXT, MD, or images) for regular quizzes or UTS/UAS.
    """
    enforce_rate_limit("ai_quiz_doc", f"{session.get('nidn')}:{get_client_ip(request)}", limit=15, window_seconds=60)
    uploaded_files = [
        uf for uf in (([file] if file else []) + list(files or []))
        if uf is not None and getattr(uf, "filename", None)
    ]
    if not uploaded_files:
        raise HTTPException(status_code=400, detail="Pilih minimal 1 berkas materi (PDF, PPTX, DOCX, dll.).")
    if len(uploaded_files) > 7:
        raise HTTPException(status_code=400, detail="Maksimal 7 berkas materi dapat diunggah sekaligus untuk pembuatan kuis/UTS/UAS.")

    extracted_segments = []
    filenames: List[str] = []
    total_words = 0
    total_pages = 0
    source_types = []

    try:
        per_file_cap = max(1200, 9600 // len(uploaded_files))
        for idx, uf in enumerate(uploaded_files, start=1):
            fname = uf.filename or f"modul_{idx}.pdf"
            contents = await read_limited_upload(uf, MAX_UPLOAD_BYTES)
            ocr_res = doc_ocr.extract_from_bytes(contents, fname)
            txt = str(ocr_res.get("text", "")).strip()
            if txt:
                filenames.append(fname)
                total_words += int(ocr_res.get("word_count", 0) or 0)
                total_pages += int(ocr_res.get("page_count", 1) or 1)
                st_label = ocr_res.get("source_type", "Dokumen")
                if st_label not in source_types:
                    source_types.append(st_label)
                extracted_segments.append(f"=== MODUL {idx}: {fname} ===\n{txt[:per_file_cap]}")

        if not extracted_segments:
            raise HTTPException(status_code=400, detail="Tidak dapat mengekstrak teks materi dari berkas yang diunggah.")

        material_text = "\n\n".join(extracted_segments)
        clean_custom_topic = (topic or "").strip()
        if clean_custom_topic:
            topic_guess = clean_custom_topic
        elif len(filenames) == 1:
            topic_guess = os.path.splitext(filenames[0])[0].replace("_", " ").replace("-", " ")
        else:
            first_stem = os.path.splitext(filenames[0])[0].replace("_", " ").replace("-", " ")
            topic_guess = f"Evaluasi Gabungan ({len(filenames)} Modul): {first_stem}"

        questions = rag_engine.generate_quiz(
            topic=topic_guess,
            content_text=material_text,
            count=count,
            quiz_type=quiz_type,
            pg_count=pg_count,
            essay_count=essay_count
        )
        return {
            "success": True,
            "filename": filenames[0],
            "filenames": filenames,
            "file_count": len(filenames),
            "topic": topic_guess,
            "word_count": total_words,
            "page_count": total_pages,
            "source_type": ", ".join(source_types) if source_types else "Dokumen",
            "count": len(questions),
            "quiz_type": quiz_type,
            "questions": questions
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=safe_error_detail(e))

@app.post("/api/quizzes/{quiz_id}/toggle-status", dependencies=[Depends(require_portal_session)])
def toggle_quiz_status_endpoint(quiz_id: int):
    """Toggles quiz active status (Master Kill-Switch Open / Close)."""
    quiz = db.toggle_quiz_status(quiz_id)
    if not quiz:
        raise HTTPException(status_code=404, detail=f"Kuis dengan ID {quiz_id} tidak ditemukan.")
    is_act = bool(quiz.get("is_active", 1))
    return {
        "success": True,
        "quiz_id": quiz_id,
        "is_active": is_act,
        "message": "Sesi kuis berhasil dibuka kembali" if is_act else "Sesi kuis berhasil ditutup (mahasiswa baru tidak bisa masuk)",
        "quiz": quiz
    }

class UpdateQuizRequest(BaseModel):
    title: str
    topic: str
    duration_minutes: Optional[int] = 30
    questions: Optional[List[Dict[str, Any]]] = None


@app.post("/api/quizzes/close-all", dependencies=[Depends(require_admin_session)])
def close_all_quizzes_endpoint():
    """Closes all currently active quizzes in the system."""
    closed_count = db.close_all_active_quizzes()
    return {
        "success": True,
        "closed_count": closed_count,
        "message": f"Berhasil menutup {closed_count} sesi kuis aktif."
    }


@app.put("/api/quizzes/{quiz_id}", dependencies=[Depends(require_portal_session)])
@app.post("/api/quizzes/{quiz_id}/update", dependencies=[Depends(require_portal_session)])
def update_quiz_endpoint(quiz_id: int, req: UpdateQuizRequest):
    """Updates quiz details/questions only when the quiz is closed (is_active == 0)."""
    ok, msg, updated = db.update_quiz(
        quiz_id=quiz_id,
        title=req.title,
        topic=req.topic,
        duration_minutes=req.duration_minutes or 30,
        questions=req.questions,
    )
    if not ok:
        status = 404 if "tidak ditemukan" in msg.lower() else 400
        raise HTTPException(status_code=status, detail=msg)
    return {"success": True, "message": msg, "quiz": updated}


@app.delete("/api/quizzes/{quiz_id}", dependencies=[Depends(require_portal_session)])
def delete_quiz_endpoint(quiz_id: int):
    """Deletes a closed quiz along with its submissions and sessions."""
    ok, msg = db.delete_quiz(quiz_id)
    if not ok:
        status = 404 if "tidak ditemukan" in msg.lower() else 400
        raise HTTPException(status_code=status, detail=msg)
    return {"success": True, "message": msg}

@app.post("/api/quizzes/create", dependencies=[Depends(require_portal_session)])
def create_quiz(req: CreateQuizRequest):
    """Saves approved quiz into database and generates unique shareable code."""
    result = db.create_quiz_advanced(
        meeting_id=req.meeting_id,
        title=req.title,
        topic=req.topic,
        questions=req.questions,
        quiz_type=req.quiz_type or "pg",
        question_count=req.question_count or len(req.questions),
        quiz_code=req.quiz_code,
        duration_minutes=req.duration_minutes or 30,
        access_close_time=req.access_close_time
    )
    return {
        "success": True,
        "quiz": result,
        "quiz_id": result["id"],
        "quiz_code": result["quiz_code"],
        "shareable_url": result["shareable_url"]
    }

@app.get("/quiz/{quiz_code}")
def serve_student_quiz_portal(quiz_code: str):
    """Serves student quiz portal single page application."""
    quiz_page = os.path.join(STATIC_DIR, "student_quiz.html")
    if os.path.exists(quiz_page):
        return FileResponse(quiz_page)
    raise HTTPException(status_code=404, detail="Halaman kuis tidak ditemukan")

@app.get("/api/quizzes/code/{quiz_code}")
def get_quiz_by_code(quiz_code: str):
    """Returns public quiz metadata (never exposes PIN, submissions, or answer keys prior to login)."""
    quiz = db.get_quiz_by_code(quiz_code)
    if not quiz:
        raise HTTPException(status_code=404, detail="Kuis tidak ditemukan")
    safe_quiz = {
        "id": quiz.get("id"),
        "quiz_code": quiz.get("quiz_code"),
        "title": quiz.get("title"),
        "topic": quiz.get("topic"),
        "quiz_type": quiz.get("quiz_type"),
        "question_count": quiz.get("question_count") or len(quiz.get("questions") or []),
        "duration_minutes": quiz.get("duration_minutes"),
        "is_active": quiz.get("is_active"),
        "meeting_id": quiz.get("meeting_id"),
    }
    return {"success": True, "quiz": safe_quiz}


@app.get("/api/quizzes/{quiz_code}/verify-nim/{nim}")
def verify_student_nim_api(quiz_code: str, nim: str, request: Request):
    """Instantly resolves student name and class for Kahoot-style identity confirmation."""
    enforce_rate_limit("quiz_verify", get_client_ip(request), limit=30, window_seconds=60)
    clean_nim = str(nim).strip()
    student = db.get_student_by_nim(clean_nim)
    if not student:
        raise HTTPException(status_code=404, detail="NIM tidak terdaftar pada sistem akademik")
    return {
        "success": True,
        "student": {
            "nim": student["nim"],
            "name": student["name"],
            "class_code": student.get("class_code", "07TPLP003"),
            "prodi": "Teknik Informatika S1"
        }
    }

@app.post("/api/quizzes/portal/login")
def student_quiz_login(req: QuizLoginRequest, request: Request):
    """Student login by NIM with Anti-Joki Concurrency Session Lock."""
    enforce_rate_limit("quiz_login", get_client_ip(request), limit=15, window_seconds=60)
    success, message, session_data = db.start_quiz_session(
        quiz_code=req.quiz_code,
        student_nim=req.student_nim,
        device_info=req.device_info,
        client_session_token=req.session_token,
        session_pin=req.session_pin
    )
    if not success:
        return {"success": False, "message": message, "session": session_data}

    # Hide answer keys from student questions
    quiz = db.get_quiz_by_code(req.quiz_code)
    safe_questions = []
    if quiz and quiz.get("questions"):
        for q in quiz["questions"]:
            sq = dict(q)
            sq.pop("correct", None)
            sq.pop("explanation", None)
            sq.pop("rubric", None)
            safe_questions.append(sq)

    session_data["questions"] = safe_questions
    return {"success": True, "message": message, "session": session_data}

@app.post("/api/quizzes/portal/submit")
def student_quiz_submit(req: QuizPortalSubmitRequest, request: Request):
    """Submits answers, grades PG instantly + optional text Essay or stores compressed paper-essay photo."""
    enforce_rate_limit("quiz_submit", get_client_ip(request), limit=20, window_seconds=60)
    quiz = db.get_quiz_by_code(req.quiz_code)
    if not quiz:
        raise HTTPException(status_code=404, detail="Kuis tidak ditemukan")

    if req.essay_photo_data:
        if len(req.essay_photo_data) > 900_000:
            raise HTTPException(status_code=400, detail="Ukuran foto lembar jawaban terlalu besar (maks. ~650 KB setelah kompresi).")
        if not req.essay_photo_data.startswith("data:image/"):
            raise HTTPException(status_code=400, detail="Format foto lembar jawaban harus berupa data URL gambar yang valid.")

    questions = quiz.get("questions", [])
    essay_scores = {}
    essay_feedbacks = {}

    for q in questions:
        if q.get("type") == "essay":
            qid_str = str(q["id"])
            user_ans = str(req.answers.get(qid_str, "") or "").strip()
            if user_ans:
                grade_res = rag_engine.grade_essay(q["question"], q.get("rubric", ""), user_ans)
                essay_scores[qid_str] = grade_res.get("score", 0.0)
                essay_feedbacks[qid_str] = grade_res.get("feedback", "")

    success, message, result = db.submit_student_quiz(
        quiz_code=req.quiz_code,
        student_nim=req.student_nim,
        session_token=req.session_token,
        answers=req.answers,
        essay_scores=essay_scores or None,
        essay_feedbacks=essay_feedbacks or None,
        duration_seconds=req.duration_seconds,
        essay_photo_data=req.essay_photo_data,
    )
    if not success:
        return {"success": False, "message": message}
    return {"success": True, "message": message, "result": result}


@app.get("/api/quizzes/{quiz_id_or_code}/submission-photo/{student_nim}", dependencies=[Depends(require_portal_session)])
def get_quiz_submission_photo(quiz_id_or_code: str, student_nim: str):
    """Returns stored compressed paper-essay photo and current grade for a student submission."""
    data = db.get_quiz_submission_photo(quiz_id_or_code, student_nim)
    if not data:
        raise HTTPException(status_code=404, detail="Data pengumpulan kuis mahasiswa tidak ditemukan")
    return {"success": True, "submission": data}


@app.post("/api/quizzes/{quiz_id_or_code}/grade-essay", dependencies=[Depends(require_portal_session)])
def grade_student_essay_endpoint(quiz_id_or_code: str, req: GradeEssayRequest):
    """Saves manual lecturer essay score (0-100) and recalculates final submission score."""
    ok, msg, res = db.grade_student_essay(
        quiz_id_or_code=quiz_id_or_code,
        student_nim=req.student_nim,
        score_essay=req.score_essay,
        essay_feedback=req.essay_feedback or "",
    )
    if not ok:
        raise HTTPException(status_code=404, detail=msg)
    return {"success": True, "message": msg, "result": res}

@app.get("/api/quizzes/code/{quiz_code}/submissions", dependencies=[Depends(require_portal_session)])
def get_quiz_submissions_leaderboard(quiz_code: str):
    """Returns live student submissions for lecturer monitoring."""
    quiz = db.get_quiz_by_code(quiz_code)
    if not quiz:
        raise HTTPException(status_code=404, detail="Kuis tidak ditemukan")
    return {
        "success": True,
        "quiz_code": quiz["quiz_code"],
        "title": quiz["title"],
        "topic": quiz["topic"],
        "submissions": quiz.get("submissions", []),
        "submission_count": len(quiz.get("submissions", []))
    }


@app.get("/api/quizzes/code/{quiz_code}/leaderboard-detail")
@app.get("/api/quizzes/{quiz_code}/leaderboard-detail")
def get_quiz_leaderboard_detail_api(quiz_code: str):
    """Returns full leaderboard ranking plus pending students list for the dedicated leaderboard page."""
    data = db.get_quiz_leaderboard_and_status(quiz_code)
    if not data:
        raise HTTPException(status_code=404, detail="Kuis tidak ditemukan")
    return {"success": True, **data}


@app.get("/quiz/{quiz_code}/leaderboard-page")
def serve_quiz_leaderboard_page(quiz_code: str):
    """Serves dedicated standalone leaderboard & completion status page (anti-clutter separate page)."""
    lb_page = os.path.join(STATIC_DIR, "quiz_leaderboard.html")
    if os.path.exists(lb_page):
        return FileResponse(lb_page)
    raise HTTPException(status_code=404, detail="Halaman leaderboard kuis tidak ditemukan")

@app.post("/api/quizzes/{quiz_id}/submit", dependencies=[Depends(require_portal_session)])
def submit_quiz_answer(quiz_id: int, req: SubmitQuizRequest):
    """Records an individual student submission."""
    try:
        score, correct_count, total = db.submit_quiz_answer(
            quiz_id=quiz_id,
            student_nim=req.student_nim,
            answers=req.answers,
            duration_seconds=req.duration_seconds,
        )
        return {
            "success": True,
            "score": score,
            "correct_count": correct_count,
            "total_questions": total
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=safe_error_detail(e, "Gagal menyimpan jawaban kuis."))

@app.post("/api/quizzes/{quiz_id}/simulate-class", dependencies=[Depends(require_portal_session)])
def simulate_class_quiz_responses(quiz_id: int, pass_rate: float = Query(0.75, ge=0.2, le=0.98)):
    """
    Simulates responses from students in the quiz's class with realistic durations and PG/Essay scores.
    """
    import random
    quiz = db.get_quiz_by_id(quiz_id)
    if not quiz:
        raise HTTPException(status_code=404, detail="Kuis tidak ditemukan")

    mtg = db.get_meeting(int(quiz.get("meeting_id") or 1))
    cls_cc = mtg.get("class_code") if mtg else db.get_active_class_code()
    students = db.get_all_students(cls_cc)
    questions = quiz.get("questions", [])

    for idx, st in enumerate(students):
        answers = {}
        for q_idx, q in enumerate(questions, start=1):
            qid_str = str(q.get("id") or q_idx)
            prob = pass_rate
            if idx < 10:
                prob = min(0.96, prob + 0.20)
            elif idx > 22:
                prob = max(0.20, prob - 0.25)

            if q.get("type") == "essay":
                answers[qid_str] = "Pembahasan terstruktur sesuai materi pertemuan perkuliahan." if (random.random() < prob) else "Singkat."
                continue

            corr = str(q.get("correct") or q.get("correct_answer") or "A").strip().upper()
            if random.random() < prob:
                chosen = corr
            else:
                wrong_opts = [o[0] for o in q.get("options", []) if o and o[0].upper() != corr]
                chosen = random.choice(wrong_opts) if wrong_opts else "D"
            answers[qid_str] = chosen

        sim_duration = random.randint(115, 540)
        db.submit_quiz_answer(quiz_id, st["nim"], answers, duration_seconds=sim_duration)

    # Return updated analytics
    analysis = PsychometricsEngine.analyze_quiz(quiz_id)
    return {"success": True, "message": f"Berhasil mensimulasikan {len(students)} respons mahasiswa", "analytics": analysis}


# ==========================================
# 6. CHAT AI BOT ENDPOINTS (Fitur 4)
# ==========================================

@app.post("/api/chat")
def chat_ai(
    req: ChatRequest,
    request: Request,
    session: Dict[str, Any] = Depends(require_portal_session),
):
    """
    Conversational AI grounded in read-only class tools via Gemini.
    """
    enforce_rate_limit("ai_chat", f"{session.get('nidn')}:{get_client_ip(request)}", limit=20, window_seconds=60)
    clean_msg = str(req.message or "").strip()
    if not clean_msg:
        raise HTTPException(status_code=400, detail="Pertanyaan tidak boleh kosong.")
    if len(clean_msg) > 4000:
        raise HTTPException(status_code=400, detail="Panjang pesan maksimal 4000 karakter.")
    bounded_history = (req.history or [])[-20:]
    try:
        reply = rag_engine.chat(clean_msg, bounded_history)
        meta = getattr(rag_engine, "last_chat_meta", {}) or {}
        return {
            "success": True,
            "reply": reply,
            "model_used": meta.get("model"),
            "tools_used": meta.get("tools_used", []),
            "read_only": True,
            # Audio cue text stripped of markdown for smooth browser TTS speech
            "speech_text": reply.replace("*", "").replace("#", "").replace("`", "")
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=safe_error_detail(e, "Layanan Asisten AI sedang sibuk. Silakan coba lagi."))


# ==========================================
# 7. STATIC FILES & FRONTEND SERVING
# ==========================================

@app.get("/favicon.ico", include_in_schema=False)
def serve_favicon():
    """Serves the UNPAM emblem as favicon.ico fallback across all browser tabs."""
    icon_file = os.path.join(STATIC_DIR, "images", "Logo_Unpam-removebg-preview.png")
    if os.path.exists(icon_file):
        return FileResponse(icon_file, media_type="image/png")
    raise HTTPException(status_code=404, detail="Favicon tidak ditemukan")

@app.get("/")
def serve_index():
    index_file = os.path.join(STATIC_DIR, "index.html")
    if os.path.exists(index_file):
        return FileResponse(index_file, headers={"Cache-Control": "no-cache, no-store, must-revalidate", "Pragma": "no-cache", "Expires": "0"})
    return JSONResponse({
        "status": "online",
        "message": "ACAD Assistant API is running! Frontend is initializing."
    })

# Mount remaining static assets
if os.path.isdir(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

ASSETS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets")
if os.path.exists(ASSETS_DIR):
    app.mount("/assets", StaticFiles(directory=ASSETS_DIR), name="assets")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)

# ==========================================
# LECTURER AUTHENTICATION & MULTI-DOSEN
# ==========================================


# ==========================================
# SILABUS & RPS PERKULIAHAN (FITUR 4)
# ==========================================

@app.get("/api/syllabus", dependencies=[Depends(require_portal_session)])
def get_syllabus_api(class_code: str = Query("07TPLP003")):
    """Returns complete RPS matrix, learning outcomes (CPL), and curriculum progress."""
    data = db.get_syllabus_rps(class_code)
    return {"success": True, "data": data}

@app.post("/api/syllabus/{meeting_id}/update", dependencies=[Depends(require_portal_session)])
def update_syllabus_meeting_api(meeting_id: int, req: UpdateSyllabusMeetingRequest):
    """Updates RPS data or session status for a specific meeting."""
    updated = db.update_syllabus_meeting(
        meeting_id=meeting_id,
        sub_cpmk=req.sub_cpmk,
        metode=req.metode,
        ringkasan_materi=req.ringkasan_materi,
        indikator=req.indikator,
        status=req.status,
    )
    if not updated:
        return {"success": False, "message": "Tidak ada data yang diperbarui"}
    return {"success": True, "message": f"Silabus Pertemuan ID {meeting_id} berhasil diperbarui"}

@app.get("/api/auth/lecturers", dependencies=[Depends(require_portal_session)])
def get_lecturers_list():
    """Returns registered UNPAM lecturers."""
    lecturers = db.get_all_lecturers()
    return {"success": True, "lecturers": lecturers}

@app.post("/api/auth/lecturer/register", dependencies=[Depends(require_admin_session)])
def register_lecturer_api(req: LecturerRegisterRequest):
    """Registers a new lecturer and creates their custom course workspace (Admin only)."""
    res = db.register_lecturer(
        nidn=req.nidn,
        name=req.name,
        title=req.title or f"Dosen {req.course_name}",
        email=req.email,
        password=req.password,
        prodi=req.prodi or "Teknik Informatika S-1",
        course_name=req.course_name,
        class_code=req.class_code,
        sks=req.sks or 2
    )
    if not res.get("success"):
        raise HTTPException(status_code=400, detail=res.get("message"))
    lect = db.authenticate_lecturer(req.nidn, req.password)
    prefix = "ADMIN" if (lect and lect.get("role") == "admin") else "LECT"
    if lect:
        token = issue_portal_token(lect)
        lect["token"] = token
    else:
        token = f"{prefix}-{secrets.token_hex(16)}"
    return {"success": True, "message": res.get("message"), "lecturer": lect, "token": token}

@app.post("/api/auth/lecturer/change-password")
def change_password_api(
    req: LecturerChangePasswordRequest,
    session: Dict[str, Any] = Depends(require_portal_session),
):
    """Changes password for an authenticated lecturer or portal account (anti-IDOR enforced)."""
    if session.get("role") != "admin" and str(session.get("nidn") or "").strip().lower() != str(req.nidn or "").strip().lower():
        raise HTTPException(status_code=403, detail="Akses ditolak: Anda hanya dapat mengubah kata sandi akun sendiri.")
    res = db.change_lecturer_password(req.nidn, req.old_password, req.new_password)
    if not res.get("success"):
        raise HTTPException(status_code=400, detail=res.get("message"))
    return {"success": True, "message": res.get("message")}

@app.post("/api/auth/lecturer/login")
@app.post("/api/auth/login")
def lecturer_login(req: LecturerLoginRequest, request: Request):
    """Authenticates lecturer or admin account and returns assigned classes, role, and session token."""
    enforce_rate_limit("portal_login", get_client_ip(request), limit=12, window_seconds=60)
    lect = db.authenticate_lecturer(req.nidn_or_email, req.password)
    if not lect:
        raise HTTPException(status_code=401, detail="NIDN/Username/Email atau Kata sandi salah.")
    role = str(lect.get("role") or "lecturer").strip().lower()
    lect["role"] = role
    token = issue_portal_token(lect)
    lect["token"] = token
    return {"success": True, "lecturer": lect, "token": token, "role": role}

@app.post("/api/auth/logout")
def portal_logout(
    authorization: Optional[str] = Header(default=None),
    x_portal_token: Optional[str] = Header(default=None, alias="X-Portal-Token"),
):
    """Revokes active portal session token on logout."""
    token = extract_portal_token(authorization=authorization, x_portal_token=x_portal_token)
    revoked = revoke_portal_session(token) if token else False
    return {"success": True, "revoked": revoked}

@app.get("/api/auth/session")
def get_portal_session_status(
    authorization: Optional[str] = Header(default=None),
    x_portal_token: Optional[str] = Header(default=None, alias="X-Portal-Token"),
):
    """Verifies whether the supplied portal session token is currently active."""
    token = extract_portal_token(authorization=authorization, x_portal_token=x_portal_token)
    session = get_portal_session(token)
    if not session:
        raise HTTPException(status_code=401, detail="Sesi portal tidak ditemukan atau telah berakhir.")
    return {"success": True, "session": session}
@app.get("/api/auth/lecturer/classes/{nidn}")
def get_lecturer_classes_api(nidn: str, session: Dict[str, Any] = Depends(require_portal_session)):
    """Returns classes taught by the specific lecturer (anti-IDOR enforced)."""
    if session.get("role") != "admin" and str(session.get("nidn") or "").strip().lower() != str(nidn or "").strip().lower():
        raise HTTPException(status_code=403, detail="Akses ditolak: Tidak dapat mengakses jadwal kelas akun lain.")
    classes = db.get_classes_by_lecturer(nidn)
    return {"success": True, "classes": classes}

@app.get("/api/lecturers", dependencies=[Depends(require_portal_session)])
def list_lecturers_api():
    """Returns public profile metadata for registered UNPAM lecturers (excluding passwords)."""
    return {"success": True, "lecturers": db.get_all_lecturers()}

@app.post("/api/lecturers/avatar")
def update_lecturer_avatar_api(
    req: LecturerAvatarUpdateRequest,
    session: Dict[str, Any] = Depends(require_portal_session),
):
    """Updates or resets a lecturer's circular/square profile photo (anti-IDOR enforced)."""
    if session.get("role") != "admin" and str(session.get("nidn") or "").strip().lower() != str(req.nidn or "").strip().lower():
        raise HTTPException(status_code=403, detail="Akses ditolak: Tidak dapat mengubah foto profil akun lain.")
    res = db.update_lecturer_avatar(req.nidn, req.avatar_url or "")
    if not res.get("success"):
        status_code = 404 if "tidak ditemukan" in res.get("message", "").lower() else 400
        raise HTTPException(status_code=status_code, detail=res.get("message"))
    return res

@app.get("/api/meetings/{meeting_id}/detailed-stats", dependencies=[Depends(require_portal_session)])
def get_meeting_detailed_stats_api(meeting_id: int):
    """Returns detailed statistics for a specific meeting session."""
    stats = db.get_meeting_detailed_stats(meeting_id)
    if not stats:
        raise HTTPException(status_code=404, detail="Pertemuan tidak ditemukan")
    return {"success": True, "data": stats}

# ==========================================
# QUIZ LEADERBOARD & GAME HISTORY
# ==========================================

@app.get("/api/quizzes/{quiz_id}/leaderboard", dependencies=[Depends(require_portal_session)])
def get_quiz_leaderboard_api(quiz_id: int):
    """Returns ranked student leaderboard sorted by highest score and fastest duration."""
    leaderboard = db.get_quiz_leaderboard(quiz_id)
    return {"success": True, "quiz_id": quiz_id, "leaderboard": leaderboard, "count": len(leaderboard)}



# ==========================================
# BARCODE PERTEMUAN & PRESENSI MANDIRI / MANUAL
# ==========================================

@app.get("/api/attendance/meeting-qr/{meeting_id}", dependencies=[Depends(require_portal_session)])
def get_meeting_qr_api(meeting_id: int, request: Request):
    """Generates unique Barcode / QR token for students to scan during lecture."""
    m = db.get_meeting(meeting_id) if hasattr(db, "get_meeting") else None
    if m:
        m_no = m.get("meeting_no", meeting_id)
        d_str = str(m.get("date_str") or "20261027").replace("-", "")
        cls = m.get("class_code") or db.active_class_code
        token = f"UNPAM-{cls}-P{m_no}-{d_str}"
    else:
        token = db.get_meeting_qr_token(meeting_id)
    if tunnel_manager.is_active and tunnel_manager.public_url:
        base_url = tunnel_manager.public_url.rstrip("/")
    else:
        xf_proto = (request.headers.get("x-forwarded-proto") or "").split(",")[0].strip()
        xf_host = (request.headers.get("x-forwarded-host") or request.headers.get("host") or "").split(",")[0].strip()
        if xf_host:
            scheme = xf_proto or request.url.scheme or "https"
            base_url = f"{scheme}://{xf_host}".rstrip("/")
        else:
            base_url = str(request.base_url).rstrip("/")
    gps_req_val = m.get("gps_required") if m else 1
    qr_open_val = m.get("qr_open") if m else 0
    is_qr_open = bool(int(qr_open_val or 0))
    return {
        "success": True,
        "meeting_id": meeting_id,
        "meeting_no": m["meeting_no"] if m else meeting_id,
        "topic": (m.get("topic") or "") if m else "",
        "class_code": (m.get("class_code") or db.active_class_code) if m else db.active_class_code,
        "status": m["status"] if m else "active",
        "qr_open": is_qr_open,
        "qr_token": token if is_qr_open else "",
        "scan_url": f"{base_url}/attendance/scan/{token}" if is_qr_open else "",
        "is_tunnel_active": tunnel_manager.is_active,
        "public_url": tunnel_manager.public_url,
        "gps_required": True if gps_req_val is None else bool(gps_req_val),
        "gps_lat": m.get("gps_lat") if m else None,
        "gps_lng": m.get("gps_lng") if m else None,
        "gps_radius_m": int(m.get("gps_radius_m") or 150) if m else 150,
        "gps_label": (m.get("gps_label") or "") if m else "",
    }


@app.post("/api/attendance/meeting-qr/{meeting_id}/toggle", dependencies=[Depends(require_portal_session)])
def toggle_meeting_qr_open(meeting_id: int, req: Optional[ToggleMeetingQrRequest] = None):
    """Opens or closes QR barcode self-attendance for a specific meeting session."""
    m = db.get_meeting(meeting_id)
    if not m:
        raise HTTPException(status_code=404, detail="Sesi pertemuan tidak ditemukan.")
    target_state = req.qr_open if req is not None else None
    updated = db.set_meeting_qr_open(meeting_id, qr_open=target_state)
    if not updated:
        raise HTTPException(status_code=404, detail="Gagal memperbarui status barcode pertemuan.")
    qr_open_val = updated.get("qr_open")
    is_open = bool(int(qr_open_val or 0))
    info("attendance", "MEETING_QR_TOGGLED", f"Barcode QR pertemuan {meeting_id} diubah ke {'OPEN' if is_open else 'CLOSED'}", {
        "meeting_id": meeting_id,
        "class_code": updated.get("class_code"),
        "meeting_no": updated.get("meeting_no"),
        "qr_open": is_open,
    })
    return {
        "success": True,
        "meeting_id": meeting_id,
        "qr_open": is_open,
        "meeting": updated,
        "message": f"Barcode QR Pertemuan {updated.get('meeting_no', '')} {'dibuka' if is_open else 'ditutup'}.",
    }


@app.post("/api/attendance/meeting-gps/{meeting_id}", dependencies=[Depends(require_portal_session)])
def update_meeting_gps_geofence(meeting_id: int, req: MeetingGpsConfigRequest):
    """Sets or clears mandatory GPS geofence coordinates & radius for a meeting session."""
    m = db.get_meeting(meeting_id)
    if not m:
        raise HTTPException(status_code=404, detail="Sesi pertemuan tidak ditemukan.")
    if (req.gps_lat is None) != (req.gps_lng is None):
        raise HTTPException(status_code=400, detail="Latitude dan Longitude harus diisi berpasangan.")
    if req.gps_lat is not None and req.gps_lng is not None:
        if not (-90.0 <= float(req.gps_lat) <= 90.0) or not (-180.0 <= float(req.gps_lng) <= 180.0):
            raise HTTPException(status_code=400, detail="Koordinat GPS di luar rentang valid (-90..90, -180..180).")
    updated = db.set_meeting_gps_geofence(
        meeting_id=meeting_id,
        gps_required=bool(req.gps_required),
        gps_lat=float(req.gps_lat) if req.gps_lat is not None else None,
        gps_lng=float(req.gps_lng) if req.gps_lng is not None else None,
        gps_radius_m=req.gps_radius_m,
        gps_label=req.gps_label or "",
    )
    info("attendance", "MEETING_GPS_UPDATED", f"Geofence GPS pertemuan {meeting_id} diperbarui", {
        "meeting_id": meeting_id,
        "gps_required": bool(req.gps_required),
        "has_coords": req.gps_lat is not None,
        "gps_radius_m": updated.get("gps_radius_m") if updated else req.gps_radius_m,
    })
    return {"success": True, "meeting": updated}


@app.post("/api/attendance/student-verify-upload")
async def student_verify_upload(
    request: Request,
    token: str = Form(...),
    student_nim: str = Form(...),
    ktm_file: UploadFile = File(...),
    student_lat: Optional[float] = Form(None),
    student_lng: Optional[float] = Form(None),
    gps_accuracy_m: Optional[float] = Form(None),
    capture_source: Optional[str] = Form(""),
):
    """
    Validates student mobile self-attendance with strict anti-joki cross-verification:
    1. Verifies token is valid for the currently active meeting session.
    2. Validates student registration in the matching class.
    3. Enforces mandatory device GPS and Haversine geofence radius when enabled.
    4. Analyzes uploaded/captured physical KTM image (QR / Barcode / Natural RGB Gemini OCR).
    5. Cross-verifies input NIM matches the physical KTM photo & validates card authenticity.
    """
    enforce_rate_limit("student_att", get_client_ip(request), limit=25, window_seconds=60)
    clean_nim = str(student_nim).strip()
    clean_token = str(token).strip()

    if not clean_nim or len(clean_nim) < 10 or not clean_nim.isdigit():
        raise HTTPException(status_code=400, detail="NIM harus berupa 10-12 digit angka valid.")

    # 1. Parse class & meeting from token: e.g. UNPAM-07TPLP003-P1-20260908
    token_cc, meeting_no = db.parse_meeting_qr_token(clean_token)
    active_m = db.get_active_meeting(token_cc) if token_cc else db.get_active_meeting()
    if not active_m:
        raise HTTPException(status_code=400, detail="Tidak ada sesi perkuliahan yang sedang aktif dibuka oleh dosen.")

    active_m_id = active_m["id"]
    active_m_no = active_m["meeting_no"]
    active_cc = active_m.get("class_code") or token_cc or db.active_class_code

    # Verify meeting session matches
    if meeting_no is not None and meeting_no != active_m_no:
        raise HTTPException(
            status_code=400,
            detail=f"Barcode ini khusus untuk Pertemuan {meeting_no} dan sudah kedaluwarsa! Sesi yang aktif saat ini adalah Pertemuan {active_m_no}."
        )

    # Verify QR Open/Closed status for this meeting
    qr_open_val = active_m.get("qr_open")
    if not bool(int(qr_open_val or 0)):
        raise HTTPException(
            status_code=400,
            detail=f"Barcode QR Pertemuan {active_m_no} ({active_cc}) sedang ditutup oleh dosen."
        )

    # 2. Check student existence & class cohort isolation
    cls_info = db.get_class_by_code(active_cc) if active_cc else None
    expected_cohort = (cls_info.get("cohort_code") if cls_info else None) or db._derive_cohort_from_code(active_cc)
    display_cc = (cls_info.get("display_code") if cls_info else None) or expected_cohort
    st = db.get_student_by_nim(clean_nim)
    if not st or (expected_cohort and st.get("class_code") and st.get("class_code") != expected_cohort):
        raise HTTPException(status_code=400, detail=f"NIM {clean_nim} tidak terdaftar pada kelas perkuliahan {display_cc}.")

    # 3. GPS Geofence Validation (Anti-Titip Absen)
    gps_req_raw = active_m.get("gps_required")
    gps_required = True if gps_req_raw is None else bool(gps_req_raw)
    class_lat = active_m.get("gps_lat")
    class_lng = active_m.get("gps_lng")
    radius_m = int(active_m.get("gps_radius_m") or 150)
    distance_m: Optional[float] = None

    if (student_lat is None) != (student_lng is None):
        raise HTTPException(status_code=400, detail="Koordinat GPS mahasiswa tidak lengkap.")
    if student_lat is not None and student_lng is not None:
        if not (-90.0 <= float(student_lat) <= 90.0) or not (-180.0 <= float(student_lng) <= 180.0):
            raise HTTPException(status_code=400, detail="Koordinat GPS mahasiswa tidak valid.")
        if class_lat is not None and class_lng is not None:
            distance_m = db.haversine_distance_meters(
                float(student_lat), float(student_lng), float(class_lat), float(class_lng)
            )

    if gps_required:
        if student_lat is None or student_lng is None:
            raise HTTPException(
                status_code=400,
                detail="Lokasi GPS wajib diaktifkan! Izinkan akses lokasi pada browser HP Anda untuk mencegah titip absen."
            )
        if distance_m is not None and distance_m > float(radius_m):
            warning("attendance", "GPS_GEOFENCE_REJECTED", f"Penolakan presensi luar radius ({round(distance_m)} m > {radius_m} m)", {
                "nim": clean_nim,
                "meeting_id": active_m_id,
                "distance_m": round(distance_m, 1),
                "radius_m": radius_m,
            })
            raise HTTPException(
                status_code=400,
                detail=f"Pencegahan Titip Absen (Luar Area): Posisi GPS Anda berjarak {round(distance_m)} m dari ruang kelas (batas maksimal {radius_m} m)."
            )

    # 4. Check duplicate attendance
    conn = db.get_connection()
    cur = conn.cursor()
    cur.execute("SELECT status, timestamp, method FROM attendance WHERE meeting_id = ? AND student_nim = ?", (active_m_id, clean_nim))
    existing = cur.fetchone()
    conn.close()

    if existing and existing["status"] == "Hadir":
        return {
            "success": True,
            "already_present": True,
            "message": f"Anda sudah tercatat Hadir pada pertemuan ini (Pukul {existing['timestamp']}).",
            "student": {
                "nim": clean_nim,
                "name": st["name"],
                "timestamp": existing["timestamp"],
                "method": existing["method"] or "Foto KTM + Input NIM"
            },
            "gps": {
                "verified": bool(student_lat is not None),
                "distance_m": round(distance_m, 1) if distance_m is not None else None,
                "radius_m": radius_m,
                "accuracy_m": round(float(gps_accuracy_m), 1) if gps_accuracy_m is not None else None,
            }
        }

    # 5. Decode uploaded image & normalize oversized phone photos cleanly
    try:
        contents = await read_limited_upload(ktm_file, MAX_UPLOAD_BYTES)
        nparr = np.frombuffer(contents, np.uint8)
        img_bgr = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if img_bgr is None or img_bgr.size == 0:
            raise HTTPException(status_code=400, detail="Format berkas foto tidak valid atau rusak.")
        ih, iw = img_bgr.shape[:2]
        max_dim = max(ih, iw)
        if max_dim > 1280:
            sc = 1280.0 / float(max_dim)
            img_bgr = cv2.resize(img_bgr, (max(1, int(iw * sc)), max(1, int(ih * sc))), interpolation=cv2.INTER_AREA)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Gagal memproses berkas foto: {str(e)}")

    # 6. Dual-channel scan & cross-verification (Natural RGB Gemini Vision + Barcode QR)
    if not hasattr(ktm_scanner, "matcher") or ktm_scanner.matcher is None:
        ktm_scanner.refresh_students()

    detected_nims = set()
    barcode_results = ktm_scanner.barcode_scanner.scan(img_bgr)
    working_img = None
    if not barcode_results:
        working_img = ktm_scanner.preprocessor.extract_and_deskew_ktm(img_bgr)
        if working_img is not img_bgr:
            barcode_results = ktm_scanner.barcode_scanner.scan_deskewed_card_qr(working_img)

    for b in barcode_results:
        cand = str(b.get("nim_candidate", "")).strip()
        if cand:
            detected_nims.add(cand)

    card_target = working_img if (working_img is not None and working_img is not img_bgr) else img_bgr
    raw_texts: List[str] = []
    if not detected_nims:
        if ktm_scanner.ocr_engine.backend == "gemini":
            ocr_res = ktm_scanner.ocr_engine.extract_text(card_target, detail=1)
            raw_texts = [str(it[1]).strip() for it in ocr_res if len(it) >= 2 and str(it[1]).strip()]
        else:
            comp_img = ktm_scanner.preprocessor.compensate_backlight(card_target)
            raw_texts = ktm_scanner.extract_physical_text_zone(comp_img)
            if not raw_texts:
                enh_img = ktm_scanner.preprocessor.enhance_for_ocr(comp_img)
                raw_texts, _ = ktm_scanner.ocr_engine.extract_clean_lines(enh_img)
        for cand in ktm_scanner.matcher.extract_candidate_numbers(raw_texts):
            detected_nims.add(cand)

    # Cross-Verification Decision
    match_confirmed = False
    base_method = "Foto KTM + Input NIM"

    if clean_nim in detected_nims:
        match_confirmed = True
        base_method = "Barcode QR KTM" if barcode_results else "Foto KTM OCR"
    else:
        for cand in detected_nims:
            if cand != clean_nim and len(cand) >= 10:
                raise HTTPException(
                    status_code=400,
                    detail=f"Pencegahan Joki: Foto KTM terdeteksi milik NIM {cand}, tidak cocok dengan NIM yang Anda ketik ({clean_nim})!"
                )

        if raw_texts and st.get("name"):
            name_lower = st["name"].lower()
            from rapidfuzz import fuzz
            for line in raw_texts:
                if fuzz.partial_ratio(name_lower, line.lower()) >= 78:
                    match_confirmed = True
                    base_method = "Foto KTM OCR"
                    break

    if not match_confirmed:
        raise HTTPException(
            status_code=400,
            detail="Foto KTM tidak terdeteksi atau terlalu buram. Pastikan memotret kartu KTM fisik secara tegak, terang, dan QR Code/NIM terlihat jelas."
        )

    # 6.5 Physical Card Authenticity Guard (Anti-Paper Spoofing & Fake Card Guard)
    is_valid_ktm, auth_msg, auth_diag = ktm_scanner.preprocessor.validate_ktm_authenticity(card_target, raw_texts)
    if not is_valid_ktm and card_target is not img_bgr and not auth_diag.get("is_paper"):
        is_valid_ktm, auth_msg, auth_diag = ktm_scanner.preprocessor.validate_ktm_authenticity(img_bgr, raw_texts)
    if not is_valid_ktm:
        raise HTTPException(
            status_code=400,
            detail=f"Pencegahan Pemalsuan: {auth_msg} Pastikan Anda memotret kartu fisik KTM resmi Universitas Pamulang, bukan kertas catatan atau kartu lain."
        )

    if distance_m is not None:
        verified_method = f"{base_method} + GPS ({round(distance_m)} m)"
    elif student_lat is not None:
        verified_method = f"{base_method} + GPS Aktif"
    else:
        verified_method = base_method

    # 7. Record Attendance
    success, msg, student_data = db.record_attendance(active_m_id, clean_nim, method=verified_method)
    if not success and msg != "Sudah Melakukan Presensi":
        raise HTTPException(status_code=400, detail=msg)

    info("attendance", "MOBILE_QR_KTM_GPS_VERIFIED", f"Presensi mobile {clean_nim} ({st['name']}) via {verified_method}", {
        "nim": clean_nim,
        "meeting_id": active_m_id,
        "distance_m": round(distance_m, 1) if distance_m is not None else None,
        "accuracy_m": round(float(gps_accuracy_m), 1) if gps_accuracy_m is not None else None,
        "capture_source": capture_source or "upload",
    })

    return {
        "success": True,
        "message": "Presensi berhasil diverifikasi!",
        "student": student_data or {
            "nim": clean_nim,
            "name": st["name"],
            "timestamp": now_wib().strftime("%H:%M:%S"),
            "method": verified_method
        },
        "gps": {
            "verified": bool(student_lat is not None),
            "distance_m": round(distance_m, 1) if distance_m is not None else None,
            "radius_m": radius_m,
            "accuracy_m": round(float(gps_accuracy_m), 1) if gps_accuracy_m is not None else None,
        }
    }

@app.post("/api/attendance/student-scan", dependencies=[Depends(require_portal_session)])
def student_qr_attendance(req: StudentQrAttendanceRequest):
    """Records attendance when authenticated lecturer scans meeting fallback (protected against unauth bypass)."""
    m_id = req.meeting_id
    if not m_id:
        active_m = db.get_active_meeting()
        m_id = active_m.get("id") if active_m else 8
    success, msg, st_data = db.record_student_qr_attendance(m_id, req.student_nim)
    if not success and msg != "Sudah Melakukan Presensi":
        raise HTTPException(status_code=400, detail=msg)
    return {"success": True, "message": msg, "student": st_data}

@app.post("/api/attendance/manual-update", dependencies=[Depends(require_portal_session)])
def manual_attendance_update(req: ManualAttendanceUpdateRequest):
    """Lecturer directly marks student status (Hadir or Tidak Hadir)."""
    normalized = "Hadir" if str(req.status).strip() == "Hadir" else "Tidak Hadir"
    ok = db.toggle_manual_attendance(req.meeting_id, req.student_nim, normalized)
    return {"success": ok, "message": f"Status presensi berhasil diubah ke {normalized}"}

@app.get("/attendance/scan/{token}", response_class=HTMLResponse)
def student_scan_page(token: str):
    """Student mobile self-attendance portal upon scanning classroom projector QR."""
    token_cc, _ = db.parse_meeting_qr_token(token)
    target_m = db.get_meeting_by_token(token)
    active_m = db.get_active_meeting(token_cc) if token_cc else db.get_active_meeting()
    m_info = target_m or active_m

    m_class = (m_info.get("class_code") if m_info else None) or token_cc or db.active_class_code
    cls_info = db.get_class_by_code(m_class)
    m_display = (cls_info.get("display_code") if cls_info else None) or db._derive_cohort_from_code(m_class)
    course_name = (cls_info.get("course_name") if cls_info else None) or "Manajemen Proyek Informatika"
    m_no = m_info.get("meeting_no", 1) if m_info else 1
    m_topic = (m_info.get("topic") or "").strip() if m_info else ""
    if not m_topic:
        m_topic = "Sesi Perkuliahan Aktif"
    m_date = m_info.get("date_str", "-") if m_info else "-"
    session_open = bool(active_m and m_info and active_m.get("id") == m_info.get("id"))

    gps_src = active_m if session_open else m_info
    gps_req_val = gps_src.get("gps_required") if gps_src else 1
    qr_open_val = gps_src.get("qr_open") if gps_src else 0
    qr_open = bool(int(qr_open_val or 0))
    portal_cfg = {
        "token": token,
        "class_code": m_display,
        "course_name": course_name,
        "meeting_no": m_no,
        "topic": m_topic,
        "date_str": m_date,
        "session_open": session_open,
        "qr_open": qr_open,
        "gps_required": True if gps_req_val is None else bool(gps_req_val),
        "gps_lat": gps_src.get("gps_lat") if gps_src else None,
        "gps_lng": gps_src.get("gps_lng") if gps_src else None,
        "gps_radius_m": int(gps_src.get("gps_radius_m") or 150) if gps_src else 150,
        "gps_label": (gps_src.get("gps_label") or "") if gps_src else "",
    }
    cfg_json = json.dumps(portal_cfg).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")

    template_path = os.path.join(os.path.dirname(__file__), "static", "student_scan.html")
    if os.path.exists(template_path):
        with open(template_path, "r", encoding="utf-8") as f:
            html = f.read()
        html = html.replace("__TOKEN__", html_lib.escape(token, quote=True))
        html = html.replace("__MEETING_NO__", html_lib.escape(str(m_no), quote=True))
        html = html.replace("__TOPIC__", html_lib.escape(m_topic, quote=True))
        html = html.replace("__DATE__", html_lib.escape(str(m_date), quote=True))
        html = html.replace("__CLASS_CODE__", html_lib.escape(str(m_display), quote=True))
        html = html.replace("__COURSE_NAME__", html_lib.escape(str(course_name), quote=True))
        html = html.replace("__PORTAL_CONFIG_JSON__", cfg_json)
        return html
    return "<h3>Portal Presensi Mahasiswa Tidak Ditemukan</h3>"
