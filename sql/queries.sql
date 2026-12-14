-- ============================================================================
-- 7 Analytical SQL Queries for Student Performance & Attendance Dashboard
-- Dialect: SQLite 3 (Oracle SQL equivalents/differences noted per query)
-- ============================================================================

-- Q1: Overall & Term-Level Performance KPIs
-- Oracle note: Identical ANSI SQL (optional: NVL instead of COALESCE).
-- name: q1_term_kpis
SELECT
    f.term_id,
    t.term_name,
    COUNT(*) AS total_records,
    COUNT(DISTINCT f.student_id) AS unique_students,
    ROUND(AVG(f.attendance_pct), 2) AS avg_attendance_pct,
    ROUND(AVG(f.total_marks), 2) AS avg_total_marks,
    SUM(CASE WHEN f.result_status = 'Pass' THEN 1 ELSE 0 END) AS pass_count,
    SUM(CASE WHEN f.result_status = 'Fail' THEN 1 ELSE 0 END) AS fail_count,
    SUM(CASE WHEN f.result_status = 'Absent' THEN 1 ELSE 0 END) AS absent_count,
    ROUND(100.0 * SUM(CASE WHEN f.result_status = 'Pass' THEN 1 ELSE 0 END) / COUNT(*), 2) AS pass_rate_pct,
    SUM(CASE WHEN f.attendance_pct < 75.0 THEN 1 ELSE 0 END) AS low_attendance_count
FROM fact_student_performance f
JOIN dim_terms t ON f.term_id = t.term_id
GROUP BY f.term_id, t.term_name
ORDER BY f.term_id;

-- Q2: Department-wise Academic Performance & Low-Attendance Breakdown
-- Oracle note: Identical ANSI SQL.
-- name: q2_department_summary
SELECT
    s.department,
    COUNT(DISTINCT s.student_id) AS student_count,
    COUNT(*) AS enrollments,
    ROUND(AVG(f.attendance_pct), 2) AS avg_attendance_pct,
    ROUND(AVG(f.internal_marks), 2) AS avg_internal_marks,
    ROUND(AVG(f.external_marks), 2) AS avg_external_marks,
    ROUND(AVG(f.total_marks), 2) AS avg_total_marks,
    ROUND(100.0 * SUM(CASE WHEN f.result_status = 'Pass' THEN 1 ELSE 0 END) / COUNT(*), 2) AS pass_rate_pct,
    SUM(CASE WHEN f.attendance_pct < 75.0 THEN 1 ELSE 0 END) AS low_attendance_cases
FROM fact_student_performance f
JOIN dim_students s ON f.student_id = s.student_id
GROUP BY s.department
ORDER BY avg_total_marks DESC;

-- Q3: Course-wise Pass Rate, Average Score & Rank
-- Oracle note: Identical ANSI SQL (DENSE_RANK is native in Oracle 9i+).
-- name: q3_course_performance
SELECT
    c.course_id,
    c.course_name,
    c.department AS offering_dept,
    COUNT(*) AS total_students,
    ROUND(AVG(f.attendance_pct), 2) AS avg_attendance_pct,
    ROUND(AVG(f.total_marks), 2) AS avg_total_marks,
    ROUND(100.0 * SUM(CASE WHEN f.result_status = 'Pass' THEN 1 ELSE 0 END) / COUNT(*), 2) AS pass_rate_pct,
    SUM(CASE WHEN f.result_status = 'Absent' THEN 1 ELSE 0 END) AS absent_count,
    DENSE_RANK() OVER (ORDER BY AVG(f.total_marks) DESC) AS course_score_rank
FROM fact_student_performance f
JOIN dim_courses c ON f.course_id = c.course_id
GROUP BY c.course_id, c.course_name, c.department
ORDER BY avg_total_marks DESC;

