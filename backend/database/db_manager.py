"""
Database Manager for ACAD Assistant.
Manages SQLite storage for Students, Meetings, Attendance, Quizzes, Submissions, and Psychometrics.
"""

import csv
import json
import math
import os
import re
import secrets
import shutil
import sqlite3
import tempfile
import threading
import time
from contextlib import nullcontext
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from database.db_compat import PGPoolManager, resolve_supabase_dsn
try:
    from utils.security import hash_password, needs_password_rehash, verify_password
except ImportError:
    from backend.utils.security import hash_password, needs_password_rehash, verify_password

WIB_TZ = timezone(timedelta(hours=7))


def now_wib() -> datetime:
    """Returns current naive datetime in Asia/Jakarta (WIB / UTC+7)."""
    return datetime.now(WIB_TZ).replace(tzinfo=None)


def _read_csv_students(csv_path: str, class_code: str = "07TPLP003") -> List[Tuple[str, str, str]]:
    """Reads (nim, name, class_code) seed records from CSV using Python stdlib csv."""
    rows: List[Tuple[str, str, str]] = []
    with open(csv_path, mode="r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            nim = str(row.get("NIM") or "").strip()
            nama = str(row.get("Nama") or "").strip()
            if nim and nama:
                rows.append((nim, nama, class_code))
    return rows


DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "acad_assistant.db")
CSV_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "mahasiswa.csv")


