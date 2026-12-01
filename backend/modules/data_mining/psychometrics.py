"""
Psychometrics & Data Mining Engine for ACAD Assistant.
Implements Fitur 3 PRD:
1. Item Difficulty Index (P = B / N)
2. Discrimination Index (D = (B_upper - B_lower) / (N / 2))
3. Anomaly Detection (Extreme class drop / Alert < 50%)
4. Student Risk Clustering (K-Means into 3 segments: Mastered, Borderline, At-Risk)
"""

from typing import Any, Dict, List, Optional, Tuple
import numpy as np
from database.db_manager import db

try:
    from sklearn.cluster import KMeans
    from sklearn.preprocessing import StandardScaler
    _SKLEARN_AVAILABLE = True
except ImportError:
    KMeans = None
    StandardScaler = None
    _SKLEARN_AVAILABLE = False


def _kmeans_3_labels(X: np.ndarray) -> np.ndarray:
    """
    Standardizes 2D features and fits k=3 clusters.
    Uses scikit-learn when available locally and deterministic pure-numpy K-Means++
    on lightweight serverless bundles (eliminating scipy/sklearn >140MB footprint).
    """
    if _SKLEARN_AVAILABLE and StandardScaler is not None and KMeans is not None:
        X_scaled = StandardScaler().fit_transform(X)
        return KMeans(n_clusters=3, random_state=42, n_init=10).fit_predict(X_scaled)

    arr = np.asarray(X, dtype=float)
    mean = arr.mean(axis=0)
    std = arr.std(axis=0)
    std[std == 0.0] = 1.0
    scaled = (arr - mean) / std

    n_samples = len(scaled)
    k = 3
    rng = np.random.default_rng(42)
    best_labels = np.zeros(n_samples, dtype=int)
    best_inertia = float("inf")

    for _ in range(10):
        centroids = [scaled[int(rng.integers(n_samples))].copy()]
        for _ in range(1, k):
            sq_dists = np.min(
                np.sum((scaled[:, None, :] - np.array(centroids)[None, :, :]) ** 2, axis=2),
                axis=1,
            )
            total = float(sq_dists.sum())
            if total <= 0.0:
                idx = int(rng.integers(n_samples))
            else:
                idx = int(rng.choice(n_samples, p=sq_dists / total))
            centroids.append(scaled[idx].copy())
        centroid_arr = np.array(centroids, dtype=float)

        labels = np.zeros(n_samples, dtype=int)
        for _ in range(100):
            dist_sq = np.sum((scaled[:, None, :] - centroid_arr[None, :, :]) ** 2, axis=2)
            labels = np.argmin(dist_sq, axis=1)
            new_centroids = np.zeros_like(centroid_arr)
            for c_idx in range(k):
                members = scaled[labels == c_idx]
                if len(members) > 0:
                    new_centroids[c_idx] = members.mean(axis=0)
                else:
                    farthest_idx = int(np.argmax(np.min(dist_sq, axis=1)))
                    new_centroids[c_idx] = scaled[farthest_idx]
            if np.allclose(new_centroids, centroid_arr):
                centroid_arr = new_centroids
                break
            centroid_arr = new_centroids

        final_dist_sq = np.sum((scaled - centroid_arr[labels]) ** 2, axis=1)
        inertia = float(final_dist_sq.sum())
        if inertia < best_inertia:
            best_inertia = inertia
            best_labels = labels.copy()

    return best_labels


