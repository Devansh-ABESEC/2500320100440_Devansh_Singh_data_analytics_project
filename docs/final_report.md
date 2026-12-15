# Analytical Final Report: Student Performance and Attendance Dashboard

**Live Deployed Dashboard:** https://devansh-abesec.github.io/2500320100440_Devansh_Singh_data_analytics_project/  
**GitHub Repository:** https://github.com/Devansh-ABESEC/2500320100440_Devansh_Singh_data_analytics_project.git

## 1. Executive Abstract
The **Student Performance and Attendance Dashboard** project delivers a reproducible, end-to-end academic analytics pipeline and decision-support dashboard integrating student enrollment metadata, attendance records, and examination marks. Starting from raw, anomaly-injected CSV sources (`153` student rows, `1,812` attendance rows, and `1,818` marks rows), the Python ETL pipeline resolves **15 distinct categories of data-quality anomalies** without silently dropping valid enrollments and builds a conformed **5-table star schema** (`1,800` enrollments across `150` unique students, `10` courses, and `2` academic terms: `2025-ODD` and `2026-EVEN`).

Across the full warehouse, the cohort achieved a **90.33% pass rate** (`1,626` Pass, `99` Fail, `75` Absent), a mean total score of **61.57 / 100** (median `63.20`, SD `17.69`, total sum `110,817.8`), and mean attendance of **81.25%** (median `84.53%`, SD `13.08%`). Quantitative segmentation reveals that **389 enrollments (21.61%)** involving **87 unique students** fell below the mandatory **75.0% attendance threshold**, and students in the **Critical (<60%)** attendance band suffered a **11.77 percentage-point drop** in pass rate (`80.61%` vs. `92.38%` for the `75–89.9%` band). All Python metrics reconcile identically with SQLite warehouse queries, an Oracle SQL + PL/SQL grading implementation, a 20-student manual grade hand-check (`0` mismatches), and **8/8 passing automated verification tests**.

---

## 2. Problem Statement & Analytical Objectives
Academic departments routinely manage student profiles, attendance logs, and internal/external marks across disconnected spreadsheets. Manual consolidation introduces duplicate records, unstandardized absent markers (`"AB"`, `-1`, blanks), mixed date formats, and arithmetic errors in letter-grade assignment or rank ties.

This project addresses four measurable objectives:
1. **Auditable Data Integration**: Clean and merge raw attendance and marks tables on `(student_id, course_id, term_id)` while logging every fix and affected row count in `reports/data_quality_log.csv`.
2. **Star-Schema & SQL/PL-SQL Engineering**: Model the cleaned warehouse in SQLite (`sql/schema.sql`) and Oracle SQL/PL-SQL (`sql/oracle_schema_and_plsql.sql`), including a cursor-based grading procedure (`sp_assign_student_grades`) and 7 analytical queries (`sql/queries.sql`).
3. **Diagnostic & Predictive Analytics**: Quantify performance across academic months (with `LAG()` month-over-month deltas), departments, courses, sections, and attendance bands (`<60%`, `60–74.9%`, `75–89.9%`, `>=90%`).
4. **Interactive Decision Delivery**: Surface real-time filtered KPIs, tie-safe course toppers (`DENSE_RANK`), and downloadable `<75%` alert rosters in a Streamlit + Plotly dashboard (`app/streamlit_app.py`), an executed Jupyter notebook (`notebooks/student_analysis.ipynb`), and Power BI / Excel implementation guides.

---

## 3. Data Sources, Cleaning Methodology & Quality Audit
Raw datasets were generated deterministically with fixed seed `42` (`src/generate_data.py`) to simulate B.Tech 2nd/3rd-year coursework (`30` internal + `70` external = `100` max marks; passing requires `>= 40` total marks and `exam_status = 'Present'`).

The cleaning pipeline (`src/clean_data.py`) processed all raw tables and logged every anomaly in `reports/data_quality_log.csv`:

