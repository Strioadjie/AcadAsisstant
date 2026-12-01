"""Admin Control Console REST API router protected by strict RBAC."""

import json
import os
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from database.db_manager import db
from modules.admin.session_store import require_admin_session
from utils.logger import JSONL_LOG_PATH, get_logger_status, info

router = APIRouter(
    prefix="/api/admin",
    tags=["admin"],
    dependencies=[Depends(require_admin_session)],
)

_runtime_refs: Dict[str, Any] = {
    "scanner": None,
    "tunnel": None,
}


def bind_admin_runtime(scanner: Any = None, tunnel: Any = None) -> None:
    """Attaches live app singletons without introducing circular imports."""
    if scanner is not None:
        _runtime_refs["scanner"] = scanner
    if tunnel is not None:
        _runtime_refs["tunnel"] = tunnel


class AdminCreateLecturerRequest(BaseModel):
    nidn: str
    name: str
    title: Optional[str] = ""
    email: Optional[str] = ""
    password: str
    prodi: Optional[str] = "Teknik Informatika S-1"
    role: Optional[str] = "lecturer"
    course_name: Optional[str] = ""
    class_code: Optional[str] = ""
    sks: Optional[int] = 2
    assigned_class_codes: Optional[List[str]] = None


class AdminUpdateLecturerRequest(BaseModel):
    name: Optional[str] = None
    title: Optional[str] = None
    email: Optional[str] = None
    prodi: Optional[str] = None
    role: Optional[str] = None
    new_password: Optional[str] = None
    assigned_class_codes: Optional[List[str]] = None


class AdminBulkSemesterRequest(BaseModel):
    academic_year: str
    semester: Optional[int] = None
    class_codes: Optional[List[str]] = None


class AdminClassStudentItem(BaseModel):
    nim: str
    name: str


class AdminClassStudentsUpsertRequest(BaseModel):
    students: List[AdminClassStudentItem]


class AdminClassUpsertRequest(BaseModel):
    class_code: str
    course_name: str
    prodi: Optional[str] = "Teknik Informatika S-1"
    semester: Optional[int] = 7
    academic_year: Optional[str] = "2026/2027 Ganjil"
    schedule: Optional[str] = "Kamis, 07:30 - 09:10 WIB"
    room: Optional[str] = "Ruang 412 (Kampus Viktor)"
    sks: Optional[int] = 2
    lecturer_nidn: Optional[str] = ""


class AdminQuizToggleRequest(BaseModel):
    is_active: Optional[bool] = None


def _sanitize_log_meta(meta: Any) -> Any:
    """Masks sensitive keys in audit metadata before rendering in Admin UI."""
    if not isinstance(meta, dict):
        return meta
    sensitive_tokens = ("password", "token", "secret", "api_key", "dsn")
    cleaned = {}
    for k, v in meta.items():
        low_k = str(k).lower()
        if any(st in low_k for st in sensitive_tokens):
            cleaned[k] = "***REDACTED***"
        else:
            cleaned[k] = v
    return cleaned


def _read_tail_jsonl_logs(limit: int = 30) -> List[Dict[str, Any]]:
    """Reads up to `limit` latest entries from execution_traces.jsonl safely."""
    safe_limit = max(1, min(100, int(limit or 30)))
    if not os.path.exists(JSONL_LOG_PATH):
        return []
    entries: List[Dict[str, Any]] = []
    try:
        with open(JSONL_LOG_PATH, "rb") as f:
            f.seek(0, os.SEEK_END)
            file_size = f.tell()
            read_bytes = min(file_size, 65536)
            f.seek(max(0, file_size - read_bytes), os.SEEK_SET)
            raw_chunk = f.read().decode("utf-8", errors="ignore")
        lines = [ln.strip() for ln in raw_chunk.splitlines() if ln.strip()]
        for ln in reversed(lines[-safe_limit:]):
            try:
                parsed = json.loads(ln)
                parsed["meta"] = _sanitize_log_meta(parsed.get("meta"))
                entries.append(parsed)
            except ValueError:
                continue
    except OSError:
        return []
    return entries


