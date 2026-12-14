-- SQLite Star Schema DDL for Student Performance and Attendance Dashboard
-- Note: Enable foreign key enforcement with PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS fact_student_performance;
DROP TABLE IF EXISTS dim_date;
DROP TABLE IF EXISTS dim_terms;
DROP TABLE IF EXISTS dim_courses;
DROP TABLE IF EXISTS dim_students;

CREATE TABLE dim_students (
    student_id TEXT PRIMARY KEY,
    roll_no TEXT NOT NULL UNIQUE,
    student_name TEXT NOT NULL,
    gender TEXT NOT NULL CHECK (gender IN ('Male', 'Female', 'Other', 'Unknown')),
    department TEXT NOT NULL CHECK (department IN ('CSE', 'ECE', 'IT', 'ME', 'CE')),
    section TEXT NOT NULL CHECK (section IN ('A', 'B', 'C')),
    admission_year INTEGER NOT NULL CHECK (admission_year BETWEEN 2018 AND 2030),
    semester INTEGER NOT NULL CHECK (semester BETWEEN 1 AND 8)
);

CREATE TABLE dim_courses (
    course_id TEXT PRIMARY KEY,
    course_name TEXT NOT NULL,
    department TEXT NOT NULL,
    credits INTEGER NOT NULL CHECK (credits BETWEEN 1 AND 6),
    max_internal INTEGER NOT NULL CHECK (max_internal = 30),
    max_external INTEGER NOT NULL CHECK (max_external = 70),
    max_total INTEGER NOT NULL CHECK (max_total = 100),
    pass_marks INTEGER NOT NULL CHECK (pass_marks = 40)
);

CREATE TABLE dim_terms (
    term_id TEXT PRIMARY KEY,
    term_name TEXT NOT NULL,
    academic_year TEXT NOT NULL,
    start_date TEXT NOT NULL,
    end_date TEXT NOT NULL
);

CREATE TABLE dim_date (
    date_key TEXT PRIMARY KEY,
    year_num INTEGER NOT NULL,
    month_num INTEGER NOT NULL CHECK (month_num BETWEEN 1 AND 12),
    month_name TEXT NOT NULL,
    year_month TEXT NOT NULL,
    quarter TEXT NOT NULL CHECK (quarter IN ('Q1', 'Q2', 'Q3', 'Q4'))
);

CREATE TABLE fact_student_performance (
    record_id INTEGER PRIMARY KEY,
    student_id TEXT NOT NULL,
    course_id TEXT NOT NULL,
    term_id TEXT NOT NULL,
    date_key TEXT NOT NULL,
    classes_held INTEGER NOT NULL CHECK (classes_held > 0),
    classes_attended INTEGER NOT NULL CHECK (classes_attended >= 0 AND classes_attended <= classes_held),
    attendance_pct REAL NOT NULL CHECK (attendance_pct >= 0 AND attendance_pct <= 100),
    attendance_status TEXT NOT NULL CHECK (attendance_status IN ('Eligible', 'Low Attendance')),
    internal_marks REAL NOT NULL CHECK (internal_marks >= 0 AND internal_marks <= 30),
    external_marks REAL NOT NULL CHECK (external_marks >= 0 AND external_marks <= 70),
    total_marks REAL NOT NULL CHECK (total_marks >= 0 AND total_marks <= 100),
    exam_status TEXT NOT NULL CHECK (exam_status IN ('Present', 'Absent')),
    grade TEXT NOT NULL CHECK (grade IN ('O', 'A+', 'A', 'B+', 'B', 'C', 'P', 'F', 'AB')),
    grade_points INTEGER NOT NULL CHECK (grade_points BETWEEN 0 AND 10),
    result_status TEXT NOT NULL CHECK (result_status IN ('Pass', 'Fail', 'Absent')),
    UNIQUE (student_id, course_id, term_id),
    FOREIGN KEY (student_id) REFERENCES dim_students(student_id),
    FOREIGN KEY (course_id) REFERENCES dim_courses(course_id),
    FOREIGN KEY (term_id) REFERENCES dim_terms(term_id),
    FOREIGN KEY (date_key) REFERENCES dim_date(date_key)
);

CREATE INDEX idx_fact_student ON fact_student_performance(student_id);
CREATE INDEX idx_fact_course ON fact_student_performance(course_id);
CREATE INDEX idx_fact_term ON fact_student_performance(term_id);
CREATE INDEX idx_fact_date ON fact_student_performance(date_key);
