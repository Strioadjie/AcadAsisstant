"""
RAG Engine & AI Assistant for ACAD Assistant (Fitur 4: Chat AI Bot & Fitur 3: AutoQuiz Generator).
Connects to Google Gemini API using GEMINI_API_KEY with local academic database context injection.
Includes offline intelligent fallback if disconnected.
"""

import json
import os
import re
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Dict, List, Optional, Tuple
from database.db_manager import db
from modules.data_mining.psychometrics import PsychometricsEngine


# Model AI Dosen: Utama Gemini 3.8 Flash, Fallback Gemini 3.1 Flash Lite, 2.5 Flash & 2.5 Flash Lite
MODELS_PRIORITY = [
    "models/gemini-3.8-flash",
    "models/gemini-3.1-flash-lite",
    "models/gemini-2.5-flash",
    "models/gemini-2.5-flash-lite"
]


class RAGEngine:
    """Retrieval-Augmented Generation & Read-Only Tool-Calling assistant for lecturers."""

    def __init__(self):
        # Auto-load from .env if available
        try:
            from dotenv import load_dotenv
            for candidate in [
                os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".env")),
                os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".env")),
                os.path.abspath(".env")
            ]:
                if os.path.exists(candidate):
                    load_dotenv(candidate, override=False)
                    break
        except Exception:
            pass
        self.api_key = os.environ.get("GEMINI_API_KEY", "")
        self.last_chat_meta: Dict[str, Any] = {
            "model": None,
            "tools_used": [],
            "read_only": True,
        }

    def _post_gemini(
        self,
        model_name: str,
        payload: Dict[str, Any],
        timeout: int = 15,
    ) -> Optional[Dict[str, Any]]:
        """Posts JSON payload to Gemini v1beta generateContent endpoint."""
        if not self.api_key:
            return None
        url = f"https://generativelanguage.googleapis.com/v1beta/{model_name}:generateContent?key={self.api_key}"
        try:
            data = json.dumps(payload).encode("utf-8")
            req = urllib.request.Request(
                url,
                data=data,
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError:
            return None
        except Exception:
            return None

    def _call_gemini(
        self,
        prompt: str,
        system_instruction: str = "",
        max_output_tokens: int = 2048,
        timeout: int = 12,
    ) -> str:
        """Invokes Gemini API with prioritized fallback models (single-turn text)."""
        if not self.api_key:
            return ""

        payload: Dict[str, Any] = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.4,
                "maxOutputTokens": max_output_tokens,
            },
        }
        if system_instruction:
            payload["systemInstruction"] = {"parts": [{"text": system_instruction}]}

        for model_name in MODELS_PRIORITY:
            res_json = self._post_gemini(model_name, payload, timeout=timeout)
            if not res_json:
                continue
            candidates = res_json.get("candidates", [])
            if candidates:
                parts = candidates[0].get("content", {}).get("parts", [])
                text_chunks = [p.get("text", "") for p in parts if isinstance(p, dict) and p.get("text")]
                joined = "\n".join(text_chunks).strip()
                if joined:
                    return joined

        return ""

    # ==========================================================
    # READ-ONLY ACADEMIC DATABASE TOOLS (NO MUTATION ALLOWED)
    # ==========================================================

    def _resolve_class_code(self, class_code: Optional[str] = None) -> str:
        active = db.get_active_class_code()
        if not class_code or not str(class_code).strip():
            return active
        wanted = str(class_code).strip().upper()
        all_cls = db.get_all_classes()
        active_obj = next((c for c in all_cls if str(c.get("class_code") or "").upper() == str(active).upper()), None)
        active_nidn = str(active_obj.get("lecturer_nidn") or "").strip() if active_obj else ""
        for c in all_cls:
            if str(c.get("class_code") or "").upper() == wanted:
                return str(c["class_code"])
        if active_nidn:
            for c in all_cls:
                if str(c.get("lecturer_nidn") or "").strip() == active_nidn:
                    disp = str(c.get("display_code") or c.get("cohort_code") or "").upper()
                    code = str(c.get("class_code") or "").upper()
                    if disp == wanted or wanted in code:
                        return str(c["class_code"])
        for c in all_cls:
            disp = str(c.get("display_code") or c.get("cohort_code") or "").upper()
            code = str(c.get("class_code") or "").upper()
            if disp == wanted or wanted in code:
                return str(c["class_code"])
        return active

    def _query_quizzes_catalog(
        self,
        class_code: Optional[str] = None,
        meeting_no: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """Reads quiz metadata scoped cleanly to meeting and class (SELECT-only)."""
        sql = """
            SELECT q.id AS quiz_id, q.quiz_code, q.title, q.topic, q.quiz_type,
                   COALESCE(q.question_count, 10) AS question_count,
                   COALESCE(q.is_active, 1) AS is_active,
                   COALESCE(q.duration_minutes, 30) AS duration_minutes,
                   q.created_at,
                   q.meeting_id, m.meeting_no, COALESCE(m.topic, '') AS meeting_topic,
                   m.class_code, m.date_str,
                   (SELECT COUNT(*) FROM quiz_submissions qs WHERE qs.quiz_id = q.id) AS submission_count,
                   (SELECT AVG(score) FROM quiz_submissions qs WHERE qs.quiz_id = q.id) AS avg_score
            FROM quizzes q
            JOIN meetings m ON q.meeting_id = m.id
        """
        clauses: List[str] = []
        params: List[Any] = []
        if class_code:
            clauses.append("m.class_code = ?")
            params.append(class_code)
        if meeting_no is not None:
            clauses.append("m.meeting_no = ?")
            params.append(int(meeting_no))
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY m.class_code ASC, m.meeting_no ASC, q.id DESC"

        with db._db_lock():
            conn = db.get_connection()
            try:
                cur = conn.cursor()
                cur.execute(sql, tuple(params))
                out: List[Dict[str, Any]] = []
                for r in cur.fetchall():
                    d = dict(r)
                    d["avg_score"] = round(float(d["avg_score"]), 1) if d.get("avg_score") is not None else 0.0
                    d["is_active"] = bool(d.get("is_active", 1))
                    out.append(d)
                return out
            finally:
                conn.close()

    def _query_student_quiz_history(self, nim: str) -> List[Dict[str, Any]]:
        """Reads individual quiz submissions for one student NIM (SELECT-only)."""
        sql = """
            SELECT qs.quiz_id, qs.score, qs.submitted_at,
                   COALESCE(qs.duration_seconds, 0) AS duration_seconds,
                   q.quiz_code, q.title, q.topic,
                   m.meeting_no, m.class_code
            FROM quiz_submissions qs
            JOIN quizzes q ON qs.quiz_id = q.id
            JOIN meetings m ON q.meeting_id = m.id
            WHERE qs.student_nim = ?
            ORDER BY m.meeting_no ASC, q.id DESC
        """
        with db._db_lock():
            conn = db.get_connection()
            try:
                cur = conn.cursor()
                cur.execute(sql, (str(nim).strip(),))
                return [
                    {
                        "quiz_id": int(r["quiz_id"]),
                        "quiz_code": r["quiz_code"],
                        "title": r["title"],
                        "topic": r["topic"],
                        "meeting_no": int(r["meeting_no"]),
                        "class_code": r["class_code"],
                        "score": round(float(r["score"]), 1),
                        "submitted_at": r["submitted_at"],
                    }
                    for r in cur.fetchall()
                ]
            finally:
                conn.close()

    def _tool_get_classes_overview(self) -> Dict[str, Any]:
        active = db.get_active_class_code()
        classes = db.get_all_classes()
        active_obj = next((c for c in classes if c.get("class_code") == active), None)
        active_nidn = str(active_obj.get("lecturer_nidn") or "").strip() if active_obj else ""
        scoped = [c for c in classes if not active_nidn or str(c.get("lecturer_nidn") or "").strip() == active_nidn]
        return {
            "active_class_code": active,
            "total_classes": len(scoped),
            "classes": [
                {
                    "class_code": c.get("class_code"),
                    "display_code": c.get("display_code") or c.get("cohort_code") or c.get("class_code"),
                    "course_name": c.get("course_name"),
                    "is_active": c.get("class_code") == active,
                    "schedule": c.get("schedule") or "",
                    "room": c.get("room"),
                    "sks": c.get("sks"),
                    "semester": c.get("semester"),
                    "student_count": c.get("student_count"),
                    "meeting_count": c.get("meeting_count"),
                }
                for c in scoped
            ],
        }

    def _tool_get_meetings_and_rps(
        self,
        class_code: Optional[str] = None,
        meeting_no: Optional[int] = None,
    ) -> Dict[str, Any]:
        cc = self._resolve_class_code(class_code)
        rps = db.get_syllabus_rps(cc)
        quizzes = self._query_quizzes_catalog(class_code=cc, meeting_no=meeting_no)
        quizzes_by_mid: Dict[int, List[Dict[str, Any]]] = {}
        for q in quizzes:
            quizzes_by_mid.setdefault(int(q["meeting_id"]), []).append(
                {
                    "quiz_id": q["quiz_id"],
                    "quiz_code": q["quiz_code"],
                    "title": q["title"],
                    "topic": q["topic"],
                    "quiz_type": q["quiz_type"],
                    "question_count": q["question_count"],
                    "is_active": q["is_active"],
                    "submission_count": q["submission_count"],
                    "avg_score": q["avg_score"],
                }
            )

        matrix = rps.get("matrix", [])
        if meeting_no is not None:
            target_no = int(meeting_no)
            matched = [m for m in matrix if int(m.get("meeting_no", 0)) == target_no]
            if not matched:
                return {
                    "class_code": cc,
                    "course": rps.get("course", {}),
                    "found": False,
                    "message": f"Pertemuan {target_no} tidak ditemukan pada kelas {cc}.",
                }
            m = dict(matched[0])
            m_id = int(m["id"])
            m_quizzes = quizzes_by_mid.get(m_id, [])
            for q_item in m_quizzes:
                full_q = db.get_quiz_by_id(q_item["quiz_id"])
                if full_q:
                    subtopics: List[str] = []
                    for qu in full_q.get("questions", []):
                        st = str(qu.get("subtopic") or "").strip()
                        if st and st not in subtopics:
                            subtopics.append(st)
                    q_item["subtopics"] = subtopics[:12]

            stats = db.get_meeting_detailed_stats(m_id)
            att_rows = db.get_meeting_attendance(m_id)
            hadir_names = [f"{r['name']} ({r['nim']})" for r in att_rows if r.get("status") == "Hadir"]
            izin_names = [f"{r['name']} ({r['nim']})" for r in att_rows if r.get("status") == "Izin"]
            sakit_names = [f"{r['name']} ({r['nim']})" for r in att_rows if r.get("status") == "Sakit"]
            absent_names = [
                f"{r['name']} ({r['nim']}) [{r.get('status') or 'Belum Hadir'}]"
                for r in att_rows
                if r.get("status") not in ("Hadir", "Izin", "Sakit")
            ]
            meeting_cfg = stats.get("meeting", {}) if stats else {}

            return {
                "class_code": cc,
                "course": rps.get("course", {}),
                "found": True,
                "meeting": {
                    "meeting_no": m.get("meeting_no"),
                    "date_str": m.get("date_str"),
                    "status": m.get("status"),
                    "topic": m.get("topic") or "(Belum diisi topik)",
                    "sub_cpmk": m.get("sub_cpmk"),
                    "metode": m.get("metode"),
                    "ringkasan_materi": m.get("ringkasan_materi"),
                    "indikator": m.get("indikator"),
                    "modul_filename": m.get("modul_filename"),
                    "qr_open": bool(meeting_cfg.get("qr_open", 0)),
                    "gps_required": bool(meeting_cfg.get("gps_required", 1)),
                    "gps_radius_m": meeting_cfg.get("gps_radius_m", 150),
                    "gps_label": meeting_cfg.get("gps_label", ""),
                },
                "attendance_summary": stats.get("attendance", {}) if stats else {},
                "hadir_list": hadir_names[:50],
                "izin_list": izin_names[:50],
                "sakit_list": sakit_names[:50],
                "absent_list": absent_names[:50],
                "absent_count": len(absent_names),
                "quizzes": m_quizzes,
            }

        meetings_summary = [
            {
                "meeting_no": m.get("meeting_no"),
                "date_str": m.get("date_str"),
                "status": m.get("status"),
                "topic": m.get("topic") or "(Belum diisi)",
                "sub_cpmk": m.get("sub_cpmk"),
                "modul_filename": m.get("modul_filename"),
                "has_quiz": len(quizzes_by_mid.get(int(m["id"]), [])) > 0,
                "quizzes": quizzes_by_mid.get(int(m["id"]), []),
            }
            for m in matrix
        ]
        return {
            "class_code": cc,
            "course": rps.get("course", {}),
            "summary": rps.get("summary", {}),
            "meetings": meetings_summary,
        }

    def _tool_get_quizzes_info(
        self,
        class_code: Optional[str] = None,
        meeting_no: Optional[int] = None,
        quiz_code_or_id: Optional[str] = None,
        include_leaderboard: bool = False,
    ) -> Dict[str, Any]:
        resolved_cc = self._resolve_class_code(class_code) if class_code else None
        q_list = self._query_quizzes_catalog(class_code=resolved_cc, meeting_no=meeting_no)

        if quiz_code_or_id is not None and str(quiz_code_or_id).strip():
            needle = str(quiz_code_or_id).strip().lower()
            # Search across all classes if specific quiz code/ID was requested
            all_q = q_list if resolved_cc else self._query_quizzes_catalog(meeting_no=meeting_no)
            filtered = [
                q for q in all_q
                if str(q["quiz_id"]) == needle
                or str(q.get("quiz_code") or "").lower() == needle
                or needle in str(q.get("title") or "").lower()
                or needle in str(q.get("topic") or "").lower()
            ]
            q_list = filtered

        if not q_list and resolved_cc:
            # Fallback hint if lecturer asked without matching class filter
            return {
                "class_code": resolved_cc,
                "meeting_no": meeting_no,
                "total_quizzes": 0,
                "quizzes": [],
                "note": "Belum ada kuis tersimpan untuk filter kelas/pertemuan tersebut.",
            }

        detailed: List[Dict[str, Any]] = []
        fetch_details = len(q_list) <= 2 or bool(quiz_code_or_id) or bool(include_leaderboard)
        for idx, q in enumerate(q_list[:20]):
            entry: Dict[str, Any] = {
                "quiz_id": q["quiz_id"],
                "quiz_code": q["quiz_code"],
                "class_code": q["class_code"],
                "meeting_no": q["meeting_no"],
                "meeting_topic": q["meeting_topic"],
                "title": q["title"],
                "topic": q["topic"],
                "quiz_type": q["quiz_type"],
                "question_count": q["question_count"],
                "is_active": q["is_active"],
                "duration_minutes": q["duration_minutes"],
                "submission_count": q["submission_count"],
                "avg_score": q["avg_score"],
            }
            if fetch_details and idx < 2:
                full_q = db.get_quiz_by_id(q["quiz_id"])
                if full_q:
                    qs_preview = []
                    subtopics: List[str] = []
                    for qu in full_q.get("questions", [])[:25]:
                        st = str(qu.get("subtopic") or "").strip()
                        if st and st not in subtopics:
                            subtopics.append(st)
                        qs_preview.append(
                            {
                                "no": qu.get("id"),
                                "type": qu.get("type"),
                                "subtopic": st,
                                "question": str(qu.get("question") or "")[:180],
                            }
                        )
                    entry["subtopics"] = subtopics
                    entry["questions_preview"] = qs_preview

                lb = db.get_quiz_leaderboard_and_status(q["quiz_id"])
                if lb:
                    entry["leaderboard_summary"] = lb.get("summary", {})
                    entry["top_leaderboard"] = [
                        {
                            "rank": r.get("rank"),
                            "nim": r.get("nim"),
                            "name": r.get("name"),
                            "final_score": r.get("final_score"),
                            "duration": r.get("duration_formatted"),
                        }
                        for r in lb.get("leaderboard", [])[:15]
                    ]
                    entry["pending_students"] = [
                        {"nim": p.get("nim"), "name": p.get("name")}
                        for p in lb.get("pending_students", [])[:35]
                    ]
            detailed.append(entry)

        return {
            "total_quizzes": len(q_list),
            "quizzes": detailed,
        }

    def _tool_search_students_and_scores(
        self,
        query: Optional[str] = None,
        class_code: Optional[str] = None,
        risk_filter: Optional[str] = None,
        meeting_no: Optional[int] = None,
    ) -> Dict[str, Any]:
        clean_query = str(query or "").strip().lower()
        target_cc = self._resolve_class_code(class_code) if (class_code or not clean_query) else "all"
        students = db.get_all_students(target_cc)

        if clean_query:
            students = [
                s for s in students
                if clean_query in str(s.get("name") or "").lower()
                or clean_query in str(s.get("nim") or "").lower()
            ]

        if not students:
            return {
                "class_code": target_cc,
                "query": query or "",
                "total_matched": 0,
                "students": [],
            }

        # Read class attendance totals & quiz sums via SELECT-only queries scoped cleanly to active workspace
        active_ws = target_cc if target_cc != "all" else db.get_active_class_code()
        hadir_map: Dict[str, int] = {}
        quiz_scores_by_nim: Dict[str, List[float]] = {}
        att_for_meeting: Dict[str, Dict[str, Any]] = {}
        total_eval_meetings = 1
        held_quizzes_cnt = 0

        with db._db_lock():
            conn = db.get_connection()
            try:
                cur = conn.cursor()
                cur.execute(
                    "SELECT COUNT(*) AS cnt FROM meetings WHERE class_code = ? AND status IN ('completed', 'active')",
                    (active_ws,),
                )
                r_cnt = cur.fetchone()
                total_eval_meetings = max(1, int(r_cnt["cnt"] or 0) if r_cnt else 1)

                cur.execute(
                    "SELECT COUNT(*) AS cnt FROM quizzes q JOIN meetings m ON q.meeting_id = m.id WHERE m.class_code = ?",
                    (active_ws,),
                )
                q_cnt = cur.fetchone()
                held_quizzes_cnt = int(q_cnt["cnt"] or 0) if q_cnt else 0

                cur.execute(
                    """
                    SELECT a.student_nim, COUNT(*) AS cnt
                    FROM attendance a
                    JOIN meetings m ON a.meeting_id = m.id
                    WHERE m.class_code = ? AND a.status = 'Hadir'
                    GROUP BY a.student_nim
                    """,
                    (active_ws,),
                )
                for ar in cur.fetchall():
                    hadir_map[str(ar["student_nim"])] = int(ar["cnt"] or 0)

                cur.execute(
                    """
                    SELECT qs.student_nim, qs.score
                    FROM quiz_submissions qs
                    JOIN quizzes q ON qs.quiz_id = q.id
                    JOIN meetings m ON q.meeting_id = m.id
                    WHERE m.class_code = ?
                    """,
                    (active_ws,),
                )
                for qr in cur.fetchall():
                    quiz_scores_by_nim.setdefault(str(qr["student_nim"]), []).append(float(qr["score"] or 0.0))

                if meeting_no is not None:
                    cohort_cc = db._resolve_cohort_code(active_ws, cur=cur)
                    cur.execute(
                        """
                        SELECT s.nim, COALESCE(a.status, 'Belum Hadir') AS status,
                               COALESCE(a.timestamp, '') AS timestamp,
                               COALESCE(a.method, '') AS method
                        FROM students s
                        JOIN meetings m ON m.class_code = ? AND m.meeting_no = ?
                        LEFT JOIN attendance a ON a.student_nim = s.nim AND a.meeting_id = m.id
                        WHERE s.class_code = ?
                        """,
                        (active_ws, int(meeting_no), cohort_cc),
                    )
                    for mr in cur.fetchall():
                        att_for_meeting[str(mr["nim"])] = {
                            "status": mr["status"],
                            "timestamp": mr["timestamp"],
                            "method": mr["method"],
                        }
            finally:
                conn.close()

        rf = str(risk_filter or "").strip().lower()
        results: List[Dict[str, Any]] = []
        for s in students:
            nim = str(s["nim"])
            cc_item = str(s["class_code"])
            hadir_cnt = hadir_map.get(nim, 0)
            total_m = total_eval_meetings
            att_rate = round((hadir_cnt / total_m) * 100.0, 1)

            q_scores = quiz_scores_by_nim.get(nim, [])
            denom = max(len(q_scores), held_quizzes_cnt)
            quiz_avg = round(sum(q_scores) / denom, 1) if denom > 0 else 0.0

            if att_rate >= 75.0:
                risk_code = "AMAN"
            elif att_rate >= 50.0:
                risk_code = "RAWAN_D"
            else:
                risk_code = "NILAI_E"

            if rf:
                if rf in ("aman",) and risk_code != "AMAN":
                    continue
                if rf in ("rawan_d", "rawan d", "d") and risk_code != "RAWAN_D":
                    continue
                if rf in ("nilai_e", "nilai e", "e") and risk_code != "NILAI_E":
                    continue
                if rf in ("at_risk", "at-risk", "remedial") and not (att_rate < 75.0 or (denom > 0 and quiz_avg < 60.0)):
                    continue

            item: Dict[str, Any] = {
                "nim": nim,
                "name": s["name"],
                "class_code": cc_item,
                "hadir_count": hadir_cnt,
                "evaluated_meetings": total_m,
                "attendance_rate": att_rate,
                "quiz_submissions_count": len(q_scores),
                "quiz_avg": quiz_avg,
                "grade_risk_code": risk_code,
            }
            if nim in att_for_meeting:
                item["meeting_attendance"] = {
                    "meeting_no": int(meeting_no),
                    **att_for_meeting[nim],
                }
            results.append(item)

        if len(results) <= 5:
            for item in results:
                item["quiz_details"] = self._query_student_quiz_history(item["nim"])

        return {
            "class_code_scope": target_cc,
            "query": query or "",
            "risk_filter": risk_filter or "",
            "total_matched": len(results),
            "students": results[:35],
        }

    def _tool_get_class_analytics_summary(self) -> Dict[str, Any]:
        dashboard = PsychometricsEngine.get_dashboard_summary(include_clusters=True)
        return {
            "course": dashboard.get("course", {}),
            "kpi": dashboard.get("kpi", {}),
            "early_alert": dashboard.get("early_alert", {}),
            "cluster_summary": dashboard.get("cluster_summary", {}),
            "critical_subtopics": dashboard.get("critical_subtopics", []),
            "quiz_performance": dashboard.get("quiz_performance", []),
            "attendance_trend": dashboard.get("attendance_trend", []),
        }

    def _get_readonly_tool_declarations(self) -> List[Dict[str, Any]]:
        """Strict read-only function declarations exposed to Gemini function calling."""
        return [
            {
                "name": "get_classes_overview",
                "description": "Melihat daftar seluruh kelas perkuliahan (07TPLP001-07TPLP005) yang diampu dosen aktif, jadwal, ruangan, jumlah mahasiswa, dan kelas mana yang sedang aktif.",
                "parameters": {"type": "OBJECT", "properties": {}},
            },
            {
                "name": "get_meetings_and_rps",
                "description": "Membaca silabus RPS Pertemuan 1-14 atau 1-21 sesuai SKS kelas (7 pertemuan per SKS), topik, sub-CPMK, metode, ringkasan materi, modul, kuis yang terhubung ke pertemuan, rekap absensi pertemuan tertentu, serta status QR/GPS. Gunakan parameter meeting_no saat dosen menanyakan pertemuan tertentu (mis. Pertemuan 7 atau Pertemuan 18).",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "class_code": {"type": "STRING", "description": "Kode kelas opsional, mis. 07TPLP003."},
                        "meeting_no": {"type": "INTEGER", "description": "Nomor pertemuan 1 sampai 21 (sesuai jumlah SKS kelas) jika menanyakan pertemuan spesifik."},
                    },
                },
            },
            {
                "name": "get_quizzes_info",
                "description": "Membaca daftar kuis, topik & subtopik soal kuis, pratinjau pertanyaan, rerata nilai kelas, peringkat leaderboard, serta daftar mahasiswa yang sudah/belum mengerjakan kuis.",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "class_code": {"type": "STRING", "description": "Kode kelas opsional."},
                        "meeting_no": {"type": "INTEGER", "description": "Nomor pertemuan opsional."},
                        "quiz_code_or_id": {"type": "STRING", "description": "Kode kuis (mis. QZ-P1-2C1B), ID kuis, atau kata kunci judul/topik kuis."},
                        "include_leaderboard": {"type": "BOOLEAN", "description": "Set true untuk melihat daftar peringkat dan mahasiswa yang belum mengerjakan."},
                    },
                },
            },
            {
                "name": "search_students_and_scores",
                "description": "Mencari profil mahasiswa berdasarkan nama atau NIM, mengecek tingkat kehadiran, status kelulusan UNPAM (AMAN/RAWAN_D/NILAI_E), riwayat nilai kuis per mahasiswa, atau status kehadiran di pertemuan tertentu.",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "query": {"type": "STRING", "description": "Nama mahasiswa atau potongan NIM untuk dicari."},
                        "class_code": {"type": "STRING", "description": "Kode kelas opsional (mis. 07TPLP003)."},
                        "risk_filter": {"type": "STRING", "description": "Filter status opsional: aman, rawan_d, nilai_e, atau at_risk."},
                        "meeting_no": {"type": "INTEGER", "description": "Nomor pertemuan opsional untuk melihat Hadir/Izin/Sakit/Belum Hadir."},
                    },
                },
            },
            {
                "name": "get_class_analytics_summary",
                "description": "Mengambil ringkasan metrik analitik kelas aktif: KPI kehadiran, tren pertemuan, performa kuis, klaster K-Means (Mastered/Borderline/At-Risk), dan subtopik kritis (Difficulty P < 0.40).",
                "parameters": {"type": "OBJECT", "properties": {}},
            },
        ]

    def _execute_readonly_tool(self, fn_name: str, args: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """Dispatches only allowlisted read-only query tools."""
        safe_args = args if isinstance(args, dict) else {}
        if fn_name == "get_classes_overview":
            return self._tool_get_classes_overview()
        if fn_name == "get_meetings_and_rps":
            mno = safe_args.get("meeting_no")
            return self._tool_get_meetings_and_rps(
                class_code=safe_args.get("class_code"),
                meeting_no=int(mno) if mno is not None and str(mno).strip() != "" else None,
            )
        if fn_name == "get_quizzes_info":
            mno = safe_args.get("meeting_no")
            return self._tool_get_quizzes_info(
                class_code=safe_args.get("class_code"),
                meeting_no=int(mno) if mno is not None and str(mno).strip() != "" else None,
                quiz_code_or_id=safe_args.get("quiz_code_or_id"),
                include_leaderboard=bool(safe_args.get("include_leaderboard", False)),
            )
        if fn_name == "search_students_and_scores":
            mno = safe_args.get("meeting_no")
            return self._tool_search_students_and_scores(
                query=safe_args.get("query"),
                class_code=safe_args.get("class_code"),
                risk_filter=safe_args.get("risk_filter"),
                meeting_no=int(mno) if mno is not None and str(mno).strip() != "" else None,
            )
        if fn_name == "get_class_analytics_summary":
            return self._tool_get_class_analytics_summary()
        return {"error": f"Tool '{fn_name}' tidak tersedia. Hanya operasi baca (read-only) yang diizinkan."}

    def _build_rag_snapshot(self) -> Tuple[str, Dict[str, Any], Dict[str, Any]]:
        """Builds compact class anchor plus reusable dashboard/cluster aggregates in one pass."""
        dashboard = PsychometricsEngine.get_dashboard_summary(include_clusters=True)
        course = dashboard.get("course", {})
        clusters = dashboard.get("clusters_data", {})
        students = clusters.get("students", [])
        kpi = dashboard.get("kpi", {})

        active_meeting_label = (
            f"Pertemuan {kpi.get('active_meeting_no')} - {kpi.get('active_meeting_topic') or '(Belum Diisi)'}"
            if dashboard.get("active_meeting_open")
            else "Tidak ada sesi aktif (Sesi Ditutup)"
        )

        context_lines = [
            "=== KONTEKS RINGKAS KELAS AKTIF ===",
            f"Mata Kuliah: {course.get('name')} ({course.get('code')})",
            f"Kelas Aktif Saat Ini: {course.get('class_code')} | SKS: {course.get('sks')} | Prodi: {course.get('prodi')}",
            f"Semester: {course.get('semester')} ({course.get('academic_year')})",
            f"Total Mahasiswa Kelas Aktif: {len(students)} orang",
            f"Pertemuan Aktif: {active_meeting_label}",
            f"Kehadiran Sesi Aktif: {kpi.get('weekly_attendance_rate')}% ({kpi.get('hadir_count')}/{len(students)} hadir)",
            f"Total Kuis Terdaftar: {kpi.get('active_quiz_count')} | Mahasiswa At-Risk: {clusters.get('counts', {}).get('at_risk', 0)}",
        ]
        return "\n".join(context_lines), clusters, dashboard

    def build_rag_context(self) -> str:
        """Retrieves and formats compact class anchor context."""
        context_text, _, _ = self._build_rag_snapshot()
        return context_text

    def _call_gemini_with_tools(
        self,
        user_query: str,
        anchor_context: str,
        history: Optional[List[Dict[str, str]]] = None,
        max_turns: int = 4,
    ) -> Tuple[str, Optional[str], List[str]]:
        """Runs multi-turn read-only tool calling with Gemini 3.8 Flash + fallback models."""
        if not self.api_key:
            return "", None, []

        system_instruction = (
            "Anda adalah ACAD Assistant, asisten akademik dosen di Universitas Pamulang. "
            "Anda dilengkapi tools read-only untuk mengakses data akademik milik dosen yang sedang aktif (maksimal sesuai kelas yang diampunya), meliputi: daftar kelasnya, RPS seluruh pertemuan, status kehadiran mahasiswa per pertemuan (hadir_list, izin_list, sakit_list, absent_list), daftar & detail kuis, leaderboard, nilai mahasiswa, dan analitik kelas. "
            "ATURAN MUTLAK: "
            "1. Anda HANYA bersifat READ-ONLY (hanya membaca dan menganalisis data akademik kelas dosen). DILARANG mengubah, menambah, atau menghapus data. Jika diminta mengubah data, arahkan ke tab Presensi, Quiz, atau Data Mahasiswa. "
            "2. LINGKUP DATA: Jawab HANYA seputar data akademik kelas yang diampu dosen saat ini (absensi, nilai, kuis, data mahasiswa, RPS). JANGAN pernah membahas atau menampilkan data akun dosen, kata sandi, email dosen, atau data admin. "
            "3. WAJIB panggil tool baca terlebih dahulu jika pertanyaan menyangkut pertemuan tertentu, siapa yang tidak hadir/belum absen (gunakan `absent_list` dari `get_meetings_and_rps`), kuis, nilai mahasiswa, atau nama/NIM. Jangan pernah menebak dari ingatan. "
            "4. Sajikan jawaban yang langsung menjawab inti pertanyaan, akurat sesuai hasil tool, rapi menggunakan poin Markdown (tanpa emoji), dan selalu dalam Bahasa Indonesia."
        )

        base_contents: List[Dict[str, Any]] = []
        if history:
            for h in history[-6:]:
                role = "user" if h.get("role") == "user" else "model"
                txt = str(h.get("content") or "").strip()
                if txt:
                    base_contents.append({"role": role, "parts": [{"text": txt}]})

        base_contents.append({
            "role": "user",
            "parts": [{"text": f"{anchor_context}\n\nPERTANYAAN DOSEN:\n{user_query}"}],
        })

        tool_decls = [{"functionDeclarations": self._get_readonly_tool_declarations()}]

        for model_name in MODELS_PRIORITY:
            contents = [dict(item) for item in base_contents]
            tools_used: List[str] = []
            model_failed = False

            for _ in range(max_turns):
                payload: Dict[str, Any] = {
                    "contents": contents,
                    "tools": tool_decls,
                    "systemInstruction": {"parts": [{"text": system_instruction}]},
                    "generationConfig": {
                        "temperature": 0.25,
                        "maxOutputTokens": 2048,
                    },
                }
                res_json = self._post_gemini(model_name, payload, timeout=15)
                if not res_json:
                    model_failed = True
                    break

                candidates = res_json.get("candidates", [])
                if not candidates:
                    model_failed = True
                    break

                content = candidates[0].get("content", {})
                parts = content.get("parts", []) if isinstance(content, dict) else []
                fn_calls = [p for p in parts if isinstance(p, dict) and "functionCall" in p]

                if not fn_calls:
                    text_out = "\n".join(
                        str(p.get("text") or "") for p in parts if isinstance(p, dict) and p.get("text")
                    ).strip()
                    if text_out:
                        return text_out, model_name, tools_used
                    model_failed = True
                    break

                # Preserve exact model parts (including thoughtSignature for Gemini 3.x)
                contents.append({
                    "role": content.get("role", "model"),
                    "parts": parts,
                })

                fn_resp_parts: List[Dict[str, Any]] = []
                for call_part in fn_calls:
                    fc = call_part["functionCall"]
                    fn_name = str(fc.get("name") or "")
                    fn_args = fc.get("args") or {}
                    tools_used.append(fn_name)
                    result = self._execute_readonly_tool(fn_name, fn_args)
                    fn_resp_parts.append({
                        "functionResponse": {
                            "name": fn_name,
                            "response": {"result": result},
                        }
                    })
                contents.append({"role": "user", "parts": fn_resp_parts})

            if not model_failed:
                # Hit max_turns without final text; fall back or break cleanly
                continue

        return "", None, []

    def chat(self, user_query: str, history: Optional[List[Dict[str, str]]] = None) -> str:
        """Answers user question using Gemini Read-Only Tool-Calling with offline fallback."""
        anchor_context, clusters, dashboard = self._build_rag_snapshot()
        response_text, model_used, tools_used = self._call_gemini_with_tools(
            user_query=user_query,
            anchor_context=anchor_context,
            history=history,
        )

        if response_text:
            self.last_chat_meta = {
                "model": model_used,
                "tools_used": tools_used,
                "read_only": True,
            }
            return response_text

        self.last_chat_meta = {
            "model": "offline-fallback",
            "tools_used": [],
            "read_only": True,
        }
        return self._offline_chat_fallback(user_query, clusters=clusters, dashboard=dashboard)

    def _offline_chat_fallback(
        self,
        query: str,
        clusters: Optional[Dict[str, Any]] = None,
        dashboard: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Deterministic read-only assistant fallback when Gemini API is unavailable."""
        q_lower = query.lower().strip()
        if dashboard is None or clusters is None:
            dashboard = PsychometricsEngine.get_dashboard_summary(include_clusters=True)
            clusters = dashboard.get("clusters_data", {})

        # 0. Guard against any mutation/delete request
        if any(w in q_lower for w in ["hapus ", "delete ", "ubah nilai", "ganti nilai", "edit nilai", "ubah nama", "tambah mahasiswa", "reset semua", "update nilai"]):
            return (
                "**Akses Read-Only (Hanya Baca):**\n\n"
                "Untuk menjaga keutuhan data akademik, Asisten AI tidak dapat mengubah, menambah, atau menghapus data mahasiswa, absensi, maupun nilai. "
                "Silakan lakukan perubahan langsung melalui tab **Presensi**, **Quiz**, atau **Data Mahasiswa**."
            )

        # 0b. Guard against lecturer account / admin data requests
        if any(w in q_lower for w in ["akun dosen", "password dosen", "kata sandi dosen", "semua dosen", "daftar dosen", "data dosen", "akun admin"]):
            return (
                "**Lingkup Data Akademik Dosen:**\n\n"
                "Asisten AI hanya melayani informasi akademik kelas yang Anda ampu (absensi, nilai kuis, data mahasiswa, dan RPS pertemuan). "
                "Data akun dosen dan pengaturan sistem tidak diakses oleh asisten ini."
            )

        # Extract optional class code mentioned in query (scoped strictly to active lecturer's classes)
        cc_match = re.search(r"\b(07[a-z0-9-]{4,16})\b", q_lower)
        target_cc = cc_match.group(1).upper() if cc_match else None

        # 1. Check specific meeting number query (e.g., "pertemuan 1 yang ga absen siapa aja?" or "pertemuan 7 quiznya tentang apa?")
        m_match = re.search(r"(?:pertemuan|sesi)\s*(?:ke[-\s]*)?(\d{1,2})\b", q_lower)
        if m_match:
            mno = int(m_match.group(1))
            m_info = self._tool_get_meetings_and_rps(class_code=target_cc, meeting_no=mno)
            if not m_info.get("found"):
                return f"Data **Pertemuan {mno}** tidak ditemukan pada kelas **{m_info.get('class_code')}**."
            mtg = m_info["meeting"]
            att = m_info.get("attendance_summary", {})
            qzs = m_info.get("quizzes", [])
            absent_list = m_info.get("absent_list", [])
            izin_list = m_info.get("izin_list", [])
            sakit_list = m_info.get("sakit_list", [])
            hadir_list = m_info.get("hadir_list", [])

            asking_absent = any(w in q_lower for w in [
                "ga absen", "gak absen", "tidak absen", "belum absen",
                "tidak hadir", "ga hadir", "gak hadir", "belum hadir",
                "alpha", "absen", "hadir", "izin", "sakit", "siapa aja", "siapa saja"
            ])
            if asking_absent:
                lines = [
                    f"**Rekap Presensi Pertemuan {mtg['meeting_no']} — Kelas {m_info['class_code']}**",
                    f"- Hadir: **{att.get('hadir', len(hadir_list))}** | Izin: **{att.get('izin', len(izin_list))}** | Sakit: **{att.get('sakit', len(sakit_list))}** | Belum Hadir/Absen: **{len(absent_list)}** (Total {att.get('total_students', 0)} mhs)",
                ]
                if absent_list:
                    lines.append(f"\n**Daftar Mahasiswa Belum Hadir / Tidak Absen ({len(absent_list)} orang):**")
                    for idx, item in enumerate(absent_list, start=1):
                        lines.append(f"{idx}. {item}")
                else:
                    lines.append("\nSeluruh mahasiswa sudah tercatat Hadir / Izin / Sakit pada pertemuan ini.")
                if izin_list:
                    lines.append(f"\n**Izin ({len(izin_list)}):** " + ", ".join(izin_list))
                if sakit_list:
                    lines.append(f"**Sakit ({len(sakit_list)}):** " + ", ".join(sakit_list))
                return "\n".join(lines)

            lines = [
                f"**Detail Pertemuan {mtg['meeting_no']} — Kelas {m_info['class_code']}**",
                f"- **Topik Materi:** {mtg['topic']}",
            ]
            if mtg.get("sub_cpmk"):
                lines.append(f"- **Sub-CPMK:** {mtg['sub_cpmk']}")
            if mtg.get("ringkasan_materi"):
                lines.append(f"- **Ringkasan Materi:** {mtg['ringkasan_materi']}")
            lines.append(f"- **Status Sesi:** `{mtg['status']}` | Tanggal: `{mtg['date_str']}` | Hadir: **{att.get('hadir', 0)}/{att.get('total_students', 0)}** mahasiswa")
            if qzs:
                lines.append(f"\n**Kuis pada Pertemuan {mno} ({len(qzs)} kuis):**")
                for q in qzs:
                    subs_str = ", ".join(q.get("subtopics", []))
                    lines.append(
                        f"- **{q['title']}** (Kode: `{q['quiz_code']}`, {q['question_count']} soal `{q['quiz_type']}`, Rerata: **{q['avg_score']}%**, Responden: {q['submission_count']})"
                    )
                    if q.get("topic"):
                        lines.append(f"  Pokok bahasan kuis: {q['topic']}")
                    if subs_str:
                        lines.append(f"  Subtopik soal: {subs_str}")
            else:
                lines.append(f"\n**Kuis pada Pertemuan {mno}:** Belum ada kuis yang dibuat untuk pertemuan ini.")
            return "\n".join(lines)

        # 2. Check for Excel recap / export request
        if "rekap" in q_lower or "excel" in q_lower or "unduh" in q_lower or "download" in q_lower:
            students = clusters.get("students", [])
            aman = [s for s in students if s.get("grade_risk_code") == "AMAN"]
            rawan_d = [s for s in students if s.get("grade_risk_code") == "RAWAN_D"]
            nilai_e = [s for s in students if s.get("grade_risk_code") == "NILAI_E"]
            cc = db.get_active_class_code()
            return (
                f"**Rekapitulasi Presensi & Evaluasi Akademik (Kelas {cc})**\n\n"
                f"- Total Mahasiswa Terdaftar: **{len(students)} Mahasiswa**\n"
                f"- Kategori Aman (Presensi >= 75%): **{len(aman)} Mahasiswa**\n"
                f"- Rawan Nilai D (Presensi 50% - 74.9%): **{len(rawan_d)} Mahasiswa**\n"
                f"- Terancam Nilai E (Presensi < 50%): **{len(nilai_e)} Mahasiswa**\n\n"
                "Anda dapat mengunduh berkas rekap lengkap format Excel (.xlsx) melalui tautan berikut:\n\n"
                "[Unduh Berkas Excel Rekap Lengkap](/api/export/attendance-excel)\n"
            )

        # 3. Quiz / leaderboard / pending query
        if any(w in q_lower for w in ["kuis", "quiz", "leaderboard", "peringkat", "belum mengerjakan", "belum ikut"]):
            q_info = self._tool_get_quizzes_info(include_leaderboard=True)
            qzs = q_info.get("quizzes", [])
            if not qzs:
                return "Belum ada kuis yang tersimpan di database saat ini."
            lines = [f"**Daftar Kuis Tersimpan ({q_info['total_quizzes']} kuis):**"]
            for q in qzs[:6]:
                lines.append(
                    f"- **P{q['meeting_no']} ({q['class_code']}):** {q['title']} | Kode `{q['quiz_code']}` | Rerata **{q['avg_score']}%** ({q['submission_count']} responden)"
                )
            top = qzs[0]
            pending = top.get("pending_students", [])
            if pending:
                names_preview = ", ".join(f"{p['name']} ({p['nim']})" for p in pending[:10])
                lines.append(f"\n**Belum mengerjakan pada `{top['quiz_code']}` ({len(pending)} mhs):** {names_preview}" + (" ..." if len(pending) > 10 else ""))
            return "\n".join(lines)

        if "nilai d" in q_lower or "nilai e" in q_lower or "bawah 75" in q_lower or "< 75" in q_lower or "rawan" in q_lower or "kehadiran" in q_lower or "absen" in q_lower:
            students = clusters.get("students", [])
            rawan_d = [s for s in students if s.get("grade_risk_code") == "RAWAN_D"]
            nilai_e = [s for s in students if s.get("grade_risk_code") == "NILAI_E"]

            res = "**Status Risiko Nilai Berdasarkan Standar Presensi UNPAM:**\n\n"
            res += f"- **Terancam Nilai E (Presensi < 50%):** {len(nilai_e)} Mahasiswa\n"
            for s in nilai_e:
                res += f"  * **{s['name']}** (NIM: `{s['nim']}`) - Presensi: `{s['attendance_rate']}%` (Hadir {s['hadir_count']}/{s['total_meetings']} sesi)\n"

            res += f"\n- **Rawan Nilai D (Presensi 50% - 74.9%):** {len(rawan_d)} Mahasiswa\n"
            for s in rawan_d:
                res += f"  * **{s['name']}** (NIM: `{s['nim']}`) - Presensi: `{s['attendance_rate']}%` (Hadir {s['hadir_count']}/{s['total_meetings']} sesi)\n"

            res += "\nCatatan Akademik: Mahasiswa dengan kehadiran di bawah 75% belum memenuhi syarat kelulusan UAS reguler UNPAM."
            return res

        if "at-risk" in q_lower or "berisiko" in q_lower or "remedial" in q_lower or "pendampingan" in q_lower:
            at_risk = clusters.get("clusters", {}).get("At-Risk", [])
            res = f"Berdasarkan analisis klastering **K-Means**, terdapat **{len(at_risk)} mahasiswa** dalam kategori **At-Risk** (perlu pendampingan):\n\n"
            for s in at_risk:
                res += f"- **{s['name']}** (NIM: `{s['nim']}`) - Rerata Kuis: `{s['quiz_avg']}` | Kehadiran: `{s['attendance_rate']}%`\n"
            res += "\nRekomendasi: Jadwalkan sesi tutorial singkat atau kuis remedial terarah pada subtopik kritis."
            return res

        if "kritis" in q_lower or "sulit" in q_lower or "review" in q_lower or "wbs" in q_lower:
            crit = dashboard.get("critical_subtopics", [])
            res = "Berdasarkan **Item Difficulty Index (P < 0.40)**, topik yang paling membutuhkan pengulasan kelas adalah:\n\n"
            for t in crit:
                res += f"- **{t['subtopic']}** (Indeks P = {t['difficulty_p']})\n"
            if not crit:
                res = "Saat ini seluruh subtopik kuis yang telah dievaluasi masih berada di atas batas kesulitan kritis (P >= 0.40)."
            return res

        # 4. Lookup NIM or student name fallback
        nim_match = re.search(r"\b\d{8,14}\b", q_lower)
        if nim_match:
            st_res = self._tool_search_students_and_scores(query=nim_match.group(0))
            if st_res.get("total_matched", 0) > 0:
                s = st_res["students"][0]
                return (
                    f"**Profil Mahasiswa ({s['class_code']})**\n"
                    f"- **Nama:** {s['name']} (`{s['nim']}`)\n"
                    f"- **Kehadiran:** {s['attendance_rate']}% ({s['hadir_count']}/{s['evaluated_meetings']} sesi) — Status: `{s['grade_risk_code']}`\n"
                    f"- **Rerata Nilai Kuis:** {s['quiz_avg']} ({s['quiz_submissions_count']} kuis)"
                )

        return (
            "Saya **Asisten Akademik ACAD Assistant** (mode baca / *read-only*).\n\n"
            "Anda dapat menanyakan:\n"
            "- Topik RPS dan kuis di pertemuan tertentu (contoh: *\"Pertemuan 7 quiznya tentang apa?\"*)\n"
            "- Rekap kehadiran mahasiswa (< 75% atau status hadir per pertemuan)\n"
            "- Nilai kuis mahasiswa, leaderboard, dan siapa yang belum mengerjakan\n"
            "- Daftar mahasiswa yang perlu pendampingan dan topik yang perlu diulas"
        )

    def _parse_quiz_json(self, raw_output: str) -> List[Dict[str, Any]]:
        if not raw_output:
            return []
        try:
            clean_json = re.sub(r"```json|```", "", raw_output).strip()
            data = json.loads(clean_json)
            if isinstance(data, list) and len(data) > 0:
                out: List[Dict[str, Any]] = []
                for idx, q in enumerate(data, start=1):
                    if not isinstance(q, dict):
                        continue
                    q_copy = dict(q)
                    q_copy["id"] = idx
                    if "type" not in q_copy:
                        q_copy["type"] = "essay" if not q_copy.get("options") else "pg"
                    if q_copy["type"] == "pg" and not q_copy.get("options"):
                        q_copy["options"] = ["A. Opsi A", "B. Opsi B", "C. Opsi C", "D. Opsi D"]
                    out.append(q_copy)
                return out
        except Exception:
            pass
        return []

    def generate_quiz(
        self,
        topic: str,
        content_text: str = "",
        count: int = 10,
        quiz_type: str = "pg",
        pg_count: Optional[int] = None,
        essay_count: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        Generates configurable quiz questions (PG, Essay, or Mixed) with subtopics and explanations.
        count: number of questions (default 10, range 1-50 for kuis/UTS/UAS).
        quiz_type: 'pg' (Pilihan Ganda), 'essay' (Uraian), or 'mixed' (Campuran PG & Essay).
        """
        if pg_count is not None and essay_count is not None:
            safe_pg = max(0, min(50, int(pg_count)))
            safe_es = max(0, min(50, int(essay_count)))
            if safe_pg + safe_es > 50:
                scale = 50.0 / float(safe_pg + safe_es)
                safe_pg = max(0, int(round(safe_pg * scale)))
                safe_es = max(0, 50 - safe_pg)
            safe_count = safe_pg + safe_es
            if safe_count == 0:
                safe_pg = 5
                safe_count = 5
        else:
            safe_count = max(1, min(50, int(count or 5)))
            if quiz_type == "pg":
                safe_pg = safe_count
                safe_es = 0
            elif quiz_type == "essay":
                safe_pg = 0
                safe_es = safe_count
            else:
                if safe_count == 1:
                    safe_pg = 1
                    safe_es = 0
                else:
                    safe_es = max(1, safe_count // 3)
                    safe_pg = max(1, safe_count - safe_es)

        system_instruction = (
            "Anda adalah pembuat soal kuis/UTS/UAS perkuliahan perguruan tinggi di Universitas Pamulang. "
            "Seluruh soal WAJIB dibuat secara ketat mengacu pada isi bahan ajar / modul PDF/PPT/Word yang disediakan pengguna. "
            "Keluarkan output HANYA berupa JSON valid tanpa markdown formatting tambahan atau pembungkus lain. "
            "Format JSON harus berupa array of objects dengan struktur: "
            "[{\"id\": 1, \"type\": \"pg\", \"question\": \"...\", \"options\": [\"A. ...\", \"B. ...\", \"C. ...\", \"D. ...\"], \"correct\": \"A\", \"subtopic\": \"...\", \"explanation\": \"...\"}, "
            "{\"id\": 2, \"type\": \"essay\", \"question\": \"...\", \"options\": [], \"correct\": \"Inti jawaban referensi...\", \"rubric\": \"Kriteria penilaian...\", \"subtopic\": \"...\", \"explanation\": \"...\"}]"
        )

        # Split large UTS/UAS requests (>15 items) into batches <= 15 questions so Gemini JSON never truncates
        max_per_batch = 15
        batches: List[Tuple[int, int]] = []
        rem_pg, rem_es = safe_pg, safe_es
        while rem_pg + rem_es > 0:
            take_pg = min(rem_pg, max_per_batch)
            take_es = min(rem_es, max(0, max_per_batch - take_pg))
            if take_pg + take_es == 0:
                break
            batches.append((take_pg, take_es))
            rem_pg -= take_pg
            rem_es -= take_es

        full_text = str(content_text or "").strip()
        if not full_text:
            full_text = "Silabus standar Manajemen Proyek Informatika (SDLC, WBS, Scheduling, Cost EVA, Risk Mitigation)"
        elif len(full_text) > 10000:
            full_text = full_text[:10000]

        parsed_questions: List[Dict[str, Any]] = []
        num_batches = max(1, len(batches))
        chunk_len = max(1200, len(full_text) // num_batches)
        seen_q_texts = set()

        def _run_quiz_batch(b_idx: int, b_pg: int, b_es: int) -> List[Dict[str, Any]]:
            if b_pg > 0 and b_es > 0:
                b_instr = f"Buatkan tepat {b_pg} butir soal PILIHAN GANDA ('type': 'pg', 4 opsi A-D) dan {b_es} butir soal ESSAY/URAIAN ('type': 'essay', 'options': [], sertakan 'rubric')."
            elif b_es > 0:
                b_instr = f"Buatkan tepat {b_es} butir soal ESSAY / URAIAN ANALITIS ('type': 'essay', 'options': [], sertakan 'rubric')."
            else:
                b_instr = f"Buatkan tepat {b_pg} butir soal PILIHAN GANDA ('type': 'pg', 4 opsi: A, B, C, D)."

            start_c = b_idx * chunk_len if len(full_text) > chunk_len else 0
            slice_text = full_text[start_c:start_c + 4500] or full_text[:4500]
            prompt = f"""
{b_instr} (Bagian {b_idx + 1} dari {num_batches}) untuk mahasiswa semester 7 perguruan tinggi.
Topik Perkuliahan: {topic}
Fokus Sub-Bagian: Paket Soal Bagian {b_idx + 1}
Bahan Materi / Referensi:
{slice_text}

Persyaratan:
- Soal harus relevan, aplikatif, beragam konsep, dan memetakan sub-topik secara spesifik.
- Untuk PG: 4 opsi jawaban berkualitas (A, B, C, D) dengan 1 kunci jawaban tepat.
- Untuk Essay: pertanyaan eksploratif berbasis studi kasus nyata dan kriteria rubrik penilaian yang jelas.
- Keluarkan HANYA JSON array valid!
"""
            tok_budget = 4096 if (b_pg + b_es) <= 15 else 6144
            raw_output = self._call_gemini(prompt, system_instruction, max_output_tokens=tok_budget, timeout=15)
            return self._parse_quiz_json(raw_output)

        if len(batches) <= 1:
            batch_results = [_run_quiz_batch(0, batches[0][0], batches[0][1])] if batches else []
        else:
            with ThreadPoolExecutor(max_workers=min(4, len(batches))) as pool:
                futures = [pool.submit(_run_quiz_batch, b_idx, b_pg, b_es) for b_idx, (b_pg, b_es) in enumerate(batches)]
                batch_results = [f.result() for f in futures]

        for batch_items in batch_results:
            for item in batch_items:
                q_norm = str(item.get("question", "")).strip().lower()
                if q_norm and q_norm not in seen_q_texts:
                    seen_q_texts.add(q_norm)
                    parsed_questions.append(item)

        # Fill any shortfall deterministically so requested 1..50 count is guaranteed cleanly
        if len(parsed_questions) < safe_count:
            cur_pg = sum(1 for q in parsed_questions if q.get("type") != "essay")
            cur_es = sum(1 for q in parsed_questions if q.get("type") == "essay")
            need_pg = max(0, safe_pg - cur_pg)
            need_es = max(0, safe_es - cur_es)
            if need_pg + need_es < (safe_count - len(parsed_questions)):
                need_pg += (safe_count - len(parsed_questions)) - (need_pg + need_es)
            fallback_items = self._generate_deterministic_quiz(
                topic, need_pg + need_es, quiz_type, need_pg, need_es
            )
            parsed_questions.extend(fallback_items)

        final_questions = parsed_questions[:safe_count]
        for idx, q in enumerate(final_questions, start=1):
            q["id"] = idx
        return final_questions

    def _generate_deterministic_quiz(self, topic: str, count: int, quiz_type: str, target_pg: int = 5, target_es: int = 2) -> List[Dict[str, Any]]:
        """Fallback deterministic quiz generator covering diverse PM topics with exact PG & Essay counts."""
        """Fallback deterministic quiz generator covering diverse PM topics."""
        questions = []
        templates_pg = [
            {
                "question": f"Dalam konteks '{topic}', apakah sasaran utama yang ingin dicapai oleh manajer proyek?",
                "options": [
                    "A. Menyelesaikan seluruh deliverables sesuai batasan Scope, Time, dan Cost",
                    "B. Memaksimalkan penambahan fitur baru tanpa persetujuan stakeholder",
                    "C. Mengurangi dokumentasi teknis seminimal mungkin",
                    "D. Mengeliminasi seluruh risiko proyek menjadi nol mutlak"
                ],
                "correct": "A",
                "subtopic": f"Prinsip Dasar {topic}",
                "explanation": "Manajer proyek bertanggung jawab mencapai deliverables sesuai batasan Triple Constraint."
            },
            {
                "question": f"Indikator kunci keberhasilan evaluasi pada '{topic}' adalah?",
                "options": [
                    "A. Jumlah baris kode yang ditulis programmer per hari",
                    "B. Tingkat kepatuhan jadwal dan kualitas hasil kerja terhadap baseline",
                    "C. Penggantian metodologi setiap minggu",
                    "D. Menghindari evaluasi berkala bersama klien"
                ],
                "correct": "B",
                "subtopic": f"Metrik Kinerja {topic}",
                "explanation": "Kinerja proyek diukur dari kesesuaian progres aktual terhadap baseline rencana kerja yang disepakati."
            },
            {
                "question": f"Langkah preventif utama saat terjadi hambatan tak terduga pada '{topic}' adalah?",
                "options": [
                    "A. Melakukan eskalasi dan analisis akar masalah (Root Cause Analysis)",
                    "B. Mengabaikan kendala sampai batas waktu penyerahan akhir",
                    "C. Mengganti seluruh anggota tim secara sepihak",
                    "D. Menolak berkomunikasi dengan sponsor proyek"
                ],
                "correct": "A",
                "subtopic": f"Mitigasi Kendala {topic}",
                "explanation": "Analisis akar masalah (Root Cause Analysis) diperlukan untuk menentukan tindakan korektif yang tepat sasaran."
            },
            {
                "question": f"Manakah dari pernyataan berikut yang paling tepat mengenai integrasi perubahan pada '{topic}'?",
                "options": [
                    "A. Setiap Change Request wajib melalui proses evaluasi Change Control Board (CCB)",
                    "B. Perubahan lingkup kerja bebas dilakukan oleh developer kapan saja",
                    "C. Biaya tambahan perubahan harus ditanggung pribadi oleh developer",
                    "D. Perubahan tidak perlu dicatat dalam dokumen project plan"
                ],
                "correct": "A",
                "subtopic": f"Manajemen Perubahan {topic}",
                "explanation": "Perubahan lingkup memerlukan persetujuan formal CCB agar tidak terjadi scope creep."
            },
            {
                "question": f"Bagaimana strategi alokasi sumber daya yang paling optimal dalam implementasi '{topic}'?",
                "options": [
                    "A. Menggunakan teknik Resource Leveling untuk meratakan beban kerja tim",
                    "B. Memberikan lembur terus-menerus tanpa batasan waktu",
                    "C. Menyerahkan seluruh pekerjaan kritis hanya kepada satu orang engineer",
                    "D. Menghentikan sementara pengujian mutu demi percepatan coding"
                ],
                "correct": "A",
                "subtopic": f"Optimalisasi Sumber Daya {topic}",
                "explanation": "Resource Leveling menyeimbangkan beban tugas tim tanpa memicu burnout atau bottleneck."
            }
        ]

        templates_essay = [
            {
                "question": f"Jelaskan analisis Anda mengenai bagaimana prinsip '{topic}' diterapkan dalam mengendalikan risiko keterlambatan pada proyek sistem enterprise!",
                "options": [],
                "correct": f"Identifikasi risiko awal, pembuatan contingency buffer, pelacakan Critical Path, dan koordinasi harian tim.",
                "rubric": "Memuat minimal 3 elemen: (1) Identifikasi risiko/Critical Path, (2) Mitigasi konkret/contingency buffer, (3) Mekanisme monitoring/komunikasi stakeholder.",
                "subtopic": f"Analisis Risiko {topic}",
                "explanation": "Penerapan manajemen risiko sistemik menjaga stabilitas delivery jadwal proyek."
            },
            {
                "question": f"Uraikan langkah strategis seorang Project Manager dalam menyelesaikan konflik prioritas antara timeline dan kualitas software pada fase '{topic}'!",
                "options": [],
                "correct": "Negosiasi scope, trade-off analysis, prioritasi fitur MoSCoW, serta transparansi ke sponsor.",
                "rubric": "Mencakup analisis dampak (Trade-off), prioritas fitur MVP (MoSCoW), dan persetujuan formal stakeholder.",
                "subtopic": f"Penyelesaian Masalah {topic}",
                "explanation": "Trade-off analysis yang transparan mencegah penurunan mutu sistem tanpa persetujuan klien."
            },
            {
                "question": f"Diskusikan metrik evaluasi yang paling efektif untuk mengukur efisiensi biaya dan performa tim pada topik '{topic}'!",
                "options": [],
                "correct": "Earned Value Analysis (CPI dan SPI), burn-down chart, dan defect density pasca-rilis.",
                "rubric": "Menjelaskan formula/konsep CPI/SPI, indikator efisiensi progres, dan pengendalian variance.",
                "subtopic": f"Evaluasi Biaya & Mutu {topic}",
                "explanation": "Metrik kuantitatif memberikan bukti objektif kesehatan proyek secara finansial dan operasional."
            }
        ]

        # 1. Generate PG Questions
        for i in range(target_pg):
            qid = len(questions) + 1
            t = templates_pg[i % len(templates_pg)]
            q_txt = t["question"] if i < len(templates_pg) else f"[Butir #{i + 1}] {t['question']}"
            questions.append({
                "id": qid,
                "type": "pg",
                "question": q_txt,
                "options": t["options"],
                "correct": t["correct"],
                "subtopic": t["subtopic"],
                "explanation": t["explanation"]
            })

        # 2. Generate Essay Questions
        for i in range(target_es):
            qid = len(questions) + 1
            t = templates_essay[i % len(templates_essay)]
            q_txt = t["question"] if i < len(templates_essay) else f"[Uraian #{i + 1}] {t['question']}"
            questions.append({
                "id": qid,
                "type": "essay",
                "question": q_txt,
                "options": [],
                "correct": t["correct"],
                "rubric": t["rubric"],
                "subtopic": t["subtopic"],
                "explanation": t["explanation"]
            })
        return questions

    def grade_essay(
        self,
        question: str,
        rubric: str,
        student_answer: str
    ) -> Dict[str, Any]:
        """
        Grades student essay answer semantically (0-100) using Gemini or rule-based semantic fallback.
        Returns dict: {"score": float, "feedback": str}
        """
        clean_ans = str(student_answer or "").strip()
        if not clean_ans:
            return {
                "score": 0.0,
                "feedback": "Jawaban kosong tidak mendapatkan poin."
            }

        system_instruction = (
            "Anda adalah Dosen Penilai Ujian Essay Akademik. "
            "Evaluasi jawaban essay mahasiswa secara adil, objektif, dan berikan skor 0.0 - 100.0 "
            "serta umpan balik konstruktif 1-2 kalimat dalam format JSON: "
            "{\"score\": 85.0, \"feedback\": \"Penjelasan konsep sangat tepat...\"} "
            "Keluarkan HANYA JSON valid tanpa teks lain!"
        )

        prompt = f"""
Pertanyaan:
{question}

Kriteria Rubrik Penilaian:
{rubric}

Jawaban Mahasiswa:
{clean_ans}

Evaluasi pemahaman konsep, kelengkapan argumen, dan kesesuaian dengan kriteria rubrik. Berikan skor (0-100) dan umpan balik singkat.
"""
        raw = self._call_gemini(prompt, system_instruction)
        if raw:
            try:
                clean_json = re.sub(r"```json|```", "", raw).strip()
                data = json.loads(clean_json)
                if "score" in data:
                    score = float(data["score"])
                    feedback = str(data.get("feedback") or "Jawaban telah dievaluasi dengan baik.")
                    return {"score": round(max(0.0, min(100.0, score)), 1), "feedback": feedback}
            except Exception:
                pass

        # Fallback semantic heuristic grading
        words = clean_ans.split()
        word_count = len(words)
        
        # Keyword relevance check
        rubric_words = set(re.findall(r"\w{4,}", rubric.lower()))
        answer_words = set(re.findall(r"\w{4,}", clean_ans.lower()))
        overlap = rubric_words.intersection(answer_words)
        coverage = (len(overlap) / len(rubric_words)) if rubric_words else 0.5
        
        base_score = 50.0
        if word_count >= 30:
            base_score += 20.0
        elif word_count >= 15:
            base_score += 10.0
            
        base_score += round(coverage * 30.0, 1)
        final_score = round(max(20.0, min(100.0, base_score)), 1)
        
        feedback = f"Jawaban mencakup {len(overlap)} kata kunci esensial ({round(coverage*100)}% kesesuaian materi) dengan kedalaman penjelasan memadai."
        return {"score": final_score, "feedback": feedback}


rag_engine = RAGEngine()