| Source Table | Issue Detected | Rule Applied | Rows Affected |
|---|---|---|---:|
| `students_raw` | Duplicate `student_id` rows | Keep first occurrence per `student_id` | 3 |
| `students_raw` | Inconsistent whitespace/casing in `student_name` & `department` | Trim whitespace; Title-case names; Uppercase department codes | 12 |
| `students_raw` | Missing `gender` values | Impute with `'Unknown'` instead of dropping rows | 5 |
| `students_raw` | Missing `section` values | Impute with default section `'A'` | 4 |
| `courses_raw` | Inconsistent whitespace/casing in `department` | Trim and uppercase course department codes | 1 |
| `attendance_raw` | Duplicate `(student_id, course_id, term_id)` rows | Deduplicate on composite key keeping first record | 12 |
| `attendance_raw` | Mixed `DD/MM/YYYY` and `YYYY-MM-DD` dates | Normalize `assessment_date` to ISO `YYYY-MM-DD` | 25 |
| `attendance_raw` | Missing `classes_attended` values | Impute via median attendance ratio (`0.84`) × `classes_held` | 12 |
| `attendance_raw` | Out-of-bounds `classes_attended` (`< 0` or `> classes_held`) | Clamp to valid `[0, classes_held]` range | 10 |
| `marks_raw` | Duplicate `(student_id, course_id, term_id)` rows | Deduplicate on composite key keeping first record | 18 |
| `marks_raw` | Mixed `DD/MM/YYYY` and `YYYY-MM-DD` dates | Normalize `assessment_date` to ISO `YYYY-MM-DD` | 25 |
| `marks_raw` | Inconsistent `exam_status` strings (`'AB'`, `'absent'`, `'present'`, `' PRESENT '`) | Map to canonical `'Present'` or `'Absent'` | 70 |
| `marks_raw` | Absent external marks encoded as `'AB'`, `-1`, or `NaN` | Standardize `external_marks` to `0.0` for `'Absent'` records | 75 |
| `marks_raw` | Missing `internal_marks` values | Impute with per-course median `internal_marks` | 15 |
| `marks_raw` | Out-of-range internal (`<0` or `>30`) or external (`<0` or `>70`) marks | Clamp internal to `[0, 30]` and external to `[0, 70]` | 10 |

**Post-Cleaning Integrity**: Zero valid enrollments were dropped; inner-merging `attendance_clean` and `marks_clean` produced exactly `1,800` one-to-one matched fact rows (`150` students × `6` courses × `2` terms).

---

## 4. Architecture & Implementation Design

```mermaid
erDiagram
    dim_students ||--o{ fact_student_performance : "student_id"
    dim_courses ||--o{ fact_student_performance : "course_id"
    dim_terms ||--o{ fact_student_performance : "term_id"
    dim_date ||--o{ fact_student_performance : "date_key"
```

- **Star Schema (`sql/schema.sql`)**: Four conformed dimension tables (`dim_students`, `dim_courses`, `dim_terms`, `dim_date`) enforce referential integrity and domain `CHECK` constraints over `fact_student_performance`.
- **Oracle SQL & PL/SQL (`sql/oracle_schema_and_plsql.sql`)**: Provides Oracle `VARCHAR2`/`NUMBER`/`DATE` DDL, analytical views (`vw_low_attendance_students`, `vw_course_toppers`), and the `sp_assign_student_grades` PL/SQL cursor procedure implementing the 10-point CBCS grading scale (`O`=10, `A+`=9, `A`=8, `B+`=7, `B`=6, `C`=5, `P`=4, `F`=0, `AB`=0).
- **Analytical SQL (`sql/queries.sql`)**: Uses `JOIN`, `GROUP BY`, `CASE` segmentation, `LAG()` for month-over-month mark comparisons, and `DENSE_RANK()` for tie-safe course toppers.
- **Interactive Dashboard (`app/streamlit_app.py`)**: Powered by Streamlit and Plotly with 5 sidebar filters, 4 live KPI tiles, 3 analytical tabs, and CSV export of filtered low-attendance alerts.

---

## 5. Quantitative Analysis & Results

