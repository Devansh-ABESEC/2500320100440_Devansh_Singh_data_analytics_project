"""Interactive Student Performance and Attendance Dashboard (Streamlit).

Run with:
    streamlit run app/streamlit_app.py
"""

from __future__ import annotations

from pathlib import Path
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CLEAN_DIR = PROJECT_ROOT / "data" / "clean"
ATTENDANCE_THRESHOLD = 75.0


st.set_page_config(
    page_title="Student Performance & Attendance Dashboard",
    page_icon="🎓",
    layout="wide",
)


@st.cache_data
def load_warehouse_data() -> pd.DataFrame:
    """Load and join cleaned star-schema tables for interactive analysis."""
    fact = pd.read_csv(CLEAN_DIR / "fact_student_performance.csv")
    students = pd.read_csv(CLEAN_DIR / "dim_students.csv")
    courses = pd.read_csv(CLEAN_DIR / "dim_courses.csv")
    terms = pd.read_csv(CLEAN_DIR / "dim_terms.csv")
    dates = pd.read_csv(CLEAN_DIR / "dim_date.csv")

    df = (
        fact.merge(
            students[["student_id", "roll_no", "student_name", "gender", "department", "section", "semester"]],
            on="student_id",
            how="left",
        )
        .merge(courses[["course_id", "course_name", "credits"]], on="course_id", how="left")
        .merge(terms[["term_id", "term_name"]], on="term_id", how="left")
        .merge(dates[["date_key", "year_month", "month_name"]], on="date_key", how="left")
    )
    return df


