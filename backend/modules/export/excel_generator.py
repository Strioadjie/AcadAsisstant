"""
Modul Export Rekapitulasi Presensi & Nilai Evaluasi ke Format Excel (.xlsx)
Sesuai Standar Format Akademik Universitas Pamulang
"""

import io
from typing import Optional
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

try:
    from database.db_manager import db
    from modules.data_mining.psychometrics import PsychometricsEngine
except ImportError:
    from backend.database.db_manager import db
    from backend.modules.data_mining.psychometrics import PsychometricsEngine


def generate_attendance_and_grades_excel(class_code: Optional[str] = None) -> io.BytesIO:
    """
    Generates a professionally formatted Excel spreadsheet (.xlsx)
    containing full attendance breakdown (P1-P14/P21) and quiz evaluations.
    """
    cc = class_code or db.get_active_class_code()
    course = db.get_course_info()
    meetings = db.get_all_meetings(cc)
    cluster_data = PsychometricsEngine.get_student_risk_clusters()
    students_stats = cluster_data.get("students", [])

    cls_meta = db.get_class_by_code(cc) or {}
    display_cc = cls_meta.get("display_code") or db._derive_cohort_from_code(cc)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = f"Rekap {display_cc}"[:31]

    # Ensure grid lines visible
    ws.views.sheetView[0].showGridLines = True

    # Palette
    NAVY_FILL = PatternFill(start_color="1E40AF", end_color="1E40AF", fill_type="solid")
    HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    TITLE_FONT = Font(name="Calibri", size=14, bold=True, color="1E3A8A")
    SUBTITLE_FONT = Font(name="Calibri", size=10, bold=False, color="475569")
    BOLD_FONT = Font(name="Calibri", size=10, bold=True)
    NORMAL_FONT = Font(name="Calibri", size=10, bold=False)
    
    # Border
    thin_border = Border(
        left=Side(style="thin", color="CBD5E1"),
        right=Side(style="thin", color="CBD5E1"),
        top=Side(style="thin", color="CBD5E1"),
        bottom=Side(style="thin", color="CBD5E1")
    )

    # 1. Title Block
    ws.merge_cells("A1:V1")
    ws["A1"] = "UNIVERSITAS PAMULANG - FAKULTAS ILMU KOMPUTER"
    ws["A1"].font = TITLE_FONT
    ws["A1"].alignment = Alignment(horizontal="center", vertical="center")

    ws.merge_cells("A2:V2")
    ws["A2"] = f"REKAPITULASI PRESENSI & EVALUASI AKADEMIK • SEMESTER GANJIL 2026/2027"
    ws["A2"].font = Font(name="Calibri", size=11, bold=True, color="334155")
    ws["A2"].alignment = Alignment(horizontal="center", vertical="center")

    # Cache attendance and resolve assigned lecturer per class
    conn = db.get_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT COALESCE(l.name, 'Satrio Adjie Wicaksono, S.Kom., M.Kom.') as lecturer_name,
               COALESCE(c.lecturer_nidn, '2310') as lecturer_nidn
        FROM classes c
        LEFT JOIN lecturers l ON c.lecturer_nidn = l.nidn
        WHERE c.class_code = ?
    """, (cc,))
    lect_row = cur.fetchone()
    lect_name = lect_row["lecturer_name"] if lect_row else "Satrio Adjie Wicaksono, S.Kom., M.Kom."
    lect_nidn = lect_row["lecturer_nidn"] if lect_row else "2310"

    ws.merge_cells("A3:V3")
    course_name = course.get("name", "Manajemen Proyek TI")
    course_code = course.get("code", "TIF-701")
    ws["A3"] = f"Mata Kuliah: {course_name} ({course_code}) | Kelas: {display_cc} | Dosen: {lect_name} (NIDN: {lect_nidn})"
    ws["A3"].font = SUBTITLE_FONT
    ws["A3"].alignment = Alignment(horizontal="center", vertical="center")

    ws.row_dimensions[1].height = 24
    ws.row_dimensions[2].height = 18
    ws.row_dimensions[3].height = 18
    ws.row_dimensions[5].height = 26

    # 2. Table Headers (Row 5)
    headers = ["No", "NIM", "Nama Mahasiswa"]
    for m in meetings:
        headers.append(f"P{m['meeting_no']}")
    headers.extend(["Total Hadir", "% Kehadiran", "Rerata Kuis", "Klaster Evaluasi"])

    row_num = 5
    for col_idx, h in enumerate(headers, 1):
        cell = ws.cell(row=row_num, column=col_idx, value=h)
        cell.font = HEADER_FONT
        cell.fill = NAVY_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = thin_border

    cur.execute("""
        SELECT a.student_nim, a.meeting_id, a.status
        FROM attendance a
        JOIN meetings m ON a.meeting_id = m.id
        WHERE m.class_code = ?
    """, (cc,))
    att_dict = {}
    for r in cur.fetchall():
        att_dict[(str(r["student_nim"]), int(r["meeting_id"]))] = r["status"]
    conn.close()

    # 3. Data Rows
    GREEN_FILL = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")
    YELLOW_FILL = PatternFill(start_color="FEF9C3", end_color="FEF9C3", fill_type="solid")
    RED_FILL = PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid")
    
    GREEN_FONT = Font(name="Calibri", size=10, bold=True, color="166534")
    YELLOW_FONT = Font(name="Calibri", size=10, bold=True, color="854D0E")
    RED_FONT = Font(name="Calibri", size=10, bold=True, color="991B1B")

    for idx, st in enumerate(students_stats, 1):
        row_num += 1
        ws.row_dimensions[row_num].height = 20
        nim = str(st["nim"])
        name = st["name"]

        # Base cols
        c_no = ws.cell(row=row_num, column=1, value=idx)
        c_no.alignment = Alignment(horizontal="center", vertical="center")
        c_no.font = NORMAL_FONT
        c_no.border = thin_border

        c_nim = ws.cell(row=row_num, column=2, value=nim)
        c_nim.alignment = Alignment(horizontal="center", vertical="center")
        c_nim.font = Font(name="Calibri", size=10, bold=True, color="1E40AF")
        c_nim.border = thin_border

        c_name = ws.cell(row=row_num, column=3, value=name)
        c_name.alignment = Alignment(horizontal="left", vertical="center")
        c_name.font = NORMAL_FONT
        c_name.border = thin_border

        # Meeting attendance cols
        col_offset = 4
        for m in meetings:
            m_id = m["id"]
            stat = att_dict.get((nim, m_id), "-")
            short_stat = "H" if stat == "Hadir" else ("I" if stat == "Izin" else ("S" if stat == "Sakit" else "-"))
            cell_att = ws.cell(row=row_num, column=col_offset, value=short_stat)
            cell_att.alignment = Alignment(horizontal="center", vertical="center")
            cell_att.border = thin_border
            if short_stat == "H":
                cell_att.font = Font(name="Calibri", size=10, bold=True, color="166534")
            elif short_stat in ["I", "S"]:
                cell_att.font = Font(name="Calibri", size=10, bold=False, color="1D4ED8")
            else:
                cell_att.font = Font(name="Calibri", size=10, color="94A3B8")
            col_offset += 1

        # Summary columns
        hadir_cnt = st.get("hadir_count", 0)
        c_hadir = ws.cell(row=row_num, column=col_offset, value=hadir_cnt)
        c_hadir.alignment = Alignment(horizontal="center", vertical="center")
        c_hadir.font = BOLD_FONT
        c_hadir.border = thin_border
        col_offset += 1

        att_pct = st.get("attendance_rate", 0.0)
        c_pct = ws.cell(row=row_num, column=col_offset, value=f"{att_pct:.1f}%")
        c_pct.alignment = Alignment(horizontal="center", vertical="center")
        c_pct.font = BOLD_FONT
        c_pct.border = thin_border
        col_offset += 1

        # Quiz Avg
        q_avg = st.get("quiz_avg", 0.0)
        c_quiz = ws.cell(row=row_num, column=col_offset, value=q_avg)
        c_quiz.alignment = Alignment(horizontal="center", vertical="center")
        c_quiz.font = BOLD_FONT
        c_quiz.border = thin_border
        col_offset += 1

        # Cluster
        cluster = st.get("cluster", "Mastered")
        c_clust = ws.cell(row=row_num, column=col_offset, value=cluster)
        c_clust.alignment = Alignment(horizontal="center", vertical="center")
        c_clust.font = NORMAL_FONT
        c_clust.border = thin_border

    # Auto-adjust column widths
    for col in ws.columns:
        max_len = max(len(str(cell.value or '')) for cell in col)
        col_letter = get_column_letter(col[0].column)
        ws.column_dimensions[col_letter].width = max(max_len + 3, 6)

    # Specific override for names and titles
    ws.column_dimensions["A"].width = 6
    ws.column_dimensions["B"].width = 16
    ws.column_dimensions["C"].width = 32

    # Save to buffer
    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    return output