### 5.1 Cohort Summary & Term-over-Term Comparison (`q1_term_kpis.csv`)
| Metric | 2025-ODD | 2026-EVEN | Combined Cohort |
|---|---:|---:|---:|
| **Total Enrollments** | 900 | 900 | 1,800 |
| **Unique Students** | 150 | 150 | 150 |
| **Average Attendance (%)** | 81.09% | 81.40% | 81.25% |
| **Average Total Marks** | 61.34 | 61.79 | 61.57 |
| **Pass Count / Rate (%)** | 811 (90.11%) | 815 (90.56%) | 1,626 (90.33%) |
| **Fail Count** | 48 | 51 | 99 (5.50%) |
| **Absent Count** | 41 | 34 | 75 (4.17%) |
| **Low-Attendance Cases (<75%)** | 190 | 199 | 389 (21.61%) |

**Interpretation**: Performance remained highly stable across both terms, with `2026-EVEN` showing marginal improvements in pass rate (`+0.45 pp`), average total marks (`+0.45`), and reduced absenteeism (`34` vs. `41`), despite a slight uptick in low-attendance records (`199` vs. `190`).

### 5.2 Monthly Trend & Month-over-Month Deltas (`q4_monthly_trend_lag.csv`)
| Month | Term | Assessments | Avg Attendance (%) | Avg Total Marks | Prev Month Avg | MoM Delta | Pass Rate (%) |
|---|---|---:|---:|---:|---:|---:|---:|
| `2025-08` | `2025-ODD` | 300 | 81.28 | 60.14 | — | — | 89.33 |
| `2025-09` | `2025-ODD` | 300 | 81.49 | 62.57 | 60.14 | `+2.43` | 92.00 |
| `2025-10` | `2025-ODD` | 150 | 82.04 | 63.19 | 62.57 | `+0.62` | 90.67 |
| `2025-11` | `2025-ODD` | 150 | 78.95 | 59.40 | 63.19 | `-3.79` | 87.33 |
| `2026-01` | `2026-EVEN` | 300 | 81.40 | 59.77 | 59.40 | `+0.37` | 88.33 |
| `2026-02` | `2026-EVEN` | 300 | 81.38 | 63.55 | 59.77 | `+3.78` | 92.33 |
| `2026-03` | `2026-EVEN` | 150 | 81.45 | 61.91 | 63.55 | `-1.64` | 91.33 |
| `2026-04` | `2026-EVEN` | 150 | 81.39 | 62.23 | 61.91 | `+0.32` | 90.67 |

**Interpretation**: Using SQL `LAG()`, the sharpest single-month drop occurred in **`2025-11`** (`-3.79` marks MoM), coinciding with the lowest monthly attendance (`78.95%`) and lowest monthly pass rate (`87.33%`). Conversely, **`2026-02`** posted the strongest rebound (`+3.78` marks MoM, `63.55` avg marks, `92.33%` pass rate).

### 5.3 Department, Section & Gender Breakdown (`q2_department_summary.csv`)
| Department | Students | Enrollments | Avg Attendance (%) | Avg Internal (/30) | Avg External (/70) | Avg Total (/100) | Pass Rate (%) | Low-Att Cases (<75%) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **ME** | 30 | 360 | 81.51 | 20.97 | 44.76 | 65.74 | 94.17 | 74 |
| **ECE** | 30 | 360 | 81.94 | 20.25 | 42.55 | 62.79 | 95.00 | 68 |
| **CSE** | 30 | 360 | 82.61 | 19.96 | 41.20 | 61.15 | 88.06 | 58 |
| **IT** | 30 | 360 | 82.42 | 19.77 | 41.32 | 61.09 | 90.83 | 67 |
| **CE** | 30 | 360 | 77.76 | 19.12 | 37.94 | 57.05 | 83.61 | 122 |

