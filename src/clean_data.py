"""Clean, standardize, merge, and grade raw student attendance and marks datasets.

Reads from data/raw/ and writes:
- data/clean/dim_students.csv
- data/clean/dim_courses.csv
- data/clean/dim_terms.csv
- data/clean/dim_date.csv
- data/clean/fact_student_performance.csv
- reports/data_quality_log.csv
- reports/low_attendance_students.csv
- reports/hand_check_20_students.csv
"""

from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
CLEAN_DIR = PROJECT_ROOT / "data" / "clean"
REPORTS_DIR = PROJECT_ROOT / "reports"

ATTENDANCE_THRESHOLD = 75.0


def parse_mixed_date(series: pd.Series) -> tuple[pd.Series, int]:
    """Parse mixed YYYY-MM-DD and DD/MM/YYYY dates into ISO YYYY-MM-DD strings."""
    raw_str = series.astype(str).str.strip()
    non_iso_count = int(raw_str.str.contains("/", regex=False).sum())
    parsed_iso = pd.to_datetime(raw_str, format="%Y-%m-%d", errors="coerce")
    parsed_slash = pd.to_datetime(raw_str, format="%d/%m/%Y", errors="coerce")
    combined = parsed_iso.fillna(parsed_slash)
    return combined.dt.strftime("%Y-%m-%d"), non_iso_count


def assign_grade(total_marks: float, exam_status: str) -> tuple[str, int, str]:
    """Return (grade, grade_points, result_status) using 10-point CBCS scale."""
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


def clean_students(df: pd.DataFrame, logs: list[dict]) -> pd.DataFrame:
    """Clean student master table and log every transformation."""
    out = df.copy()

    dup_count = int(out.duplicated(subset=["student_id"]).sum())
    out = out.drop_duplicates(subset=["student_id"], keep="first").reset_index(drop=True)
    logs.append(
        {
            "issue": "Duplicate student_id rows in students_raw",
            "rule_applied": "Keep first occurrence per student_id",
            "rows_affected": dup_count,
        }
    )

    name_changed = int((out["student_name"].astype(str) != out["student_name"].astype(str).str.strip().str.title()).sum())
    dept_changed = int((out["department"].astype(str) != out["department"].astype(str).str.strip().str.upper()).sum())
    out["student_name"] = out["student_name"].astype(str).str.strip().str.title()
    out["department"] = out["department"].astype(str).str.strip().str.upper()
    logs.append(
        {
            "issue": "Inconsistent whitespace/casing in student_name & department",
            "rule_applied": "Trim whitespace; Title-case names; Uppercase department codes",
            "rows_affected": max(name_changed, dept_changed),
        }
    )

    missing_gender = int(out["gender"].isna().sum())
    out["gender"] = out["gender"].fillna("Unknown").astype(str).str.strip().str.title()
    logs.append(
        {
            "issue": "Missing gender in students_raw",
            "rule_applied": "Impute missing gender with 'Unknown' instead of dropping rows",
            "rows_affected": missing_gender,
        }
    )

    missing_section = int(out["section"].isna().sum())
    out["section"] = out["section"].fillna("A").astype(str).str.strip().str.upper()
    logs.append(
        {
            "issue": "Missing section in students_raw",
            "rule_applied": "Impute missing section with default section 'A'",
            "rows_affected": missing_section,
        }
    )

    out["admission_year"] = out["admission_year"].astype(int)
    out["semester"] = out["semester"].astype(int)
    return out


def clean_courses(df: pd.DataFrame, logs: list[dict]) -> pd.DataFrame:
    """Clean course master table."""
    out = df.copy()
    dept_changed = int((out["department"].astype(str) != out["department"].astype(str).str.strip().str.upper()).sum())
    out["course_id"] = out["course_id"].astype(str).str.strip().str.upper()
    out["course_name"] = out["course_name"].astype(str).str.strip()
    out["department"] = out["department"].astype(str).str.strip().str.upper()
    logs.append(
        {
            "issue": "Inconsistent whitespace/casing in courses_raw department",
            "rule_applied": "Trim and uppercase course department codes",
            "rows_affected": dept_changed,
        }
    )
    return out