def _refresh_scanner_students(class_code: Optional[str] = None) -> int:
    """Reloads active class students into live scanner matcher when changed by admin."""
    scanner = _runtime_refs.get("scanner")
    target_cc = class_code or db.get_active_class_code()
    students = db.get_all_students(target_cc)
    if scanner is not None and hasattr(scanner, "matcher") and scanner.matcher is not None:
        scanner.matcher.update_records(students)
    return len(students)


@router.get("/overview")
def admin_overview(admin_session: Dict[str, Any] = Depends(require_admin_session)):
    """Returns global platform overview metrics and infrastructure status for admin."""
    overview = db.admin_get_overview()
    tunnel_mgr = _runtime_refs.get("tunnel")
    tunnel_status = tunnel_mgr.get_status() if tunnel_mgr is not None and hasattr(tunnel_mgr, "get_status") else {}
    return {
        "success": True,
        "actor": {"nidn": admin_session.get("nidn"), "name": admin_session.get("name"), "role": admin_session.get("role")},
        "overview": overview,
        "logger": get_logger_status(),
        "tunnel": {
            "active": bool(tunnel_status.get("active")),
            "public_url": tunnel_status.get("public_url") or "",
        },
    }


@router.get("/lecturers")
def admin_list_lecturers():
    """Lists all portal accounts (lecturers and admins) with assigned classes, excluding passwords."""
    accounts = db.get_all_lecturers(include_admin=True)
    return {"success": True, "lecturers": accounts, "count": len(accounts)}


@router.post("/lecturers")
def admin_create_lecturer(req: AdminCreateLecturerRequest, admin_session: Dict[str, Any] = Depends(require_admin_session)):
    """Creates a new lecturer or admin account and optionally assigns/creates classes."""
    clean_nidn = str(req.nidn or "").strip()
    resolved_email = str(req.email or "").strip() or f"{clean_nidn.lower()}@unpam.ac.id"
    res = db.register_lecturer(
        nidn=clean_nidn,
        name=req.name,
        title=req.title or "",
        email=resolved_email,
        password=req.password,
        prodi=req.prodi or "Teknik Informatika S-1",
        course_name=req.course_name or "",
        class_code=req.class_code or "",
        sks=req.sks or 2,
        role=req.role or "lecturer",
    )
    if not res.get("success"):
        raise HTTPException(status_code=400, detail=res.get("message", "Gagal membuat akun dosen."))

    created_nidn = res.get("nidn") or clean_nidn
    if req.assigned_class_codes is not None:
        codes_to_assign = list(req.assigned_class_codes)
        if req.class_code and str(req.class_code).strip():
            codes_to_assign.append(str(req.class_code).strip().upper())
        db.admin_set_lecturer_classes(created_nidn, codes_to_assign)

    created = db.get_lecturer_by_nidn(created_nidn)
    info("admin", "ADMIN_CREATE_ACCOUNT", f"Admin '{admin_session.get('nidn')}' membuat akun '{created_nidn}' (role={res.get('role')}).")
    return {"success": True, "message": res.get("message"), "lecturer": created}


@router.put("/lecturers/{nidn}")
def admin_edit_lecturer(nidn: str, req: AdminUpdateLecturerRequest, admin_session: Dict[str, Any] = Depends(require_admin_session)):
    """Updates any lecturer account metadata, role, class access, or resets password directly."""
    res = db.admin_update_lecturer(
        target_nidn=nidn,
        name=req.name,
        title=req.title,
        email=req.email,
        prodi=req.prodi,
        role=req.role,
        new_password=req.new_password,
    )
    if not res.get("success"):
        msg = res.get("message", "Gagal memperbarui akun dosen.")
        status_code = 404 if "tidak ditemukan" in msg.lower() else 400
        raise HTTPException(status_code=status_code, detail=msg)

    if req.assigned_class_codes is not None:
        assign_res = db.admin_set_lecturer_classes(nidn, req.assigned_class_codes)
        if not assign_res.get("success"):
            raise HTTPException(status_code=400, detail=assign_res.get("message", "Gagal memperbarui hak akses kelas."))

    info("admin", "ADMIN_UPDATE_ACCOUNT", f"Admin '{admin_session.get('nidn')}' memperbarui profil akun '{nidn}'.")
    return res