- **Section Breakdown**: Section **B** (`n=576`) outperformed with **92.19%** pass rate, `63.26` avg marks, and `82.36%` attendance; Section **A** (`n=624`) achieved **90.71%** pass rate (`61.42` avg marks, `79.47%` attendance); Section **C** (`n=600`) recorded the lowest pass rate (**88.17%**, `60.09` avg marks, `82.03%` attendance).
- **Gender Breakdown**: Female students (`n=852`) averaged higher attendance (`83.04%` vs. `79.62%` for Male, `n=888`), while Male students averaged slightly higher marks (`62.56` vs. `60.34`) and pass rate (`91.44%` vs. `88.97%`); imputed `'Unknown'` gender records (`n=60`) had a `93.33%` pass rate (`64.18` avg marks).

### 5.4 Course-Level Performance & Difficulty Ranking (`q3_course_performance.csv`)
| Rank | Course ID | Course Name | Offering Dept | Enrollments | Avg Attendance (%) | Avg Marks | Pass Rate (%) | Absents |
|---:|---|---|---|---:|---:|---:|---:|---:|
| 1 | `CE301` | Structural Analysis | CE | 120 | 79.30 | 65.04 | 91.67 | 5 |
| 2 | `CS301` | Data Structures & Algorithms | CSE | 240 | 83.11 | 64.68 | 92.50 | 8 |
| 3 | `EC301` | Digital Electronics | ECE | 180 | 80.87 | 63.95 | 92.22 | 10 |
| 4 | `HS301` | Engineering Economics | ALL | 300 | 81.30 | 63.91 | 92.67 | 13 |
| 5 | `CS303` | Operating Systems | CSE | 60 | 83.35 | 61.97 | 90.00 | 1 |
| 6 | `CS302` | Database Management Systems | CSE | 240 | 81.17 | 61.36 | 91.25 | 10 |
| 7 | `ME301` | Engineering Thermodynamics | ME | 120 | 79.76 | 59.97 | 90.00 | 3 |
| 8 | `IT301` | Web Technologies | IT | 120 | 82.42 | 59.38 | 84.17 | 8 |
| 9 | `EC302` | Signals & Systems | ECE | 120 | 78.98 | 57.80 | 89.17 | 5 |
| 10 | `MA301` | Discrete Mathematics | ALL | 300 | 81.37 | 57.01 | 87.00 | 12 |

### 5.5 Attendance Threshold Impact (`q5_attendance_band_impact.csv`) & Grade Distribution
| Attendance Band | Records | Share | Avg Total Marks | Pass | Fail | Absent | Pass Rate (%) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `1. Critical (<60%)` | 165 | 9.17% | 53.97 | 133 | 13 | 19 | 80.61 |
| `2. Low (60–74.9%)` | 224 | 12.44% | 57.87 | 190 | 15 | 19 | 84.82 |
| `3. Good (75–89.9%)` | 997 | 55.39% | 62.71 | 921 | 52 | 24 | 92.38 |
| `4. Excellent (>=90%)` | 414 | 23.00% | 63.85 | 382 | 19 | 13 | 92.27 |

- **Attendance–Marks Relationship**: While the linear Pearson correlation among `Present` records is modest (`r = 0.1232`), **threshold risk is nonlinear**: records below 75% attendance (`389` cases) account for **50.67% of all exam absences** (`38` of `75`) despite representing only `21.61%` of enrollments. Students in `Critical (<60%)` miss exams at `11.52%` (`19/165`) compared to `3.14%` (`13/414`) for `Excellent (>=90%)`.
- **Overall Grade Distribution**: `B+` (`456`, 25.33%), `B` (`350`, 19.44%), `A` (`347`, 19.28%), `A+` (`169`, 9.39%), `C` (`132`, 7.33%), `F` (`99`, 5.50%), `P` (`97`, 5.39%), `O` (`75`, 4.17%), `AB` (`75`, 4.17%).
- **Tie-Safe Course Toppers (`DENSE_RANK`)**: Verified in `q6_course_toppers_ties.csv` — e.g., in `2025-ODD`, `EC301` Rank 1 is tied at `100.0` marks (`STU0029` Navya Dubey & `STU0114` Devansh Saxena), and `CS301` Rank 3 is tied at `94.0` marks (`STU0001` Aditya Pandey & `STU0002` Aadhya Agarwal).

---