def clean_attendance(df: pd.DataFrame, logs: list[dict]) -> pd.DataFrame:
    """Clean attendance records without silently dropping valid enrollments."""
    out = df.copy()
    key_cols = ["student_id", "course_id", "term_id"]

    dup_count = int(out.duplicated(subset=key_cols).sum())
    out = out.drop_duplicates(subset=key_cols, keep="first").reset_index(drop=True)
    logs.append(
        {
            "issue": "Duplicate (student_id, course_id, term_id) rows in attendance_raw",
            "rule_applied": "Deduplicate on composite key keeping first record",
            "rows_affected": dup_count,
        }
    )

    out["assessment_date"], non_iso_count = parse_mixed_date(out["assessment_date"])
    logs.append(
        {
            "issue": "Mixed DD/MM/YYYY and YYYY-MM-DD dates in attendance_raw",
            "rule_applied": "Normalize all assessment_date values to ISO YYYY-MM-DD",
            "rows_affected": non_iso_count,
        }
    )

    out["classes_held"] = pd.to_numeric(out["classes_held"], errors="coerce").astype(int)
    out["classes_attended"] = pd.to_numeric(out["classes_attended"], errors="coerce")

    null_att = int(out["classes_attended"].isna().sum())
    valid_ratios = (out["classes_attended"] / out["classes_held"]).dropna()
    median_ratio = float(valid_ratios.median()) if len(valid_ratios) > 0 else 0.80
    missing_mask = out["classes_attended"].isna()
    out.loc[missing_mask, "classes_attended"] = np.round(out.loc[missing_mask, "classes_held"] * median_ratio)
    logs.append(
        {
            "issue": "Missing classes_attended values in attendance_raw",
            "rule_applied": f"Impute using median attendance ratio ({median_ratio:.2f}) * classes_held",
            "rows_affected": null_att,
        }
    )

    neg_mask = out["classes_attended"] < 0
    over_mask = out["classes_attended"] > out["classes_held"]
    out_of_bounds_count = int((neg_mask | over_mask).sum())
    out["classes_attended"] = out["classes_attended"].clip(lower=0)
    out["classes_attended"] = np.minimum(out["classes_attended"], out["classes_held"]).astype(int)
    logs.append(
        {
            "issue": "Invalid classes_attended (< 0 or > classes_held) in attendance_raw",
            "rule_applied": "Clamp classes_attended to valid [0, classes_held] range",
            "rows_affected": out_of_bounds_count,
        }
    )

    return out


