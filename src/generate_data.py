"""Generate reproducible synthetic raw student datasets with controlled data-quality issues.

Outputs CSV files into data/raw/:
- students_raw.csv
- courses_raw.csv
- terms_raw.csv
- attendance_raw.csv
- marks_raw.csv
"""

from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd


SEED = 42
PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"

FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Sai", "Reyansh", "Ayaan",
    "Krishna", "Ishaan", "Ananya", "Diya", "Saanvi", "Aadhya", "Kiara", "Myra",
    "Pari", "Anika", "Navya", "Riya", "Kabir", "Rohan", "Nikhil", "Priya",
    "Sneha", "Tanvi", "Harsh", "Kunal", "Devansh", "Shruti",
]

LAST_NAMES = [
    "Sharma", "Verma", "Gupta", "Singh", "Kumar", "Mishra", "Tiwari", "Patel",
    "Agarwal", "Jain", "Yadav", "Chauhan", "Saxena", "Rastogi", "Dubey",
    "Pandey", "Bansal", "Mehta", "Nair", "Kapoor",
]

DEPARTMENTS = ["CSE", "ECE", "IT", "ME", "CE"]
SECTIONS = ["A", "B", "C"]
GENDERS = ["Male", "Female"]


def build_students(rng: np.random.Generator, n_students: int = 150) -> pd.DataFrame:
    """Create 150 synthetic B.Tech students."""
    rows = []
    for idx in range(1, n_students + 1):
        dept = DEPARTMENTS[(idx - 1) % len(DEPARTMENTS)]
        sec = SECTIONS[(idx - 1) % len(SECTIONS)]
        first = FIRST_NAMES[int(rng.integers(0, len(FIRST_NAMES)))]
        last = LAST_NAMES[int(rng.integers(0, len(LAST_NAMES)))]
        gender = GENDERS[int(rng.integers(0, len(GENDERS)))]
        adm_year = 2024 if idx <= 100 else 2023
        semester = 3 if adm_year == 2024 else 5
        rows.append(
            {
                "student_id": f"STU{idx:04d}",
                "roll_no": f"{str(adm_year)[2:]}ABES{idx:04d}",
                "student_name": f"{first} {last}",
                "gender": gender,
                "department": dept,
                "section": sec,
                "admission_year": adm_year,
                "semester": semester,
            }
        )
    return pd.DataFrame(rows)


def build_courses() -> pd.DataFrame:
    """Create 10 B.Tech engineering courses."""
    courses = [
        ("CS301", "Data Structures & Algorithms", "CSE", 4, 30, 70, 100, 40),
        ("CS302", "Database Management Systems", "CSE", 4, 30, 70, 100, 40),
        ("CS303", "Operating Systems", "CSE", 4, 30, 70, 100, 40),
        ("IT301", "Web Technologies", "IT", 3, 30, 70, 100, 40),
        ("EC301", "Digital Electronics", "ECE", 4, 30, 70, 100, 40),
        ("EC302", "Signals & Systems", "ECE", 3, 30, 70, 100, 40),
        ("ME301", "Engineering Thermodynamics", "ME", 4, 30, 70, 100, 40),
        ("CE301", "Structural Analysis", "CE", 4, 30, 70, 100, 40),
        ("MA301", "Discrete Mathematics", "ALL", 4, 30, 70, 100, 40),
        ("HS301", "Engineering Economics", "ALL", 2, 30, 70, 100, 40),
    ]
    return pd.DataFrame(
        courses,
        columns=[
            "course_id",
            "course_name",
            "department",
            "credits",
            "max_internal",
            "max_external",
            "max_total",
            "pass_marks",
        ],
    )


def build_terms() -> pd.DataFrame:
    """Create 2 academic terms."""
    terms = [
        ("2025-ODD", "Odd Semester 2025-26", "2025-26", "2025-08-01", "2025-11-30"),
        ("2026-EVEN", "Even Semester 2025-26", "2025-26", "2026-01-05", "2026-04-30"),
    ]
    return pd.DataFrame(
        terms,
        columns=["term_id", "term_name", "academic_year", "start_date", "end_date"],
    )


def select_student_courses(department: str) -> list[str]:
    """Return 6 courses per student (core + common subjects)."""
    dept_map = {
        "CSE": ["CS301", "CS302", "CS303", "IT301"],
        "IT": ["CS301", "CS302", "IT301", "EC301"],
        "ECE": ["EC301", "EC302", "CS301", "CS302"],
        "ME": ["ME301", "CE301", "CS301", "EC301"],
        "CE": ["CE301", "ME301", "CS302", "EC302"],
    }
    return dept_map[department] + ["MA301", "HS301"]