@router.delete("/lecturers/{nidn}")
def admin_remove_lecturer(nidn: str, admin_session: Dict[str, Any] = Depends(require_admin_session)):
    """Deletes a non-primary lecturer account safely."""
    res = db.admin_delete_lecturer(nidn)
    if not res.get("success"):
        msg = res.get("message", "Gagal menghapus akun dosen.")
        status_code = 404 if "tidak ditemukan" in msg.lower() else 400
        raise HTTPException(status_code=status_code, detail=msg)

    info("admin", "ADMIN_DELETE_ACCOUNT", f"Admin '{admin_session.get('nidn')}' menghapus akun '{nidn}'.")
    return res


@router.get("/classes")
def admin_list_classes():
    """Returns all courses/classes with student count, meeting count, and assigned lecturer."""
    classes = db.get_all_classes()
    return {
        "success": True,
        "classes": classes,
        "count": len(classes),
        "active_class_code": db.get_active_class_code(),
    }


@router.post("/classes")
def admin_create_class(req: AdminClassUpsertRequest, admin_session: Dict[str, Any] = Depends(require_admin_session)):
    """Creates or updates a class along with its lecturer and (SKS * 7) meetings."""
    return _save_class_helper(req, admin_session)


@router.put("/classes/{class_code}")
def admin_update_class(class_code: str, req: AdminClassUpsertRequest, admin_session: Dict[str, Any] = Depends(require_admin_session)):
    """Updates an existing class metadata, assigned lecturer, SKS, or schedule."""
    req.class_code = class_code
    return _save_class_helper(req, admin_session)


def _save_class_helper(req: AdminClassUpsertRequest, admin_session: Dict[str, Any]) -> Dict[str, Any]:
    res = db.admin_upsert_class(
        class_code=req.class_code,
        course_name=req.course_name,
        prodi=req.prodi or "Teknik Informatika S-1",
        semester=req.semester or 7,
        academic_year=req.academic_year or "2026/2027 Ganjil",
        schedule=req.schedule or "-",
        room=req.room or "-",
        sks=req.sks or 2,
        lecturer_nidn=req.lecturer_nidn or "",
    )
    if not res.get("success"):
        raise HTTPException(status_code=400, detail=res.get("message", "Gagal menyimpan data kelas."))

    if str(req.class_code).strip().upper() == db.get_active_class_code():
        _refresh_scanner_students(db.get_active_class_code())

    info(
        "admin",
        "ADMIN_UPSERT_CLASS",
        f"Admin '{admin_session.get('nidn')}' menyimpan kelas '{req.class_code}' (SKS={req.sks}, lecturer={req.lecturer_nidn}).",
    )
    return res


@router.delete("/classes/{class_code}")
def admin_remove_class(class_code: str, admin_session: Dict[str, Any] = Depends(require_admin_session)):
    """Deletes an inactive/custom class cleanly."""
    res = db.admin_delete_class(class_code)
    if not res.get("success"):
        msg = res.get("message", "Gagal menghapus kelas.")
        status_code = 404 if "tidak ditemukan" in msg.lower() else 400
        raise HTTPException(status_code=status_code, detail=msg)

    info("admin", "ADMIN_DELETE_CLASS", f"Admin '{admin_session.get('nidn')}' menghapus kelas '{class_code}'.")
    return res


@router.post("/classes/bulk-semester")
def admin_bulk_semester(req: AdminBulkSemesterRequest, admin_session: Dict[str, Any] = Depends(require_admin_session)):
    """Updates academic_year/semester across all or selected classes in one action."""
    res = db.admin_bulk_update_semester(
        academic_year=req.academic_year,
        semester=req.semester,
        class_codes=req.class_codes,
    )
    if not res.get("success"):
        raise HTTPException(status_code=400, detail=res.get("message", "Gagal memperbarui semester."))
    info("admin", "ADMIN_BULK_SEMESTER", f"Admin '{admin_session.get('nidn')}' mengubah semester ke '{req.academic_year}' ({res.get('updated_count')} kelas).")
    return res


@router.get("/classes/{class_code}/students")
def admin_list_class_students(class_code: str):
    """Returns student roster for a specific class."""
    res = db.admin_get_class_students(class_code)
    if not res.get("success"):
        raise HTTPException(status_code=404, detail=res.get("message", "Kelas tidak ditemukan."))
    return res