def clean_marks(df: pd.DataFrame, logs: list[dict]) -> pd.DataFrame:
    """Clean marks records, standardize Absent flags, and bound-check scores."""
    out = df.copy()
    key_cols = ["student_id", "course_id", "term_id"]

    dup_count = int(out.duplicated(subset=key_cols).sum())
    out = out.drop_duplicates(subset=key_cols, keep="first").reset_index(drop=True)
    logs.append(
        {
            "issue": "Duplicate (student_id, course_id, term_id) rows in marks_raw",
            "rule_applied": "Deduplicate on composite key keeping first record",
            "rows_affected": dup_count,
        }
    )

    out["assessment_date"], non_iso_count = parse_mixed_date(out["assessment_date"])
    logs.append(
        {
            "issue": "Mixed DD/MM/YYYY and YYYY-MM-DD dates in marks_raw",
            "rule_applied": "Normalize all assessment_date values to ISO YYYY-MM-DD",
            "rows_affected": non_iso_count,
        }
    )

    raw_status = out["exam_status"].astype(str).str.strip()
    norm_status = np.where(raw_status.str.upper().isin(["AB", "ABSENT"]), "Absent", "Present")
    status_changed = int((raw_status != norm_status).sum())
    out["exam_status"] = norm_status
    logs.append(
        {
            "issue": "Inconsistent exam_status strings ('AB', 'absent', 'present', ' PRESENT ')",
            "rule_applied": "Map to canonical 'Present' or 'Absent'",
            "rows_affected": status_changed,
        }
    )

    # Absent external marks encoded as 'AB', -1, or NaN
    ext_str = out["external_marks"].astype("string").str.strip().str.upper()
    absent_marker_mask = (out["exam_status"] == "Absent") | (ext_str == "AB")
    absent_fix_count = int(absent_marker_mask.sum())

    out["internal_marks"] = pd.to_numeric(out["internal_marks"], errors="coerce")
    out["external_marks"] = pd.to_numeric(out["external_marks"], errors="coerce")
    out.loc[absent_marker_mask, "exam_status"] = "Absent"
    out.loc[absent_marker_mask, "external_marks"] = 0.0
    logs.append(
        {
            "issue": "Absent exam marks encoded as 'AB', -1, or NaN",
            "rule_applied": "Standardize external_marks to 0.0 for Absent records",
            "rows_affected": absent_fix_count,
        }
    )

    null_int = int(out["internal_marks"].isna().sum())
    course_medians = out.groupby("course_id")["internal_marks"].transform("median").round(1)
    out["internal_marks"] = out["internal_marks"].fillna(course_medians).fillna(15.0)
    logs.append(
        {
            "issue": "Missing internal_marks values in marks_raw",
            "rule_applied": "Impute with per-course median internal_marks",
            "rows_affected": null_int,
        }
    )

    neg_int = out["internal_marks"] < 0
    over_int = out["internal_marks"] > 30
    neg_ext = out["external_marks"] < 0
    over_ext = out["external_marks"] > 70
    oob_marks = int((neg_int | over_int | neg_ext | over_ext).sum())
    out["internal_marks"] = out["internal_marks"].clip(lower=0.0, upper=30.0).round(1)
    out["external_marks"] = out["external_marks"].clip(lower=0.0, upper=70.0).round(1)
    logs.append(
        {
            "issue": "Out-of-range internal (>30 or <0) or external (>70 or <0) marks",
            "rule_applied": "Clamp internal_marks to [0, 30] and external_marks to [0, 70]",
            "rows_affected": oob_marks,
        }
    )

    return out


