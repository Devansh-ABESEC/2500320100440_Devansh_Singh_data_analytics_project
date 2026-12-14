# Data Dictionary & Star Schema Design

## 1. Star Schema Overview
The warehouse uses a classic star schema centered on `fact_student_performance`, surrounded by four conformed dimensions:
- `dim_students` (Student master attributes)
- `dim_courses` (Course syllabus & marking scheme)
- `dim_terms` (Academic term metadata)
- `dim_date` (Assessment/snapshot calendar month attributes)

```mermaid
erDiagram
    dim_students ||--o{ fact_student_performance : "student_id"
    dim_courses ||--o{ fact_student_performance : "course_id"
    dim_terms ||--o{ fact_student_performance : "term_id"
    dim_date ||--o{ fact_student_performance : "date_key"

    dim_students {
        TEXT student_id PK
        TEXT roll_no
        TEXT student_name
        TEXT gender
        TEXT department
        TEXT section
        INTEGER admission_year
        INTEGER semester
    }

    dim_courses {
        TEXT course_id PK
        TEXT course_name
        TEXT department
        INTEGER credits
        INTEGER max_internal
        INTEGER max_external
        INTEGER max_total
        INTEGER pass_marks
    }

    dim_terms {
        TEXT term_id PK
        TEXT term_name
        TEXT academic_year
        TEXT start_date
        TEXT end_date
    }

    dim_date {
        TEXT date_key PK
        INTEGER year_num
        INTEGER month_num
        TEXT month_name
        TEXT year_month
        TEXT quarter
    }

    fact_student_performance {
        INTEGER record_id PK
        TEXT student_id FK
        TEXT course_id FK
        TEXT term_id FK
        TEXT date_key FK
        INTEGER classes_held
        INTEGER classes_attended
        REAL attendance_pct
        TEXT attendance_status
        REAL internal_marks
        REAL external_marks
        REAL total_marks
        TEXT exam_status
        TEXT grade
        INTEGER grade_points
        TEXT result_status
    }
```

## 2. Table-by-Table Data Dictionary