def main() -> None:
    """Render sidebar filters, KPI tiles, charts, toppers, and low-attendance alerts."""
    st.title("🎓 Student Performance & Attendance Dashboard")
    st.caption(
        "Data Source: Cleaned Star Schema (`data/clean/fact_student_performance.csv` joined with "
        "`dim_students`, `dim_courses`, `dim_terms`, `dim_date`; synthetic seed=42, N=1,800 records)."
    )

    df = load_warehouse_data()

    # Sidebar Filters
    st.sidebar.header("Dashboard Filters")
    term_options = sorted(df["term_id"].unique().tolist())
    selected_terms = st.sidebar.multiselect("Academic Term", term_options, default=term_options)

    dept_options = sorted(df["department"].unique().tolist())
    selected_depts = st.sidebar.multiselect("Department", dept_options, default=dept_options)

    sec_options = sorted(df["section"].unique().tolist())
    selected_secs = st.sidebar.multiselect("Section", sec_options, default=sec_options)

    course_options = sorted(df["course_id"].unique().tolist())
    selected_courses = st.sidebar.multiselect("Course", course_options, default=course_options)

    att_options = ["Eligible", "Low Attendance"]
    selected_att = st.sidebar.multiselect("Attendance Status (>=75% vs <75%)", att_options, default=att_options)

    filtered = df[
        df["term_id"].isin(selected_terms)
        & df["department"].isin(selected_depts)
        & df["section"].isin(selected_secs)
        & df["course_id"].isin(selected_courses)
        & df["attendance_status"].isin(selected_att)
    ].copy()

    if filtered.empty:
        st.warning("No records match the current filter selection. Adjust the sidebar filters.")
        return

    # 4 KPI Tiles
    total_records = len(filtered)
    unique_students = int(filtered["student_id"].nunique())
    avg_marks = float(filtered["total_marks"].mean())
    pass_rate = float((filtered["result_status"] == "Pass").mean() * 100.0)
    avg_att = float(filtered["attendance_pct"].mean())
    low_att_count = int((filtered["attendance_pct"] < ATTENDANCE_THRESHOLD).sum())

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Enrollments (Students)", f"{total_records:,}", f"{unique_students} unique students")
    k2.metric("Average Total Marks", f"{avg_marks:.2f} / 100", f"Sum: {filtered['total_marks'].sum():,.1f}")
    k3.metric("Pass Rate", f"{pass_rate:.2f}%", f"{int((filtered['result_status'] == 'Pass').sum()):,} passed")
    k4.metric("Average Attendance", f"{avg_att:.2f}%", f"{low_att_count} below 75%", delta_color="inverse")

    st.divider()

    tab_overview, tab_toppers, tab_low_att = st.tabs(
        ["📊 Overview & Trends", "🏆 Toppers & Grades", "⚠️ Low-Attendance (<75%) Alerts"]
    )

    with tab_overview:
        # Chart 1: Monthly Trend
        monthly = (
            filtered.groupby("year_month", as_index=False)
            .agg(
                avg_marks=("total_marks", "mean"),
                avg_att=("attendance_pct", "mean"),
                pass_rate=("result_status", lambda s: (s == "Pass").mean() * 100.0),
            )
            .sort_values("year_month")
        )
        fig_monthly = go.Figure()
        fig_monthly.add_trace(
            go.Scatter(
                x=monthly["year_month"],
                y=monthly["avg_marks"].round(2),
                mode="lines+markers",
                name="Avg Total Marks",
                line=dict(color="#1F4E78", width=3),
            )
        )
        fig_monthly.add_trace(
            go.Scatter(
                x=monthly["year_month"],
                y=monthly["avg_att"].round(2),
                mode="lines+markers",
                name="Avg Attendance (%)",
                line=dict(color="#2E8B57", width=2.5, dash="dash"),
            )
        )
        fig_monthly.add_hline(y=75, line_dash="dot", line_color="#D9534F", annotation_text="75% Attendance Threshold")
        fig_monthly.update_layout(
            title="Monthly Trend: Average Marks vs. Attendance (%)",
            xaxis_title="Month (YYYY-MM)",
            yaxis_title="Score / %",
            height=380,
            margin=dict(l=20, r=20, t=50, b=20),
        )
        st.plotly_chart(fig_monthly, width="stretch")

        c1, c2 = st.columns(2)
        with c1:
            # Chart 2: Department Pass Rate & Avg Marks
            dept_df = (
                filtered.groupby("department", as_index=False)
                .agg(
                    avg_marks=("total_marks", "mean"),
                    pass_rate=("result_status", lambda s: (s == "Pass").mean() * 100.0),
                )
                .round(2)
                .sort_values("pass_rate", ascending=False)
            )
            fig_dept = px.bar(
                dept_df.melt(id_vars="department", value_vars=["pass_rate", "avg_marks"], var_name="Metric", value_name="Value"),
                x="department",
                y="Value",
                color="Metric",
                barmode="group",
                title="Department Performance: Pass Rate (%) vs. Avg Marks",
                color_discrete_map={"pass_rate": "#1F4E78", "avg_marks": "#4A90E2"},
            )
            fig_dept.update_layout(height=380, xaxis_title="Department", yaxis_title="Value")
            st.plotly_chart(fig_dept, width="stretch")

        with c2:
            # Chart 3: Course Pass Rate
            crs_df = (
                filtered.groupby(["course_id", "course_name"], as_index=False)
                .agg(
                    pass_rate=("result_status", lambda s: (s == "Pass").mean() * 100.0),
                    avg_marks=("total_marks", "mean"),
                )
                .round(2)
                .sort_values("pass_rate", ascending=True)
            )
            crs_df["label"] = crs_df["course_id"] + " - " + crs_df["course_name"].str.slice(0, 20)
            fig_crs = px.bar(
                crs_df,
                x="pass_rate",
                y="label",
                orientation="h",
                color="avg_marks",
                color_continuous_scale="Blues",
                title="Course Pass Rate (%) Colored by Average Marks",
                hover_data=["avg_marks"],
            )
            fig_crs.update_layout(height=380, xaxis_title="Pass Rate (%)", yaxis_title="Course")
            st.plotly_chart(fig_crs, width="stretch")

    with tab_toppers:
        col_left, col_right = st.columns([1.15, 0.85])
        with col_left:
            st.subheader("Course Toppers (Tie-Safe DENSE_RANK <= 3)")
            present_only = filtered[filtered["exam_status"] == "Present"].copy()
            if present_only.empty:
                st.info("No Present records in selection.")
            else:
                present_only["course_rank"] = (
                    present_only.groupby(["term_id", "course_id"])["total_marks"]
                    .rank(method="dense", ascending=False)
                    .astype(int)
                )
                toppers = (
                    present_only[present_only["course_rank"] <= 3]
                    .sort_values(["term_id", "course_id", "course_rank", "student_id"])
                    [["term_id", "course_id", "course_name", "course_rank", "student_id", "student_name", "department", "total_marks", "grade"]]
                )
                st.dataframe(toppers, width="stretch", height=400, hide_index=True)

        with col_right:
            st.subheader("Grade Distribution")
            grade_order = ["O", "A+", "A", "B+", "B", "C", "P", "F", "AB"]
            grade_counts = (
                filtered["grade"].value_counts()
                .reindex(grade_order, fill_value=0)
                .reset_index()
            )
            grade_counts.columns = ["grade", "count"]
            fig_grade = px.bar(
                grade_counts,
                x="grade",
                y="count",
                color="grade",
                title="Count of Grades Awarded",
            )
            fig_grade.update_layout(showlegend=False, height=400, xaxis_title="Grade", yaxis_title="Students")
            st.plotly_chart(fig_grade, width="stretch")

    with tab_low_att:
        c_scat, c_tbl = st.columns([1.0, 1.0])
        with c_scat:
            fig_scatter = px.scatter(
                filtered,
                x="attendance_pct",
                y="total_marks",
                color="result_status",
                hover_data=["student_id", "student_name", "course_id", "grade"],
                title="Attendance (%) vs. Total Marks",
                color_discrete_map={"Pass": "#2E8B57", "Fail": "#D9534F", "Absent": "#6C757D"},
            )
            fig_scatter.add_vline(x=75.0, line_dash="dash", line_color="#D9534F", annotation_text="75% Min Attendance")
            fig_scatter.add_hline(y=40.0, line_dash="dot", line_color="#1F4E78", annotation_text="40 Pass Marks")
            fig_scatter.update_layout(height=420, xaxis_title="Attendance (%)", yaxis_title="Total Marks")
            st.plotly_chart(fig_scatter, width="stretch")

        with c_tbl:
            low_df = (
                filtered[filtered["attendance_pct"] < ATTENDANCE_THRESHOLD]
                .sort_values(["attendance_pct", "student_id"])
                [["student_id", "student_name", "department", "section", "term_id", "course_id", "attendance_pct", "total_marks", "result_status"]]
            )
            st.subheader(f"Low-Attendance List ({len(low_df)} records)")
            st.dataframe(low_df, width="stretch", height=340, hide_index=True)
            st.download_button(
                "Download Filtered Low-Attendance CSV",
                data=low_df.to_csv(index=False).encode("utf-8"),
                file_name="filtered_low_attendance.csv",
                mime="text/csv",
            )


if __name__ == "__main__":
    main()