-- Q4: Monthly Performance Trend with Month-over-Month LAG Comparison
-- Oracle note: Identical window function syntax; in Oracle, order by TO_DATE(year_month, 'YYYY-MM').
-- name: q4_monthly_trend_lag
WITH monthly AS (
    SELECT
        d.year_month,
        d.month_name,
        f.term_id,
        COUNT(*) AS assessments_count,
        ROUND(AVG(f.attendance_pct), 2) AS avg_attendance_pct,
        ROUND(AVG(f.total_marks), 2) AS avg_total_marks,
        ROUND(100.0 * SUM(CASE WHEN f.result_status = 'Pass' THEN 1 ELSE 0 END) / COUNT(*), 2) AS pass_rate_pct
    FROM fact_student_performance f
    JOIN dim_date d ON f.date_key = d.date_key
    GROUP BY d.year_month, d.month_name, f.term_id
)
SELECT
    year_month,
    month_name,
    term_id,
    assessments_count,
    avg_attendance_pct,
    avg_total_marks,
    LAG(avg_total_marks) OVER (ORDER BY year_month) AS prev_month_avg_marks,
    ROUND(avg_total_marks - LAG(avg_total_marks) OVER (ORDER BY year_month), 2) AS mom_marks_delta,
    pass_rate_pct
FROM monthly
ORDER BY year_month;

-- Q5: Attendance Band vs Exam Result Analysis (CASE Segmentation)
-- Oracle note: Identical CASE expression syntax.
-- name: q5_attendance_band_impact
SELECT
    CASE
        WHEN f.attendance_pct < 60.0 THEN '1. Critical (<60%)'
        WHEN f.attendance_pct < 75.0 THEN '2. Low (60-74.9%)'
        WHEN f.attendance_pct < 90.0 THEN '3. Good (75-89.9%)'
        ELSE '4. Excellent (>=90%)'
    END AS attendance_band,
    COUNT(*) AS record_count,
    ROUND(AVG(f.total_marks), 2) AS avg_total_marks,
    SUM(CASE WHEN f.result_status = 'Pass' THEN 1 ELSE 0 END) AS pass_count,
    SUM(CASE WHEN f.result_status = 'Fail' THEN 1 ELSE 0 END) AS fail_count,
    SUM(CASE WHEN f.result_status = 'Absent' THEN 1 ELSE 0 END) AS absent_count,
    ROUND(100.0 * SUM(CASE WHEN f.result_status = 'Pass' THEN 1 ELSE 0 END) / COUNT(*), 2) AS pass_rate_pct
FROM fact_student_performance f
GROUP BY attendance_band
ORDER BY attendance_band;

-- Q6: Course Toppers per Term with Tie-Safe DENSE_RANK
-- Oracle note: Identical CTE + DENSE_RANK syntax (Oracle also supports FETCH FIRST).
-- name: q6_course_toppers_ties
WITH ranked AS (
    SELECT
        f.term_id,
        f.course_id,
        c.course_name,
        f.student_id,
        s.student_name,
        s.department,
        f.total_marks,
        f.grade,
        DENSE_RANK() OVER (
            PARTITION BY f.term_id, f.course_id
            ORDER BY f.total_marks DESC
        ) AS course_rank
    FROM fact_student_performance f
    JOIN dim_students s ON f.student_id = s.student_id
    JOIN dim_courses c ON f.course_id = c.course_id
    WHERE f.exam_status = 'Present'
)
SELECT
    term_id,
    course_id,
    course_name,
    course_rank,
    student_id,
    student_name,
    department,
    total_marks,
    grade
FROM ranked
WHERE course_rank <= 3
ORDER BY term_id, course_id, course_rank, student_id;

-- Q7: Low-Attendance Alert List (< 75% Threshold)
-- Oracle note: Identical ANSI SQL.
-- name: q7_low_attendance_alerts
SELECT
    f.record_id,
    f.term_id,
    s.student_id,
    s.roll_no,
    s.student_name,
    s.department,
    s.section,
    c.course_id,
    c.course_name,
    f.classes_held,
    f.classes_attended,
    f.attendance_pct,
    f.total_marks,
    f.grade,
    f.result_status
FROM fact_student_performance f
JOIN dim_students s ON f.student_id = s.student_id
JOIN dim_courses c ON f.course_id = c.course_id
WHERE f.attendance_pct < 75.0
ORDER BY f.attendance_pct ASC, s.student_id ASC;
