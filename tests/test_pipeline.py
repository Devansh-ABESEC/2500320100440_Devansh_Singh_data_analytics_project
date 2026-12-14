"""Automated verification suite for the Student Performance & Attendance pipeline.

Checks:
1. No duplicate primary/composite keys
2. No missing required fields
3. Valid value ranges & total_marks arithmetic
4. Every fact row has matching dimension rows (referential integrity)
5. Python totals equal SQLite warehouse totals
6. Hand-check grade verification for 20 sample students
7. Absent marks & <75% low-attendance list consistency
8. Tie-in-rank handling via DENSE_RANK

Prints PASS/FAIL per test case and writes reports/test_results.csv.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CLEAN_DIR = PROJECT_ROOT / "data" / "clean"
REPORTS_DIR = PROJECT_ROOT / "reports"
DB_PATH = PROJECT_ROOT / "data" / "student_warehouse.db"


def expected_grade_tuple(total_marks: float, exam_status: str) -> tuple[str, int, str]:
    """Independent grading reference formula for 20-student hand-check."""
    if exam_status == "Absent":
        return "AB", 0, "Absent"
    if total_marks >= 90:
        return "O", 10, "Pass"
    if total_marks >= 80:
        return "A+", 9, "Pass"
    if total_marks >= 70:
        return "A", 8, "Pass"
    if total_marks >= 60:
        return "B+", 7, "Pass"
    if total_marks >= 50:
        return "B", 6, "Pass"
    if total_marks >= 45:
        return "C", 5, "Pass"
    if total_marks >= 40:
        return "P", 4, "Pass"
    return "F", 0, "Fail"


def run_all_tests() -> list[dict]:
    """Execute all 8 verification tests and return structured results."""
    fact = pd.read_csv(CLEAN_DIR / "fact_student_performance.csv")
    students = pd.read_csv(CLEAN_DIR / "dim_students.csv")
    courses = pd.read_csv(CLEAN_DIR / "dim_courses.csv")
    terms = pd.read_csv(CLEAN_DIR / "dim_terms.csv")
    dates = pd.read_csv(CLEAN_DIR / "dim_date.csv")

    results: list[dict] = []

    def record(test_id: str, passed: bool, details: str) -> None:
        status = "PASS" if passed else "FAIL"
        results.append({"test_id": test_id, "status": status, "details": details})
        print(f"[{status}] {test_id}: {details}")

    # TC01: No duplicate keys
    dup_checks = {
        "dim_students.student_id": int(students["student_id"].duplicated().sum()),
        "dim_courses.course_id": int(courses["course_id"].duplicated().sum()),
        "dim_terms.term_id": int(terms["term_id"].duplicated().sum()),
        "dim_date.date_key": int(dates["date_key"].duplicated().sum()),
        "fact.record_id": int(fact["record_id"].duplicated().sum()),
        "fact.composite_key": int(fact.duplicated(subset=["student_id", "course_id", "term_id"]).sum()),
    }
    tc01_ok = all(v == 0 for v in dup_checks.values())
    record("TC01_no_duplicate_keys", tc01_ok, f"Duplicate counts={dup_checks}")

    # TC02: No missing required fields
    null_counts = {
        "dim_students": int(students.isna().sum().sum()),
        "dim_courses": int(courses.isna().sum().sum()),
        "dim_terms": int(terms.isna().sum().sum()),
        "dim_date": int(dates.isna().sum().sum()),
        "fact_student_performance": int(fact.isna().sum().sum()),
    }
    tc02_ok = all(v == 0 for v in null_counts.values())
    record("TC02_no_missing_required_fields", tc02_ok, f"Null counts={null_counts}")

    # TC03: Valid value ranges
    valid_grades = {"O", "A+", "A", "B+", "B", "C", "P", "F", "AB"}
    range_ok = bool(
        (fact["internal_marks"].between(0, 30)).all()
        and (fact["external_marks"].between(0, 70)).all()
        and (fact["total_marks"].between(0, 100)).all()
        and ((fact["internal_marks"] + fact["external_marks"] - fact["total_marks"]).abs() < 1e-6).all()
        and (fact["classes_held"] > 0).all()
        and (fact["classes_attended"] >= 0).all()
        and (fact["classes_attended"] <= fact["classes_held"]).all()
        and (fact["attendance_pct"].between(0, 100)).all()
        and set(fact["grade"].unique()).issubset(valid_grades)
    )
    record("TC03_valid_value_ranges", range_ok, f"Checked {len(fact)} rows across marks, attendance, and grades")

    # TC04: Referential integrity (every fact row matches a dimension row)
    missing_students = int((~fact["student_id"].isin(students["student_id"])).sum())
    missing_courses = int((~fact["course_id"].isin(courses["course_id"])).sum())
    missing_terms = int((~fact["term_id"].isin(terms["term_id"])).sum())
    missing_dates = int((~fact["date_key"].isin(dates["date_key"])).sum())
    tc04_ok = (missing_students + missing_courses + missing_terms + missing_dates) == 0
    record(
        "TC04_referential_integrity",
        tc04_ok,
        f"Orphan FKs: students={missing_students}, courses={missing_courses}, terms={missing_terms}, dates={missing_dates}",
    )

    # TC05: Python totals equal SQL totals
    kpis = json.loads((REPORTS_DIR / "kpis.json").read_text(encoding="utf-8"))
    conn = sqlite3.connect(DB_PATH)
    sql_row = conn.execute(
        "SELECT COUNT(*), ROUND(SUM(total_marks), 2), "
        "SUM(CASE WHEN result_status='Pass' THEN 1 ELSE 0 END) "
        "FROM fact_student_performance"
    ).fetchone()
    conn.close()

    q1_df = pd.read_csv(REPORTS_DIR / "sql_results" / "q1_term_kpis.csv")
    q1_total_records = int(q1_df["total_records"].sum())
    q1_pass_count = int(q1_df["pass_count"].sum())

    tc05_ok = (
        int(sql_row[0]) == kpis["total_enrollments"] == q1_total_records
        and abs(float(sql_row[1]) - float(kpis["sum_total_marks"])) < 0.01
        and int(sql_row[2]) == kpis["pass_count"] == q1_pass_count
    )
    record(
        "TC05_python_equals_sql_totals",
        tc05_ok,
        f"rows={sql_row[0]}/{kpis['total_enrollments']}, sum_marks={sql_row[1]}/{kpis['sum_total_marks']}, pass={sql_row[2]}/{kpis['pass_count']}",
    )

    # TC06: Hand-check grades for 20 students
    hand_20 = pd.read_csv(REPORTS_DIR / "hand_check_20_students.csv")
    mismatches = 0
    for _, r in hand_20.iterrows():
        calc_total = round(float(r["internal_marks"]) + float(r["external_marks"]), 2)
        exp_g, exp_pts, exp_res = expected_grade_tuple(calc_total, str(r["exam_status"]))
        if (
            abs(calc_total - float(r["total_marks"])) > 1e-6
            or exp_g != str(r["grade"])
            or exp_pts != int(r["grade_points"])
            or exp_res != str(r["result_status"])
        ):
            mismatches += 1
    tc06_ok = (len(hand_20) == 20) and (mismatches == 0)
    record("TC06_hand_check_20_students_grades", tc06_ok, f"Checked {len(hand_20)} students, mismatches={mismatches}")

    # TC07: Absent marks and low-attendance threshold (<75%)
    absent_rows = fact[fact["exam_status"] == "Absent"]
    absent_ok = bool(
        len(absent_rows) > 0
        and (absent_rows["external_marks"] == 0.0).all()
        and (absent_rows["grade"] == "AB").all()
        and (absent_rows["result_status"] == "Absent").all()
    )
    low_att_csv = pd.read_csv(REPORTS_DIR / "low_attendance_students.csv")
    expected_low_att = fact[fact["attendance_pct"] < 75.0]
    low_att_ok = len(low_att_csv) == len(expected_low_att) and (low_att_csv["attendance_pct"] < 75.0).all()
    tc07_ok = absent_ok and low_att_ok
    record(
        "TC07_absent_and_low_attendance_rules",
        tc07_ok,
        f"absent_rows={len(absent_rows)} (valid={absent_ok}), low_attendance_rows={len(low_att_csv)} (matches={low_att_ok})",
    )

    # TC08: Tie in rank handled with DENSE_RANK
    toppers = pd.read_csv(REPORTS_DIR / "sql_results" / "q6_course_toppers_ties.csv")
    ties = toppers[toppers.duplicated(subset=["term_id", "course_id", "course_rank"], keep=False)]
    # Verify tied pairs have equal total_marks
    tie_marks_consistent = True
    for (_, _, _), grp in ties.groupby(["term_id", "course_id", "course_rank"]):
        if grp["total_marks"].nunique() != 1:
            tie_marks_consistent = False
    tc08_ok = len(ties) >= 2 and tie_marks_consistent
    record("TC08_tie_in_rank_dense_rank", tc08_ok, f"Found {len(ties)} tied topper rows with consistent DENSE_RANK")

    return results


def main() -> None:
    """Run pipeline tests, save reports/test_results.csv, and exit non-zero on any failure."""
    results = run_all_tests()
    out_df = pd.DataFrame(results)
    out_path = REPORTS_DIR / "test_results.csv"
    out_df.to_csv(out_path, index=False)
    print(f"\nSaved test results to {out_path}")

    failed = [r for r in results if r["status"] != "PASS"]
    if failed:
        print(f"FAILED {len(failed)} test(s).")
        sys.exit(1)
    print(f"ALL {len(results)} TESTS PASSED.")


if __name__ == "__main__":
    main()