class DatabaseManager:
    """Thread-safe Dual-Mode Database Manager (PostgreSQL/Supabase & SQLite fallback)."""

    def __init__(self, db_path: str = DB_PATH):
        self.db_path = os.path.abspath(db_path)
        self._lock = threading.Lock()
        self.active_class_code = '07TPLP003'
        self._active_meeting_cache: Dict[str, Tuple[float, Optional[Dict[str, Any]]]] = {}
        self._active_meeting_cache_lock = threading.Lock()
        self._active_meeting_cache_ttl = 15.0
        self._pg_pool: Optional[PGPoolManager] = None
        self.backend = "sqlite"
        self.is_postgres = False
        self._pg_lecturers_id_text = False

        backend_pref = (os.environ.get("ACAD_DB_BACKEND") or "auto").strip().lower()
        explicit_sqlite = (os.path.abspath(db_path) != os.path.abspath(DB_PATH))
        supa_dsn = resolve_supabase_dsn() if (not explicit_sqlite and backend_pref != "sqlite") else ""

        if supa_dsn and backend_pref in ("auto", "postgres"):
            try:
                self._pg_pool = PGPoolManager(supa_dsn)
                self.backend = "postgres"
                self.is_postgres = True
            except Exception as exc:
                if backend_pref == "postgres":
                    raise RuntimeError(f"PostgreSQL connection failed: {exc}") from exc
                print(f"[DB] Peringatan: Koneksi Supabase tidak tersedia ({type(exc).__name__}), beralih ke SQLite lokal.")
                self._pg_pool = None

        self._readonly_tmp_sqlite = False
        if not self.is_postgres:
            readonly_env = bool(
                os.environ.get("VERCEL")
                or os.environ.get("VERCEL_ENV")
                or os.environ.get("AWS_LAMBDA_FUNCTION_NAME")
                or (os.environ.get("ACAD_READONLY_FS", "").strip().lower() in ("1", "true", "yes"))
            )
            parent_dir = os.path.dirname(self.db_path)
            writable = False
            if not readonly_env:
                try:
                    os.makedirs(parent_dir, exist_ok=True)
                    probe_path = os.path.join(parent_dir, f".write_probe_{os.getpid()}")
                    with open(probe_path, "w", encoding="utf-8") as pf:
                        pf.write("ok")
                    os.remove(probe_path)
                    writable = True
                except OSError:
                    writable = False

            if not writable:
                tmp_db = os.path.join(tempfile.gettempdir(), os.path.basename(self.db_path))
                if os.path.exists(self.db_path) and not os.path.exists(tmp_db):
                    try:
                        shutil.copy2(self.db_path, tmp_db)
                    except OSError:
                        pass
                self.db_path = tmp_db
                self._readonly_tmp_sqlite = True
                os.makedirs(os.path.dirname(self.db_path), exist_ok=True)

        self.init_database()

    def get_backend_info(self) -> Dict[str, Any]:
        """Returns active database backend metadata without leaking credentials."""
        return {
            "backend": self.backend,
            "is_postgres": self.is_postgres,
            "pooled": self._pg_pool is not None,
            "readonly_tmp_sqlite": self._readonly_tmp_sqlite,
            "active_class_code": self.active_class_code,
        }

    def _db_lock(self):
        """Uses mutex lock for local SQLite file writes, while PostgreSQL relies on thread-safe pool + MVCC."""
        return nullcontext() if self.is_postgres else self._lock

    def get_connection(self):
        if self.is_postgres and self._pg_pool is not None:
            return self._pg_pool.acquire()
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _insert_returning_id(self, cur, sql: str, params: Tuple[Any, ...]) -> int:
        """Executes an INSERT and returns generated primary key id for both PostgreSQL and SQLite."""
        clean_sql = sql.strip().rstrip(";")
        if self.is_postgres:
            cur.execute(f"{clean_sql} RETURNING id", params)
            row = cur.fetchone()
            return int(row[0]) if row else 0
        cur.execute(clean_sql, params)
        return int(cur.lastrowid or 0)

    def _init_postgres_database(self) -> None:
        """Verifies PostgreSQL/Supabase schema and seeds missing defaults in minimal round-trips."""
        schema_path = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..", "..", "scripts", "supabase_schema.sql")
        )
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("""
                SELECT
                    (SELECT COUNT(*) FROM information_schema.tables
                     WHERE table_schema = 'public'
                       AND table_name IN ('courses', 'classes', 'lecturers', 'students', 'meetings',
                                          'attendance', 'quizzes', 'quiz_submissions',
                                          'quiz_active_sessions', 'topic_mastery', 'chat_messages')) AS tbl_cnt,
                    (SELECT data_type || ':' || COALESCE(column_default, '')
                     FROM information_schema.columns
                     WHERE table_schema = 'public' AND table_name = 'lecturers' AND column_name = 'id'
                     LIMIT 1) AS lect_id_meta,
                    (SELECT COUNT(*) FROM information_schema.columns
                     WHERE table_schema = 'public' AND table_name = 'lecturers' AND column_name = 'avatar_url') AS has_avatar,
                    (SELECT COUNT(*) FROM information_schema.columns
                     WHERE table_schema = 'public' AND table_name = 'lecturers' AND column_name = 'role') AS has_role,
                    (SELECT COUNT(*) FROM information_schema.columns
                     WHERE table_schema = 'public' AND table_name = 'meetings'
                       AND column_name IN ('gps_required', 'gps_lat', 'gps_lng', 'gps_radius_m', 'gps_label', 'qr_open')) AS gps_cols_cnt,
                    (SELECT COUNT(*) FROM information_schema.columns
                     WHERE table_schema = 'public' AND table_name = 'classes'
                       AND column_name IN ('display_code', 'cohort_code')) AS cls_cols_cnt,
                    (SELECT COUNT(*) FROM information_schema.columns
                     WHERE table_schema = 'public' AND table_name = 'quiz_submissions'
                       AND column_name IN ('essay_photo_data', 'essay_graded')) AS sub_cols_cnt
            """)
            meta = cur.fetchone()
            tbl_cnt = int(meta["tbl_cnt"] or 0) if meta else 0
            lect_id_meta = str(meta["lect_id_meta"] or "") if meta else ""
            has_avatar = int(meta["has_avatar"] or 0) if meta else 0
            has_role = int(meta["has_role"] or 0) if meta else 0
            gps_cols_cnt = int(meta["gps_cols_cnt"] or 0) if meta else 0
            cls_cols_cnt = int(meta["cls_cols_cnt"] or 0) if meta else 0
            sub_cols_cnt = int(meta["sub_cols_cnt"] or 0) if meta else 0

            if tbl_cnt < 11 and os.path.exists(schema_path):
                with open(schema_path, "r", encoding="utf-8") as sf:
                    schema_sql = sf.read()
                cur.execute(schema_sql)
                conn.commit()
                cur.execute("""
                    SELECT
                        (SELECT data_type || ':' || COALESCE(column_default, '')
                         FROM information_schema.columns
                         WHERE table_schema = 'public' AND table_name = 'lecturers' AND column_name = 'id'
                         LIMIT 1) AS lect_id_meta,
                        (SELECT COUNT(*) FROM information_schema.columns
                         WHERE table_schema = 'public' AND table_name = 'lecturers' AND column_name = 'avatar_url') AS has_avatar,
                        (SELECT COUNT(*) FROM information_schema.columns
                         WHERE table_schema = 'public' AND table_name = 'lecturers' AND column_name = 'role') AS has_role,
                        (SELECT COUNT(*) FROM information_schema.columns
                         WHERE table_schema = 'public' AND table_name = 'meetings'
                           AND column_name IN ('gps_required', 'gps_lat', 'gps_lng', 'gps_radius_m', 'gps_label', 'qr_open')) AS gps_cols_cnt,
                        (SELECT COUNT(*) FROM information_schema.columns
                         WHERE table_schema = 'public' AND table_name = 'classes'
                           AND column_name IN ('display_code', 'cohort_code')) AS cls_cols_cnt,
                        (SELECT COUNT(*) FROM information_schema.columns
                         WHERE table_schema = 'public' AND table_name = 'quiz_submissions'
                           AND column_name IN ('essay_photo_data', 'essay_graded')) AS sub_cols_cnt
                """)
                meta2 = cur.fetchone()
                lect_id_meta = str(meta2["lect_id_meta"] or "") if meta2 else ""
                has_avatar = int(meta2["has_avatar"] or 0) if meta2 else 0
                has_role = int(meta2["has_role"] or 0) if meta2 else 0
                gps_cols_cnt = int(meta2["gps_cols_cnt"] or 0) if meta2 else 0
                cls_cols_cnt = int(meta2["cls_cols_cnt"] or 0) if meta2 else 0
                sub_cols_cnt = int(meta2["sub_cols_cnt"] or 0) if meta2 else 0

            dt_part, _, def_part = lect_id_meta.partition(":")
            self._pg_lecturers_id_text = (dt_part in ("text", "character varying") and def_part == "")

            if has_avatar == 0:
                cur.execute("ALTER TABLE lecturers ADD COLUMN IF NOT EXISTS avatar_url TEXT DEFAULT ''")
                conn.commit()
            if has_role == 0:
                cur.execute("ALTER TABLE lecturers ADD COLUMN IF NOT EXISTS role TEXT DEFAULT 'lecturer'")
                cur.execute("UPDATE lecturers SET role = 'lecturer' WHERE role IS NULL OR role = ''")
                conn.commit()
            if gps_cols_cnt < 6:
                for ddl in (
                    "ALTER TABLE meetings ADD COLUMN IF NOT EXISTS gps_required INTEGER DEFAULT 1",
                    "ALTER TABLE meetings ADD COLUMN IF NOT EXISTS gps_lat DOUBLE PRECISION",
                    "ALTER TABLE meetings ADD COLUMN IF NOT EXISTS gps_lng DOUBLE PRECISION",
                    "ALTER TABLE meetings ADD COLUMN IF NOT EXISTS gps_radius_m INTEGER DEFAULT 150",
                    "ALTER TABLE meetings ADD COLUMN IF NOT EXISTS gps_label TEXT DEFAULT ''",
                    "ALTER TABLE meetings ADD COLUMN IF NOT EXISTS qr_open INTEGER DEFAULT 0",
                ):
                    cur.execute(ddl)
                conn.commit()
            if cls_cols_cnt < 2:
                cur.execute("ALTER TABLE classes ADD COLUMN IF NOT EXISTS display_code TEXT DEFAULT ''")
                cur.execute("ALTER TABLE classes ADD COLUMN IF NOT EXISTS cohort_code TEXT DEFAULT ''")
                conn.commit()
            if sub_cols_cnt < 2:
                cur.execute("ALTER TABLE quiz_submissions ADD COLUMN IF NOT EXISTS essay_photo_data TEXT")
                cur.execute("ALTER TABLE quiz_submissions ADD COLUMN IF NOT EXISTS essay_graded INTEGER DEFAULT 0")
                conn.commit()

            # Check non-empty status of all 5 base tables in a single query
            cur.execute("""
                SELECT
                    EXISTS (SELECT 1 FROM courses) AS has_courses,
                    EXISTS (SELECT 1 FROM classes) AS has_classes,
                    EXISTS (SELECT 1 FROM lecturers) AS has_lecturers,
                    EXISTS (SELECT 1 FROM students) AS has_students,
                    EXISTS (SELECT 1 FROM meetings) AS has_meetings
            """)
            ex = cur.fetchone()
            # Ensure canonical 6 lecturers (2310-2315) & distinct courses stay in sync
            self._sync_canonical_lecturers_and_classes(cur, conn)

            if ex and ex["has_courses"] and ex["has_classes"] and ex["has_lecturers"] and ex["has_students"] and ex["has_meetings"]:
                conn.close()
                return

            if not (ex and ex["has_courses"]):
                cur.execute("""
                INSERT INTO courses (id, name, code, class_code, prodi, semester, academic_year, sks)
                VALUES ('MPI-07TPLP003', 'Manajemen Proyek Informatika', 'TIF-701', '07TPLP003',
                        'Teknik Informatika S1', 7, '2026/2027 Ganjil', 3)
                ON CONFLICT DO NOTHING
                """)

            if not (ex and ex["has_students"]) and os.path.exists(CSV_PATH):
                csv_rows = _read_csv_students(CSV_PATH, "07TPLP003")
                if csv_rows:
                    cur.executemany(
                        "INSERT INTO students (nim, name, class_code) VALUES (?, ?, ?) ON CONFLICT DO NOTHING",
                        csv_rows,
                    )

            if not (ex and ex["has_meetings"]):
                sample_meetings = [
                    (i, "", "2026-09-08", "active" if i == 1 else "upcoming", "07TPLP003")
                    for i in range(1, 15)
                ]
                cur.executemany(
                    "INSERT INTO meetings (meeting_no, topic, date_str, status, class_code) VALUES (?, ?, ?, ?, ?)",
                    sample_meetings
                )

            conn.commit()
            conn.close()

    @staticmethod
    def _canonical_lecturers_and_classes() -> Tuple[List[Tuple[str, ...]], List[Tuple[Any, ...]]]:
        """Single source of truth for 6 UNPAM lecturers (2310-2315) each teaching 07TPLP001-07TPLP005 of their own course."""
        lecturers = [
            ('2310', 'Budi Apriyanto, S.Kom., M.Kom.', 'Dosen Pengampu Manajemen Proyek Informatika', 'dosen2310@unpam.ac.id', 'dosen#2310', 'Teknik Informatika S-1'),
            ('2311', 'Dr. Safarudin, S.Pd., M.Kom.', 'Dosen Pengampu Keamanan Komputer', 'dosen2311@unpam.ac.id', 'dosen#2311', 'Teknik Informatika S-1'),
            ('2312', 'Lala Septi, S.Pd., M.Kom.', 'Dosen Pengampu Etika Profesi', 'dosen2312@unpam.ac.id', 'dosen#2312', 'Teknik Informatika S-1'),
            ('2313', 'Ahmad Fauzi, S.Kom., M.Kom.', 'Dosen Pengampu Testing dan QA Software', 'dosen2313@unpam.ac.id', 'dosen#2313', 'Teknik Informatika S-1'),
            ('2314', 'Nurul Hidayah, S.Kom., M.Kom.', 'Dosen Pengampu Arsitektur Enterprise', 'dosen2314@unpam.ac.id', 'dosen#2314', 'Teknik Informatika S-1'),
            ('2315', 'Rizky Pratama, S.Kom., M.Kom.', 'Dosen Pengampu Audit Sistem Informasi', 'dosen2315@unpam.ac.id', 'dosen#2315', 'Teknik Informatika S-1'),
        ]
        course_specs = [
            ('2310', 'Manajemen Proyek Informatika', 2, '07TPLP003'),
            ('2311', 'Keamanan Komputer', 3, '07TPLP001'),
            ('2312', 'Etika Profesi', 3, '07TPLP002'),
            ('2313', 'Testing dan QA Software', 2, '07TPLP004'),
            ('2314', 'Arsitektur Enterprise', 2, '07TPLP005'),
            ('2315', 'Audit Sistem Informasi', 2, None),
        ]
        cohorts = ['07TPLP001', '07TPLP002', '07TPLP003', '07TPLP004', '07TPLP005']
        day_slots = [
            'Senin, 07:30 - 09:10 WIB',
            'Selasa, 09:20 - 11:00 WIB',
            'Rabu, 10:00 - 11:40 WIB',
            'Kamis, 07:30 - 09:10 WIB',
            'Jumat, 07:30 - 09:10 WIB',
            'Sabtu, 08:00 - 09:40 WIB',
        ]
        fixed_overrides = {
            ('2310', '07TPLP003'): ('Kamis, 07:30 - 09:10 WIB', 'Ruang 412 (Kampus Viktor)'),
            ('2311', '07TPLP001'): ('Senin, 07:30 - 09:10 WIB', 'Ruang 410 (Kampus Viktor)'),
            ('2312', '07TPLP002'): ('Selasa, 09:20 - 11:00 WIB', 'Ruang 411 (Kampus Viktor)'),
            ('2313', '07TPLP004'): ('Jumat, 07:30 - 09:10 WIB', 'Ruang 413 (Kampus Viktor)'),
            ('2314', '07TPLP005'): ('Sabtu, 08:00 - 09:40 WIB', 'Ruang 414 (Kampus Viktor)'),
        }
        classes: List[Tuple[Any, ...]] = []
        for l_idx, (nidn, course_name, sks, primary_cohort) in enumerate(course_specs):
            for c_idx, cohort in enumerate(cohorts):
                # Keep primary canonical code unprefixed so existing quizzes/attendance/tokens remain compatible
                workspace_code = cohort if cohort == primary_cohort else f"{nidn}-{cohort}"
                sched, room = fixed_overrides.get(
                    (nidn, cohort),
                    (
                        day_slots[(l_idx + c_idx) % len(day_slots)],
                        f"Ruang {401 + ((l_idx * 5 + c_idx) % 15)} (Kampus Viktor)",
                    ),
                )
                classes.append((
                    workspace_code,
                    cohort,
                    cohort,
                    f"{course_name} ({cohort})",
                    course_name,
                    'Teknik Informatika S-1',
                    7,
                    '2026/2027 Ganjil',
                    sched,
                    room,
                    sks,
                    nidn,
                ))
        return lecturers, classes

    @staticmethod
    def _resolve_course_code(course_name: str = "", class_code: str = "", lecturer_nidn: str = "") -> str:
        """Maps course title or lecturer NIDN to official UNPAM course code."""
        cname = str(course_name or "").strip().lower()
        nidn = str(lecturer_nidn or "").strip()
        if "manajemen proyek" in cname or nidn == "2310":
            return "TIF-701"
        if "keamanan komputer" in cname or nidn == "2311":
            return "TIF-702"
        if "etika profesi" in cname or nidn == "2312":
            return "TIF-703"
        if "testing" in cname or "qa" in cname or nidn == "2313":
            return "TIF-704"
        if "arsitektur enterprise" in cname or nidn == "2314":
            return "TIF-705"
        if "audit" in cname or nidn == "2315":
            return "TIF-706"
        return {
            "07TPLP003": "TIF-701",
            "07TPLP001": "TIF-702",
            "07TPLP002": "TIF-703",
            "07TPLP004": "TIF-704",
            "07TPLP005": "TIF-705",
        }.get(str(class_code or "").strip().upper(), "TIF-701")

    @staticmethod
    def _derive_cohort_from_code(class_code: str) -> str:
        clean = str(class_code or "").strip().upper()
        if "-" in clean:
            prefix, suffix = clean.split("-", 1)
            if suffix.startswith("07TPLP") or prefix.isdigit():
                return suffix
        return clean

    def _resolve_cohort_code(self, class_code: Optional[str] = None, cur=None) -> str:
        """Resolves underlying student cohort class_code (e.g. 2310-07TPLP001 -> 07TPLP001)."""
        target = str(class_code or self.active_class_code or "07TPLP003").strip().upper()
        if cur is not None:
            cur.execute("SELECT COALESCE(NULLIF(cohort_code, ''), class_code) AS cohort FROM classes WHERE class_code = ? LIMIT 1", (target,))
            r = cur.fetchone()
            return str(r["cohort"]) if r and r["cohort"] else self._derive_cohort_from_code(target)
        with self._db_lock():
            conn = self.get_connection()
            try:
                c = conn.cursor()
                c.execute("SELECT COALESCE(NULLIF(cohort_code, ''), class_code) AS cohort FROM classes WHERE class_code = ? LIMIT 1", (target,))
                r = c.fetchone()
                return str(r["cohort"]) if r and r["cohort"] else self._derive_cohort_from_code(target)
            finally:
                conn.close()

    def _sync_canonical_lecturers_and_classes(self, cur, conn) -> None:
        """Idempotently ensures canonical admin, 6 lecturers (2310-2315) each with 07TPLP001-07TPLP005, and (SKS * 7) meetings stay in sync."""
        lecturers, classes = self._canonical_lecturers_and_classes()

        # Ensure default portal admin role account ('admin' / 'admin') exists without overwriting edited attributes
        cur.execute("SELECT role FROM lecturers WHERE nidn = 'admin' LIMIT 1")
        admin_row = cur.fetchone()
        admin_synced = False
        if not admin_row or str(admin_row["role"] or "").strip().lower() != "admin":
            cur.execute("UPDATE lecturers SET role = 'lecturer' WHERE role IS NULL OR role = ''")
            admin_tuple = ('admin', 'Administrator Sistem', 'Administrator Portal ACAD', 'admin@unpam.ac.id', 'admin', 'LPTI & Akademik UNPAM', 'admin')
            if self.is_postgres and self._pg_lecturers_id_text:
                cur.execute("""
                INSERT INTO lecturers (id, nidn, name, title, email, password, prodi, role)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(nidn) DO UPDATE SET role = 'admin'
                """, ('admin',) + admin_tuple)
            else:
                cur.execute("""
                INSERT INTO lecturers (nidn, name, title, email, password, prodi, role)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(nidn) DO UPDATE SET role = 'admin'
                """, admin_tuple)
            admin_synced = True

        canonical_codes = [c[0] for c in classes]
        placeholders = ",".join(["?"] * len(canonical_codes))
        cur.execute(
            f"""
            SELECT COUNT(*) AS cnt
            FROM classes
            WHERE class_code IN ({placeholders})
              AND COALESCE(NULLIF(display_code, ''), '') != ''
              AND COALESCE(NULLIF(cohort_code, ''), '') != ''
            """,
            tuple(canonical_codes),
        )
        synced_cls_cnt = int(cur.fetchone()["cnt"] or 0)
        cur.execute("SELECT COUNT(*) AS cnt FROM classes WHERE class_code = '07TPLP006'")
        has_obsolete_006 = int(cur.fetchone()["cnt"] or 0) > 0
        cur.execute("SELECT COUNT(*) AS cnt FROM meetings WHERE class_code = '2315-07TPLP005'")
        has_2315_mtgs = int(cur.fetchone()["cnt"] or 0) >= 14
        cur.execute("SELECT COUNT(*) AS cnt FROM meetings WHERE class_code = '2311-07TPLP003'")
        has_2311_mtgs = int(cur.fetchone()["cnt"] or 0) >= 21

        cur.execute("SELECT name FROM lecturers WHERE nidn = '2310' LIMIT 1")
        row_2310 = cur.fetchone()
        if row_2310 and "Satrio Adjie Wicaksono" in str(row_2310["name"] or ""):
            cur.execute(
                "UPDATE lecturers SET name = 'Budi Apriyanto, S.Kom., M.Kom.' WHERE nidn = '2310'"
            )
            admin_synced = True

        if synced_cls_cnt >= len(classes) and not has_obsolete_006 and has_2315_mtgs and has_2311_mtgs:
            if admin_synced and not getattr(conn, "autocommit", False):
                conn.commit()
            return

        if self.is_postgres and self._pg_lecturers_id_text:
            cur.executemany("""
            INSERT INTO lecturers (id, nidn, name, title, email, password, prodi, role)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'lecturer')
            ON CONFLICT(nidn) DO UPDATE SET
                name = excluded.name,
                title = excluded.title,
                email = excluded.email,
                prodi = excluded.prodi,
                role = COALESCE(NULLIF(lecturers.role, ''), 'lecturer')
            """, [(lect[0],) + lect for lect in lecturers])
        else:
            cur.executemany("""
            INSERT INTO lecturers (nidn, name, title, email, password, prodi, role)
            VALUES (?, ?, ?, ?, ?, ?, 'lecturer')
            ON CONFLICT(nidn) DO UPDATE SET
                name = excluded.name,
                title = excluded.title,
                email = excluded.email,
                prodi = excluded.prodi,
                role = COALESCE(NULLIF(lecturers.role, ''), 'lecturer')
            """, lecturers)

        # Clean up legacy 07TPLP006 workaround now that each of 2310-2315 teaches cohorts 07TPLP001-07TPLP005
        if has_obsolete_006:
            cur.execute("DELETE FROM quiz_active_sessions WHERE quiz_id IN (SELECT id FROM quizzes WHERE meeting_id IN (SELECT id FROM meetings WHERE class_code = '07TPLP006'))")
            cur.execute("DELETE FROM quiz_submissions WHERE quiz_id IN (SELECT id FROM quizzes WHERE meeting_id IN (SELECT id FROM meetings WHERE class_code = '07TPLP006'))")
            cur.execute("DELETE FROM quizzes WHERE meeting_id IN (SELECT id FROM meetings WHERE class_code = '07TPLP006')")
            cur.execute("DELETE FROM attendance WHERE meeting_id IN (SELECT id FROM meetings WHERE class_code = '07TPLP006')")
            cur.execute("DELETE FROM meetings WHERE class_code = '07TPLP006'")
            cur.execute("DELETE FROM students WHERE class_code = '07TPLP006'")
            cur.execute("DELETE FROM classes WHERE class_code = '07TPLP006'")

        cur.executemany("""
        INSERT INTO classes (class_code, display_code, cohort_code, name, course_name, prodi, semester, academic_year, schedule, room, sks, lecturer_nidn)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(class_code) DO UPDATE SET
            display_code = excluded.display_code,
            cohort_code = excluded.cohort_code,
            name = excluded.name,
            course_name = excluded.course_name,
            prodi = excluded.prodi,
            semester = excluded.semester,
            academic_year = excluded.academic_year,
            schedule = excluded.schedule,
            room = excluded.room,
            sks = excluded.sks,
            lecturer_nidn = excluded.lecturer_nidn
        """, classes)

        # Ensure every class offering has (sks * 7) meetings in a single batched check + executemany
        cur.execute(
            f"SELECT class_code, meeting_no FROM meetings WHERE class_code IN ({placeholders})",
            tuple(canonical_codes),
        )
        existing_map: Dict[str, set] = {}
        for row_m in cur.fetchall():
            if row_m["meeting_no"] is not None:
                existing_map.setdefault(str(row_m["class_code"]), set()).add(int(row_m["meeting_no"]))

        module_prefix_by_nidn = {
            "2310": "Manajemen_Proyek_Informatika",
            "2311": "Keamanan_Komputer",
            "2312": "Etika_Profesi",
            "2313": "Testing_QA_Software",
            "2314": "Arsitektur_Enterprise",
            "2315": "Audit_SI",
        }
        missing_rows: List[Tuple[Any, ...]] = []
        for cls in classes:
            ws_code = cls[0]
            cohort = cls[2]
            sks_val = int(cls[10] or 2)
            nidn_val = cls[11]
            target_total = sks_val * 7
            existing_nos = existing_map.get(ws_code, set())
            mod_tag = f"{module_prefix_by_nidn.get(nidn_val, 'Materi')}_{cohort}"
            for m_no in range(1, target_total + 1):
                if m_no not in existing_nos:
                    missing_rows.append((
                        m_no,
                        "",
                        "2026-09-09",
                        "active" if (m_no == 1 and not existing_nos) else "upcoming",
                        ws_code,
                        f"Modul_{m_no:02d}_{mod_tag}.pdf",
                        0,
                    ))
        if missing_rows:
            cur.executemany(
                "INSERT INTO meetings (meeting_no, topic, date_str, status, class_code, modul_filename, qr_open) VALUES (?, ?, ?, ?, ?, ?, ?)",
                missing_rows,
            )
        if not getattr(conn, "autocommit", False):
            conn.commit()

    def init_database(self) -> None:
        """Initializes tables and seeds initial data from mahasiswa.csv."""
        if self.is_postgres:
            self._init_postgres_database()
            return
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()

            # 1. Course Table
            cur.execute("""
            CREATE TABLE IF NOT EXISTS courses (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                code TEXT NOT NULL,
                class_code TEXT NOT NULL,
                prodi TEXT NOT NULL,
                semester INTEGER NOT NULL,
                academic_year TEXT NOT NULL,
                sks INTEGER NOT NULL
            )
            """)

            # 2. Students Table
            cur.execute("""
            CREATE TABLE IF NOT EXISTS students (
                nim TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                class_code TEXT NOT NULL
            )
            """)

            # 3. Meetings Table
            cur.execute("""
            CREATE TABLE IF NOT EXISTS meetings (
                id INTEGER PRIMARY KEY,
                meeting_no INTEGER NOT NULL,
                topic TEXT NOT NULL,
                date_str TEXT NOT NULL,
                status TEXT NOT NULL, -- 'completed', 'active', 'upcoming'
                class_code TEXT DEFAULT '07TPLP003',
                gps_required INTEGER DEFAULT 1,
                gps_lat REAL,
                gps_lng REAL,
                gps_radius_m INTEGER DEFAULT 150,
                gps_label TEXT DEFAULT '',
                qr_open INTEGER DEFAULT 0,
                modul_filename TEXT DEFAULT '',
                sub_cpmk TEXT DEFAULT '',
                metode TEXT DEFAULT '',
                ringkasan_materi TEXT DEFAULT '',
                indikator TEXT DEFAULT ''
            )
            """)
            cur.execute("PRAGMA table_info(meetings)")
            m_cols = [r["name"] for r in cur.fetchall()]
            for col_name, col_ddl in (
                ("class_code", "TEXT DEFAULT '07TPLP003'"),
                ("gps_required", "INTEGER DEFAULT 1"),
                ("gps_lat", "REAL"),
                ("gps_lng", "REAL"),
                ("gps_radius_m", "INTEGER DEFAULT 150"),
                ("gps_label", "TEXT DEFAULT ''"),
                ("qr_open", "INTEGER DEFAULT 0"),
                ("modul_filename", "TEXT DEFAULT ''"),
                ("sub_cpmk", "TEXT DEFAULT ''"),
                ("metode", "TEXT DEFAULT ''"),
                ("ringkasan_materi", "TEXT DEFAULT ''"),
                ("indikator", "TEXT DEFAULT ''"),
            ):
                if col_name not in m_cols:
                    cur.execute(f"ALTER TABLE meetings ADD COLUMN {col_name} {col_ddl}")

            # 4. Attendance Table
            cur.execute("""
            CREATE TABLE IF NOT EXISTS attendance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                meeting_id INTEGER NOT NULL,
                student_nim TEXT NOT NULL,
                status TEXT NOT NULL, -- 'Hadir', 'Belum Hadir', 'Izin', 'Sakit'
                timestamp TEXT,
                method TEXT, -- 'NIM Exact', 'Nama Fuzzy', 'Barcode/QR', 'Manual'
                FOREIGN KEY (meeting_id) REFERENCES meetings (id),
                FOREIGN KEY (student_nim) REFERENCES students (nim),
                UNIQUE(meeting_id, student_nim)
            )
            """)

            # 5. Quizzes Table
            cur.execute("""
            CREATE TABLE IF NOT EXISTS quizzes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                quiz_code TEXT UNIQUE,
                meeting_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                topic TEXT NOT NULL,
                quiz_type TEXT DEFAULT 'pg',
                question_count INTEGER DEFAULT 10,
                questions_json TEXT NOT NULL, -- JSON list of questions
                created_at TEXT NOT NULL,
                is_active INTEGER DEFAULT 1,
                FOREIGN KEY (meeting_id) REFERENCES meetings (id)
            )
            """)
            cur.execute("PRAGMA table_info(quizzes)")
            q_cols = [r["name"] for r in cur.fetchall()]
            if "quiz_code" not in q_cols:
                cur.execute("ALTER TABLE quizzes ADD COLUMN quiz_code TEXT")
                cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_quizzes_code ON quizzes (quiz_code)")
            if "quiz_type" not in q_cols:
                cur.execute("ALTER TABLE quizzes ADD COLUMN quiz_type TEXT DEFAULT 'pg'")
            if "question_count" not in q_cols:
                cur.execute("ALTER TABLE quizzes ADD COLUMN question_count INTEGER DEFAULT 10")
            if "duration_minutes" not in q_cols:
                cur.execute("ALTER TABLE quizzes ADD COLUMN duration_minutes INTEGER DEFAULT 30")
            if "access_close_time" not in q_cols:
                cur.execute("ALTER TABLE quizzes ADD COLUMN access_close_time TEXT")

            # 6. Quiz Submissions Table
            cur.execute("""
            CREATE TABLE IF NOT EXISTS quiz_submissions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                quiz_id INTEGER NOT NULL,
                student_nim TEXT NOT NULL,
                score REAL NOT NULL,
                score_pg REAL DEFAULT 0,
                score_essay REAL DEFAULT 0,
                essay_feedback TEXT,
                answers_json TEXT NOT NULL, -- JSON dict {question_id: choice}
                submitted_at TEXT NOT NULL,
                FOREIGN KEY (quiz_id) REFERENCES quizzes (id),
                FOREIGN KEY (student_nim) REFERENCES students (nim),
                UNIQUE(quiz_id, student_nim)
            )
            """)
            cur.execute("PRAGMA table_info(quiz_submissions)")
            sub_cols = [r["name"] for r in cur.fetchall()]
            if "score_pg" not in sub_cols:
                cur.execute("ALTER TABLE quiz_submissions ADD COLUMN score_pg REAL DEFAULT 0")
            if "score_essay" not in sub_cols:
                cur.execute("ALTER TABLE quiz_submissions ADD COLUMN score_essay REAL DEFAULT 0")
            if "essay_feedback" not in sub_cols:
                cur.execute("ALTER TABLE quiz_submissions ADD COLUMN essay_feedback TEXT")
            if "duration_seconds" not in sub_cols:
                cur.execute("ALTER TABLE quiz_submissions ADD COLUMN duration_seconds INTEGER DEFAULT 120")
            if "essay_photo_data" not in sub_cols:
                cur.execute("ALTER TABLE quiz_submissions ADD COLUMN essay_photo_data TEXT")
            if "essay_graded" not in sub_cols:
                cur.execute("ALTER TABLE quiz_submissions ADD COLUMN essay_graded INTEGER DEFAULT 0")

            # 6b. Quiz Active Sessions Table (Anti-Joki Concurrency Session Lock)
            cur.execute("""
            CREATE TABLE IF NOT EXISTS quiz_active_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                quiz_id INTEGER NOT NULL,
                student_nim TEXT NOT NULL,
                session_token TEXT NOT NULL UNIQUE,
                started_at TEXT NOT NULL,
                last_heartbeat TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'IN_PROGRESS', -- 'IN_PROGRESS', 'SUBMITTED', 'EXPIRED'
                device_info TEXT,
                FOREIGN KEY (quiz_id) REFERENCES quizzes (id),
                FOREIGN KEY (student_nim) REFERENCES students (nim),
                UNIQUE(quiz_id, student_nim)
            )
            """)

            # 7. Topic Mastery & Psychometrics Cache
            cur.execute("""
            CREATE TABLE IF NOT EXISTS topic_mastery (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                quiz_id INTEGER NOT NULL,
                meeting_id INTEGER NOT NULL,
                subtopic TEXT NOT NULL,
                difficulty_p REAL NOT NULL,
                discrimination_d REAL NOT NULL,
                status TEXT NOT NULL, -- 'Mastered', 'Need Review', 'Critical'
                anomaly_alert INTEGER DEFAULT 0,
                calculated_at TEXT NOT NULL,
                FOREIGN KEY (quiz_id) REFERENCES quizzes (id)
            )
            """)

            # 8. Chat History Table
            cur.execute("""
            CREATE TABLE IF NOT EXISTS chat_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                role TEXT NOT NULL, -- 'user', 'assistant'
                content TEXT NOT NULL,
                timestamp TEXT NOT NULL
            )
            """)

            # 9. Lecturers Table
            cur.execute("""
            CREATE TABLE IF NOT EXISTS lecturers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nidn TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                title TEXT NOT NULL,
                email TEXT NOT NULL,
                password TEXT NOT NULL,
                prodi TEXT NOT NULL,
                avatar_url TEXT DEFAULT '',
                role TEXT DEFAULT 'lecturer'
            )
            """)
            cur.execute("PRAGMA table_info(lecturers)")
            lect_cols = [c[1] for c in cur.fetchall()]
            if "avatar_url" not in lect_cols:
                cur.execute("ALTER TABLE lecturers ADD COLUMN avatar_url TEXT DEFAULT ''")
            if "role" not in lect_cols:
                cur.execute("ALTER TABLE lecturers ADD COLUMN role TEXT DEFAULT 'lecturer'")
                cur.execute("UPDATE lecturers SET role = 'lecturer' WHERE role IS NULL OR role = ''")

            # 10. Classes Table & Canonical Sync (6 Lecturers 2310-2315 x 5 Classes 07TPLP001-07TPLP005)
            cur.execute("""
            CREATE TABLE IF NOT EXISTS classes (
                class_code TEXT PRIMARY KEY,
                display_code TEXT DEFAULT '',
                cohort_code TEXT DEFAULT '',
                name TEXT NOT NULL,
                course_name TEXT NOT NULL,
                prodi TEXT NOT NULL,
                semester INTEGER NOT NULL,
                academic_year TEXT NOT NULL,
                schedule TEXT,
                room TEXT,
                sks INTEGER DEFAULT 2,
                lecturer_nidn TEXT
            )
            """)
            cur.execute("PRAGMA table_info(classes)")
            cls_cols = [c[1] for c in cur.fetchall()]
            if "display_code" not in cls_cols:
                cur.execute("ALTER TABLE classes ADD COLUMN display_code TEXT DEFAULT ''")
            if "cohort_code" not in cls_cols:
                cur.execute("ALTER TABLE classes ADD COLUMN cohort_code TEXT DEFAULT ''")
            self._sync_canonical_lecturers_and_classes(cur, conn)
            conn.commit()

            # Seed Course if empty
            cur.execute("SELECT COUNT(*) FROM courses")
            if cur.fetchone()[0] == 0:
                cur.execute("""
                INSERT INTO courses (id, name, code, class_code, prodi, semester, academic_year, sks)
                VALUES ('MPI-07TPLP003', 'Manajemen Proyek Informatika', 'TIF-701', '07TPLP003', 
                        'Teknik Informatika S1', 7, '2026/2027 Ganjil', 3)
                """)
                conn.commit()

            # Seed Students from CSV
            cur.execute("SELECT COUNT(*) FROM students")
            if cur.fetchone()[0] == 0 and os.path.exists(CSV_PATH):
                csv_rows = _read_csv_students(CSV_PATH, "07TPLP003")
                if csv_rows:
                    cur.executemany(
                        "INSERT OR IGNORE INTO students (nim, name, class_code) VALUES (?, ?, ?)",
                        csv_rows,
                    )
                conn.commit()

            # Seed empty Meetings (topic filled manually by lecturer)
            cur.execute("SELECT COUNT(*) FROM meetings")
            if cur.fetchone()[0] == 0:
                sample_meetings = [
                    (i, i, "", "2026-09-08", "active" if i == 1 else "upcoming")
                    for i in range(1, 15)
                ]
                cur.executemany(
                    "INSERT INTO meetings (id, meeting_no, topic, date_str, status) VALUES (?, ?, ?, ?, ?)",
                    sample_meetings
                )
                conn.commit()

            # Seed Historical Attendance & Quizzes if needed
            self._seed_sample_data(conn)
            conn.close()

    def _seed_sample_data(self, conn: sqlite3.Connection) -> None:
        """Starts clean from Meeting 1 without mock historical attendance."""
        return

    # --- Data Retrieval Methods ---

    def get_course_info(self) -> Dict[str, Any]:
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("SELECT * FROM classes WHERE class_code = ? LIMIT 1", (self.active_class_code,))
            cls_row = cur.fetchone()
            cur.execute("SELECT * FROM courses LIMIT 1")
            row = cur.fetchone()
            conn.close()
            base = dict(row) if row else {}
            if cls_row:
                cdict = dict(cls_row)
                cc = cdict.get("class_code") or self.active_class_code
                display_cc = cdict.get("display_code") or self._derive_cohort_from_code(cc)
                cohort_cc = cdict.get("cohort_code") or self._derive_cohort_from_code(cc)
                c_name = cdict.get("course_name") or base.get("name", "Manajemen Proyek Informatika")
                base["name"] = c_name
                base["code"] = self._resolve_course_code(c_name, display_cc, cdict.get("lecturer_nidn", ""))
                base["class_code"] = cc
                base["display_code"] = display_cc
                base["cohort_code"] = cohort_cc
                base["prodi"] = cdict.get("prodi") or base.get("prodi", "Teknik Informatika S-1")
                base["semester"] = cdict.get("semester") or base.get("semester", 7)
                base["academic_year"] = cdict.get("academic_year") or base.get("academic_year", "2026/2027 Ganjil")
                base["sks"] = cdict.get("sks") or base.get("sks", 2)
            return base

    # --- Multi-Class Management Methods ---

    def get_all_classes(self, lecturer_nidn: Optional[str] = None) -> List[Dict[str, Any]]:
        """Returns configured classes (optionally filtered by lecturer_nidn) with cohort student counts."""
        clean_nidn = str(lecturer_nidn or "").strip()
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            base_sql = """
            SELECT c.*,
                   COALESCE(NULLIF(c.display_code, ''), c.class_code) as display_code,
                   COALESCE(NULLIF(c.cohort_code, ''), c.class_code) as cohort_code,
                   COALESCE(l.name, '') as lecturer_name,
                   COALESCE(l.avatar_url, '') as lecturer_avatar_url,
                   (SELECT COUNT(*) FROM students s WHERE s.class_code = COALESCE(NULLIF(c.cohort_code, ''), c.class_code)) as student_count,
                   (SELECT COUNT(*) FROM meetings m WHERE m.class_code = c.class_code) as meeting_count
            FROM classes c
            LEFT JOIN lecturers l ON c.lecturer_nidn = l.nidn
            """
            if clean_nidn:
                cur.execute(
                    base_sql + " WHERE c.lecturer_nidn = ? ORDER BY COALESCE(NULLIF(c.display_code, ''), c.class_code) ASC",
                    (clean_nidn,),
                )
            else:
                cur.execute(
                    base_sql + " ORDER BY c.lecturer_nidn ASC, COALESCE(NULLIF(c.display_code, ''), c.class_code) ASC"
                )
            rows = [dict(r) for r in cur.fetchall()]
            conn.close()
            return rows

    def get_active_class_code(self) -> str:
        return self.active_class_code

    def invalidate_active_meeting_cache(self, class_code: Optional[str] = None) -> None:
        """Clears short-TTL active-meeting cache immediately on session or class changes."""
        with self._active_meeting_cache_lock:
            if class_code:
                self._active_meeting_cache.pop(class_code, None)
            else:
                self._active_meeting_cache.clear()

    def set_active_class_code(self, class_code: str) -> bool:
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("SELECT class_code FROM classes WHERE class_code = ?", (class_code,))
            row = cur.fetchone()
            conn.close()
            if row:
                self.active_class_code = class_code
                self.invalidate_active_meeting_cache()
                return True
            return False

    def get_class_by_code(self, class_code: Optional[str] = None) -> Optional[Dict[str, Any]]:
        cc = class_code or self.active_class_code
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("""
            SELECT c.*,
                   COALESCE(NULLIF(c.display_code, ''), c.class_code) as display_code,
                   COALESCE(NULLIF(c.cohort_code, ''), c.class_code) as cohort_code,
                   COALESCE(l.name, '') as lecturer_name,
                   COALESCE(l.avatar_url, '') as lecturer_avatar_url,
                   (SELECT COUNT(*) FROM students s WHERE s.class_code = COALESCE(NULLIF(c.cohort_code, ''), c.class_code)) as student_count
            FROM classes c
            LEFT JOIN lecturers l ON c.lecturer_nidn = l.nidn
            WHERE c.class_code = ?
            """, (cc,))
            row = cur.fetchone()
            conn.close()
            return dict(row) if row else None

    def get_student_by_nim(self, nim: str) -> Optional[Dict[str, Any]]:
        """Finds a student across all classes by NIM."""
        clean_nim = str(nim).strip()
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("SELECT nim, name, class_code FROM students WHERE nim = ?", (clean_nim,))
            row = cur.fetchone()
            conn.close()
            return dict(row) if row else None

    def get_all_students(self, class_code: Optional[str] = None) -> List[Dict[str, Any]]:
        if class_code == "all":
            with self._db_lock():
                conn = self.get_connection()
                cur = conn.cursor()
                cur.execute("SELECT nim, name, class_code FROM students ORDER BY name ASC")
                rows = [dict(r) for r in cur.fetchall()]
                conn.close()
                return rows
        cohort_cc = self._resolve_cohort_code(class_code or self.active_class_code)
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("SELECT nim, name, class_code FROM students WHERE class_code = ? ORDER BY name ASC", (cohort_cc,))
            rows = [dict(r) for r in cur.fetchall()]
            conn.close()
            return rows

    def get_all_meetings(self, class_code: Optional[str] = None) -> List[Dict[str, Any]]:
        cc = class_code or self.active_class_code
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("SELECT * FROM meetings WHERE class_code = ? ORDER BY meeting_no ASC", (cc,))
            rows = [dict(r) for r in cur.fetchall()]
            if not rows:
                # Fallback to any meetings if class has not been individually seeded
                cur.execute("SELECT * FROM meetings ORDER BY meeting_no ASC")
                rows = [dict(r) for r in cur.fetchall()]
            conn.close()
            return rows

    def get_active_meeting(self, class_code: Optional[str] = None) -> Optional[Dict[str, Any]]:
        cc = class_code or self.active_class_code
        now = time.monotonic()
        with self._active_meeting_cache_lock:
            cached = self._active_meeting_cache.get(cc)
            if cached is not None and (now - cached[0]) < self._active_meeting_cache_ttl:
                return dict(cached[1]) if cached[1] is not None else None
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("SELECT * FROM meetings WHERE status = 'active' AND class_code = ? LIMIT 1", (cc,))
            row = cur.fetchone()
            conn.close()
            result = dict(row) if row else None
        with self._active_meeting_cache_lock:
            self._active_meeting_cache[cc] = (time.monotonic(), dict(result) if result is not None else None)
        return dict(result) if result is not None else None

    def set_active_meeting(self, meeting_id: int) -> bool:
        return self.open_meeting_session(meeting_id) is not None

    def open_meeting_session(self, meeting_id: int) -> Optional[Dict[str, Any]]:
        """Opens attendance session for a specific meeting (sets status to 'active' within its class)."""
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("SELECT class_code FROM meetings WHERE id = ?", (meeting_id,))
            m_row = cur.fetchone()
            target_cc = m_row["class_code"] if m_row and m_row["class_code"] else None
            if target_cc:
                cur.execute("UPDATE meetings SET status = 'completed' WHERE status = 'active' AND class_code = ? AND id != ?", (target_cc, meeting_id))
            else:
                cur.execute("UPDATE meetings SET status = 'completed' WHERE status = 'active' AND id != ?", (meeting_id,))
            cur.execute("UPDATE meetings SET status = 'active' WHERE id = ?", (meeting_id,))
            conn.commit()
            cur.execute("SELECT * FROM meetings WHERE id = ?", (meeting_id,))
            row = cur.fetchone()
            conn.close()
            self.invalidate_active_meeting_cache(target_cc)
            return dict(row) if row else None

    def get_meeting(self, meeting_id: Any) -> Optional[Dict[str, Any]]:
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            try:
                cur.execute("SELECT * FROM meetings WHERE id = ?", (int(meeting_id),))
                row = cur.fetchone()
                conn.close()
                return dict(row) if row else None
            except Exception:
                conn.close()
                return None

    def open_meeting(self, meeting_id: int) -> Optional[Dict[str, Any]]:
        return self.open_meeting_session(meeting_id)

    def close_meeting(self, meeting_id: Optional[int] = None) -> bool:
        return self.close_meeting_session(meeting_id)

    def reset_all_attendance(self, meeting_id: int) -> bool:
        return self.reset_meeting_attendance(meeting_id)

    def close_meeting_session(self, meeting_id: Optional[int] = None) -> bool:
        """Closes active meeting session (sets status to 'completed' within active class when unspecified)."""
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            if meeting_id:
                cur.execute("UPDATE meetings SET status = 'completed' WHERE id = ?", (meeting_id,))
            else:
                cur.execute(
                    "UPDATE meetings SET status = 'completed' WHERE status = 'active' AND class_code = ?",
                    (self.active_class_code,)
                )
            conn.commit()
            conn.close()
            self.invalidate_active_meeting_cache()
            return True

    def update_syllabus_meeting(
        self,
        meeting_id: int,
        sub_cpmk: Optional[str] = None,
        metode: Optional[str] = None,
        ringkasan_materi: Optional[str] = None,
        indikator: Optional[str] = None,
        status: Optional[str] = None,
    ) -> bool:
        """Updates RPS syllabus fields for a meeting using dialect-safe parameters."""
        fields = []
        vals: List[Any] = []
        if sub_cpmk is not None:
            fields.append("sub_cpmk = ?")
            vals.append(sub_cpmk)
        if metode is not None:
            fields.append("metode = ?")
            vals.append(metode)
        if ringkasan_materi is not None:
            fields.append("ringkasan_materi = ?")
            vals.append(ringkasan_materi)
        if indikator is not None:
            fields.append("indikator = ?")
            vals.append(indikator)
        if status is not None:
            fields.append("status = ?")
            vals.append(status)

        if not fields:
            return False

        vals.append(meeting_id)
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute(f"UPDATE meetings SET {', '.join(fields)} WHERE id = ?", tuple(vals))
            conn.commit()
            conn.close()
            self.invalidate_active_meeting_cache()
            return True

    def update_meeting(
        self,
        meeting_id: int,
        topic: str = "",
        date_str: Optional[str] = None,
        status: Optional[str] = None,
        sub_cpmk: Optional[str] = None,
        metode: Optional[str] = None,
        ringkasan_materi: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """Updates meeting topic, date, status, and syllabus details as configured by lecturer."""
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            
            # If status is set to active, ensure previous active meeting in the same class is set to completed
            if status == "active":
                cur.execute("SELECT class_code FROM meetings WHERE id = ?", (meeting_id,))
                m_row = cur.fetchone()
                target_cc = m_row["class_code"] if m_row and m_row["class_code"] else None
                if target_cc:
                    cur.execute("UPDATE meetings SET status = 'completed' WHERE status = 'active' AND class_code = ? AND id != ?", (target_cc, meeting_id))
                else:
                    cur.execute("UPDATE meetings SET status = 'completed' WHERE status = 'active' AND id != ?", (meeting_id,))
            
            updates = []
            params = []
            if topic is not None:
                updates.append("topic = ?")
                params.append(topic.strip())
            if date_str is not None:
                updates.append("date_str = ?")
                params.append(date_str.strip())
            if status is not None:
                updates.append("status = ?")
                params.append(status.strip())
            if sub_cpmk is not None:
                updates.append("sub_cpmk = ?")
                params.append(sub_cpmk.strip())
            if metode is not None:
                updates.append("metode = ?")
                params.append(metode.strip())
            if ringkasan_materi is not None:
                updates.append("ringkasan_materi = ?")
                params.append(ringkasan_materi.strip())

            if updates:
                params.append(meeting_id)
                query = f"UPDATE meetings SET {', '.join(updates)} WHERE id = ?"
                cur.execute(query, tuple(params))
                conn.commit()

            cur.execute("SELECT * FROM meetings WHERE id = ?", (meeting_id,))
            row = cur.fetchone()
            conn.close()
            self.invalidate_active_meeting_cache()
            return dict(row) if row else None

    def input_manual_quiz(
        self,
        meeting_id: int,
        title: str,
        scores: Dict[str, float]
    ) -> Dict[str, Any]:
        """
        Creates or updates a manual quiz (e.g. dictated/paper quiz) and stores grades per student.
        Scores dict format: { "NIM": score_float }
        """
        clean_title = title.strip() or f"Kuis Manual Pertemuan {meeting_id}"
        quiz_code = f"MNL-P{meeting_id}-{int(now_wib().timestamp()) % 10000:04d}"
        
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            
            # Fetch meeting info
            cur.execute("SELECT * FROM meetings WHERE id = ?", (meeting_id,))
            m = cur.fetchone()
            topic = m["topic"] if m and m["topic"] else f"Kuis Materi Pertemuan {meeting_id}"
            now_str = now_wib().strftime("%Y-%m-%d %H:%M:%S")
            
            # Insert quiz record cross-DB compatible
            quiz_id = self._insert_returning_id(
                cur,
                """
                INSERT INTO quizzes (
                    quiz_code, meeting_id, title, topic, quiz_type, question_count, questions_json, created_at, is_active, session_pin
                ) VALUES (?, ?, ?, ?, 'manual', 1, ?, ?, 0, '0000')
                """,
                (quiz_code, meeting_id, clean_title, topic, json.dumps([{"id": 1, "question": "Kuis Manual / Kertas Kelas", "options": [], "correct": "-", "subtopic": topic, "explanation": ""}]), now_str),
            )
            
            # Insert or replace submissions
            submitted_count = 0
            for nim, score in scores.items():
                clean_nim = str(nim).strip()
                try:
                    num_score = max(0.0, min(100.0, float(score)))
                except (ValueError, TypeError):
                    continue
                
                cur.execute("""
                INSERT INTO quiz_submissions (
                    quiz_id, student_nim, score, score_pg, score_essay, answers_json, submitted_at, duration_seconds
                ) VALUES (?, ?, ?, ?, 0, '{}', ?, 0)
                ON CONFLICT(quiz_id, student_nim) DO UPDATE SET score = excluded.score, submitted_at = excluded.submitted_at
                """, (quiz_id, clean_nim, num_score, num_score, now_str))
                submitted_count += 1
                
            conn.commit()
            conn.close()
            return {
                "quiz_id": quiz_id,
                "quiz_code": quiz_code,
                "title": clean_title,
                "meeting_id": meeting_id,
                "submitted_count": submitted_count
            }

    def get_meeting_attendance(self, meeting_id: int) -> List[Dict[str, Any]]:
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("""
            SELECT s.nim, s.name, s.class_code,
                   COALESCE(a.status, 'Belum Hadir') as status,
                   COALESCE(a.timestamp, '') as timestamp,
                   COALESCE(a.method, '') as method
            FROM students s
            LEFT JOIN attendance a ON s.nim = a.student_nim AND a.meeting_id = ?
            WHERE s.class_code = COALESCE(
                (SELECT COALESCE(NULLIF(c.cohort_code, ''), m.class_code)
                 FROM meetings m
                 LEFT JOIN classes c ON c.class_code = m.class_code
                 WHERE m.id = ? LIMIT 1),
                (SELECT COALESCE(NULLIF(c2.cohort_code, ''), ?)
                 FROM classes c2
                 WHERE c2.class_code = ? LIMIT 1),
                ?
            )
            ORDER BY s.name ASC
            """, (meeting_id, meeting_id, self.active_class_code, self.active_class_code, self._derive_cohort_from_code(self.active_class_code)))
            rows = [dict(r) for r in cur.fetchall()]
            if not rows:
                # Fallback to all students if no match on class_code
                cur.execute("""
                SELECT s.nim, s.name, s.class_code,
                       COALESCE(a.status, 'Belum Hadir') as status,
                       COALESCE(a.timestamp, '') as timestamp,
                       COALESCE(a.method, '') as method
                FROM students s
                LEFT JOIN attendance a ON s.nim = a.student_nim AND a.meeting_id = ?
                ORDER BY s.name ASC
                """, (meeting_id,))
                rows = [dict(r) for r in cur.fetchall()]
            conn.close()
            return rows

    def record_attendance(
        self,
        meeting_id: int,
        student_nim: str,
        method: str = "NIM Exact",
        custom_timestamp: Optional[str] = None
    ) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """
        Records or updates student attendance for a specific meeting.
        Implements duplicate prevention (FR-04).
        """
        clean_nim = str(student_nim).strip()
        timestamp = custom_timestamp or now_wib().strftime("%H:%M:%S")

        if self.is_postgres:
            with self._db_lock():
                conn = self.get_connection()
                raw_conn = conn._conn
                prev_autocommit = raw_conn.autocommit
                cur = None
                try:
                    raw_conn.autocommit = True
                    cur = conn.cursor()
                    cur.execute(
                        """
                        WITH st AS (
                            SELECT nim, name, class_code FROM students WHERE nim = %s
                        ),
                        up AS (
                            INSERT INTO attendance (meeting_id, student_nim, status, timestamp, method)
                            SELECT %s, st.nim, 'Hadir', %s, %s FROM st
                            ON CONFLICT (meeting_id, student_nim) DO UPDATE
                                SET status = 'Hadir',
                                    timestamp = EXCLUDED.timestamp,
                                    method = EXCLUDED.method
                                WHERE attendance.status != 'Hadir'
                            RETURNING status, timestamp, method
                        )
                        SELECT
                            st.nim,
                            st.name,
                            st.class_code,
                            CASE WHEN up.status IS NOT NULL THEN 1 ELSE 0 END AS inserted_now,
                            COALESCE(up.status, a.status) AS status,
                            COALESCE(up.timestamp, a.timestamp) AS timestamp,
                            COALESCE(up.method, a.method) AS method
                        FROM st
                        LEFT JOIN up ON TRUE
                        LEFT JOIN attendance a ON a.meeting_id = %s AND a.student_nim = st.nim
                        """,
                        (clean_nim, meeting_id, timestamp, method, meeting_id),
                    )
                    row = cur.fetchone()
                    if not row:
                        return False, "Data Mahasiswa Tidak Ditemukan", None
                    student_data = {
                        "nim": row["nim"],
                        "name": row["name"],
                        "class_code": row["class_code"],
                        "status": row["status"] or "Hadir",
                        "timestamp": row["timestamp"] or timestamp,
                        "method": row["method"] or method,
                    }
                    if row["inserted_now"]:
                        return True, "Presensi Berhasil", student_data
                    return False, "Sudah Melakukan Presensi", student_data
                finally:
                    if cur is not None:
                        try:
                            cur.close()
                        except Exception:
                            pass
                    try:
                        if not raw_conn.closed:
                            raw_conn.autocommit = prev_autocommit
                    except Exception:
                        pass
                    conn.close()

        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()

            # Check student exists
            cur.execute("SELECT nim, name, class_code FROM students WHERE nim = ?", (clean_nim,))
            st = cur.fetchone()
            if not st:
                conn.close()
                return False, "Data Mahasiswa Tidak Ditemukan", None

            student_data = dict(st)

            # Check existing attendance in this meeting
            cur.execute("SELECT status, timestamp, method FROM attendance WHERE meeting_id = ? AND student_nim = ?", (meeting_id, clean_nim))
            att = cur.fetchone()

            if att and att["status"] == "Hadir":
                conn.close()
                student_data["timestamp"] = att["timestamp"]
                student_data["method"] = att["method"]
                student_data["status"] = "Hadir"
                return False, "Sudah Melakukan Presensi", student_data

            # Insert or update
            cur.execute("""
            INSERT INTO attendance (meeting_id, student_nim, status, timestamp, method)
            VALUES (?, ?, 'Hadir', ?, ?)
            ON CONFLICT(meeting_id, student_nim) DO UPDATE SET
                status = 'Hadir',
                timestamp = excluded.timestamp,
                method = excluded.method
            """, (meeting_id, clean_nim, timestamp, method))
            conn.commit()
            conn.close()

            student_data["status"] = "Hadir"
            student_data["timestamp"] = timestamp
            student_data["method"] = method
            return True, "Presensi Berhasil", student_data

    def toggle_manual_attendance(self, meeting_id: int, student_nim: str, new_status: str) -> bool:
        clean_nim = str(student_nim).strip()
        normalized_status = "Hadir" if str(new_status).strip() == "Hadir" else "Tidak Hadir"
        timestamp = now_wib().strftime("%H:%M:%S") if normalized_status == "Hadir" else ""
        method = "Manual"

        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("""
            INSERT INTO attendance (meeting_id, student_nim, status, timestamp, method)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(meeting_id, student_nim) DO UPDATE SET
                status = excluded.status,
                timestamp = excluded.timestamp,
                method = excluded.method
            """, (meeting_id, clean_nim, normalized_status, timestamp, method))
            conn.commit()
            conn.close()
            self.invalidate_active_meeting_cache()
            return True

    def reset_student_attendance(self, meeting_id: int, student_nim: str) -> bool:
        """Resets attendance for a specific student in a meeting back to Belum Hadir."""
        clean_nim = str(student_nim).strip()
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("""
            INSERT INTO attendance (meeting_id, student_nim, status, timestamp, method)
            VALUES (?, ?, 'Belum Hadir', '', '')
            ON CONFLICT(meeting_id, student_nim) DO UPDATE SET
                status = 'Belum Hadir',
                timestamp = '',
                method = ''
            """, (meeting_id, clean_nim))
            conn.commit()
            conn.close()
            self.invalidate_active_meeting_cache()
            return True

    def reset_meeting_attendance(self, meeting_id: int) -> bool:
        """Resets all attendance records for a meeting back to Belum Hadir."""
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("""
            UPDATE attendance SET status = 'Belum Hadir', timestamp = '', method = ''
            WHERE meeting_id = ?
            """, (meeting_id,))
            conn.commit()
            conn.close()
            self.invalidate_active_meeting_cache()
            return True

    def get_all_quizzes(self, class_code: Optional[str] = None) -> List[Dict[str, Any]]:
        target_cc = class_code if class_code is not None else self.active_class_code
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            if str(target_cc).lower() == "all":
                cur.execute("""
                SELECT q.*, m.meeting_no, m.topic as meeting_topic, m.class_code,
                       (SELECT COUNT(*) FROM quiz_submissions qs WHERE qs.quiz_id = q.id) as submission_count,
                       (SELECT AVG(score) FROM quiz_submissions qs WHERE qs.quiz_id = q.id) as avg_score
                FROM quizzes q
                JOIN meetings m ON q.meeting_id = m.id
                ORDER BY q.id DESC
                """)
            else:
                cur.execute("""
                SELECT q.*, m.meeting_no, m.topic as meeting_topic, m.class_code,
                       (SELECT COUNT(*) FROM quiz_submissions qs WHERE qs.quiz_id = q.id) as submission_count,
                       (SELECT AVG(score) FROM quiz_submissions qs WHERE qs.quiz_id = q.id) as avg_score
                FROM quizzes q
                JOIN meetings m ON q.meeting_id = m.id
                WHERE m.class_code = ?
                ORDER BY q.id DESC
                """, (target_cc,))
            rows = []
            for r in cur.fetchall():
                d = dict(r)
                d["questions"] = json.loads(d.get("questions_json", "[]"))
                d["avg_score"] = round(float(d["avg_score"]), 1) if d.get("avg_score") is not None else 0.0
                if not d.get("session_pin"):
                    d["session_pin"] = "8421"
                rows.append(d)
            conn.close()
            return rows

    def get_quiz_by_id(self, quiz_id: int) -> Optional[Dict[str, Any]]:
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("""
            SELECT q.*, m.meeting_no, m.topic as meeting_topic
            FROM quizzes q
            JOIN meetings m ON q.meeting_id = m.id
            WHERE q.id = ?
            """, (quiz_id,))
            row = cur.fetchone()
            if not row:
                conn.close()
                return None
            d = dict(row)
            d["questions"] = json.loads(d.get("questions_json", "[]"))
            if not d.get("session_pin"):
                d["session_pin"] = "8421"

            # Fetch submissions
            cur.execute("SELECT student_nim, score, answers_json, submitted_at FROM quiz_submissions WHERE quiz_id = ?", (quiz_id,))
            sub_rows = cur.fetchall()
            d["submissions"] = [
                {
                    "student_nim": sr["student_nim"],
                    "score": sr["score"],
                    "answers": json.loads(sr["answers_json"]),
                    "submitted_at": sr["submitted_at"]
                }
                for sr in sub_rows
            ]
            conn.close()
            return d

    def create_quiz(self, meeting_id: int, title: str, topic: str, questions: List[Dict[str, Any]]) -> int:
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            now_str = now_wib().strftime("%Y-%m-%d %H:%M:%S")
            quiz_id = self._insert_returning_id(
                cur,
                """
                INSERT INTO quizzes (meeting_id, title, topic, questions_json, created_at, is_active)
                VALUES (?, ?, ?, ?, ?, 1)
                """,
                (meeting_id, title, topic, json.dumps(questions), now_str),
            )
            conn.commit()
            conn.close()
            return quiz_id


    def get_quiz_by_code(self, quiz_code: str) -> Optional[Dict[str, Any]]:
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("""
            SELECT q.*, m.meeting_no, m.topic as meeting_topic, m.class_code
            FROM quizzes q
            JOIN meetings m ON q.meeting_id = m.id
            WHERE q.quiz_code = ? OR CAST(q.id AS TEXT) = ?
            """, (quiz_code, quiz_code))
            row = cur.fetchone()
            if not row:
                conn.close()
                return None
            d = dict(row)
            d["questions"] = json.loads(d.get("questions_json", "[]"))
            if not d.get("session_pin"):
                d["session_pin"] = "8421"

            # Fetch submissions with student details
            cur.execute("""
            SELECT s.nim, s.name, qs.score, qs.score_pg, qs.score_essay, qs.essay_feedback, qs.answers_json, qs.submitted_at
            FROM quiz_submissions qs
            JOIN students s ON qs.student_nim = s.nim
            WHERE qs.quiz_id = ?
            ORDER BY qs.score DESC, qs.submitted_at ASC
            """, (d["id"],))
            sub_rows = cur.fetchall()
            d["submissions"] = [
                {
                    "student_nim": sr["nim"],
                    "student_name": sr["name"],
                    "score": sr["score"],
                    "score_pg": sr["score_pg"] or 0,
                    "score_essay": sr["score_essay"] or 0,
                    "essay_feedback": sr["essay_feedback"] or "",
                    "answers": json.loads(sr["answers_json"]) if sr["answers_json"] else {},
                    "submitted_at": sr["submitted_at"]
                }
                for sr in sub_rows
            ]
            conn.close()
            return d

    def create_quiz_advanced(
        self,
        meeting_id: int,
        title: str,
        topic: str,
        questions: List[Dict[str, Any]],
        quiz_type: str = "pg",
        question_count: Optional[int] = None,
        quiz_code: Optional[str] = None,
        duration_minutes: int = 30,
        access_close_time: Optional[str] = None
    ) -> Dict[str, Any]:
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            now_str = now_wib().strftime("%Y-%m-%d %H:%M:%S")
            q_count = question_count or len(questions)

            cur.execute("SELECT meeting_no, class_code FROM meetings WHERE id = ?", (meeting_id,))
            m_row = cur.fetchone()
            m_no = m_row["meeting_no"] if m_row else 5

            code = quiz_code or f"QZ-P{m_no}-{secrets.token_hex(2).upper()}"
            pin = f"{secrets.randbelow(9000) + 1000}"

            quiz_id = self._insert_returning_id(
                cur,
                """
                INSERT INTO quizzes (quiz_code, meeting_id, title, topic, quiz_type, question_count, questions_json, created_at, is_active, session_pin, duration_minutes, access_close_time)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?)
                """,
                (code, meeting_id, title, topic, quiz_type, q_count, json.dumps(questions), now_str, pin, duration_minutes or 30, access_close_time),
            )
            conn.commit()
            conn.close()

            return {
                "id": quiz_id,
                "quiz_code": code,
                "meeting_id": meeting_id,
                "title": title,
                "topic": topic,
                "quiz_type": quiz_type,
                "question_count": q_count,
                "questions": questions,
                "created_at": now_str,
                "shareable_url": f"/quiz/{code}",
                "session_pin": pin,
                "duration_minutes": duration_minutes or 30,
                "access_close_time": access_close_time,
                "is_active": 1
            }

    def start_quiz_session(
        self,
        quiz_code: str,
        student_nim: str,
        device_info: Optional[str] = None,
        client_session_token: Optional[str] = None,
        session_pin: Optional[str] = None
    ) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        clean_nim = str(student_nim).strip()
        quiz = self.get_quiz_by_code(quiz_code)
        if not quiz:
            return False, "Kuis tidak ditemukan atau kode tidak valid.", None

        quiz_id = quiz["id"]
        class_code = quiz.get("class_code")

        # 0a. Check Master Kill-Switch (is_active)
        if not quiz.get("is_active", 1):
            return False, "Sesi kuis telah ditutup oleh dosen. Akses pengerjaan tidak lagi tersedia.", None

        # 0b. Check Access Close Time (Jendela Masuk / Access Window)
        close_time = quiz.get("access_close_time")
        if close_time and str(close_time).strip():
            try:
                now = now_wib()
                c_str = str(close_time).strip()
                if ":" in c_str and len(c_str) <= 5: # Format HH:MM
                    h, m = map(int, c_str.split(":"))
                    close_dt = now.replace(hour=h, minute=m, second=0, microsecond=0)
                    if now > close_dt:
                        return False, f"Pintu pendaftaran kuis telah ditutup pada pukul {c_str}. Anda melewati batas waktu masuk kelas.", None
                elif len(c_str) > 5:
                    close_dt = datetime.strptime(c_str, "%Y-%m-%d %H:%M")
                    if now > close_dt:
                        return False, f"Pintu pendaftaran kuis telah ditutup pada {c_str}. Anda melewati batas waktu masuk kelas.", None
            except Exception:
                pass

        # 0c. Validate Classroom Session PIN (Kahoot-style)
        expected_pin = quiz.get("session_pin")
        if expected_pin and str(expected_pin).strip():
            if session_pin is not None and str(session_pin).strip() != str(expected_pin).strip():
                return False, f"PIN Kuis salah! Silakan periksa PIN yang ditampilkan dosen di layar proyektor kelas.", None

        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()

            # 1. Verify student exists in system
            cur.execute("SELECT nim, name, class_code FROM students WHERE nim = ?", (clean_nim,))
            st = cur.fetchone()
            if not st:
                conn.close()
                return False, f"NIM {clean_nim} tidak terdaftar di sistem akademik.", None

            student_info = dict(st)

            # Check class enrollment if quiz has a class binding
            if class_code and student_info.get("class_code") != class_code:
                conn.close()
                return False, f"NIM {clean_nim} terdaftar di kelas {student_info.get('class_code')}, bukan kelas kuis {class_code}.", None

            # 2. Check if student already submitted (FR: 1 NIM only 1x submission)
            cur.execute("SELECT score, submitted_at FROM quiz_submissions WHERE quiz_id = ? AND student_nim = ?", (quiz_id, clean_nim))
            existing_sub = cur.fetchone()
            if existing_sub:
                conn.close()
                return False, f"NIM {clean_nim} ({student_info['name']}) sudah mengumpulkan kuis ini. Jawaban telah tersimpan sah di sistem akademik. (1 NIM hanya diperbolehkan 1x pengerjaan).", {
                    "already_submitted": True,
                    "submitted_at": existing_sub["submitted_at"],
                    "student_name": student_info["name"]
                }

            # 3. Check Active Session Lock (Anti-Joki Concurrency Guard)
            now_str = now_wib().strftime("%Y-%m-%d %H:%M:%S")
            cur.execute("SELECT id, session_token, status, started_at, device_info FROM quiz_active_sessions WHERE quiz_id = ? AND student_nim = ?", (quiz_id, clean_nim))
            act_sess = cur.fetchone()

            if act_sess:
                sess_data = dict(act_sess)
                if sess_data["status"] == "SUBMITTED":
                    conn.close()
                    return False, f"NIM {clean_nim} sudah menyelesaikan kuis.", None

                if sess_data["status"] == "IN_PROGRESS":
                    if client_session_token and client_session_token == sess_data["session_token"]:
                        cur.execute("UPDATE quiz_active_sessions SET last_heartbeat = ? WHERE id = ?", (now_str, sess_data["id"]))
                        conn.commit()
                        conn.close()
                        return True, "Sesi ujian dilanjutkan.", {
                            "session_token": sess_data["session_token"],
                            "student_nim": clean_nim,
                            "student_name": student_info["name"],
                            "quiz_id": quiz_id,
                            "quiz_code": quiz["quiz_code"],
                            "title": quiz["title"],
                            "topic": quiz["topic"],
                            "quiz_type": quiz.get("quiz_type", "pg"),
                            "question_count": quiz.get("question_count", len(quiz["questions"])),
                            "duration_minutes": quiz.get("duration_minutes", 30),
                            "is_resumed": True
                        }
                    else:
                        conn.close()
                        return False, f"NIM {clean_nim} sedang aktif mengerjakan kuis pada perangkat lain. Sistem melarang multi-login joki ujian!", None

            # 4. No active session exists -> create new session token
            new_token = secrets.token_hex(16)
            cur.execute("""
            INSERT INTO quiz_active_sessions (quiz_id, student_nim, session_token, started_at, last_heartbeat, status, device_info)
            VALUES (?, ?, ?, ?, ?, 'IN_PROGRESS', ?)
            ON CONFLICT(quiz_id, student_nim) DO UPDATE SET
                session_token = excluded.session_token,
                started_at = excluded.started_at,
                last_heartbeat = excluded.last_heartbeat,
                status = 'IN_PROGRESS',
                device_info = excluded.device_info
            """, (quiz_id, clean_nim, new_token, now_str, now_str, device_info or "Unknown Device"))
            conn.commit()
            conn.close()

            return True, "Sesi ujian berhasil dimulai.", {
                "session_token": new_token,
                "student_nim": clean_nim,
                "student_name": student_info["name"],
                "quiz_id": quiz_id,
                "quiz_code": quiz["quiz_code"],
                "title": quiz["title"],
                "topic": quiz["topic"],
                "quiz_type": quiz.get("quiz_type", "pg"),
                "question_count": quiz.get("question_count", len(quiz["questions"])),
                "duration_minutes": quiz.get("duration_minutes", 30),
                "is_resumed": False
            }

    def submit_student_quiz(
        self,
        quiz_code: str,
        student_nim: str,
        session_token: str,
        answers: Dict[str, str],
        essay_scores: Optional[Dict[str, float]] = None,
        essay_feedbacks: Optional[Dict[str, str]] = None,
        duration_seconds: Optional[int] = None,
        essay_photo_data: Optional[str] = None,
    ) -> Tuple[bool, str, Dict[str, Any]]:
        clean_nim = str(student_nim).strip()
        quiz = self.get_quiz_by_code(quiz_code)
        if not quiz:
            return False, "Kuis tidak ditemukan.", {}

        quiz_id = quiz["id"]
        questions = quiz["questions"]
        now_dt = now_wib()
        now_str = now_dt.strftime("%Y-%m-%d %H:%M:%S")

        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()

            # 1. Verify Active Session & Token
            cur.execute("SELECT id, session_token, status, started_at FROM quiz_active_sessions WHERE quiz_id = ? AND student_nim = ?", (quiz_id, clean_nim))
            sess = cur.fetchone()
            if not sess:
                conn.close()
                return False, "Sesi ujian tidak ditemukan. Silakan login kembali.", {}

            sess_dict = dict(sess)
            if sess_dict["session_token"] != session_token:
                conn.close()
                return False, "Token sesi tidak valid (Multi-device conflict).", {}

            if sess_dict["status"] == "SUBMITTED":
                conn.close()
                return False, "Kuis sudah pernah dikumpulkan sebelumnya (1 NIM 1x Pengerjaan).", {}

            # 2. Check duplicate submission
            cur.execute("SELECT id FROM quiz_submissions WHERE quiz_id = ? AND student_nim = ?", (quiz_id, clean_nim))
            if cur.fetchone():
                conn.close()
                return False, "Kuis sudah pernah dikumpulkan sebelumnya.", {}

            # 3. Calculate Scores (PG and Essay) and authoritative elapsed duration
            pg_questions = [q for q in questions if q.get("type", "pg") == "pg"]
            essay_questions = [q for q in questions if q.get("type") == "essay"]

            pg_correct = 0
            for q_idx, q in enumerate(pg_questions, start=1):
                qid_str = str(q.get("id") or q_idx)
                user_ans = str(answers.get(qid_str, "")).strip().upper()
                corr_ans = str(q.get("correct") or q.get("correct_answer") or "").strip().upper()
                if user_ans and corr_ans and (user_ans == corr_ans or (len(user_ans) == 1 and corr_ans.startswith(user_ans))):
                    pg_correct += 1

            pg_score = round((pg_correct / len(pg_questions)) * 100, 1) if pg_questions else 0.0

            essay_score_sum = 0.0
            essay_graded_flag = 0
            if essay_scores and essay_questions:
                for q_idx, q in enumerate(essay_questions, start=1):
                    qid_str = str(q.get("id") or q_idx)
                    essay_score_sum += float(essay_scores.get(qid_str, 0.0))
                essay_score = round(essay_score_sum / len(essay_questions), 1)
                essay_graded_flag = 1
            else:
                essay_score = 0.0

            if pg_questions and essay_questions:
                if essay_graded_flag == 1:
                    total_score = round((pg_score * 0.5) + (essay_score * 0.5), 1)
                else:
                    total_score = pg_score
            elif pg_questions:
                total_score = pg_score
            else:
                total_score = essay_score

            elapsed_seconds = 0
            raw_start = str(sess_dict.get("started_at") or "").strip()
            if raw_start:
                try:
                    start_dt = datetime.strptime(raw_start[:19], "%Y-%m-%d %H:%M:%S")
                    elapsed_seconds = max(0, int((now_dt - start_dt).total_seconds()))
                except ValueError:
                    elapsed_seconds = 0
            if elapsed_seconds < 1 and duration_seconds is not None and int(duration_seconds or 0) > 0:
                elapsed_seconds = int(duration_seconds)
            elapsed_seconds = max(1, elapsed_seconds)

            feedback_combined = json.dumps(essay_feedbacks or {})
            clean_photo = str(essay_photo_data).strip() if essay_photo_data else None

            # 4. Save to quiz_submissions
            cur.execute("""
            INSERT INTO quiz_submissions (quiz_id, student_nim, score, score_pg, score_essay, essay_feedback, answers_json, submitted_at, duration_seconds, essay_photo_data, essay_graded)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (quiz_id, clean_nim, total_score, pg_score, essay_score, feedback_combined, json.dumps(answers), now_str, elapsed_seconds, clean_photo, essay_graded_flag))

            # 5. Mark Session as SUBMITTED
            cur.execute("""
            UPDATE quiz_active_sessions
            SET status = 'SUBMITTED', last_heartbeat = ?
            WHERE id = ?
            """, (now_str, sess_dict["id"]))

            conn.commit()
            conn.close()

            return True, "Jawaban kuis berhasil dikumpulkan dan dinilai.", {
                "score": total_score,
                "score_pg": pg_score,
                "score_essay": essay_score,
                "pg_correct": pg_correct,
                "pg_total": len(pg_questions),
                "essay_total": len(essay_questions),
                "duration_seconds": elapsed_seconds,
                "submitted_at": now_str,
                "feedbacks": essay_feedbacks or {}
            }

    def submit_quiz_answer(self, quiz_id: int, student_nim: str, answers: Dict[str, str], duration_seconds: Optional[int] = None) -> Tuple[float, int, int]:
        """Scores and saves student quiz submission with PG breakdown and duration_seconds."""
        clean_nim = str(student_nim).strip()
        quiz = self.get_quiz_by_id(quiz_id)
        if not quiz:
            raise ValueError("Kuis tidak ditemukan.")

        questions = quiz["questions"]
        pg_questions = [q for q in questions if q.get("type", "pg") != "essay"]
        essay_questions = [q for q in questions if q.get("type") == "essay"]

        pg_correct = 0
        for q_idx, q in enumerate(pg_questions, start=1):
            qid_str = str(q.get("id") or q_idx)
            corr = str(q.get("correct") or q.get("correct_answer") or "").strip().upper()
            u_ans = str(answers.get(qid_str, "")).strip().upper()
            if u_ans and corr and (u_ans == corr or (len(u_ans) == 1 and corr.startswith(u_ans))):
                pg_correct += 1

        pg_score = round((pg_correct / len(pg_questions)) * 100, 1) if pg_questions else 0.0
        essay_score = 0.0
        if essay_questions:
            answered_es = sum(
                1 for idx_e, eq in enumerate(essay_questions, start=1)
                if len(str(answers.get(str(eq.get("id") or idx_e), "")).strip()) >= 8
            )
            essay_score = round((answered_es / len(essay_questions)) * 100, 1) if answered_es > 0 else 0.0

        if pg_questions and essay_questions:
            score = round((pg_score * 0.5) + (essay_score * 0.5), 1)
        elif pg_questions:
            score = pg_score
        else:
            score = essay_score

        dur_sec = max(1, int(duration_seconds)) if (duration_seconds is not None and int(duration_seconds) > 0) else 120
        total_q = len(questions)

        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            now_str = now_wib().strftime("%Y-%m-%d %H:%M:%S")
            cur.execute("""
            INSERT INTO quiz_submissions (quiz_id, student_nim, score, score_pg, score_essay, answers_json, submitted_at, duration_seconds)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(quiz_id, student_nim) DO UPDATE SET
                score = excluded.score,
                score_pg = excluded.score_pg,
                score_essay = excluded.score_essay,
                answers_json = excluded.answers_json,
                submitted_at = excluded.submitted_at,
                duration_seconds = excluded.duration_seconds
            """, (quiz_id, clean_nim, score, pg_score, essay_score, json.dumps(answers), now_str, dur_sec))
            conn.commit()
            conn.close()

        return score, pg_correct, total_q



    def get_quiz_leaderboard(self, quiz_id_or_code) -> list:
        """Returns ranked student leaderboard sorted by highest score and fastest duration."""
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("""
            SELECT id, title, topic, quiz_code FROM quizzes
            WHERE CAST(id AS TEXT) = ? OR quiz_code = ?
            """, (str(quiz_id_or_code), str(quiz_id_or_code)))
            q_row = cur.fetchone()
            if not q_row:
                conn.close()
                return []
            q_id = q_row["id"]

            cur.execute("""
            SELECT s.nim, s.name, qs.score, qs.score_pg, qs.score_essay, qs.essay_feedback,
                   COALESCE(qs.duration_seconds, 120) as duration_seconds,
                   qs.submitted_at
            FROM quiz_submissions qs
            JOIN students s ON qs.student_nim = s.nim
            WHERE qs.quiz_id = ?
            ORDER BY qs.score DESC, qs.duration_seconds ASC, qs.submitted_at ASC
            """, (q_id,))
            rows = cur.fetchall()
            leaderboard = []
            for rank, r in enumerate(rows, start=1):
                dur = r["duration_seconds"]
                m = dur // 60
                s = dur % 60
                dur_fmt = f"{m}m {s}d" if m > 0 else f"{s}d"
                leaderboard.append({
                    "rank": rank,
                    "nim": r["nim"],
                    "name": r["name"],
                    "score": r["score"],
                    "score_pg": r["score_pg"] or 0,
                    "score_essay": r["score_essay"] or 0,
                    "duration_seconds": dur,
                    "duration_formatted": dur_fmt,
                    "submitted_at": r["submitted_at"]
                })
            conn.close()
            return leaderboard

    def get_quiz_leaderboard_and_status(self, quiz_id_or_code) -> Optional[Dict[str, Any]]:
        """Returns quiz info, ranked leaderboard, and pending students in that class."""
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("""
            SELECT q.id, q.quiz_code, q.title, q.topic, q.quiz_type, q.question_count,
                   COALESCE(q.is_active, 1) as is_active,
                   COALESCE(q.duration_minutes, 30) as duration_minutes,
                   q.meeting_id,
                   m.meeting_no,
                   COALESCE(m.class_code, ?) as class_code,
                   COALESCE(NULLIF(c.display_code, ''), COALESCE(m.class_code, ?)) as display_code,
                   COALESCE(NULLIF(c.cohort_code, ''), COALESCE(m.class_code, ?)) as cohort_code,
                   COALESCE(c.course_name, 'Manajemen Proyek Informatika') as course_name
            FROM quizzes q
            JOIN meetings m ON q.meeting_id = m.id
            LEFT JOIN classes c ON c.class_code = m.class_code
            WHERE CAST(q.id AS TEXT) = ? OR UPPER(q.quiz_code) = UPPER(?)
            LIMIT 1
            """, (self.active_class_code, self.active_class_code, self.active_class_code, str(quiz_id_or_code), str(quiz_id_or_code)))
            q_row = cur.fetchone()
            if not q_row:
                conn.close()
                return None

            q_info = dict(q_row)
            q_id = q_info["id"]
            cls_code = q_info.get("class_code") or self.active_class_code
            display_code = q_info.get("display_code") or self._derive_cohort_from_code(cls_code)
            cohort_code = q_info.get("cohort_code") or self._derive_cohort_from_code(cls_code)

            cur.execute("""
            SELECT s.nim, s.name, qs.score, qs.score_pg, qs.score_essay,
                   COALESCE(qs.duration_seconds, 120) as duration_seconds,
                   qs.submitted_at,
                   CASE WHEN qs.essay_photo_data IS NOT NULL AND qs.essay_photo_data != '' THEN 1 ELSE 0 END as has_essay_photo,
                   COALESCE(qs.essay_graded, 0) as essay_graded
            FROM quiz_submissions qs
            JOIN students s ON qs.student_nim = s.nim
            WHERE qs.quiz_id = ?
            ORDER BY qs.score DESC, qs.duration_seconds ASC, qs.submitted_at ASC
            """, (q_id,))
            sub_rows = cur.fetchall()

            leaderboard: List[Dict[str, Any]] = []
            submitted_nims = set()
            total_score = 0.0
            for rank, r in enumerate(sub_rows, start=1):
                submitted_nims.add(str(r["nim"]).strip())
                sc = round(float(r["score"] or 0.0), 1)
                total_score += sc
                dur = int(r["duration_seconds"] or 0)
                m_dur = dur // 60
                s_dur = dur % 60
                dur_fmt = f"{m_dur}m {s_dur}d" if m_dur > 0 else f"{s_dur}d"
                leaderboard.append({
                    "rank": rank,
                    "nim": r["nim"],
                    "name": r["name"],
                    "score": sc,
                    "score_pg": round(float(r["score_pg"] or 0.0), 1),
                    "score_essay": round(float(r["score_essay"] or 0.0), 1),
                    "duration_seconds": dur,
                    "duration_formatted": dur_fmt,
                    "submitted_at": r["submitted_at"],
                    "has_essay_photo": bool(r["has_essay_photo"]),
                    "essay_graded": bool(r["essay_graded"]),
                })

            cur.execute(
                "SELECT nim, name FROM students WHERE class_code = ? ORDER BY name ASC",
                (cohort_code,),
            )
            class_students = [dict(r) for r in cur.fetchall()]
            conn.close()

            pending_students = [
                {"nim": st["nim"], "name": st["name"], "status": "Belum Mengerjakan"}
                for st in class_students
                if str(st["nim"]).strip() not in submitted_nims
            ]
            total_students = len(class_students)
            sub_count = len(leaderboard)
            pen_count = len(pending_students)
            avg_score = round(total_score / sub_count, 1) if sub_count > 0 else 0.0
            comp_rate = round((sub_count / total_students) * 100.0, 1) if total_students > 0 else 0.0

            return {
                "quiz": {
                    "id": q_id,
                    "quiz_code": q_info.get("quiz_code") or f"QZ-{q_id}",
                    "title": q_info.get("title"),
                    "topic": q_info.get("topic"),
                    "quiz_type": q_info.get("quiz_type"),
                    "question_count": q_info.get("question_count") or 0,
                    "is_active": bool(q_info.get("is_active", 1)),
                    "duration_minutes": int(q_info.get("duration_minutes") or 30),
                    "meeting_no": q_info.get("meeting_no"),
                    "class_code": cls_code,
                    "display_code": display_code,
                    "cohort_code": cohort_code,
                    "course_name": q_info.get("course_name"),
                },
                "summary": {
                    "total_students": total_students,
                    "submitted_count": sub_count,
                    "pending_count": pen_count,
                    "completion_rate": comp_rate,
                    "class_average": avg_score,
                    "top_scorer": leaderboard[0] if leaderboard else None,
                },
                "leaderboard": leaderboard,
                "pending_students": pending_students,
            }

    def get_quiz_submission_photo(self, quiz_id_or_code, student_nim: str) -> Optional[Dict[str, Any]]:
        """Fetches stored compressed paper-essay photo and current grade for a single student submission."""
        clean_nim = str(student_nim).strip()
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("""
            SELECT qs.id, qs.quiz_id, qs.student_nim, s.name, qs.score, qs.score_pg, qs.score_essay,
                   COALESCE(qs.essay_graded, 0) as essay_graded, qs.essay_feedback, qs.essay_photo_data, qs.submitted_at
            FROM quiz_submissions qs
            JOIN quizzes q ON qs.quiz_id = q.id
            JOIN students s ON qs.student_nim = s.nim
            WHERE (CAST(q.id AS TEXT) = ? OR UPPER(q.quiz_code) = UPPER(?))
              AND qs.student_nim = ?
            LIMIT 1
            """, (str(quiz_id_or_code), str(quiz_id_or_code), clean_nim))
            row = cur.fetchone()
            conn.close()
            return dict(row) if row else None

    def grade_student_essay(
        self,
        quiz_id_or_code,
        student_nim: str,
        score_essay: float,
        essay_feedback: str = ""
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """Updates manual essay score for a submission and recalculates total quiz score."""
        clean_nim = str(student_nim).strip()
        bounded_essay = round(max(0.0, min(100.0, float(score_essay))), 1)
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("""
            SELECT qs.id, qs.quiz_id, qs.score_pg, q.questions_json, q.quiz_type
            FROM quiz_submissions qs
            JOIN quizzes q ON qs.quiz_id = q.id
            WHERE (CAST(q.id AS TEXT) = ? OR UPPER(q.quiz_code) = UPPER(?))
              AND qs.student_nim = ?
            LIMIT 1
            """, (str(quiz_id_or_code), str(quiz_id_or_code), clean_nim))
            row = cur.fetchone()
            if not row:
                conn.close()
                return False, "Data pengumpulan kuis mahasiswa tidak ditemukan.", {}

            rdict = dict(row)
            pg_score = float(rdict.get("score_pg") or 0.0)
            try:
                q_list = json.loads(rdict.get("questions_json") or "[]")
            except Exception:
                q_list = []
            has_pg = any(q.get("type", "pg") == "pg" for q in q_list) or str(rdict.get("quiz_type") or "").lower() in ("pg", "mixed")
            new_total = round((pg_score * 0.5) + (bounded_essay * 0.5), 1) if has_pg else bounded_essay

            cur.execute("""
            UPDATE quiz_submissions
            SET score_essay = ?, essay_feedback = ?, essay_graded = 1, score = ?
            WHERE id = ?
            """, (bounded_essay, str(essay_feedback or "").strip(), new_total, rdict["id"]))
            conn.commit()
            conn.close()
            return True, "Nilai essay berhasil disimpan.", {
                "student_nim": clean_nim,
                "score_pg": round(pg_score, 1),
                "score_essay": bounded_essay,
                "score": new_total,
                "essay_graded": True,
            }

    def get_quiz_history(self, class_code = None) -> list:
        """Returns history of quiz games scoped to active or specified class with participant stats."""
        target_cc = class_code if class_code is not None else self.active_class_code
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            if str(target_cc).lower() == "all":
                cur.execute("""
                SELECT q.id, q.quiz_code, q.title, q.topic, q.quiz_type, q.question_count, q.created_at,
                       COALESCE(q.is_active, 1) as is_active,
                       COALESCE(q.duration_minutes, 30) as duration_minutes,
                       q.access_close_time,
                       m.meeting_no, m.topic as meeting_topic, m.date_str, m.class_code
                FROM quizzes q
                JOIN meetings m ON q.meeting_id = m.id
                ORDER BY q.id DESC
                """)
            else:
                cur.execute("""
                SELECT q.id, q.quiz_code, q.title, q.topic, q.quiz_type, q.question_count, q.created_at,
                       COALESCE(q.is_active, 1) as is_active,
                       COALESCE(q.duration_minutes, 30) as duration_minutes,
                       q.access_close_time,
                       m.meeting_no, m.topic as meeting_topic, m.date_str, m.class_code
                FROM quizzes q
                JOIN meetings m ON q.meeting_id = m.id
                WHERE m.class_code = ?
                ORDER BY q.id DESC
                """, (target_cc,))
            quizzes = cur.fetchall()
            stats_by_quiz: Dict[int, Tuple[int, float]] = {}
            top_by_quiz: Dict[int, Dict[str, Any]] = {}
            if quizzes:
                cur.execute("""
                    SELECT quiz_id, COUNT(*) as sub_count, AVG(score) as avg_score
                    FROM quiz_submissions
                    GROUP BY quiz_id
                """)
                for st_r in cur.fetchall():
                    qid_s = int(st_r["quiz_id"])
                    avg_v = round(float(st_r["avg_score"]), 1) if st_r["avg_score"] is not None else 0.0
                    stats_by_quiz[qid_s] = (int(st_r["sub_count"] or 0), avg_v)

                cur.execute("""
                    SELECT qs.quiz_id, s.name, s.nim, qs.score,
                           COALESCE(qs.duration_seconds, 120) as duration_seconds
                    FROM quiz_submissions qs
                    JOIN students s ON qs.student_nim = s.nim
                    ORDER BY qs.quiz_id ASC, qs.score DESC, COALESCE(qs.duration_seconds, 120) ASC
                """)
                for tr in cur.fetchall():
                    qid_t = int(tr["quiz_id"])
                    if qid_t not in top_by_quiz:
                        dur = int(tr["duration_seconds"] or 120)
                        m_val = dur // 60
                        s_val = dur % 60
                        top_by_quiz[qid_t] = {
                            "name": tr["name"],
                            "nim": tr["nim"],
                            "score": float(tr["score"]),
                            "duration_formatted": f"{m_val}m {s_val}d" if m_val > 0 else f"{s_val}d"
                        }

            history = []
            for q in quizzes:
                qd = dict(q)
                qid = int(qd["id"])
                sub_count, avg_score = stats_by_quiz.get(qid, (0, 0.0))
                top_scorer = top_by_quiz.get(qid)

                status = "Selesai" if sub_count >= 20 else ("Sedang Berlangsung" if qd.get("is_active", 1) else "Ditutup")

                history.append({
                    "quiz_id": qid,
                    "quiz_code": qd.get("quiz_code") or f"QZ-{qid}",
                    "title": qd.get("title"),
                    "topic": qd.get("topic"),
                    "meeting_no": qd.get("meeting_no"),
                    "date_str": qd.get("date_str"),
                    "quiz_type": qd.get("quiz_type"),
                    "question_count": qd.get("question_count") or 10,
                    "created_at": qd.get("created_at"),
                    "total_submissions": sub_count,
                    "class_average": avg_score,
                    "top_scorer": top_scorer,
                    "status": status,
                    "is_active": qd.get("is_active", 1),
                    "duration_minutes": qd.get("duration_minutes", 30),
                    "access_close_time": qd.get("access_close_time")
                })
            conn.close()
            return history

    @staticmethod
    def haversine_distance_meters(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
        """Calculates great-circle distance in meters between two WGS84 coordinates."""
        r_earth_m = 6371000.0
        phi1 = math.radians(float(lat1))
        phi2 = math.radians(float(lat2))
        d_phi = math.radians(float(lat2) - float(lat1))
        d_lam = math.radians(float(lng2) - float(lng1))
        a = (
            math.sin(d_phi / 2.0) ** 2
            + math.cos(phi1) * math.cos(phi2) * (math.sin(d_lam / 2.0) ** 2)
        )
        c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
        return r_earth_m * c

    @staticmethod
    def parse_meeting_qr_token(token: str) -> Tuple[Optional[str], Optional[int]]:
        """Extracts (class_code, meeting_no) from tokens like UNPAM-07TPLP003-P1-20260908 or UNPAM-2310-07TPLP001-P1-20260908."""
        clean = str(token or "").strip()
        m_full = re.match(r"^UNPAM-([A-Za-z0-9_-]+?)-P(\d+)-", clean, flags=re.IGNORECASE)
        if m_full:
            return m_full.group(1).upper(), int(m_full.group(2))
        m_no_only = re.search(r"-P(\d+)-", clean, flags=re.IGNORECASE)
        return None, (int(m_no_only.group(1)) if m_no_only else None)

    def get_meeting_by_token(self, token: str) -> Optional[Dict[str, Any]]:
        """Finds target meeting row from QR token safely across classes."""
        cls_code, m_no = self.parse_meeting_qr_token(token)
        if m_no is None:
            return None
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            if cls_code:
                cur.execute(
                    "SELECT * FROM meetings WHERE class_code = ? AND meeting_no = ? LIMIT 1",
                    (cls_code, m_no),
                )
            else:
                cur.execute(
                    "SELECT * FROM meetings WHERE class_code = ? AND meeting_no = ? LIMIT 1",
                    (self.active_class_code, m_no),
                )
            row = cur.fetchone()
            conn.close()
            return dict(row) if row else None

    def set_meeting_gps_geofence(
        self,
        meeting_id: int,
        gps_required: bool = True,
        gps_lat: Optional[float] = None,
        gps_lng: Optional[float] = None,
        gps_radius_m: int = 150,
        gps_label: str = "",
    ) -> Optional[Dict[str, Any]]:
        """Persists GPS geofence rules for a meeting and invalidates active session cache."""
        clamped_radius = max(25, min(5000, int(gps_radius_m or 150)))
        req_val = 1 if gps_required else 0
        clean_label = str(gps_label or "").strip()[:120]
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("SELECT class_code FROM meetings WHERE id = ?", (int(meeting_id),))
            m_row = cur.fetchone()
            target_cc = m_row["class_code"] if m_row and m_row["class_code"] else None
            cur.execute(
                """
                UPDATE meetings
                SET gps_required = ?, gps_lat = ?, gps_lng = ?, gps_radius_m = ?, gps_label = ?
                WHERE id = ?
                """,
                (req_val, gps_lat, gps_lng, clamped_radius, clean_label, int(meeting_id)),
            )
            conn.commit()
            cur.execute("SELECT * FROM meetings WHERE id = ?", (int(meeting_id),))
            updated = cur.fetchone()
            conn.close()
            self.invalidate_active_meeting_cache(target_cc)
            return dict(updated) if updated else None

    def set_meeting_qr_open(
        self,
        meeting_id: int,
        qr_open: Optional[bool] = None,
    ) -> Optional[Dict[str, Any]]:
        """Opens or closes the student self-attendance QR barcode for a specific meeting."""
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("SELECT id, status, class_code, qr_open FROM meetings WHERE id = ?", (int(meeting_id),))
            row = cur.fetchone()
            if not row:
                conn.close()
                return None

            row_d = dict(row)
            target_cc = row_d.get("class_code")
            cur_open = int(row_d.get("qr_open") or 0)
            new_open = (0 if cur_open else 1) if qr_open is None else (1 if qr_open else 0)

            if new_open == 1 and row_d.get("status") != "active":
                if target_cc:
                    cur.execute(
                        "UPDATE meetings SET status = 'completed' WHERE status = 'active' AND class_code = ? AND id != ?",
                        (target_cc, int(meeting_id)),
                    )
                else:
                    cur.execute(
                        "UPDATE meetings SET status = 'completed' WHERE status = 'active' AND id != ?",
                        (int(meeting_id),),
                    )
                cur.execute(
                    "UPDATE meetings SET status = 'active', qr_open = 1 WHERE id = ?",
                    (int(meeting_id),),
                )
            else:
                cur.execute(
                    "UPDATE meetings SET qr_open = ? WHERE id = ?",
                    (new_open, int(meeting_id)),
                )

            conn.commit()
            cur.execute("SELECT * FROM meetings WHERE id = ?", (int(meeting_id),))
            updated = cur.fetchone()
            conn.close()
            self.invalidate_active_meeting_cache(target_cc)
            return dict(updated) if updated else None

    def get_meeting_qr_token(self, meeting_id: int) -> str:
        """Generates unique Barcode / QR token for specific meeting."""
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("SELECT meeting_no, date_str, class_code FROM meetings WHERE id = ?", (meeting_id,))
            row = cur.fetchone()
            conn.close()
            m_no = row["meeting_no"] if row else meeting_id
            d_str = row["date_str"].replace("-", "") if row else "20261027"
            cc = (row["class_code"] if row and row["class_code"] else self.active_class_code) or "07TPLP003"
            return f"UNPAM-{cc}-P{m_no}-{d_str}"

    def get_meeting_detailed_stats(self, meeting_id: int) -> dict:
        """Returns detailed meeting stats (Date, Material, Attendance Breakdown, and Quiz Status)."""
        if self.is_postgres:
            from concurrent.futures import ThreadPoolExecutor

            def _fetch_meeting():
                c = self.get_connection()
                try:
                    cur = c.cursor()
                    cur.execute("SELECT * FROM meetings WHERE id = ?", (meeting_id,))
                    r = cur.fetchone()
                    return dict(r) if r else None
                finally:
                    c.close()

            def _fetch_att_counts():
                c = self.get_connection()
                try:
                    cur = c.cursor()
                    cur.execute(
                        "SELECT status, COUNT(*) as count FROM attendance WHERE meeting_id = ? GROUP BY status",
                        (meeting_id,),
                    )
                    return {r["status"]: r["count"] for r in cur.fetchall()}
                finally:
                    c.close()

            def _fetch_student_count():
                c = self.get_connection()
                try:
                    cur = c.cursor()
                    cur.execute(
                        """
                        SELECT COUNT(*) FROM students
                        WHERE class_code = COALESCE(
                            (SELECT COALESCE(NULLIF(cl.cohort_code, ''), m.class_code)
                             FROM meetings m
                             LEFT JOIN classes cl ON cl.class_code = m.class_code
                             WHERE m.id = ? LIMIT 1),
                            (SELECT COALESCE(NULLIF(cl2.cohort_code, ''), ?)
                             FROM classes cl2
                             WHERE cl2.class_code = ? LIMIT 1),
                            ?
                        )
                        """,
                        (meeting_id, self.active_class_code, self.active_class_code, self._derive_cohort_from_code(self.active_class_code)),
                    )
                    row = cur.fetchone()
                    return int(row[0] or 32) if row else 32
                finally:
                    c.close()

            def _fetch_quiz_info():
                c = self.get_connection()
                try:
                    cur = c.cursor()
                    cur.execute("SELECT * FROM quizzes WHERE meeting_id = ? ORDER BY id DESC LIMIT 1", (meeting_id,))
                    q = cur.fetchone()
                    if not q:
                        return {"has_quiz": False}
                    qid = q["id"]
                    cur.execute(
                        """
                        SELECT s.name, s.nim, qs.score, COALESCE(qs.duration_seconds, 120) as dur
                        FROM quiz_submissions qs
                        JOIN students s ON qs.student_nim = s.nim
                        WHERE qs.quiz_id = ?
                        ORDER BY qs.score DESC, qs.duration_seconds ASC
                        """,
                        (qid,),
                    )
                    sub_rows = cur.fetchall()
                    cnt = len(sub_rows)
                    avg_sc = round(sum(float(r["score"] or 0.0) for r in sub_rows) / cnt, 1) if cnt > 0 else 0.0
                    top_winner = None
                    if sub_rows:
                        top_m = sub_rows[0]
                        m_d = int(top_m["dur"]) // 60
                        s_d = int(top_m["dur"]) % 60
                        top_winner = {
                            "name": top_m["name"],
                            "nim": top_m["nim"],
                            "score": top_m["score"],
                            "duration": f"{m_d}m {s_d}d" if m_d > 0 else f"{s_d}d",
                        }
                    return {
                        "has_quiz": True,
                        "quiz_id": qid,
                        "quiz_code": q["quiz_code"] or f"QZ-{qid}",
                        "title": q["title"],
                        "question_count": q["question_count"] or 10,
                        "quiz_type": q["quiz_type"],
                        "submissions_count": cnt,
                        "class_average": avg_sc,
                        "top_scorer": top_winner,
                    }
                finally:
                    c.close()

            with ThreadPoolExecutor(max_workers=4) as pool:
                f_m = pool.submit(_fetch_meeting)
                f_a = pool.submit(_fetch_att_counts)
                f_s = pool.submit(_fetch_student_count)
                f_q = pool.submit(_fetch_quiz_info)
                m_dict = f_m.result()
                if not m_dict:
                    return {}
                att_counts = f_a.result()
                total_st = f_s.result()
                quiz_info = f_q.result()

            hadir = att_counts.get("Hadir", 0)
            izin = att_counts.get("Izin", 0)
            sakit = att_counts.get("Sakit", 0)
            alpa = att_counts.get("Belum Hadir", 0) + att_counts.get("Absen", 0) + att_counts.get("Alpa", 0)
            rate = round((hadir / total_st) * 100, 1) if total_st > 0 else 0.0
            return {
                "meeting": m_dict,
                "attendance": {
                    "hadir": hadir,
                    "izin": izin,
                    "sakit": sakit,
                    "alpa": alpa,
                    "total_students": total_st,
                    "rate": rate,
                },
                "quiz": quiz_info,
            }

        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("SELECT * FROM meetings WHERE id = ?", (meeting_id,))
            m = cur.fetchone()
            if not m:
                conn.close()
                return {}
            m_dict = dict(m)

            cur.execute("""
            SELECT status, COUNT(*) as count FROM attendance
            WHERE meeting_id = ? GROUP BY status
            """, (meeting_id,))
            att_counts = {r["status"]: r["count"] for r in cur.fetchall()}
            hadir = att_counts.get("Hadir", 0)
            izin = att_counts.get("Izin", 0)
            sakit = att_counts.get("Sakit", 0)
            alpa = att_counts.get("Belum Hadir", 0) + att_counts.get("Absen", 0) + att_counts.get("Alpa", 0)

            target_cc = m_dict.get("class_code") or self.active_class_code
            cur.execute("SELECT COALESCE(NULLIF(cohort_code, ''), class_code) AS cohort FROM classes WHERE class_code = ? LIMIT 1", (target_cc,))
            c_row = cur.fetchone()
            target_cohort = str(c_row["cohort"]) if c_row and c_row["cohort"] else self._derive_cohort_from_code(target_cc)
            cur.execute("SELECT COUNT(*) FROM students WHERE class_code = ?", (target_cohort,))
            total_st = cur.fetchone()[0] or 32
            rate = round((hadir / total_st) * 100, 1) if total_st > 0 else 0.0

            cur.execute("SELECT * FROM quizzes WHERE meeting_id = ? ORDER BY id DESC LIMIT 1", (meeting_id,))
            q = cur.fetchone()
            quiz_info = None
            if q:
                qid = q["id"]
                cur.execute("SELECT COUNT(*) as cnt, AVG(score) as avg_sc FROM quiz_submissions WHERE quiz_id = ?", (qid,))
                qstats = cur.fetchone()
                cnt = int(qstats["cnt"] or 0) if qstats else 0
                avg_sc = round(float(qstats["avg_sc"]), 1) if qstats and qstats["avg_sc"] is not None else 0.0

                cur.execute("""
                SELECT s.name, s.nim, qs.score, COALESCE(qs.duration_seconds, 120) as dur
                FROM quiz_submissions qs
                JOIN students s ON qs.student_nim = s.nim
                WHERE qs.quiz_id = ?
                ORDER BY qs.score DESC, qs.duration_seconds ASC LIMIT 1
                """, (qid,))
                top_m = cur.fetchone()
                top_winner = None
                if top_m:
                    m_d = top_m["dur"] // 60
                    s_d = top_m["dur"] % 60
                    top_winner = {
                        "name": top_m["name"],
                        "nim": top_m["nim"],
                        "score": top_m["score"],
                        "duration": f"{m_d}m {s_d}d" if m_d > 0 else f"{s_d}d"
                    }

                quiz_info = {
                    "has_quiz": True,
                    "quiz_id": qid,
                    "quiz_code": q["quiz_code"] or f"QZ-{qid}",
                    "title": q["title"],
                    "question_count": q["question_count"] or 10,
                    "quiz_type": q["quiz_type"],
                    "submissions_count": cnt,
                    "class_average": avg_sc,
                    "top_scorer": top_winner
                }
            else:
                quiz_info = {
                    "has_quiz": False
                }

            conn.close()
            return {
                "meeting": m_dict,
                "attendance": {
                    "hadir": hadir,
                    "izin": izin,
                    "sakit": sakit,
                    "alpa": alpa,
                    "total_students": total_st,
                    "rate": rate
                },
                "quiz": quiz_info
            }

    def record_student_qr_attendance(self, meeting_id: int, student_nim: str):
        """Records student self-attendance via Meeting Barcode / QR Scan."""
        return self.record_attendance(meeting_id, student_nim, method="Barcode Pertemuan (QR Mandiri)")



    def get_syllabus_rps(self, class_code: str = "07TPLP003") -> dict:
        """Returns the full RPS syllabus matrix, learning outcomes (CPL), and curriculum progress."""
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            
            # Fetch class info
            cur.execute("SELECT * FROM classes WHERE class_code = ?", (class_code,))
            cls_row = cur.fetchone()
            class_info = dict(cls_row) if cls_row else {
                "class_code": class_code,
                "course_name": "Manajemen Proyek TI",
                "prodi": "Teknik Informatika",
                "semester": 7,
                "sks": 2
            }
            
            # Fetch lecturer info
            lect_nidn = class_info.get("lecturer_nidn", "2310")
            cur.execute("SELECT name, title, nidn FROM lecturers WHERE nidn = ?", (lect_nidn,))
            lect_row = cur.fetchone()
            lect_info = dict(lect_row) if lect_row else {"name": "Budi Apriyanto, S.Kom., M.Kom.", "nidn": lect_nidn}
            
            # Fetch all meetings for class
            cur.execute("""
                SELECT id, meeting_no, COALESCE(topic, '') as topic, date_str, status, 
                       COALESCE(sub_cpmk, '') as sub_cpmk,
                       COALESCE(metode, '') as metode,
                       COALESCE(ringkasan_materi, '') as ringkasan_materi,
                       COALESCE(indikator, '') as indikator,
                       COALESCE(modul_filename, '') as modul_filename
                FROM meetings 
                WHERE class_code = ? 
                ORDER BY meeting_no ASC
            """, (class_code,))
            meetings = [dict(r) for r in cur.fetchall()]
            
            # Enrich with quiz status
            cur.execute("SELECT meeting_id, COUNT(*) as cnt FROM quizzes GROUP BY meeting_id")
            quiz_counts = {r["meeting_id"]: r["cnt"] for r in cur.fetchall()}
            
            for m in meetings:
                m["has_quiz"] = quiz_counts.get(m["id"], 0) > 0
                
            total_m = len(meetings)
            completed_m = sum(1 for m in meetings if m["status"] == "completed")
            active_m = sum(1 for m in meetings if m["status"] == "active")
            upcoming_m = sum(1 for m in meetings if m["status"] == "upcoming")
            progress_pct = round((completed_m / total_m) * 100, 1) if total_m > 0 else 0.0
            
            cpl_list = [
                {
                    "kode": "CPL-01",
                    "deskripsi": "Menguasai konsep teoritis dan prinsip rekayasa perangkat lunak serta metodologi manajemen proyek TI kontemporer."
                },
                {
                    "kode": "CPL-02",
                    "deskripsi": "Mampu merancang ruang lingkup (WBS), estimasi biaya (EVA), dan penjadwalan kritis (CPM) secara kuantitatif."
                },
                {
                    "kode": "CPL-03",
                    "deskripsi": "Mampu mengelola tata kelola risiko, jaminan mutu (QA), dan kerangka kerja Agile/Scrum dalam tim pengembang."
                },
                {
                    "kode": "CPL-04",
                    "deskripsi": "Memiliki keterampilan kepemimpinan transformasional, etika profesi, dan komunikasi efektif dalam mengawal siklus hidup proyek."
                }
            ]
            
            conn.close()
            c_name = class_info.get("course_name", "Manajemen Proyek Informatika")
            display_cc = class_info.get("display_code") or self._derive_cohort_from_code(class_code)
            cohort_cc = class_info.get("cohort_code") or self._derive_cohort_from_code(class_code)
            return {
                "course": {
                    "code": self._resolve_course_code(c_name, display_cc, lect_nidn),
                    "name": c_name,
                    "class_code": class_code,
                    "display_code": display_cc,
                    "cohort_code": cohort_cc,
                    "sks": class_info.get("sks", 2),
                    "semester": class_info.get("semester", 7),
                    "prodi": class_info.get("prodi", "Teknik Informatika S1"),
                    "academic_year": "2026/2027 Ganjil",
                    "lecturer": lect_info
                },
                "summary": {
                    "total_meetings": total_m,
                    "completed_meetings": completed_m,
                    "active_meetings": active_m,
                    "upcoming_meetings": upcoming_m,
                    "progress_percentage": progress_pct
                },
                "cpl": cpl_list,
                "matrix": meetings
            }

    def get_all_lecturers(self, include_admin: bool = False) -> list:
        """Returns list of registered UNPAM portal accounts with assigned classes (excluding passwords)."""
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            if include_admin:
                cur.execute("""
                SELECT nidn, name, title, email, prodi,
                       COALESCE(avatar_url, '') as avatar_url,
                       COALESCE(NULLIF(role, ''), 'lecturer') as role
                FROM lecturers
                ORDER BY CASE WHEN COALESCE(role, 'lecturer') = 'admin' THEN 0 ELSE 1 END, id ASC
                """)
            else:
                cur.execute("""
                SELECT nidn, name, title, email, prodi,
                       COALESCE(avatar_url, '') as avatar_url,
                       COALESCE(NULLIF(role, ''), 'lecturer') as role
                FROM lecturers
                WHERE COALESCE(NULLIF(role, ''), 'lecturer') != 'admin'
                ORDER BY id ASC
                """)
            rows = [dict(r) for r in cur.fetchall()]
            for r in rows:
                if r.get("role") == "admin":
                    cur.execute("SELECT class_code, COALESCE(NULLIF(display_code, ''), class_code) as display_code, course_name, sks FROM classes ORDER BY lecturer_nidn ASC, COALESCE(NULLIF(display_code, ''), class_code) ASC")
                else:
                    cur.execute(
                        "SELECT *, COALESCE(NULLIF(display_code, ''), class_code) as display_code, COALESCE(NULLIF(cohort_code, ''), class_code) as cohort_code FROM classes WHERE lecturer_nidn = ? ORDER BY COALESCE(NULLIF(display_code, ''), class_code) ASC",
                        (r["nidn"],),
                    )
                r["classes"] = [dict(c) for c in cur.fetchall()]
            conn.close()
            return rows

    def get_lecturer_by_nidn(self, nidn: str) -> dict:
        """Returns lecturer or portal account details by NIDN/username (excluding password)."""
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("""
            SELECT nidn, name, title, email, prodi,
                   COALESCE(avatar_url, '') as avatar_url,
                   COALESCE(NULLIF(role, ''), 'lecturer') as role
            FROM lecturers WHERE LOWER(nidn) = LOWER(?)
            """, (str(nidn).strip(),))
            row = cur.fetchone()
            conn.close()
            return dict(row) if row else None

    def authenticate_lecturer(self, nidn_or_email: str, password: str) -> dict:
        """Authenticates lecturer or admin account using PBKDF2 or legacy plaintext (auto-upgraded)."""
        val = str(nidn_or_email).strip()
        plain_pw = str(password or "").strip()
        if not val or not plain_pw:
            return None
        lect = None
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("""
            SELECT nidn, name, title, email, prodi, password,
                   COALESCE(avatar_url, '') as avatar_url,
                   COALESCE(NULLIF(role, ''), 'lecturer') as role
            FROM lecturers
            WHERE LOWER(nidn) = LOWER(?) OR LOWER(email) = LOWER(?)
            LIMIT 1
            """, (val, val))
            row = cur.fetchone()
            if not row:
                conn.close()
                return None
            rec = dict(row)
            stored_pw = rec.pop("password", "")
            if not verify_password(plain_pw, stored_pw):
                conn.close()
                return None
            if needs_password_rehash(stored_pw):
                try:
                    cur.execute(
                        "UPDATE lecturers SET password = ? WHERE nidn = ?",
                        (hash_password(plain_pw), rec["nidn"]),
                    )
                    conn.commit()
                except Exception:
                    conn.rollback()
            conn.close()
            lect = rec
        lect["classes"] = self.get_classes_by_lecturer(lect["nidn"])
        return lect

    def get_classes_by_lecturer(self, nidn: str) -> list:
        """Returns classes taught by the specific lecturer (all classes for admin)."""
        acct = self.get_lecturer_by_nidn(nidn)
        if acct and acct.get("role") == "admin":
            return self.get_all_classes()
        return self.get_all_classes(lecturer_nidn=nidn)

    def register_lecturer(self, nidn: str, name: str, title: str, email: str, password: str, prodi: str, course_name: str = "", class_code: str = "", sks: int = 2, role: str = "lecturer") -> dict:
        """Registers a new lecturer (or portal account) and optionally creates/assigns a class workspace."""
        clean_nidn = str(nidn).strip()
        clean_name = str(name).strip()
        clean_email = str(email).strip().lower()
        clean_pw = str(password).strip()
        clean_class = str(class_code or "").strip().upper()
        clean_course = str(course_name or "").strip()
        clean_prodi = str(prodi).strip() if prodi else "Teknik Informatika S-1"
        clean_role = "admin" if str(role or "").strip().lower() == "admin" else "lecturer"
        clean_title = str(title).strip() if title else (f"Dosen {clean_course}" if clean_course else "Dosen Pengampu")
        clean_sks = max(1, min(6, int(sks or 2)))

        if not clean_nidn or not clean_name or not clean_email or not clean_pw:
            return {"success": False, "message": "NIDN/Username, nama, email, dan kata sandi wajib diisi."}
        if len(clean_pw) < 6:
            return {"success": False, "message": "Kata sandi minimal terdiri dari 6 karakter."}
        hashed_pw = hash_password(clean_pw)

        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("SELECT nidn FROM lecturers WHERE LOWER(nidn) = LOWER(?) OR LOWER(email) = LOWER(?)", (clean_nidn, clean_email))
            if cur.fetchone():
                conn.close()
                return {"success": False, "message": "NIDN/Username atau Email akun sudah terdaftar."}

            if self.is_postgres and self._pg_lecturers_id_text:
                cur.execute("""
                INSERT INTO lecturers (id, nidn, name, title, email, password, prodi, role)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (clean_nidn, clean_nidn, clean_name, clean_title, clean_email, hashed_pw, clean_prodi, clean_role))
            else:
                cur.execute("""
                INSERT INTO lecturers (nidn, name, title, email, password, prodi, role)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (clean_nidn, clean_name, clean_title, clean_email, hashed_pw, clean_prodi, clean_role))

            if clean_class and clean_course:
                clean_display = self._derive_cohort_from_code(clean_class)
                cur.execute("""
                INSERT INTO classes (class_code, display_code, cohort_code, name, course_name, prodi, semester, academic_year, schedule, room, sks, lecturer_nidn)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(class_code) DO UPDATE SET
                    display_code = COALESCE(NULLIF(classes.display_code, ''), excluded.display_code),
                    cohort_code = COALESCE(NULLIF(classes.cohort_code, ''), excluded.cohort_code),
                    name = excluded.name,
                    course_name = excluded.course_name,
                    prodi = excluded.prodi,
                    semester = excluded.semester,
                    academic_year = excluded.academic_year,
                    schedule = excluded.schedule,
                    room = excluded.room,
                    sks = excluded.sks,
                    lecturer_nidn = excluded.lecturer_nidn
                """, (clean_class, clean_display, clean_display, f"{clean_course} ({clean_display})", clean_course, clean_prodi, 7, "2026/2027 Ganjil", "Kamis, 07:30 - 10:00 WIB", "V.412 Kampus Viktor", clean_sks, clean_nidn))

                total_meetings = clean_sks * 7
                for m_no in range(1, total_meetings + 1):
                    status = "active" if m_no == 1 else "upcoming"
                    cur.execute("""
                    INSERT INTO meetings (meeting_no, topic, date_str, status, class_code, sub_cpmk, metode, ringkasan_materi, indikator, qr_open)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT DO NOTHING
                    """, (m_no, "", "2026-09-08", status, clean_class, "", "", "", "", 0))

            conn.commit()
            conn.close()
            return {"success": True, "message": f"Akun {clean_name} berhasil didaftarkan.", "nidn": clean_nidn, "role": clean_role}

    def change_lecturer_password(self, nidn: str, old_password: str, new_password: str) -> dict:
        """Changes password for an authenticated lecturer using PBKDF2 verification & hashing."""
        clean_nidn = str(nidn).strip()
        clean_old = str(old_password).strip()
        clean_new = str(new_password).strip()
        if len(clean_new) < 6:
            return {"success": False, "message": "Kata sandi baru minimal terdiri dari 6 karakter."}

        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("SELECT id, password FROM lecturers WHERE nidn = ?", (clean_nidn,))
            row = cur.fetchone()
            if not row or not verify_password(clean_old, dict(row).get("password", "")):
                conn.close()
                return {"success": False, "message": "Password lama salah."}

            cur.execute("UPDATE lecturers SET password = ? WHERE nidn = ?", (hash_password(clean_new), clean_nidn))
            conn.commit()
            conn.close()
            return {"success": True, "message": "Password dosen berhasil diperbarui."}

    def update_lecturer_avatar(self, nidn: str, avatar_url: str) -> dict:
        """Updates or resets a lecturer's profile avatar data URI or URL."""
        clean_nidn = str(nidn).strip()
        clean_avatar = str(avatar_url or "").strip()
        if not clean_nidn:
            return {"success": False, "message": "NIDN dosen wajib diisi."}
        if len(clean_avatar) > 700000:
            return {"success": False, "message": "Ukuran gambar melebihi batas maksimal (500 KB)."}
        if clean_avatar and not (
            clean_avatar.startswith("data:image/png;base64,")
            or clean_avatar.startswith("data:image/jpeg;base64,")
            or clean_avatar.startswith("data:image/webp;base64,")
        ):
            return {"success": False, "message": "Format gambar harus PNG, JPEG, atau WebP."}

        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("SELECT nidn, name FROM lecturers WHERE nidn = ?", (clean_nidn,))
            row = cur.fetchone()
            if not row:
                conn.close()
                return {"success": False, "message": "Akun dosen tidak ditemukan."}
            cur.execute("UPDATE lecturers SET avatar_url = ? WHERE nidn = ?", (clean_avatar, clean_nidn))
            conn.commit()
            conn.close()
            return {
                "success": True,
                "message": "Foto profil dosen berhasil diperbarui." if clean_avatar else "Foto profil dikembalikan ke avatar inisial.",
                "nidn": clean_nidn,
                "avatar_url": clean_avatar
            }

    def toggle_quiz_status(self, quiz_id: int, is_active: Optional[bool] = None) -> Dict[str, Any]:
        """Toggles or sets the is_active status of a quiz (Master Kill-Switch)."""
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("SELECT is_active FROM quizzes WHERE id = ?", (quiz_id,))
            row = cur.fetchone()
            if not row:
                conn.close()
                return {}

            current = row["is_active"]
            if is_active is None:
                new_status = 0 if current else 1
            else:
                new_status = 1 if is_active else 0

            cur.execute("UPDATE quizzes SET is_active = ? WHERE id = ?", (new_status, quiz_id))
            conn.commit()
            conn.close()

        return self.get_quiz_by_id(quiz_id) or {}

    def close_all_active_quizzes(self) -> int:
        """Closes all currently active quizzes in the system (Bulk Kill-Switch)."""
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("UPDATE quizzes SET is_active = 0 WHERE is_active = 1")
            closed_count = cur.rowcount
            conn.commit()
            conn.close()
            return closed_count

    def update_quiz(
        self,
        quiz_id: int,
        title: str,
        topic: str,
        duration_minutes: int = 30,
        questions: Optional[List[Dict[str, Any]]] = None,
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """Updates a quiz only if it has been closed (is_active == 0)."""
        clean_title = str(title or "").strip()
        clean_topic = str(topic or "").strip()
        if not clean_title or not clean_topic:
            return False, "Judul dan topik kuis wajib diisi.", {}
        bounded_dur = max(1, min(180, int(duration_minutes or 30)))

        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("SELECT id, is_active FROM quizzes WHERE id = ?", (quiz_id,))
            row = cur.fetchone()
            if not row:
                conn.close()
                return False, f"Kuis dengan ID {quiz_id} tidak ditemukan.", {}
            if int(row["is_active"] or 0) == 1:
                conn.close()
                return False, "Tutup kuis terlebih dahulu sebelum mengedit kuis.", {}

            if questions is not None and len(questions) > 0:
                has_pg = any(q.get("type", "pg") != "essay" for q in questions)
                has_es = any(q.get("type") == "essay" for q in questions)
                q_type = "mixed" if (has_pg and has_es) else ("essay" if has_es else "pg")
                cur.execute(
                    """
                    UPDATE quizzes
                    SET title = ?, topic = ?, duration_minutes = ?, questions_json = ?, question_count = ?, quiz_type = ?
                    WHERE id = ?
                    """,
                    (clean_title, clean_topic, bounded_dur, json.dumps(questions), len(questions), q_type, quiz_id),
                )
            else:
                cur.execute(
                    "UPDATE quizzes SET title = ?, topic = ?, duration_minutes = ? WHERE id = ?",
                    (clean_title, clean_topic, bounded_dur, quiz_id),
                )
            conn.commit()
            conn.close()

        return True, "Kuis berhasil diperbarui.", self.get_quiz_by_id(quiz_id) or {}

    def delete_quiz(self, quiz_id: int) -> Tuple[bool, str]:
        """Deletes a quiz and its submissions/sessions only if it has been closed (is_active == 0)."""
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("SELECT id, is_active FROM quizzes WHERE id = ?", (quiz_id,))
            row = cur.fetchone()
            if not row:
                conn.close()
                return False, f"Kuis dengan ID {quiz_id} tidak ditemukan."
            if int(row["is_active"] or 0) == 1:
                conn.close()
                return False, "Tutup kuis terlebih dahulu sebelum menghapus kuis."

            cur.execute("DELETE FROM quiz_submissions WHERE quiz_id = ?", (quiz_id,))
            cur.execute("DELETE FROM quiz_active_sessions WHERE quiz_id = ?", (quiz_id,))
            cur.execute("DELETE FROM quizzes WHERE id = ?", (quiz_id,))
            conn.commit()
            conn.close()
            return True, "Kuis berhasil dihapus."

    # ==========================================
    # ADMIN CONTROL PANEL OPERATIONS (RBAC)
    # ==========================================

    def admin_get_overview(self) -> Dict[str, Any]:
        """Returns global system telemetry counts for the Admin Console."""
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("""
                SELECT
                    (SELECT COUNT(*) FROM lecturers WHERE COALESCE(NULLIF(role, ''), 'lecturer') != 'admin') AS total_lecturers,
                    (SELECT COUNT(*) FROM lecturers WHERE COALESCE(role, '') = 'admin') AS total_admins,
                    (SELECT COUNT(*) FROM classes) AS total_classes,
                    (SELECT COUNT(*) FROM students) AS total_students,
                    (SELECT COUNT(*) FROM meetings) AS total_meetings,
                    (SELECT COUNT(*) FROM meetings WHERE COALESCE(qr_open, 0) = 1) AS open_qr_meetings,
                    (SELECT COUNT(*) FROM attendance WHERE status = 'Hadir') AS total_hadir,
                    (SELECT COUNT(*) FROM quizzes) AS total_quizzes,
                    (SELECT COUNT(*) FROM quizzes WHERE is_active = 1) AS active_quizzes,
                    (SELECT COUNT(*) FROM quiz_submissions) AS total_submissions
            """)
            row = cur.fetchone()
            conn.close()
        stats = dict(row) if row else {}
        stats["backend"] = self.backend
        stats["is_postgres"] = self.is_postgres
        stats["active_class_code"] = self.active_class_code
        return stats

    def admin_update_lecturer(
        self,
        target_nidn: str,
        name: Optional[str] = None,
        title: Optional[str] = None,
        email: Optional[str] = None,
        prodi: Optional[str] = None,
        role: Optional[str] = None,
        new_password: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Allows an authenticated admin to update any lecturer profile, role, or password."""
        clean_nidn = str(target_nidn).strip()
        if not clean_nidn:
            return {"success": False, "message": "NIDN atau username akun target wajib diisi."}

        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("""
                SELECT nidn, name, title, email, prodi,
                       COALESCE(avatar_url, '') as avatar_url,
                       COALESCE(NULLIF(role, ''), 'lecturer') as role
                FROM lecturers
                WHERE LOWER(nidn) = LOWER(?)
            """, (clean_nidn,))
            existing = cur.fetchone()
            if not existing:
                conn.close()
                return {"success": False, "message": f"Akun '{clean_nidn}' tidak ditemukan."}

            ex = dict(existing)
            canonical_nidn = ex["nidn"]
            next_name = str(name).strip() if (name is not None and str(name).strip()) else ex["name"]
            next_title = str(title).strip() if (title is not None and str(title).strip()) else ex["title"]
            next_email = str(email).strip().lower() if (email is not None and str(email).strip()) else ex["email"]
            next_prodi = str(prodi).strip() if (prodi is not None and str(prodi).strip()) else ex["prodi"]

            next_role = ex["role"]
            if role is not None and str(role).strip():
                req_role = str(role).strip().lower()
                if req_role not in ("lecturer", "admin"):
                    conn.close()
                    return {"success": False, "message": "Role harus bernilai 'lecturer' atau 'admin'."}
                if canonical_nidn.lower() == "admin" and req_role != "admin":
                    conn.close()
                    return {"success": False, "message": "Role akun utama 'admin' tidak dapat diturunkan."}
                next_role = req_role

            cur.execute(
                "SELECT nidn FROM lecturers WHERE LOWER(email) = LOWER(?) AND LOWER(nidn) != LOWER(?)",
                (next_email, canonical_nidn),
            )
            if cur.fetchone():
                conn.close()
                return {"success": False, "message": f"Email '{next_email}' sudah digunakan akun lain."}

            clean_pw = str(new_password).strip() if new_password is not None else ""
            if clean_pw:
                if len(clean_pw) < 6:
                    conn.close()
                    return {"success": False, "message": "Kata sandi baru minimal terdiri dari 6 karakter."}
                cur.execute("""
                    UPDATE lecturers
                    SET name = ?, title = ?, email = ?, prodi = ?, role = ?, password = ?
                    WHERE nidn = ?
                """, (next_name, next_title, next_email, next_prodi, next_role, hash_password(clean_pw), canonical_nidn))
            else:
                cur.execute("""
                    UPDATE lecturers
                    SET name = ?, title = ?, email = ?, prodi = ?, role = ?
                    WHERE nidn = ?
                """, (next_name, next_title, next_email, next_prodi, next_role, canonical_nidn))

            conn.commit()
            cur.execute("""
                SELECT nidn, name, title, email, prodi,
                       COALESCE(avatar_url, '') as avatar_url,
                       COALESCE(NULLIF(role, ''), 'lecturer') as role
                FROM lecturers WHERE nidn = ?
            """, (canonical_nidn,))
            updated = dict(cur.fetchone())
            conn.close()
            return {"success": True, "message": f"Informasi akun {updated['name']} berhasil diperbarui.", "lecturer": updated}

    def admin_delete_lecturer(self, target_nidn: str) -> Dict[str, Any]:
        """Removes a non-admin lecturer account safely while preserving classes/students."""
        clean_nidn = str(target_nidn).strip()
        if clean_nidn.lower() == "admin":
            return {"success": False, "message": "Akun utama 'admin' dilindungi dan tidak dapat dihapus."}

        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("SELECT nidn, name, COALESCE(NULLIF(role, ''), 'lecturer') as role FROM lecturers WHERE LOWER(nidn) = LOWER(?)", (clean_nidn,))
            row = cur.fetchone()
            if not row:
                conn.close()
                return {"success": False, "message": f"Akun '{clean_nidn}' tidak ditemukan."}

            target = dict(row)
            if target["role"] == "admin":
                cur.execute("SELECT COUNT(*) AS cnt FROM lecturers WHERE COALESCE(role, '') = 'admin'")
                if int(cur.fetchone()["cnt"] or 0) <= 1:
                    conn.close()
                    return {"success": False, "message": "Minimal harus tersisa 1 akun administrator di sistem."}

            cur.execute("UPDATE classes SET lecturer_nidn = '' WHERE lecturer_nidn = ?", (target["nidn"],))
            cur.execute("DELETE FROM lecturers WHERE nidn = ?", (target["nidn"],))
            conn.commit()
            conn.close()
            return {"success": True, "message": f"Akun {target['name']} ({target['nidn']}) telah dihapus.", "deleted_nidn": target["nidn"]}

    def admin_upsert_class(
        self,
        class_code: str,
        course_name: str,
        prodi: str = "Teknik Informatika S-1",
        semester: int = 7,
        academic_year: str = "2026/2027 Ganjil",
        schedule: str = "Kamis, 07:30 - 09:10 WIB",
        room: str = "Ruang 412 (Kampus Viktor)",
        sks: int = 2,
        lecturer_nidn: str = "",
    ) -> Dict[str, Any]:
        """Creates or updates a class, its lecturer assignment, schedule, and (SKS * 7) meetings."""
        clean_code = str(class_code or "").strip().upper()
        clean_course = str(course_name or "").strip()
        if not clean_code or not clean_course:
            return {"success": False, "message": "Kode kelas dan nama mata kuliah wajib diisi."}

        clean_prodi = str(prodi or "").strip() or "Teknik Informatika S-1"
        clean_sem = max(1, min(14, int(semester or 7)))
        clean_year = str(academic_year or "").strip() or "2026/2027 Ganjil"
        clean_sched = str(schedule or "").strip() or "-"
        clean_room = str(room or "").strip() or "-"
        clean_sks = max(1, min(6, int(sks or 2)))
        clean_nidn = str(lecturer_nidn or "").strip()

        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            if clean_nidn:
                cur.execute("SELECT nidn FROM lecturers WHERE nidn = ?", (clean_nidn,))
                if not cur.fetchone():
                    conn.close()
                    return {"success": False, "message": f"Dosen dengan NIDN '{clean_nidn}' tidak ditemukan."}

            clean_display = self._derive_cohort_from_code(clean_code)
            cur.execute(
                "SELECT COALESCE(NULLIF(display_code, ''), '') AS display_code, COALESCE(NULLIF(cohort_code, ''), '') AS cohort_code FROM classes WHERE class_code = ? LIMIT 1",
                (clean_code,),
            )
            prev_cls = cur.fetchone()
            if prev_cls:
                if prev_cls["display_code"]:
                    clean_display = str(prev_cls["display_code"])
                clean_cohort = str(prev_cls["cohort_code"] or clean_display)
            else:
                clean_cohort = clean_display

            cur.execute("""
            INSERT INTO classes (class_code, display_code, cohort_code, name, course_name, prodi, semester, academic_year, schedule, room, sks, lecturer_nidn)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(class_code) DO UPDATE SET
                display_code = COALESCE(NULLIF(classes.display_code, ''), excluded.display_code),
                cohort_code = COALESCE(NULLIF(classes.cohort_code, ''), excluded.cohort_code),
                name = excluded.name,
                course_name = excluded.course_name,
                prodi = excluded.prodi,
                semester = excluded.semester,
                academic_year = excluded.academic_year,
                schedule = excluded.schedule,
                room = excluded.room,
                sks = excluded.sks,
                lecturer_nidn = excluded.lecturer_nidn
            """, (clean_code, clean_display, clean_cohort, f"{clean_course} ({clean_display})", clean_course, clean_prodi, clean_sem, clean_year, clean_sched, clean_room, clean_sks, clean_nidn))

            target_meetings = clean_sks * 7
            cur.execute("SELECT meeting_no FROM meetings WHERE class_code = ?", (clean_code,))
            existing_nos = {int(r["meeting_no"]) for r in cur.fetchall() if r["meeting_no"] is not None}
            missing_nos = [m_no for m_no in range(1, target_meetings + 1) if m_no not in existing_nos]
            if missing_nos:
                cur.executemany(
                    "INSERT INTO meetings (meeting_no, topic, date_str, status, class_code, qr_open) VALUES (?, ?, ?, ?, ?, ?)",
                    [
                        (
                            m_no,
                            "",
                            "2026-09-09",
                            "active" if (m_no == 1 and not existing_nos) else "upcoming",
                            clean_code,
                            0,
                        )
                        for m_no in missing_nos
                    ],
                )
            conn.commit()
            conn.close()

        if clean_code == self.active_class_code:
            self.invalidate_active_meeting_cache(clean_code)
        updated_cls = self.get_class_by_code(clean_code)
        return {"success": True, "message": f"Kelas {clean_code} ({clean_course}, {clean_sks} SKS / {target_meetings} sesi) berhasil disimpan.", "class": updated_cls}

    def admin_delete_class(self, class_code: str) -> Dict[str, Any]:
        """Deletes a custom/non-active class and its unused meetings safely."""
        clean_code = str(class_code or "").strip().upper()
        if not clean_code:
            return {"success": False, "message": "Kode kelas wajib diisi."}
        if clean_code == "07TPLP003" or clean_code == self.active_class_code:
            return {"success": False, "message": f"Kelas {clean_code} sedang aktif atau merupakan kelas utama sistem sehingga tidak dapat dihapus."}

        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("SELECT class_code, COALESCE(NULLIF(cohort_code, ''), class_code) AS cohort_code FROM classes WHERE class_code = ?", (clean_code,))
            target_row = cur.fetchone()
            if not target_row:
                conn.close()
                return {"success": False, "message": f"Kelas '{clean_code}' tidak ditemukan."}

            target_cohort = str(target_row["cohort_code"] or clean_code)
            cur.execute("DELETE FROM meetings WHERE class_code = ?", (clean_code,))
            cur.execute("DELETE FROM classes WHERE class_code = ?", (clean_code,))
            cur.execute(
                "SELECT COUNT(*) AS cnt FROM classes WHERE COALESCE(NULLIF(cohort_code, ''), class_code) = ?",
                (target_cohort,),
            )
            if int(cur.fetchone()["cnt"] or 0) == 0:
                cur.execute("DELETE FROM students WHERE class_code = ?", (target_cohort,))
            conn.commit()
            conn.close()
            return {"success": True, "message": f"Kelas {clean_code} berhasil dihapus.", "deleted_class_code": clean_code}

    def admin_get_quizzes_summary(self) -> List[Dict[str, Any]]:
        """Returns summary of all quizzes across all classes for admin oversight."""
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("""
                SELECT q.id, q.quiz_code, q.title, q.quiz_type, q.question_count, q.is_active,
                       q.duration_minutes, q.created_at, m.meeting_no, m.class_code,
                       COALESCE(NULLIF(c.display_code, ''), m.class_code) as display_code,
                       COALESCE(c.course_name, '') as course_name,
                       (SELECT COUNT(*) FROM quiz_submissions qs WHERE qs.quiz_id = q.id) as submission_count
                FROM quizzes q
                LEFT JOIN meetings m ON q.meeting_id = m.id
                LEFT JOIN classes c ON m.class_code = c.class_code
                ORDER BY q.id DESC
                LIMIT 100
            """)
            rows = [dict(r) for r in cur.fetchall()]
            conn.close()
            return rows

    def admin_set_lecturer_classes(self, target_nidn: str, class_codes: List[str]) -> Dict[str, Any]:
        """Assigns exact list of classes to a lecturer, unassigning removed classes."""
        clean_nidn = str(target_nidn or "").strip()
        if not clean_nidn:
            return {"success": False, "message": "NIDN dosen wajib diisi."}

        normalized = []
        seen = set()
        for code in (class_codes or []):
            c = str(code or "").strip().upper()
            if c and c not in seen:
                seen.add(c)
                normalized.append(c)

        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("SELECT nidn FROM lecturers WHERE LOWER(nidn) = LOWER(?)", (clean_nidn,))
            row = cur.fetchone()
            if not row:
                conn.close()
                return {"success": False, "message": f"Akun '{clean_nidn}' tidak ditemukan."}
            canonical_nidn = row["nidn"]

            cur.execute("UPDATE classes SET lecturer_nidn = '' WHERE lecturer_nidn = ?", (canonical_nidn,))
            if normalized:
                placeholders = ",".join("?" for _ in normalized)
                cur.execute(
                    f"UPDATE classes SET lecturer_nidn = ? WHERE UPPER(class_code) IN ({placeholders})",
                    [canonical_nidn, *normalized],
                )
            conn.commit()
            conn.close()
        return {"success": True, "nidn": canonical_nidn, "assigned_class_codes": normalized}

    def admin_bulk_update_semester(
        self,
        academic_year: str,
        semester: Optional[int] = None,
        class_codes: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Updates academic_year (and optionally semester) across all or selected classes."""
        clean_year = str(academic_year or "").strip()
        if not clean_year:
            return {"success": False, "message": "Semester & Tahun Akademik wajib diisi."}

        clean_sem = max(1, min(14, int(semester))) if semester is not None else None
        normalized = [str(c or "").strip().upper() for c in (class_codes or []) if str(c or "").strip()]

        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            if normalized:
                placeholders = ",".join("?" for _ in normalized)
                if clean_sem is not None:
                    cur.execute(
                        f"UPDATE classes SET academic_year = ?, semester = ? WHERE UPPER(class_code) IN ({placeholders})",
                        [clean_year, clean_sem, *normalized],
                    )
                else:
                    cur.execute(
                        f"UPDATE classes SET academic_year = ? WHERE UPPER(class_code) IN ({placeholders})",
                        [clean_year, *normalized],
                    )
            else:
                if clean_sem is not None:
                    cur.execute("UPDATE classes SET academic_year = ?, semester = ?", (clean_year, clean_sem))
                else:
                    cur.execute("UPDATE classes SET academic_year = ?", (clean_year,))
            updated_count = cur.rowcount or 0
            conn.commit()
            conn.close()
        return {
            "success": True,
            "updated_count": updated_count,
            "academic_year": clean_year,
            "message": f"Tahun akademik '{clean_year}' berhasil diterapkan pada {updated_count} kelas.",
        }

    def admin_get_class_students(self, class_code: str) -> Dict[str, Any]:
        """Returns students belonging to the given class (resolving shared cohort if any)."""
        clean_code = str(class_code or "").strip().upper()
        cohort_cc = self._resolve_cohort_code(clean_code)
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("SELECT class_code, course_name FROM classes WHERE UPPER(class_code) = ? LIMIT 1", (clean_code,))
            cls_row = cur.fetchone()
            if not cls_row:
                conn.close()
                return {"success": False, "message": f"Kelas '{clean_code}' tidak ditemukan."}
            cur.execute(
                "SELECT nim, name, class_code FROM students WHERE class_code = ? ORDER BY name ASC",
                (cohort_cc,),
            )
            students = [dict(r) for r in cur.fetchall()]
            conn.close()
        return {
            "success": True,
            "class_code": clean_code,
            "cohort_code": cohort_cc,
            "course_name": cls_row["course_name"],
            "students": students,
            "count": len(students),
        }

    def admin_upsert_class_students(self, class_code: str, students: List[Dict[str, str]]) -> Dict[str, Any]:
        """Adds or updates students in a class roster."""
        clean_code = str(class_code or "").strip().upper()
        cohort_cc = self._resolve_cohort_code(clean_code)
        cleaned: List[tuple] = []
        for item in (students or []):
            nim = str((item or {}).get("nim") or "").strip()
            name = str((item or {}).get("name") or "").strip().upper()
            if nim and name:
                cleaned.append((nim, name, cohort_cc))

        if not cleaned:
            return {"success": False, "message": "Minimal 1 mahasiswa dengan NIM dan Nama valid wajib diisi."}

        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("SELECT class_code FROM classes WHERE UPPER(class_code) = ? LIMIT 1", (clean_code,))
            if not cur.fetchone():
                conn.close()
                return {"success": False, "message": f"Kelas '{clean_code}' tidak ditemukan."}
            cur.executemany(
                """
                INSERT INTO students (nim, name, class_code)
                VALUES (?, ?, ?)
                ON CONFLICT(nim) DO UPDATE SET
                    name = excluded.name,
                    class_code = excluded.class_code
                """,
                cleaned,
            )
            conn.commit()
            conn.close()
        return {
            "success": True,
            "class_code": clean_code,
            "cohort_code": cohort_cc,
            "saved_count": len(cleaned),
            "message": f"{len(cleaned)} mahasiswa berhasil disimpan ke kelas {clean_code}.",
        }

    def admin_delete_class_student(self, class_code: str, nim: str) -> Dict[str, Any]:
        """Removes a student from a class roster."""
        clean_code = str(class_code or "").strip().upper()
        clean_nim = str(nim or "").strip()
        cohort_cc = self._resolve_cohort_code(clean_code)
        with self._db_lock():
            conn = self.get_connection()
            cur = conn.cursor()
            cur.execute("DELETE FROM students WHERE nim = ? AND class_code = ?", (clean_nim, cohort_cc))
            deleted = cur.rowcount or 0
            conn.commit()
            conn.close()
        if not deleted:
            return {"success": False, "message": f"Mahasiswa NIM '{clean_nim}' tidak ditemukan di kelas {clean_code}."}
        return {"success": True, "message": f"Mahasiswa {clean_nim} dihapus dari kelas {clean_code}."}


# Global Singleton
db = DatabaseManager()