class PsychometricsEngine:
    """Calculates educational item metrics and student risk clustering."""

    @staticmethod
    def analyze_quiz(quiz_id: int) -> Dict[str, Any]:
        """
        Calculates Difficulty Index (P) and Discrimination Index (D) for each question in a quiz.
        Returns item-level statistics and identifies critical subtopics.
        """
        quiz = db.get_quiz_by_id(quiz_id)
        if not quiz:
            return {"error": "Kuis tidak ditemukan"}

        questions = quiz.get("questions", [])
        submissions = quiz.get("submissions", [])
        total_respondents = len(submissions)

        if total_respondents == 0:
            return {
                "quiz_id": quiz_id,
                "title": quiz.get("title"),
                "total_respondents": 0,
                "items": [],
                "critical_subtopics": [],
                "class_average": 0.0,
                "anomaly_alert": False
            }

        # Sort submissions by score descending to determine Upper and Lower groups
        sorted_subs = sorted(submissions, key=lambda s: s["score"], reverse=True)
        half_n = max(1, total_respondents // 2)
        upper_group = sorted_subs[:half_n]
        lower_group = sorted_subs[-half_n:]

        items_analysis = []
        critical_subtopics = []

        for q_idx, q in enumerate(questions, start=1):
            qid_str = str(q.get("id") or q_idx)
            correct_key = str(q.get("correct") or q.get("correct_answer") or "").strip().upper()
            subtopic = q.get("subtopic", f"Butir {qid_str}")
            is_pg_item = bool(correct_key) and str(q.get("type") or "pg").lower() != "essay"

            def _is_sub_correct(sub: Dict[str, Any]) -> bool:
                if is_pg_item:
                    ans_val = str((sub.get("answers") or {}).get(qid_str) or "").strip().upper()
                    return ans_val == correct_key
                return float(sub.get("score") or 0.0) >= 70.0

            # Count total correct answers B
            correct_b = sum(1 for s in submissions if _is_sub_correct(s))

            # Difficulty Index P = B / N
            p_value = round(correct_b / total_respondents, 3)

            # Discrimination Index D
            b_upper = sum(1 for s in upper_group if _is_sub_correct(s))
            b_lower = sum(1 for s in lower_group if _is_sub_correct(s))

            d_value = round((b_upper - b_lower) / half_n, 3)

            # PRD Section 3: Nilai P < 0.4 ditandai sebagai sub-topik kritis / belum dikuasai kelas
            is_critical = p_value < 0.40
            if is_critical:
                critical_subtopics.append({
                    "subtopic": subtopic,
                    "difficulty_p": p_value,
                    "discrimination_d": d_value,
                    "question_id": q["id"]
                })

            # Status interpretation
            if p_value < 0.40:
                difficulty_label = "Sukar (Kritis)"
            elif p_value <= 0.70:
                difficulty_label = "Sedang (Ideal)"
            else:
                difficulty_label = "Mudah"

            if d_value >= 0.40:
                discrimination_label = "Sangat Baik"
            elif d_value >= 0.30:
                discrimination_label = "Baik"
            elif d_value >= 0.20:
                discrimination_label = "Cukup"
            elif d_value >= 0:
                discrimination_label = "Buruk / Perlu Revisi"
            else:
                discrimination_label = "Kunci/Soal Berindikasi Anomali"

            items_analysis.append({
                "question_id": q["id"],
                "question_text": q["question"],
                "subtopic": subtopic,
                "correct_key": correct_key,
                "total_respondents": total_respondents,
                "correct_count": correct_b,
                "difficulty_p": p_value,
                "difficulty_label": difficulty_label,
                "discrimination_d": d_value,
                "discrimination_label": discrimination_label,
                "is_critical": is_critical
            })

        class_average = round(sum(s["score"] for s in submissions) / total_respondents, 1)

        # Anomaly Detection: Rata-rata di bawah 50% memicu alert otomatis
        anomaly_alert = class_average < 50.0

        return {
            "quiz_id": quiz_id,
            "title": quiz.get("title"),
            "meeting_no": quiz.get("meeting_no"),
            "meeting_topic": quiz.get("meeting_topic"),
            "total_respondents": total_respondents,
            "class_average": class_average,
            "items": items_analysis,
            "critical_subtopics": critical_subtopics,
            "anomaly_alert": anomaly_alert
        }

    @staticmethod
    def _fetch_class_aggregates(class_code: str) -> Dict[str, Any]:
        """Fetches attendance and quiz submission aggregates for clustering and trends in a single query."""
        conn = db.get_connection()
        cur = conn.cursor()
        cur.execute("""
            SELECT 'QUIZZES_HELD' AS metric, '' AS key_id, COUNT(DISTINCT qs.quiz_id) AS cnt, 0.0 AS total
            FROM quiz_submissions qs
            JOIN quizzes q ON qs.quiz_id = q.id
            JOIN meetings m ON q.meeting_id = m.id
            WHERE m.class_code = ?
            UNION ALL
            SELECT 'HADIR_ST' AS metric, a.student_nim AS key_id, COUNT(*) AS cnt, 0.0 AS total
            FROM attendance a
            JOIN meetings m ON a.meeting_id = m.id
            WHERE m.class_code = ? AND a.status = 'Hadir'
            GROUP BY a.student_nim
            UNION ALL
            SELECT 'QUIZ_SUM' AS metric, qs.student_nim AS key_id, 0 AS cnt, COALESCE(SUM(qs.score), 0) AS total
            FROM quiz_submissions qs
            JOIN quizzes q ON qs.quiz_id = q.id
            JOIN meetings m ON q.meeting_id = m.id
            WHERE m.class_code = ?
            GROUP BY qs.student_nim
            UNION ALL
            SELECT 'HADIR_MTG' AS metric, CAST(a.meeting_id AS TEXT) AS key_id, COUNT(*) AS cnt, 0.0 AS total
            FROM attendance a
            JOIN meetings m ON a.meeting_id = m.id
            WHERE m.class_code = ? AND a.status = 'Hadir'
            GROUP BY a.meeting_id
        """, (class_code, class_code, class_code, class_code))
        total_quizzes_held = 0
        hadir_by_nim: Dict[str, int] = {}
        quiz_sum_by_nim: Dict[str, float] = {}
        hadir_by_meeting: Dict[int, int] = {}
        for r in cur.fetchall():
            metric = r["metric"]
            if metric == "QUIZZES_HELD":
                total_quizzes_held = int(r["cnt"] or 0)
            elif metric == "HADIR_ST":
                hadir_by_nim[str(r["key_id"])] = int(r["cnt"] or 0)
            elif metric == "QUIZ_SUM":
                quiz_sum_by_nim[str(r["key_id"])] = float(r["total"] or 0.0)
            elif metric == "HADIR_MTG":
                hadir_by_meeting[int(r["key_id"])] = int(r["cnt"] or 0)
        conn.close()
        return {
            "total_quizzes_held": total_quizzes_held,
            "hadir_by_nim": hadir_by_nim,
            "quiz_sum_by_nim": quiz_sum_by_nim,
            "hadir_by_meeting": hadir_by_meeting,
        }

    @staticmethod
    def get_student_risk_clusters(
        students: Optional[List[Dict[str, Any]]] = None,
        meetings: Optional[List[Dict[str, Any]]] = None,
        quizzes: Optional[List[Dict[str, Any]]] = None,
        aggregates: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Segments all students in active class into 3 clusters using K-Means:
        - Segment 1: Mastered
        - Segment 2: Borderline
        - Segment 3: At-Risk
        Features used: Attendance Rate (%), Quiz Average Score (0-100).
        """
        if students is None:
            students = db.get_all_students()
        if meetings is None:
            meetings = db.get_all_meetings()
        completed_meetings = [m for m in meetings if m["status"] in ["completed", "active"]]
        total_meetings_evaluated = max(1, len(completed_meetings))

        agg = aggregates if aggregates is not None else PsychometricsEngine._fetch_class_aggregates(db.get_active_class_code())
        total_quizzes_held = agg["total_quizzes_held"]
        hadir_by_nim = agg["hadir_by_nim"]
        quiz_sum_by_nim = agg["quiz_sum_by_nim"]

        student_data = []

        for st in students:
            nim = str(st["nim"])
            name = st["name"]

            hadir_count = hadir_by_nim.get(nim, 0)
            att_rate = round((hadir_count / total_meetings_evaluated) * 100, 1)

            sum_quiz = quiz_sum_by_nim.get(nim, 0.0)
            if total_quizzes_held > 0:
                quiz_avg = round(sum_quiz / total_quizzes_held, 1)
            else:
                quiz_avg = 0.0

            # UNPAM Grade Risk Categorization:
            # D = attendance < 75%, E = attendance < 50%
            if att_rate >= 75.0:
                grade_risk = "Aman (>=75%)"
                grade_risk_code = "AMAN"
            elif att_rate >= 50.0:
                grade_risk = "Rawan Nilai D (<75%)"
                grade_risk_code = "RAWAN_D"
            else:
                grade_risk = "Tidak Lulus Mata Kuliah (<50%)"
                grade_risk_code = "NILAI_E"

            # Combined Composite Score
            composite = round((0.4 * att_rate) + (0.6 * quiz_avg), 1)

            student_data.append({
                "nim": nim,
                "name": name,
                "attendance_rate": att_rate,
                "quiz_avg": quiz_avg,
                "composite": composite,
                "hadir_count": hadir_count,
                "total_meetings": total_meetings_evaluated,
                "grade_risk": grade_risk,
                "grade_risk_code": grade_risk_code
            })

        if not student_data:
            return {"clusters": {}, "summary": {}}

        # Prepare feature matrix for K-Means: [attendance_rate, quiz_avg]
        X = np.array([[s["attendance_rate"], s["quiz_avg"]] for s in student_data])
        unique_points = len(np.unique(X, axis=0))

        if unique_points >= 3:
            labels = _kmeans_3_labels(X)

            # Map cluster numeric labels to domain semantics:
            cluster_composite_means = {}
            for c_id in range(3):
                scores = [student_data[i]["composite"] for i in range(len(student_data)) if labels[i] == c_id]
                cluster_composite_means[c_id] = np.mean(scores) if scores else 0.0

            sorted_clusters = sorted(cluster_composite_means.keys(), key=lambda k: cluster_composite_means[k], reverse=True)
            label_map = {
                sorted_clusters[0]: "Mastered",
                sorted_clusters[1]: "Borderline",
                sorted_clusters[2]: "At-Risk"
            }

            for i, s in enumerate(student_data):
                raw_cluster = labels[i]
                s["cluster"] = label_map[raw_cluster]
        else:
            # Deterministic rule-based clustering when variance is zero (e.g., beginning of semester with 0 data)
            for s in student_data:
                if s["composite"] >= 75.0:
                    s["cluster"] = "Mastered"
                elif s["composite"] >= 50.0:
                    s["cluster"] = "Borderline"
                else:
                    s["cluster"] = "At-Risk" 

        # Sort students within each cluster
        mastered_list = [s for s in student_data if s["cluster"] == "Mastered"]
        borderline_list = [s for s in student_data if s["cluster"] == "Borderline"]
        at_risk_list = [s for s in student_data if s["cluster"] == "At-Risk"]

        rawan_d_list = [s for s in student_data if s["grade_risk_code"] == "RAWAN_D"]
        nilai_e_list = [s for s in student_data if s["grade_risk_code"] == "NILAI_E"]
        aman_list = [s for s in student_data if s["grade_risk_code"] == "AMAN"]

        return {
            "total_students": len(student_data),
            "total_quizzes_held": total_quizzes_held,
            "counts": {
                "mastered": len(mastered_list),
                "borderline": len(borderline_list),
                "at_risk": len(at_risk_list),
                "aman": len(aman_list),
                "rawan_d": len(rawan_d_list),
                "nilai_e": len(nilai_e_list)
            },
            "clusters": {
                "Mastered": mastered_list,
                "Borderline": borderline_list,
                "At-Risk": at_risk_list
            },
            "unpam_risk": {
                "aman": aman_list,
                "rawan_d": rawan_d_list,
                "nilai_e": nilai_e_list
            },
            "students": student_data
        }

    @staticmethod
    def get_dashboard_summary(include_clusters: bool = False) -> Dict[str, Any]:
        """
        Compiles all metrics for Fitur 1 (Home Beranda Dashboard):
        - KPI Cards
        - Attendance Trend line chart data
        - Topic Mastery / Quiz performance heatmap/bar data
        - Early Alert Banners
        """
        cc = db.get_active_class_code()
        if db.is_postgres:
            from concurrent.futures import ThreadPoolExecutor

            with ThreadPoolExecutor(max_workers=5) as executor:
                f_course = executor.submit(db.get_course_info)
                f_meetings = executor.submit(db.get_all_meetings, cc)
                f_students = executor.submit(db.get_all_students, cc)
                f_agg = executor.submit(PsychometricsEngine._fetch_class_aggregates, cc)
                f_quizzes = executor.submit(db.get_all_quizzes)
                course = f_course.result()
                meetings = f_meetings.result()
                students = f_students.result()
                agg = f_agg.result()
                quizzes = f_quizzes.result()
        else:
            course = db.get_course_info()
            meetings = db.get_all_meetings(cc)
            students = db.get_all_students(cc)
            agg = PsychometricsEngine._fetch_class_aggregates(cc)
            quizzes = db.get_all_quizzes()
        active_meeting = next((m for m in meetings if m.get("status") == "active"), None)

        # 1. Active / Current Week Attendance
        fallback_m_id = meetings[0].get("id", 1) if meetings else 1
        act_id = active_meeting.get("id", fallback_m_id) if active_meeting else fallback_m_id
        hadir_by_meeting = agg["hadir_by_meeting"]
        hadir_count = hadir_by_meeting.get(int(act_id), 0)
        total_students = len(students)
        weekly_att_rate = round((hadir_count / total_students) * 100, 1) if total_students > 0 else 0.0

        # 2. Risk Clustering (reuse already-fetched students, meetings & aggregates)
        clustering_result = PsychometricsEngine.get_student_risk_clusters(
            students=students,
            meetings=meetings,
            aggregates=agg,
        )
        at_risk_count = clustering_result["counts"]["at_risk"]

        # 3. Attendance Trend across meetings (zero extra queries, uses cached aggregate map)
        attendance_trend = []
        for m in meetings:
            h = hadir_by_meeting.get(int(m["id"]), 0)
            rate = round((h / total_students) * 100, 1) if total_students > 0 else 0.0
            attendance_trend.append({
                "meeting_no": m["meeting_no"],
                "meeting_id": m["id"],
                "topic": m["topic"],
                "hadir_count": h,
                "total_students": total_students,
                "rate": rate,
                "status": m["status"]
            })

        # 4. Quizzes & Topic Mastery (reuse pre-fetched quizzes)
        active_quiz_count = sum(1 for q in quizzes if q.get("is_active", 0) == 1)

        quiz_metrics = []
        all_critical_subtopics = []
        early_alert = False
        alert_message = ""

        for q in quizzes:
            if int(q.get("submission_count") or 0) == 0:
                analysis = {
                    "quiz_id": q["id"],
                    "title": q.get("title"),
                    "meeting_no": q.get("meeting_no"),
                    "meeting_topic": q.get("meeting_topic"),
                    "total_respondents": 0,
                    "class_average": 0.0,
                    "critical_subtopics": [],
                    "anomaly_alert": False,
                }
            else:
                analysis = PsychometricsEngine.analyze_quiz(q["id"])
            if analysis.get("critical_subtopics"):
                all_critical_subtopics.extend(analysis["critical_subtopics"])
            if analysis.get("anomaly_alert"):
                early_alert = True
                alert_message = f"Peringatan Dini: Rata-rata pemahaman Pertemuan {analysis.get('meeting_no')} ({analysis.get('meeting_topic')}) berada di bawah 50% ({analysis.get('class_average')}%). Disarankan sesi review/remedial!"

            quiz_metrics.append({
                "quiz_id": q["id"],
                "meeting_no": q.get("meeting_no"),
                "topic": q.get("meeting_topic"),
                "class_average": analysis.get("class_average", 0.0),
                "total_respondents": analysis.get("total_respondents", 0),
                "critical_count": len(analysis.get("critical_subtopics", []))
            })

        result = {
            "course": course,
            "active_meeting_id": int(act_id),
            "active_meeting_open": active_meeting is not None,
            "kpi": {
                "weekly_attendance_rate": weekly_att_rate,
                "active_meeting_no": active_meeting.get("meeting_no") if active_meeting else (meetings[0].get("meeting_no", 1) if meetings else 1),
                "active_meeting_topic": active_meeting.get("topic") if active_meeting else "",
                "hadir_count": hadir_count,
                "total_students": total_students,
                "active_quiz_count": len(quizzes),
                "need_review_topics_count": len(all_critical_subtopics),
                "at_risk_students_count": at_risk_count
            },
            "early_alert": {
                "triggered": early_alert,
                "message": alert_message
            },
            "attendance_trend": attendance_trend,
            "quiz_performance": quiz_metrics,
            "critical_subtopics": all_critical_subtopics,
            "cluster_summary": clustering_result["counts"]
        }
        if include_clusters:
            result["clusters_data"] = clustering_result
        return result
