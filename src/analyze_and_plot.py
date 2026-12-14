"""Compute academic KPIs and generate 4 publication-ready PNG charts from cleaned star-schema data.

Outputs:
- reports/kpis.json
- reports/figures/01_monthly_trend.png
- reports/figures/02_department_performance.png
- reports/figures/03_course_pass_rate.png
- reports/figures/04_attendance_problem_area.png
"""

from __future__ import annotations

import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CLEAN_DIR = PROJECT_ROOT / "data" / "clean"
REPORTS_DIR = PROJECT_ROOT / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"

# Assumption: Passing requires >= 40 total marks AND exam_status == 'Present';
# Eligible attendance requires >= 75.0% attendance_pct.
ATTENDANCE_THRESHOLD = 75.0


def compute_kpis(
    fact: pd.DataFrame,
    students: pd.DataFrame,
    courses: pd.DataFrame,
    dates: pd.DataFrame,
) -> dict:
    """Compute core KPIs and breakdown summaries for reports/kpis.json."""
    merged = (
        fact.merge(students[["student_id", "department", "section", "gender"]], on="student_id")
        .merge(courses[["course_id", "course_name", "credits"]], on="course_id")
        .merge(dates[["date_key", "year_month", "month_name"]], on="date_key")
    )

    total_records = int(len(merged))
    unique_students = int(merged["student_id"].nunique())
    pass_count = int((merged["result_status"] == "Pass").sum())
    fail_count = int((merged["result_status"] == "Fail").sum())
    absent_count = int((merged["result_status"] == "Absent").sum())
    low_att_count = int((merged["attendance_pct"] < ATTENDANCE_THRESHOLD).sum())
    low_att_students = int(merged.loc[merged["attendance_pct"] < ATTENDANCE_THRESHOLD, "student_id"].nunique())

    # Correlation between attendance % and total marks for Present students
    present_df = merged[merged["exam_status"] == "Present"]
    att_marks_corr = round(float(present_df["attendance_pct"].corr(present_df["total_marks"])), 4)

    dept_summary = (
        merged.groupby("department", as_index=False)
        .agg(
            enrollments=("record_id", "count"),
            avg_attendance_pct=("attendance_pct", "mean"),
            avg_total_marks=("total_marks", "mean"),
            pass_rate_pct=("result_status", lambda s: (s == "Pass").mean() * 100.0),
            low_attendance_cases=("attendance_pct", lambda s: int((s < ATTENDANCE_THRESHOLD).sum())),
        )
        .round(2)
        .to_dict(orient="records")
    )

    kpis = {
        "total_enrollments": total_records,
        "unique_students": unique_students,
        "total_courses": int(courses["course_id"].nunique()),
        "avg_attendance_pct": round(float(merged["attendance_pct"].mean()), 2),
        "avg_total_marks": round(float(merged["total_marks"].mean()), 2),
        "sum_total_marks": round(float(merged["total_marks"].sum()), 2),
        "pass_count": pass_count,
        "fail_count": fail_count,
        "absent_count": absent_count,
        "pass_rate_pct": round((pass_count / total_records) * 100.0, 2),
        "absent_rate_pct": round((absent_count / total_records) * 100.0, 2),
        "low_attendance_records": low_att_count,
        "low_attendance_unique_students": low_att_students,
        "low_attendance_pct_of_records": round((low_att_count / total_records) * 100.0, 2),
        "attendance_marks_pearson_r_present": att_marks_corr,
        "department_summary": dept_summary,
    }
    return kpis


