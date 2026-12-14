-- ============================================================================
-- Oracle SQL & PL/SQL Implementation: Student Performance & Attendance Dashboard
-- Differences from SQLite (sql/schema.sql):
--   1. TEXT -> VARCHAR2(n); INTEGER -> NUMBER(p); REAL -> NUMBER(p,2); DATE for dates.
--   2. DROP TABLE uses BEGIN/EXECUTE IMMEDIATE exception block in Oracle.
--   3. Includes Oracle Analytical Views and PL/SQL Procedure sp_assign_student_grades.
-- ============================================================================

-- 1. Oracle Star Schema DDL
CREATE TABLE dim_students (
    student_id     VARCHAR2(12) PRIMARY KEY,
    roll_no        VARCHAR2(20) NOT NULL UNIQUE,
    student_name   VARCHAR2(100) NOT NULL,
    gender         VARCHAR2(10) NOT NULL CHECK (gender IN ('Male', 'Female', 'Other', 'Unknown')),
    department     VARCHAR2(10) NOT NULL CHECK (department IN ('CSE', 'ECE', 'IT', 'ME', 'CE')),
    section        VARCHAR2(5)  NOT NULL CHECK (section IN ('A', 'B', 'C')),
    admission_year NUMBER(4)    NOT NULL CHECK (admission_year BETWEEN 2018 AND 2030),
    semester       NUMBER(2)    NOT NULL CHECK (semester BETWEEN 1 AND 8)
);

CREATE TABLE dim_courses (
    course_id    VARCHAR2(12) PRIMARY KEY,
    course_name  VARCHAR2(100) NOT NULL,
    department   VARCHAR2(10)  NOT NULL,
    credits      NUMBER(2)     NOT NULL CHECK (credits BETWEEN 1 AND 6),
    max_internal NUMBER(3)     DEFAULT 30 NOT NULL CHECK (max_internal = 30),
    max_external NUMBER(3)     DEFAULT 70 NOT NULL CHECK (max_external = 70),
    max_total    NUMBER(3)     DEFAULT 100 NOT NULL CHECK (max_total = 100),
    pass_marks   NUMBER(3)     DEFAULT 40 NOT NULL CHECK (pass_marks = 40)
);

CREATE TABLE dim_terms (
    term_id       VARCHAR2(15) PRIMARY KEY,
    term_name     VARCHAR2(50) NOT NULL,
    academic_year VARCHAR2(12) NOT NULL,
    start_date    DATE         NOT NULL,
    end_date      DATE         NOT NULL
);

CREATE TABLE dim_date (
    date_key   DATE PRIMARY KEY,
    year_num   NUMBER(4)    NOT NULL,
    month_num  NUMBER(2)    NOT NULL CHECK (month_num BETWEEN 1 AND 12),
    month_name VARCHAR2(15) NOT NULL,
    year_month VARCHAR2(7)  NOT NULL,
    quarter    VARCHAR2(6)  NOT NULL CHECK (quarter IN ('Q1', 'Q2', 'Q3', 'Q4'))
);

CREATE TABLE fact_student_performance (
    record_id         NUMBER(10) PRIMARY KEY,
    student_id        VARCHAR2(12) NOT NULL REFERENCES dim_students(student_id),
    course_id         VARCHAR2(12) NOT NULL REFERENCES dim_courses(course_id),
    term_id           VARCHAR2(15) NOT NULL REFERENCES dim_terms(term_id),
    date_key          DATE         NOT NULL REFERENCES dim_date(date_key),
    classes_held      NUMBER(4)    NOT NULL CHECK (classes_held > 0),
    classes_attended  NUMBER(4)    NOT NULL CHECK (classes_attended >= 0),
    attendance_pct    NUMBER(5,2)  NOT NULL CHECK (attendance_pct BETWEEN 0 AND 100),
    attendance_status VARCHAR2(20) NOT NULL CHECK (attendance_status IN ('Eligible', 'Low Attendance')),
    internal_marks    NUMBER(5,2)  NOT NULL CHECK (internal_marks BETWEEN 0 AND 30),
    external_marks    NUMBER(5,2)  NOT NULL CHECK (external_marks BETWEEN 0 AND 70),
    total_marks       NUMBER(5,2)  NOT NULL CHECK (total_marks BETWEEN 0 AND 100),
    exam_status       VARCHAR2(12) NOT NULL CHECK (exam_status IN ('Present', 'Absent')),
    grade             VARCHAR2(4)  NOT NULL CHECK (grade IN ('O', 'A+', 'A', 'B+', 'B', 'C', 'P', 'F', 'AB')),
    grade_points      NUMBER(2)    NOT NULL CHECK (grade_points BETWEEN 0 AND 10),
    result_status     VARCHAR2(12) NOT NULL CHECK (result_status IN ('Pass', 'Fail', 'Absent')),
    CONSTRAINT uq_fact_stu_crs_term UNIQUE (student_id, course_id, term_id),
    CONSTRAINT chk_att_bounds CHECK (classes_attended <= classes_held)
);