def build_attendance_and_marks(
    rng: np.random.Generator,
    students_df: pd.DataFrame,
    terms_df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Generate clean base attendance & marks rows before injecting anomalies."""
    term_dates = {
        "2025-ODD": ["2025-08-15", "2025-09-15", "2025-10-15", "2025-11-15"],
        "2026-EVEN": ["2026-01-15", "2026-02-15", "2026-03-15", "2026-04-15"],
    }

    att_rows = []
    marks_rows = []

    for _, stu in students_df.iterrows():
        stu_id = stu["student_id"]
        dept = stu["department"]
        # Give each student a persistent aptitude and attendance tendency
        aptitude = float(np.clip(rng.normal(0.0, 1.0), -2.0, 2.0))
        is_low_att_profile = rng.random() < 0.18
        courses = select_student_courses(dept)

        for term_id in terms_df["term_id"]:
            dates = term_dates[term_id]
            for c_idx, course_id in enumerate(courses):
                assessment_date = dates[c_idx % len(dates)]
                classes_held = int(rng.integers(36, 49))

                if is_low_att_profile:
                    att_ratio = float(np.clip(rng.uniform(0.45, 0.74), 0.40, 0.74))
                else:
                    att_ratio = float(np.clip(rng.normal(0.86, 0.07), 0.60, 1.0))

                classes_attended = int(round(classes_held * att_ratio))
                classes_attended = max(0, min(classes_held, classes_attended))

                # Absent in exam (~4% overall, slightly higher for low attendance)
                absent_prob = 0.10 if att_ratio < 0.75 else 0.03
                is_absent = rng.random() < absent_prob

                # Correlation between attendance & marks
                att_bonus = (att_ratio - 0.75) * 18.0
                if is_absent:
                    internal = float(np.round(np.clip(rng.normal(14.0 + aptitude * 3.0, 4.0), 4.0, 28.0), 1))
                    external = 0.0
                    exam_status = "Absent"
                else:
                    difficulty_shift = -4.0 if course_id in ("EC302", "ME301", "MA301") else 1.5
                    internal = float(
                        np.round(
                            np.clip(20.0 + aptitude * 3.5 + att_bonus * 0.35 + rng.normal(0, 3.0), 6.0, 30.0),
                            1,
                        )
                    )
                    external = float(
                        np.round(
                            np.clip(
                                43.0 + aptitude * 8.0 + att_bonus * 0.65 + difficulty_shift + rng.normal(0, 8.5),
                                10.0,
                                70.0,
                            ),
                            1,
                        )
                    )
                    exam_status = "Present"

                att_rows.append(
                    {
                        "student_id": stu_id,
                        "course_id": course_id,
                        "term_id": term_id,
                        "assessment_date": assessment_date,
                        "classes_held": classes_held,
                        "classes_attended": classes_attended,
                    }
                )
                marks_rows.append(
                    {
                        "student_id": stu_id,
                        "course_id": course_id,
                        "term_id": term_id,
                        "assessment_date": assessment_date,
                        "internal_marks": internal,
                        "external_marks": external,
                        "exam_status": exam_status,
                    }
                )

    att_df = pd.DataFrame(att_rows)
    marks_df = pd.DataFrame(marks_rows)

    # Enforce deterministic rank ties in CS301 and CS302 (2025-ODD) for test case verification
    tie_mask_1 = (marks_df["course_id"] == "CS301") & (marks_df["term_id"] == "2025-ODD")
    tie_indices_1 = marks_df.index[tie_mask_1][:2]
    marks_df.loc[tie_indices_1, ["internal_marks", "external_marks", "exam_status"]] = [28.0, 66.0, "Present"]

    tie_mask_2 = (marks_df["course_id"] == "CS302") & (marks_df["term_id"] == "2025-ODD")
    tie_indices_2 = marks_df.index[tie_mask_2][2:4]
    marks_df.loc[tie_indices_2, ["internal_marks", "external_marks", "exam_status"]] = [27.0, 64.0, "Present"]

    return att_df, marks_df


def inject_quality_issues(
    rng: np.random.Generator,
    students_df: pd.DataFrame,
    courses_df: pd.DataFrame,
    att_df: pd.DataFrame,
    marks_df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Inject realistic data-quality anomalies to be caught and logged by clean_data.py."""
    s_raw = students_df.copy()
    c_raw = courses_df.copy()
    a_raw = att_df.copy().astype({"classes_attended": "object"})
    m_raw = marks_df.copy().astype(
        {"internal_marks": "object", "external_marks": "object", "exam_status": "object"}
    )

    # 1. Students: whitespace/casing inconsistencies, missing gender/section, duplicates
    for idx in rng.choice(s_raw.index, size=12, replace=False):
        s_raw.loc[idx, "student_name"] = f"  {str(s_raw.loc[idx, 'student_name']).lower()}  "
        s_raw.loc[idx, "department"] = f" {str(s_raw.loc[idx, 'department']).lower()} "
    s_raw.loc[rng.choice(s_raw.index, size=5, replace=False), "gender"] = np.nan
    s_raw.loc[rng.choice(s_raw.index, size=4, replace=False), "section"] = np.nan
    s_raw = pd.concat([s_raw, s_raw.iloc[[2, 14, 49]]], ignore_index=True)

    # 2. Courses: minor casing/whitespace anomaly
    c_raw.loc[0, "department"] = " cse "

    # 3. Attendance: missing classes_attended, invalid (> classes_held, negative), mixed dates, duplicates
    att_null_idx = rng.choice(a_raw.index, size=12, replace=False)
    a_raw.loc[att_null_idx, "classes_attended"] = np.nan

    att_over_idx = rng.choice(a_raw.index.difference(att_null_idx), size=6, replace=False)
    for idx in att_over_idx:
        a_raw.loc[idx, "classes_attended"] = int(a_raw.loc[idx, "classes_held"]) + 4

    att_neg_idx = rng.choice(
        a_raw.index.difference(att_null_idx).difference(att_over_idx), size=4, replace=False
    )
    a_raw.loc[att_neg_idx, "classes_attended"] = -2

    date_fmt_idx = rng.choice(a_raw.index, size=25, replace=False)
    for idx in date_fmt_idx:
        yyyy, mm, dd = str(a_raw.loc[idx, "assessment_date"]).split("-")
        a_raw.loc[idx, "assessment_date"] = f"{dd}/{mm}/{yyyy}"

    a_raw = pd.concat([a_raw, a_raw.iloc[:12]], ignore_index=True)

    # 4. Marks: missing internal_marks, negative/overflow marks, inconsistent Absent encoding & casing, mixed dates, duplicates
    # Protect deterministic tie rows (indices in tie_mask) from corruption
    protected = set(m_raw.index[(m_raw["internal_marks"] == 28.0) & (m_raw["external_marks"] == 66.0)])
    protected |= set(m_raw.index[(m_raw["internal_marks"] == 27.0) & (m_raw["external_marks"] == 64.0)])
    eligible_present = [i for i in m_raw.index if m_raw.loc[i, "exam_status"] == "Present" and i not in protected]

    null_int_idx = rng.choice(eligible_present, size=15, replace=False)
    m_raw.loc[null_int_idx, "internal_marks"] = np.nan

    remaining = list(set(eligible_present) - set(null_int_idx))
    neg_idx = rng.choice(remaining, size=5, replace=False)
    m_raw.loc[neg_idx, "external_marks"] = -5.0

    remaining = list(set(remaining) - set(neg_idx))
    over_idx = rng.choice(remaining, size=5, replace=False)
    m_raw.loc[over_idx[:3], "internal_marks"] = 35.0
    m_raw.loc[over_idx[3:], "external_marks"] = 78.0

    # Inconsistent casing for Present
    remaining = list(set(remaining) - set(over_idx))
    case_idx = rng.choice(remaining, size=20, replace=False)
    m_raw.loc[case_idx[:10], "exam_status"] = "present"
    m_raw.loc[case_idx[10:], "exam_status"] = " PRESENT "

    # Inconsistent Absent markers ("AB", -1, NaN)
    absent_idx = list(m_raw.index[m_raw["exam_status"] == "Absent"])
    for k, idx in enumerate(absent_idx):
        if k % 3 == 0:
            m_raw.loc[idx, "external_marks"] = "AB"
            m_raw.loc[idx, "exam_status"] = "AB"
        elif k % 3 == 1:
            m_raw.loc[idx, "external_marks"] = -1
            m_raw.loc[idx, "exam_status"] = "absent"
        else:
            m_raw.loc[idx, "external_marks"] = np.nan
            m_raw.loc[idx, "exam_status"] = "Absent"

    # Mixed dates in marks
    m_date_idx = rng.choice(m_raw.index, size=25, replace=False)
    for idx in m_date_idx:
        yyyy, mm, dd = str(m_raw.loc[idx, "assessment_date"]).split("-")
        m_raw.loc[idx, "assessment_date"] = f"{dd}/{mm}/{yyyy}"

    # Duplicate rows in marks
    m_raw = pd.concat([m_raw, m_raw.iloc[10:28]], ignore_index=True)

    return s_raw, c_raw, a_raw, m_raw


def main() -> None:
    """Generate and save all raw CSV files into data/raw/."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)

    students_df = build_students(rng, n_students=150)
    courses_df = build_courses()
    terms_df = build_terms()
    att_df, marks_df = build_attendance_and_marks(rng, students_df, terms_df)

    s_raw, c_raw, a_raw, m_raw = inject_quality_issues(
        rng, students_df, courses_df, att_df, marks_df
    )

    s_raw.to_csv(RAW_DIR / "students_raw.csv", index=False)
    c_raw.to_csv(RAW_DIR / "courses_raw.csv", index=False)
    terms_df.to_csv(RAW_DIR / "terms_raw.csv", index=False)
    a_raw.to_csv(RAW_DIR / "attendance_raw.csv", index=False)
    m_raw.to_csv(RAW_DIR / "marks_raw.csv", index=False)

    print("Generated raw datasets in:", RAW_DIR)
    print(f"  students_raw.csv:   {len(s_raw)} rows")
    print(f"  courses_raw.csv:    {len(c_raw)} rows")
    print(f"  terms_raw.csv:      {len(terms_df)} rows")
    print(f"  attendance_raw.csv: {len(a_raw)} rows")
    print(f"  marks_raw.csv:      {len(m_raw)} rows")


if __name__ == "__main__":
    main()
