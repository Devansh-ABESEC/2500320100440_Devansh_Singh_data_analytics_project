# Problem Statement, Objectives & Software Requirements Specification (SRS)

## 1. Problem Statement
Academic departments often store student enrollment details, monthly attendance logs, and internal/external exam marks in separate, unvalidated spreadsheets with inconsistent formatting, duplicate entries, and missing values. As a result, faculty and coordinators struggle to identify at-risk students below the 75% attendance threshold, verify grade calculations accurately, and track pass rates or rank toppers across sections and semesters. This project builds an end-to-end automated data pipeline, SQL/Oracle star-schema warehouse, and interactive Streamlit/Power BI dashboard to merge, clean, validate, and visualize student marks and attendance reliably.

## 2. Measurable Objectives
1. **Data Integration & Cleaning**: Merge raw student, course, attendance, and marks CSVs using Python (`pandas`) while resolving 100% of injected anomalies (duplicates, invalid marks, text inconsistencies, absent codes, and attendance > 100%) and logging every transformation in `reports/data_quality_log.csv`.
2. **Relational & Star-Schema Modeling**: Load cleaned data into a normalized star schema (`dim_students`, `dim_courses`, `dim_terms`, `dim_date`, `fact_student_performance`) in SQLite with full Oracle SQL + PL/SQL grade-procedure equivalents.
3. **Analytical KPIs & Verification**: Compute class pass rate, average marks, average attendance %, low-attendance (< 75%) headcount, absent count, and tied course ranks (`DENSE_RANK`), achieving 100% agreement between Python KPIs, SQL outputs, and a 20-student manual grade hand-check.
4. **Interactive Decision Dashboard**: Deliver a multi-filter Streamlit dashboard (`app/streamlit_app.py`), publication-ready PNG charts, an executed Jupyter Notebook (`notebooks/student_analysis.ipynb`), and a Power BI / Excel implementation guide.

## 3. Five Business / Academic Questions Answered
1. **Overall & Monthly Performance**: How do average total marks, pass rate, and average attendance vary across academic months and terms?
2. **Department & Course Comparison**: Which departments and courses have the highest and lowest pass rates and average scores?
3. **Attendance Risk Identification**: Which students fall below the mandatory 75% attendance threshold, and how strongly does attendance correlate with exam pass/fail outcomes?
4. **Toppers & Rank Ties**: Who are the top-performing students per department and course when handling rank ties accurately (`DENSE_RANK`)?
5. **Absenteeism & Problem Areas**: How many students were absent or failed due to low internal/external marks, and which courses require academic intervention?

---

## 4. Software Requirements Specification (SRS)

### 4.1 Introduction & Overall Description
- **Purpose**: Provide an auditable, reproducible student academic analytics pipeline and dashboard for a B.Tech engineering institution.
- **Target Users**: Academic Deans, Heads of Department (HODs), Class Coordinators, Faculty Advisors, and Exam Cell Staff.
- **Assumptions**:
  - Passing criteria: Minimum 40 total marks out of 100 (30 internal + 70 external) AND `exam_status = 'Present'`.
  - Minimum required attendance threshold: 75.0%.
  - Grading scale (10-point CBCS): `O` (90–100, 10 pts), `A+` (80–89, 9 pts), `A` (70–79, 8 pts), `B+` (60–69, 7 pts), `B` (50–59, 6 pts), `C` (45–49, 5 pts), `P` (40–44, 4 pts), `F` (<40, 0 pts), `AB` (Absent, 0 pts).
- **Constraints**: Runs locally on Python 3.10+ with SQLite 3 (zero external database server required to run locally); Oracle SQL DDL, views, and PL/SQL grade procedure are provided for enterprise Oracle deployment.

### 4.2 Functional Requirements
| ID | Requirement | Priority |
|---|---|---|
| FR1 | Generate reproducible raw student, course, term, attendance, and marks CSVs with fixed seed (`42`) and controlled anomalies in `data/raw/`. | High |
| FR2 | Clean, standardize, and merge marks and attendance data without silently dropping valid records; export `reports/data_quality_log.csv`. | High |
| FR3 | Assign deterministic letter grades, grade points, pass/fail status, and low-attendance flags (`< 75%`). | High |
| FR4 | Build a SQLite star schema from `sql/schema.sql`, load `data/clean/*.csv`, and execute 7 analytical SQL queries (`JOIN`, `GROUP BY`, `CASE`, `DENSE_RANK`, `LAG`). | High |
| FR5 | Provide Oracle-compatible DDL, views, and a PL/SQL `sp_assign_student_grades` procedure in `sql/oracle_schema_and_plsql.sql`. | Medium |
| FR6 | Compute KPIs (`reports/kpis.json`), generate 4 diagnostic PNG charts (`reports/figures/`), and export a low-attendance roster (`reports/low_attendance_students.csv`). | High |
| FR7 | Provide an interactive Streamlit dashboard (`app/streamlit_app.py`) with sidebar filters (Department, Term, Course, Section, Attendance Status), 4 KPI tiles, and interactive charts. | High |
| FR8 | Execute automated pipeline tests (`tests/test_pipeline.py`) including 20-student manual grade verification, rank-tie validation, and SQL-vs-Python reconciliation. | High |

### 4.3 Non-Functional Requirements
| ID | Requirement | Measurement / Verification |
|---|---|---|
| NFR1 | **Reproducibility**: All random generation and cleaning must produce identical outputs across runs. | Fixed seed `42`; repeated runs produce byte-identical KPIs (`reports/kpis.json`). |
| NFR2 | **Data Integrity**: Zero duplicate primary keys, zero orphan foreign keys, and all numeric fields within domain bounds. | Verified by `tests/test_pipeline.py` (all checks return `PASS`). |
| NFR3 | **Consistency**: Python-computed totals and pass rates must match SQL query results within 0.01%. | Reconciled automatically in `tests/test_pipeline.py`. |
| NFR4 | **Auditability**: Every cleaning rule and affected row count must be logged. | `reports/data_quality_log.csv` records every rule and row count. |
| NFR5 | **Usability**: Dashboard loads and updates filtered charts in under 2 seconds for ~1,800+ student-course records. | Verified via Streamlit app execution and caching (`@st.cache_data`). |