def save_monthly_trend_chart(merged: pd.DataFrame, out_path: Path) -> None:
    """Chart 1: Monthly Trend of Average Marks and Attendance %."""
    monthly = (
        merged.groupby("year_month", as_index=False)
        .agg(
            avg_marks=("total_marks", "mean"),
            avg_att=("attendance_pct", "mean"),
            pass_rate=("result_status", lambda s: (s == "Pass").mean() * 100.0),
        )
        .sort_values("year_month")
    )

    fig, ax1 = plt.subplots(figsize=(10, 5.2))
    x = np.arange(len(monthly))
    ax1.plot(x, monthly["avg_marks"], marker="o", linewidth=2.5, color="#1F4E78", label="Avg Total Marks (out of 100)")
    ax1.plot(x, monthly["avg_att"], marker="s", linewidth=2.2, linestyle="--", color="#2E8B57", label="Avg Attendance (%)")
    ax1.axhline(75.0, color="#D9534F", linestyle=":", linewidth=1.4, label="Attendance Threshold (75%)")

    for xi, ym, mk, at in zip(x, monthly["year_month"], monthly["avg_marks"], monthly["avg_att"]):
        ax1.annotate(f"{mk:.1f}", (xi, mk), textcoords="offset points", xytext=(0, 8), ha="center", fontsize=8.5, color="#1F4E78")
        ax1.annotate(f"{at:.1f}%", (xi, at), textcoords="offset points", xytext=(0, -14), ha="center", fontsize=8.5, color="#2E8B57")

    ax1.set_xticks(x)
    ax1.set_xticklabels(monthly["year_month"], rotation=20)
    ax1.set_ylim(50, 95)
    ax1.set_xlabel("Academic Assessment Month (YYYY-MM)", fontsize=10, fontweight="bold")
    ax1.set_ylabel("Score / Percentage", fontsize=10, fontweight="bold")
    ax1.set_title("Monthly Trend: Average Total Marks vs. Attendance Percentage", fontsize=12, fontweight="bold", pad=12)
    ax1.grid(axis="y", linestyle="--", alpha=0.4)
    ax1.legend(loc="lower left", frameon=True)
    plt.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def save_department_chart(merged: pd.DataFrame, out_path: Path) -> None:
    """Chart 2: Performance by Department (Pass Rate % and Average Total Marks)."""
    dept = (
        merged.groupby("department", as_index=False)
        .agg(
            avg_marks=("total_marks", "mean"),
            pass_rate=("result_status", lambda s: (s == "Pass").mean() * 100.0),
        )
        .sort_values("pass_rate", ascending=False)
    )

    fig, ax = plt.subplots(figsize=(9.5, 5.2))
    x = np.arange(len(dept))
    width = 0.36
    bars1 = ax.bar(x - width / 2, dept["pass_rate"], width, color="#1F4E78", label="Pass Rate (%)")
    bars2 = ax.bar(x + width / 2, dept["avg_marks"], width, color="#4A90E2", label="Avg Total Marks")

    for b in bars1:
        ax.annotate(f"{b.get_height():.1f}%", (b.get_x() + b.get_width() / 2, b.get_height()),
                    xytext=(0, 4), textcoords="offset points", ha="center", fontsize=8.5)
    for b in bars2:
        ax.annotate(f"{b.get_height():.1f}", (b.get_x() + b.get_width() / 2, b.get_height()),
                    xytext=(0, 4), textcoords="offset points", ha="center", fontsize=8.5)

    ax.set_xticks(x)
    ax.set_xticklabels(dept["department"], fontweight="bold")
    ax.set_ylim(0, 105)
    ax.set_xlabel("Department", fontsize=10, fontweight="bold")
    ax.set_ylabel("Percentage / Average Marks", fontsize=10, fontweight="bold")
    ax.set_title("Department-wise Pass Rate and Average Total Marks", fontsize=12, fontweight="bold", pad=12)
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.legend(frameon=True)
    plt.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def save_course_chart(merged: pd.DataFrame, out_path: Path) -> None:
    """Chart 3: Course-wise Pass Rate Comparison."""
    crs = (
        merged.groupby(["course_id", "course_name"], as_index=False)
        .agg(
            pass_rate=("result_status", lambda s: (s == "Pass").mean() * 100.0),
            avg_marks=("total_marks", "mean"),
        )
        .sort_values("pass_rate", ascending=True)
    )
    labels = [f"{cid} - {cname[:22]}" for cid, cname in zip(crs["course_id"], crs["course_name"])]
    colors = ["#D9534F" if pr < 80 else "#2E8B57" if pr >= 90 else "#1F4E78" for pr in crs["pass_rate"]]

    fig, ax = plt.subplots(figsize=(10.5, 5.6))
    bars = ax.barh(labels, crs["pass_rate"], color=colors)
    for b, avg_m in zip(bars, crs["avg_marks"]):
        ax.annotate(f"{b.get_width():.1f}% (Avg {avg_m:.1f})",
                    (b.get_width(), b.get_y() + b.get_height() / 2),
                    xytext=(5, 0), textcoords="offset points", va="center", fontsize=8.5)

    ax.set_xlim(0, 112)
    ax.set_xlabel("Pass Rate (%)", fontsize=10, fontweight="bold")
    ax.set_ylabel("Course", fontsize=10, fontweight="bold")
    ax.set_title("Course-wise Pass Rate & Average Marks (Red <80%, Green >=90%)", fontsize=12, fontweight="bold", pad=12)
    ax.grid(axis="x", linestyle="--", alpha=0.4)
    plt.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def save_attendance_problem_chart(merged: pd.DataFrame, out_path: Path) -> None:
    """Chart 4: Problem Area — Attendance Bands vs Pass Rate & Fail/Absent Rate."""
    df = merged.copy()
    bins = [0, 60, 75, 90, 100.01]
    labels = ["Critical (<60%)", "Low (60-74.9%)", "Good (75-89.9%)", "Excellent (>=90%)"]
    df["att_band"] = pd.cut(df["attendance_pct"], bins=bins, labels=labels, right=False)

    band_stats = (
        df.groupby("att_band", observed=False, as_index=False)
        .agg(
            records=("record_id", "count"),
            pass_rate=("result_status", lambda s: (s == "Pass").mean() * 100.0),
            fail_or_absent_rate=("result_status", lambda s: (s != "Pass").mean() * 100.0),
        )
    )

    fig, ax = plt.subplots(figsize=(9.5, 5.2))
    x = np.arange(len(band_stats))
    p1 = ax.bar(x, band_stats["pass_rate"], width=0.52, color="#2E8B57", label="Pass (%)")
    p2 = ax.bar(x, band_stats["fail_or_absent_rate"], width=0.52, bottom=band_stats["pass_rate"], color="#D9534F", label="Fail / Absent (%)")

    for xi, row in band_stats.iterrows():
        ax.annotate(f"n={int(row['records'])}\n{row['pass_rate']:.1f}% Pass",
                    (xi, row["pass_rate"] / 2), ha="center", va="center", color="white", fontweight="bold", fontsize=9)

    ax.set_xticks(x)
    ax.set_xticklabels(band_stats["att_band"].astype(str), fontweight="bold")
    ax.set_ylim(0, 108)
    ax.set_xlabel("Attendance Threshold Band", fontsize=10, fontweight="bold")
    ax.set_ylabel("Outcome Share (%)", fontsize=10, fontweight="bold")
    ax.set_title("Problem Area Analysis: Impact of Low Attendance (<75%) on Pass Rate", fontsize=12, fontweight="bold", pad=12)
    ax.legend(loc="upper right", frameon=True)
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    plt.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def main() -> None:
    """Compute KPIs, save reports/kpis.json, and save 4 PNG charts."""
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)

    fact = pd.read_csv(CLEAN_DIR / "fact_student_performance.csv")
    students = pd.read_csv(CLEAN_DIR / "dim_students.csv")
    courses = pd.read_csv(CLEAN_DIR / "dim_courses.csv")
    dates = pd.read_csv(CLEAN_DIR / "dim_date.csv")

    kpis = compute_kpis(fact, students, courses, dates)
    kpi_path = REPORTS_DIR / "kpis.json"
    kpi_path.write_text(json.dumps(kpis, indent=2), encoding="utf-8")

    merged = (
        fact.merge(students[["student_id", "department", "section", "gender"]], on="student_id")
        .merge(courses[["course_id", "course_name"]], on="course_id")
        .merge(dates[["date_key", "year_month"]], on="date_key")
    )

    save_monthly_trend_chart(merged, FIGURES_DIR / "01_monthly_trend.png")
    save_department_chart(merged, FIGURES_DIR / "02_department_performance.png")
    save_course_chart(merged, FIGURES_DIR / "03_course_pass_rate.png")
    save_attendance_problem_chart(merged, FIGURES_DIR / "04_attendance_problem_area.png")

    print("Saved KPIs to:", kpi_path)
    print(json.dumps({k: v for k, v in kpis.items() if k != "department_summary"}, indent=2))
    print("Saved 4 PNG charts to:", FIGURES_DIR)


if __name__ == "__main__":
    main()