-- 2. PL/SQL Grade & Attendance Classification Procedure (Deliverable from Project #12)
CREATE OR REPLACE PROCEDURE sp_assign_student_grades (
    p_term_id IN VARCHAR2 DEFAULT NULL
) AS
    CURSOR cur_perf IS
        SELECT record_id, classes_held, classes_attended,
               internal_marks, external_marks, exam_status
        FROM fact_student_performance
        WHERE (p_term_id IS NULL OR term_id = p_term_id)
        FOR UPDATE OF attendance_pct, attendance_status, total_marks, grade, grade_points, result_status;

    v_att_pct      NUMBER(5,2);
    v_att_status   VARCHAR2(20);
    v_total        NUMBER(5,2);
    v_grade        VARCHAR2(4);
    v_points       NUMBER(2);
    v_result       VARCHAR2(12);
    v_updated_cnt  NUMBER := 0;
BEGIN
    FOR rec IN cur_perf LOOP
        v_att_pct := ROUND((rec.classes_attended / rec.classes_held) * 100, 2);
        v_att_status := CASE WHEN v_att_pct >= 75 THEN 'Eligible' ELSE 'Low Attendance' END;
        v_total := ROUND(rec.internal_marks + CASE WHEN rec.exam_status = 'Absent' THEN 0 ELSE rec.external_marks END, 2);

        IF rec.exam_status = 'Absent' THEN
            v_grade := 'AB'; v_points := 0; v_result := 'Absent';
        ELSIF v_total >= 90 THEN
            v_grade := 'O';  v_points := 10; v_result := 'Pass';
        ELSIF v_total >= 80 THEN
            v_grade := 'A+'; v_points := 9;  v_result := 'Pass';
        ELSIF v_total >= 70 THEN
            v_grade := 'A';  v_points := 8;  v_result := 'Pass';
        ELSIF v_total >= 60 THEN
            v_grade := 'B+'; v_points := 7;  v_result := 'Pass';
        ELSIF v_total >= 50 THEN
            v_grade := 'B';  v_points := 6;  v_result := 'Pass';
        ELSIF v_total >= 45 THEN
            v_grade := 'C';  v_points := 5;  v_result := 'Pass';
        ELSIF v_total >= 40 THEN
            v_grade := 'P';  v_points := 4;  v_result := 'Pass';
        ELSE
            v_grade := 'F';  v_points := 0;  v_result := 'Fail';
        END IF;

        UPDATE fact_student_performance
        SET attendance_pct    = v_att_pct,
            attendance_status = v_att_status,
            total_marks       = v_total,
            grade             = v_grade,
            grade_points      = v_points,
            result_status     = v_result
        WHERE CURRENT OF cur_perf;

        v_updated_cnt := v_updated_cnt + 1;
    END LOOP;

    COMMIT;
    DBMS_OUTPUT.PUT_LINE('sp_assign_student_grades updated rows: ' || v_updated_cnt);
EXCEPTION
    WHEN OTHERS THEN
        ROLLBACK;
        RAISE;
END sp_assign_student_grades;
/

-- 3. Oracle Analytical Views
CREATE OR REPLACE VIEW vw_low_attendance_students AS
SELECT f.record_id, s.student_id, s.roll_no, s.student_name, s.department, s.section,
       f.term_id, c.course_id, c.course_name, f.attendance_pct, f.total_marks, f.grade, f.result_status
FROM fact_student_performance f
JOIN dim_students s ON f.student_id = s.student_id
JOIN dim_courses  c ON f.course_id  = c.course_id
WHERE f.attendance_pct < 75;

CREATE OR REPLACE VIEW vw_course_toppers AS
SELECT term_id, course_id, course_name, student_id, student_name, department, total_marks, grade, course_rank
FROM (
    SELECT f.term_id, f.course_id, c.course_name, f.student_id, s.student_name, s.department,
           f.total_marks, f.grade,
           DENSE_RANK() OVER (PARTITION BY f.term_id, f.course_id ORDER BY f.total_marks DESC) AS course_rank
    FROM fact_student_performance f
    JOIN dim_students s ON f.student_id = s.student_id
    JOIN dim_courses  c ON f.course_id  = c.course_id
    WHERE f.exam_status = 'Present'
)
WHERE course_rank <= 3;
