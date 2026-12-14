# Power BI Desktop & Excel Implementation Guide

## Part A: Power BI Desktop Setup (Star Schema & DAX Measures)

### 1. Click-by-Click Data Load & Star Schema Modeling
1. Open **Power BI Desktop** -> **Home** -> **Get data** -> **Text/CSV**.
2. Load all five cleaned CSVs from `data/clean/`:
   - `fact_student_performance.csv`
   - `dim_students.csv`
   - `dim_courses.csv`
   - `dim_terms.csv`
   - `dim_date.csv`
3. Verify column types in **Power Query Editor** (`attendance_pct`, `internal_marks`, `external_marks`, `total_marks` as Decimal Number; `classes_held`, `classes_attended`, `grade_points` as Whole Number; `date_key`, `start_date`, `end_date` as Date) -> **Close & Apply**.
4. Go to **Model view** and create 1-to-Many (`1:*`) single-direction relationships from each dimension to `fact_student_performance`:
   - `dim_students[student_id]` -> `fact_student_performance[student_id]`
   - `dim_courses[course_id]` -> `fact_student_performance[course_id]`
   - `dim_terms[term_id]` -> `fact_student_performance[term_id]`
   - `dim_date[date_key]` -> `fact_student_performance[date_key]`
5. In **Data view**, select `dim_date`, go to **Table tools** -> **Mark as date table**, and choose `date_key`.

### 2. Core DAX Measures
```dax
Total Enrollments = COUNTROWS(fact_student_performance)
-- Counts total student-course enrollment records in the current filter context.

Unique Students = DISTINCTCOUNT(fact_student_performance[student_id])
-- Counts distinct students across selected terms, departments, or courses.

Avg Total Marks = AVERAGE(fact_student_performance[total_marks])
-- Computes the mean score out of 100 across filtered records.

Avg Attendance % = AVERAGE(fact_student_performance[attendance_pct])
-- Computes the average class attendance percentage across filtered records.

Pass Count = CALCULATE(COUNTROWS(fact_student_performance), fact_student_performance[result_status] = "Pass")
-- Counts records where the student passed (>=40 marks and Present).

Pass Rate % = DIVIDE([Pass Count], [Total Enrollments], 0)
-- Computes the proportion of passing enrollments formatted as a percentage.

Low Attendance Count = CALCULATE(COUNTROWS(fact_student_performance), fact_student_performance[attendance_pct] < 75)
-- Counts enrollments falling below the mandatory 75% attendance threshold.

Course Dense Rank = RANKX(ALLSELECTED(dim_students[student_name]), [Avg Total Marks], , DESC, Dense)
-- Ranks students with Dense tie-handling so tied marks receive the same rank without skipping numbers.
```

### 3. Suggested 3-Page Power BI Report Layout
- **Page 1 — Executive Overview**:
  - Top KPI Cards: `Total Enrollments`, `Avg Total Marks`, `Pass Rate %`, `Avg Attendance %`, `Low Attendance Count`.
  - Visuals: Line chart (`dim_date[year_month]` vs `Avg Total Marks` & `Avg Attendance %`), Clustered Bar (`dim_students[department]` vs `Pass Rate %`), Donut chart (`result_status` split).
  - Slicers: `dim_terms[term_id]`, `dim_students[department]`, `dim_students[section]`.
- **Page 2 — Department, Course & Toppers**:
  - Visuals: Horizontal Bar (`dim_courses[course_name]` vs `Pass Rate %`), Matrix of Toppers (`Course Dense Rank <= 3`, `student_name`, `total_marks`, `grade`), Bar chart of `grade` distribution.
  - Drill-through: Right-click any `course_name` or `department` to drill through to Page 3's student roster.
- **Page 3 — Attendance Risk & Student Drill-Through**:
  - Visuals: Scatter plot (`Avg Attendance %` vs `Avg Total Marks` by `student_id`), Conditional-formatted Table of students with `attendance_pct < 75` (red highlight for `< 60%`, amber for `60–74.9%`).
- **Color Palette Tips**: Use Navy `#1F4E78` for primary metrics, Teal/Green `#2E8B57` for Pass/Eligible, Amber `#F0AD4E` for Low Attendance (`60–74.9%`), and Crimson `#D9534F` for Critical/Fail (`<60%` or `<40` marks) on a light `#F8FAFC` canvas.

---

## Part B: Excel Power Query & Pivot Table Route

### 1. Power Query Cleaning Steps
1. **Data** -> **Get Data** -> **From File** -> **From Text/CSV** for `students_raw.csv`, `courses_raw.csv`, `attendance_raw.csv`, `marks_raw.csv`.
2. **Remove Duplicates**: Home -> **Remove Rows** -> **Remove Duplicates** on `student_id` (students) and `(student_id, course_id, term_id)` (attendance & marks).
3. **Fix Text**: Transform -> **Format** -> **Trim** & **UPPERCASE** on `department` and `section`; **Capitalize Each Word** on `student_name`.
4. **Replace Errors & Values**: Transform -> **Replace Values** to map `"AB"`/`"absent"` -> `0` external marks; replace nulls in `gender` with `"Unknown"`; clamp `classes_attended` and marks using Custom Columns (`List.Min` / `List.Max`).
5. **Merge Queries**: Merge `attendance` and `marks` on `(student_id, course_id, term_id)`, then merge `students` and `courses` -> **Close & Load** to Excel Table.

### 2. Pivot Tables & Cross-Check Formulas
- **Pivot 1 (Department Summary)**: Rows = `department`, Values = `Count of record_id`, `Average of total_marks`, `Average of attendance_pct`.
- **Pivot 2 (Course Pass Rate)**: Rows = `course_name`, Columns = `result_status`, Values = `Count of record_id` (% of Row Total).
- **Dashboard Sheet**: Combine both pivots with Slicers (**Insert** -> **Slicer** on `term_id`, `department`, `attendance_status`).
- **Cross-Check Formulas** (against `reports/kpis.json` & SQLite):
  - Total Marks Sum: `=SUM(fact_table[total_marks])` (Expected: `110817.8`)
  - Overall Pass Rate: `=COUNTIF(fact_table[result_status],"Pass")/COUNTA(fact_table[record_id])` (Expected: `90.33%`)
  - Low-Attendance Count: `=COUNTIF(fact_table[attendance_pct],"<75")` (Expected: `389`)