def build_dim_date(dates: pd.Series) -> pd.DataFrame:
    """Create conformed date dimension from assessment dates."""
    unique_dates = sorted(dates.dropna().unique())
    dt = pd.to_datetime(unique_dates)
    return pd.DataFrame(
        {
            "date_key": unique_dates,
            "year_num": dt.year,
            "month_num": dt.month,
            "month_name": dt.strftime("%b"),
            "year_month": dt.strftime("%Y-%m"),
            "quarter": ["Q" + str((m - 1) // 3 + 1) for m in dt.month],
        }
    )


def main() -> None:
    """Execute full cleaning, merge, grading, and export pipeline."""
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    logs: list[dict] = []

    students_raw = pd.read_csv(RAW_DIR / "students_raw.csv")
    courses_raw = pd.read_csv(RAW_DIR / "courses_raw.csv")
    terms_raw = pd.read_csv(RAW_DIR / "terms_raw.csv")
    att_raw = pd.read_csv(RAW_DIR / "attendance_raw.csv")
    marks_raw = pd.read_csv(RAW_DIR / "marks_raw.csv")

    dim_students = clean_students(students_raw, logs)
    dim_courses = clean_courses(courses_raw, logs)
    dim_terms = terms_raw.copy()
    att_clean = clean_attendance(att_raw, logs)
    marks_clean = clean_marks(marks_raw, logs)

    # Merge attendance and marks on student, course, term
    fact = pd.merge(
        att_clean,
        marks_clean.drop(columns=["assessment_date"]),
        on=["student_id", "course_id", "term_id"],
        how="inner",
        validate="one_to_one",
    )

    fact = fact.rename(columns={"assessment_date": "date_key"})
    fact = fact.sort_values(["term_id", "course_id", "student_id"]).reset_index(drop=True)
    fact.insert(0, "record_id", np.arange(1, len(fact) + 1))

    fact["attendance_pct"] = np.round((fact["classes_attended"] / fact["classes_held"]) * 100.0, 2)
    fact["attendance_status"] = np.where(
        fact["attendance_pct"] >= ATTENDANCE_THRESHOLD, "Eligible", "Low Attendance"
    )
    fact["total_marks"] = np.round(fact["internal_marks"] + fact["external_marks"], 2)

    grades = [assign_grade(t, s) for t, s in zip(fact["total_marks"], fact["exam_status"])]
    fact["grade"] = [g[0] for g in grades]
    fact["grade_points"] = [g[1] for g in grades]
    fact["result_status"] = [g[2] for g in grades]

    dim_date = build_dim_date(fact["date_key"])

    # Export star schema CSVs
    dim_students.to_csv(CLEAN_DIR / "dim_students.csv", index=False)
    dim_courses.to_csv(CLEAN_DIR / "dim_courses.csv", index=False)
    dim_terms.to_csv(CLEAN_DIR / "dim_terms.csv", index=False)
    dim_date.to_csv(CLEAN_DIR / "dim_date.csv", index=False)
    fact.to_csv(CLEAN_DIR / "fact_student_performance.csv", index=False)

    # Export data quality log
    dq_df = pd.DataFrame(logs)
    dq_df.to_csv(REPORTS_DIR / "data_quality_log.csv", index=False)

    # Export low-attendance roster (<75%)
    low_att = (
        fact[fact["attendance_pct"] < ATTENDANCE_THRESHOLD]
        .merge(dim_students[["student_id", "roll_no", "student_name", "department", "section"]], on="student_id")
        .merge(dim_courses[["course_id", "course_name"]], on="course_id")
        [
            [
                "record_id",
                "student_id",
                "roll_no",
                "student_name",
                "department",
                "section",
                "term_id",
                "course_id",
                "course_name",
                "classes_held",
                "classes_attended",
                "attendance_pct",
                "total_marks",
                "grade",
                "result_status",
            ]
        ]
        .sort_values(["attendance_pct", "student_id"])
    )
    low_att.to_csv(REPORTS_DIR / "low_attendance_students.csv", index=False)

    # Export 20-student hand-check verification sample (CS301, 2025-ODD)
    sample_20 = (
        fact[(fact["course_id"] == "CS301") & (fact["term_id"] == "2025-ODD")]
        .merge(dim_students[["student_id", "student_name", "department"]], on="student_id")
        .sort_values(["total_marks", "student_id"], ascending=[False, True])
        .head(20)
        .copy()
    )
    sample_20["course_dense_rank"] = sample_20["total_marks"].rank(method="dense", ascending=False).astype(int)
    sample_20 = sample_20[
        [
            "record_id",
            "student_id",
            "student_name",
            "department",
            "course_id",
            "term_id",
            "attendance_pct",
            "internal_marks",
            "external_marks",
            "total_marks",
            "exam_status",
            "grade",
            "grade_points",
            "result_status",
            "course_dense_rank",
        ]
    ]
    sample_20.to_csv(REPORTS_DIR / "hand_check_20_students.csv", index=False)

    print("Cleaning complete! Clean tables saved to:", CLEAN_DIR)
    print(f"  dim_students: {len(dim_students)} rows")
    print(f"  dim_courses:  {len(dim_courses)} rows")
    print(f"  dim_terms:    {len(dim_terms)} rows")
    print(f"  dim_date:     {len(dim_date)} rows")
    print(f"  fact_student_performance: {len(fact)} rows")
    print(f"  Low-attendance records (<75%): {len(low_att)}")
    print("\nData Quality Log Summary:")
    print(dq_df.to_string(index=False))


if __name__ == "__main__":
    main()