## 6. Key Insights & Actionable Recommendations
1. **Enforce Mid-Semester Attendance Interventions (Target: 389 At-Risk Enrollments)**: Because `<60%` attendance drops pass rates to `80.61%` and drives over half of exam absences, faculty advisors should trigger automated alerts at Week 6 whenever attendance dips below `75%`, using `reports/low_attendance_students.csv` and the Streamlit export.
2. **Prioritize Civil Engineering (`CE`) Academic & Attendance Coaching**: `CE` exhibits the lowest average attendance (`77.76%`), the highest low-attendance burden (`122` cases — `33.89%` of its enrollments vs. `16.11%` in `CSE`), and the lowest pass rate (`83.61%`, trailing `ECE` by `11.39` percentage points).
3. **Launch Remedial Tutorials for High-Difficulty Core Courses**: Target `MA301` (lowest average score `57.01`, `87.00%` pass rate across `300` students), `IT301` (lowest pass rate `84.17%`), and `EC302` (`57.80` avg marks, `78.98%` attendance).
4. **Standardize Tie-Safe Merit Lists & Data Validation**: Adopt `DENSE_RANK()` across exam-cell reporting so tied scores receive equal rank without skipping, and enforce schema `CHECK` constraints at data entry to prevent `'AB'`/`-1` inconsistencies.

---

## 7. Verification & Testing Summary
All **8 automated test cases** in `tests/test_pipeline.py` passed (`reports/test_results.csv`):
- `TC01_no_duplicate_keys`: `PASS` (`0` duplicates across all 5 tables and composite keys).
- `TC02_no_missing_required_fields`: `PASS` (`0` nulls across all 5 cleaned tables).
- `TC03_valid_value_ranges`: `PASS` (`1,800` rows verified for `[0,30]` internal, `[0,70]` external, `[0,100]` total/attendance, and arithmetic sum).
- `TC04_referential_integrity`: `PASS` (`0` orphan foreign keys).
- `TC05_python_equals_sql_totals`: `PASS` (Python and SQLite match identically: `1,800` rows, `110,817.8` sum marks, `1,626` passes).
- `TC06_hand_check_20_students_grades`: `PASS` (`0` mismatches across 20 hand-checked `CS301` students).
- `TC07_absent_and_low_attendance_rules`: `PASS` (`75` absent rows with `external_marks=0.0`, `grade='AB'`; `389` low-attendance rows `<75%`).
- `TC08_tie_in_rank_dense_rank`: `PASS` (`8` tied topper rows verified with consistent `DENSE_RANK`).

Both `notebooks/student_analysis.ipynb` (executed via `nbconvert`) and `app/streamlit_app.py` (verified via Streamlit `AppTest` with `0` exceptions and live filter reconciliation) ran cleanly.

---

## 8. Limitations & Conclusion
- **Limitations**: The dataset is synthetically generated (`seed=42`) to model B.Tech academic records cleanly without exposing real student PII; Power BI (`.pbix`) and Excel pivot workflows are documented in `docs/powerbi_and_excel_guide.md` rather than committed as proprietary binary workbooks.
- **Conclusion**: This project demonstrates a production-grade analytics workflow uniting Python data engineering, relational star-schema modeling, Oracle PL/SQL compatibility, automated quality testing, and interactive visual analytics—turning raw departmental spreadsheets into verifiable, actionable academic intelligence.

---

## 9. Repository & References
- **Live Deployed Dashboard**: https://devansh-abesec.github.io/2500320100440_Devansh_Singh_data_analytics_project/
- **GitHub Repository**: https://github.com/Devansh-ABESEC/2500320100440_Devansh_Singh_data_analytics_project.git
- **Executable Pipeline**: `run_all.py`, `src/generate_data.py`, `src/clean_data.py`, `src/load_and_query.py`, `src/analyze_and_plot.py`, `tests/test_pipeline.py`
- **SQL & Oracle Artifacts**: `sql/schema.sql`, `sql/queries.sql`, `sql/oracle_schema_and_plsql.sql`
- **Dashboard & Notebook**: `app/streamlit_app.py`, `notebooks/student_analysis.ipynb`