@router.post("/classes/{class_code}/students")
def admin_save_class_students(class_code: str, req: AdminClassStudentsUpsertRequest, admin_session: Dict[str, Any] = Depends(require_admin_session)):
    """Adds or updates students in a class roster."""
    payload = [{"nim": s.nim, "name": s.name} for s in req.students]
    res = db.admin_upsert_class_students(class_code, payload)
    if not res.get("success"):
        raise HTTPException(status_code=400, detail=res.get("message", "Gagal menyimpan daftar mahasiswa."))
    if str(class_code).strip().upper() == db.get_active_class_code():
        _refresh_scanner_students(db.get_active_class_code())
    info("admin", "ADMIN_UPSERT_STUDENTS", f"Admin '{admin_session.get('nidn')}' menyimpan {res.get('saved_count')} mahasiswa ke kelas '{class_code}'.")
    return res


@router.delete("/classes/{class_code}/students/{nim}")
def admin_remove_class_student(class_code: str, nim: str, admin_session: Dict[str, Any] = Depends(require_admin_session)):
    """Removes a student from a class roster."""
    res = db.admin_delete_class_student(class_code, nim)
    if not res.get("success"):
        raise HTTPException(status_code=404, detail=res.get("message", "Mahasiswa tidak ditemukan."))
    if str(class_code).strip().upper() == db.get_active_class_code():
        _refresh_scanner_students(db.get_active_class_code())
    info("admin", "ADMIN_DELETE_STUDENT", f"Admin '{admin_session.get('nidn')}' menghapus mahasiswa '{nim}' dari kelas '{class_code}'.")
    return res


@router.get("/quizzes")
def admin_list_quizzes():
    """Returns cross-class summary of quizzes for admin supervision."""
    quizzes = db.admin_get_quizzes_summary()
    return {"success": True, "quizzes": quizzes, "count": len(quizzes)}


@router.post("/quizzes/{quiz_id}/toggle")
def admin_toggle_quiz(quiz_id: int, req: Optional[AdminQuizToggleRequest] = None, admin_session: Dict[str, Any] = Depends(require_admin_session)):
    """Enables or disables a quiz directly from the Admin Console."""
    desired = req.is_active if req is not None else None
    updated = db.toggle_quiz_status(quiz_id, is_active=desired)
    if not updated:
        raise HTTPException(status_code=404, detail=f"Kuis ID {quiz_id} tidak ditemukan.")
    info("admin", "ADMIN_TOGGLE_QUIZ", f"Admin '{admin_session.get('nidn')}' mengubah status kuis ID {quiz_id} -> {updated.get('is_active')}.")
    return {"success": True, "quiz": updated}


@router.post("/quizzes/close-all")
def admin_close_all_quizzes(admin_session: Dict[str, Any] = Depends(require_admin_session)):
    """Emergency bulk kill-switch closing all active quizzes across all classes."""
    closed_count = db.close_all_active_quizzes()
    info("admin", "ADMIN_CLOSE_ALL_QUIZZES", f"Admin '{admin_session.get('nidn')}' menutup {closed_count} kuis aktif.")
    return {"success": True, "closed_count": closed_count, "message": f"{closed_count} kuis aktif berhasil ditutup."}


@router.get("/logs")
def admin_recent_logs(limit: int = Query(default=30, ge=1, le=100)):
    """Returns recent sanitized execution trace records for website auditing."""
    entries = _read_tail_jsonl_logs(limit=limit)
    return {"success": True, "logs": entries, "count": len(entries), "logger": get_logger_status()}


@router.post("/system/refresh-cache")
def admin_refresh_system_cache(admin_session: Dict[str, Any] = Depends(require_admin_session)):
    """Invalidates active meeting cache and reloads live scanner student index."""
    db.invalidate_active_meeting_cache()
    active_cc = db.get_active_class_code()
    reloaded = _refresh_scanner_students(active_cc)
    info("admin", "ADMIN_REFRESH_CACHE", f"Admin '{admin_session.get('nidn')}' menyegarkan cache kelas {active_cc} ({reloaded} mhs).")
    return {
        "success": True,
        "active_class_code": active_cc,
        "reloaded_students": reloaded,
        "message": f"Cache pertemuan dan scanner kelas {active_cc} berhasil disegarkan ({reloaded} mahasiswa).",
    }