| Table | Column | Data Type | Description | Example / Validation Rule |
|---|---|---|---|---|
| `dim_students` | `student_id` | `TEXT / VARCHAR2(12)` | Unique student primary key | `STU0001` (Not Null, Unique) |
| `dim_students` | `roll_no` | `TEXT / VARCHAR2(20)` | University roll number | `24ABES0001` (Unique) |
| `dim_students` | `student_name` | `TEXT / VARCHAR2(100)` | Standardized Title-Case full name | `Aarav Sharma` (Trimmed) |
| `dim_students` | `gender` | `TEXT / VARCHAR2(10)` | Student gender | `Male`, `Female`, `Other` |
| `dim_students` | `department` | `TEXT / VARCHAR2(10)` | Engineering branch code | `CSE`, `ECE`, `IT`, `ME`, `CE` |
| `dim_students` | `section` | `TEXT / VARCHAR2(5)` | Class section | `A`, `B`, `C` |
| `dim_students` | `admission_year` | `INTEGER / NUMBER(4)` | Year of admission | `2024` (2021–2025) |
| `dim_students` | `semester` | `INTEGER / NUMBER(2)` | Current B.Tech semester | `3` or `4` (1–8) |
| `dim_courses` | `course_id` | `TEXT / VARCHAR2(12)` | Unique course code (PK) | `CS301` |
| `dim_courses` | `course_name` | `TEXT / VARCHAR2(100)` | Official subject title | `Data Structures` |
| `dim_courses` | `department` | `TEXT / VARCHAR2(10)` | Offering department (`ALL` for core) | `CSE`, `ALL` |
| `dim_courses` | `credits` | `INTEGER / NUMBER(2)` | Academic credit weight | `4` (2–4) |
| `dim_courses` | `max_internal` | `INTEGER / NUMBER(3)` | Maximum internal sessional marks | `30` |
| `dim_courses` | `max_external` | `INTEGER / NUMBER(3)` | Maximum end-semester exam marks | `70` |
| `dim_courses` | `max_total` | `INTEGER / NUMBER(3)` | Total maximum marks | `100` |
| `dim_courses` | `pass_marks` | `INTEGER / NUMBER(3)` | Minimum total marks to pass | `40` |
| `dim_terms` | `term_id` | `TEXT / VARCHAR2(15)` | Academic term key (PK) | `2025-ODD` |
| `dim_terms` | `term_name` | `TEXT / VARCHAR2(50)` | Descriptive term name | `Odd Semester 2025-26` |
| `dim_terms` | `academic_year` | `TEXT / VARCHAR2(12)` | Academic session | `2025-26` |
| `dim_terms` | `start_date` | `TEXT / DATE` | ISO start date (`YYYY-MM-DD`) | `2025-08-01` |
| `dim_terms` | `end_date` | `TEXT / DATE` | ISO end date (`YYYY-MM-DD`) | `2025-12-20` |
| `dim_date` | `date_key` | `TEXT / DATE` | Assessment date key (PK) | `2025-09-15` |
| `dim_date` | `year_num` | `INTEGER / NUMBER(4)` | Calendar year | `2025` |
| `dim_date` | `month_num` | `INTEGER / NUMBER(2)` | Calendar month number (1–12) | `9` |
| `dim_date` | `month_name` | `TEXT / VARCHAR2(15)` | Short month label | `Sep` |
| `dim_date` | `year_month` | `TEXT / VARCHAR2(7)` | Sortable year-month key | `2025-09` |
| `dim_date` | `quarter` | `TEXT / VARCHAR2(6)` | Calendar quarter | `Q3` |
| `fact_student_performance` | `record_id` | `INTEGER / NUMBER(10)` | Surrogate primary key | `1` (Unique, > 0) |
| `fact_student_performance` | `student_id` | `TEXT / VARCHAR2(12)` | Foreign key to `dim_students` | `STU0001` |
| `fact_student_performance` | `course_id` | `TEXT / VARCHAR2(12)` | Foreign key to `dim_courses` | `CS301` |
| `fact_student_performance` | `term_id` | `TEXT / VARCHAR2(15)` | Foreign key to `dim_terms` | `2025-ODD` |
| `fact_student_performance` | `date_key` | `TEXT / DATE` | Foreign key to `dim_date` | `2025-09-15` |
| `fact_student_performance` | `classes_held` | `INTEGER / NUMBER(4)` | Total classes conducted | `40` (> 0) |
| `fact_student_performance` | `classes_attended` | `INTEGER / NUMBER(4)` | Classes attended by student | `34` (`0 <= x <= classes_held`) |
| `fact_student_performance` | `attendance_pct` | `REAL / NUMBER(5,2)` | `(classes_attended / classes_held) * 100` | `85.00` (0.00–100.00) |
| `fact_student_performance` | `attendance_status` | `TEXT / VARCHAR2(20)` | Threshold classification (`>= 75%`) | `Eligible` or `Low Attendance` |
| `fact_student_performance` | `internal_marks` | `REAL / NUMBER(5,2)` | Internal marks (`0–30`) | `24.50` |
| `fact_student_performance` | `external_marks` | `REAL / NUMBER(5,2)` | External marks (`0–70`, `0` if Absent) | `56.00` |
| `fact_student_performance` | `total_marks` | `REAL / NUMBER(5,2)` | `internal_marks + external_marks` | `80.50` (0–100) |
| `fact_student_performance` | `exam_status` | `TEXT / VARCHAR2(12)` | Exam appearance status | `Present` or `Absent` |
| `fact_student_performance` | `grade` | `TEXT / VARCHAR2(4)` | Letter grade (`O, A+, A, B+, B, C, P, F, AB`) | `A+` |
| `fact_student_performance` | `grade_points` | `INTEGER / NUMBER(2)` | CBCS grade points (`0–10`) | `9` |
| `fact_student_performance` | `result_status` | `TEXT / VARCHAR2(12)` | Final course outcome | `Pass`, `Fail`, `Absent` |

## 3. Draw.io ER Diagram Drawing Guide
1. Open [draw.io](https://app.diagrams.net/) and create a blank diagram.
2. Enable the **Entity Relation** shape library (left sidebar -> More Shapes -> Software -> Entity Relation).
3. Place `fact_student_performance` in the center using a **Table** shape with bold header `#1F4E78`.
4. Place the 4 dimension tables (`dim_students`, `dim_courses`, `dim_terms`, `dim_date`) around the four corners of the fact table.
5. Connect each dimension primary key (`1`) to the corresponding foreign key in `fact_student_performance` (`0..N` crow's foot connector).
6. Mark PK columns with bold + `[PK]` and FK columns with italic + `[FK]`.
