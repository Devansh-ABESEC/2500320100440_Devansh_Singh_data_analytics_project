"""Build a fast, self-contained interactive static dashboard for GitHub Pages (site/index.html).

Reads cleaned star-schema CSVs and reports, embeds compact JSON payloads,
copies the analytical PDF report into site/, and renders a Plotly.js + Vanilla JS
interactive dashboard with live filtering, tie-safe toppers, and CSV export.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CLEAN_DIR = PROJECT_ROOT / "data" / "clean"
REPORTS_DIR = PROJECT_ROOT / "reports"
DOCS_DIR = PROJECT_ROOT / "docs"
SITE_DIR = PROJECT_ROOT / "site"


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Student Performance &amp; Attendance Dashboard</title>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <style>
    :root {
      --navy: #1F4E78;
      --navy-dark: #163857;
      --blue: #2b6cb0;
      --green: #2E8B57;
      --amber: #D97706;
      --red: #D9534F;
      --bg: #f1f5f9;
      --card: #ffffff;
      --border: #cbd5e1;
      --text: #0f172a;
      --muted: #475569;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: "Segoe UI", system-ui, -apple-system, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.45;
    }
    header {
      background: linear-gradient(135deg, var(--navy) 0%, var(--blue) 100%);
      color: #ffffff;
      padding: 20px 28px;
      box-shadow: 0 2px 10px rgba(15, 23, 42, 0.15);
    }
    .header-top {
      max-width: 1360px;
      margin: 0 auto;
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 14px;
    }
    header h1 {
      margin: 0 0 4px 0;
      font-size: 1.55rem;
    }
    .subtitle {
      font-size: 0.88rem;
      opacity: 0.92;
    }
    .header-actions {
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
    }
    .btn {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 8px 14px;
      border-radius: 6px;
      font-size: 0.85rem;
      font-weight: 600;
      text-decoration: none;
      cursor: pointer;
      border: 1px solid transparent;
      transition: transform 0.12s ease, opacity 0.12s ease;
    }
    .btn:hover { opacity: 0.92; transform: translateY(-1px); }
    .btn-light { background: #ffffff; color: var(--navy); }
    .btn-outline { background: rgba(255,255,255,0.12); color: #ffffff; border-color: rgba(255,255,255,0.35); }
    .btn-primary { background: var(--navy); color: #ffffff; }
    .btn-secondary { background: #e2e8f0; color: var(--text); }

    main {
      max-width: 1360px;
      margin: 18px auto 40px auto;
      padding: 0 20px;
    }
    .filters-card {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 14px 16px;
      margin-bottom: 16px;
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
      gap: 12px;
      align-items: end;
    }
    .filter-group label {
      display: block;
      font-size: 0.76rem;
      font-weight: 700;
      text-transform: uppercase;
      color: var(--muted);
      margin-bottom: 4px;
    }
    .filter-group select, .filter-group input {
      width: 100%;
      padding: 7px 10px;
      border: 1px solid var(--border);
      border-radius: 6px;
      font-size: 0.88rem;
      background: #ffffff;
      color: var(--text);
    }

    .kpi-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
      gap: 14px;
      margin-bottom: 18px;
    }
    .kpi-card {
      background: var(--card);
      border: 1px solid var(--border);
      border-top: 4px solid var(--navy);
      border-radius: 10px;
      padding: 14px 16px;
      box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05);
    }
    .kpi-card.warn { border-top-color: var(--red); }
    .kpi-card.good { border-top-color: var(--green); }
    .kpi-label { font-size: 0.8rem; color: var(--muted); font-weight: 600; }
    .kpi-value { font-size: 1.65rem; font-weight: 800; color: var(--navy); margin: 4px 0 2px 0; }
    .kpi-card.warn .kpi-value { color: var(--red); }
    .kpi-card.good .kpi-value { color: var(--green); }
    .kpi-delta { font-size: 0.8rem; color: var(--muted); }

    .tabs {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-bottom: 14px;
    }
    .tab-btn {
      padding: 9px 16px;
      border-radius: 8px;
      border: 1px solid var(--border);
      background: var(--card);
      color: var(--muted);
      font-weight: 600;
      font-size: 0.9rem;
      cursor: pointer;
    }
    .tab-btn.active {
      background: var(--navy);
      color: #ffffff;
      border-color: var(--navy);
    }
    .tab-panel { display: none; }
    .tab-panel.active { display: block; }

    .charts-2col {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(460px, 1fr));
      gap: 16px;
      margin-bottom: 16px;
    }
    .panel-card {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 14px 16px;
      margin-bottom: 16px;
    }
    .panel-card h3 {
      margin: 0 0 10px 0;
      font-size: 1rem;
      color: var(--navy);
    }
    .table-wrap {
      overflow-x: auto;
      max-height: 420px;
      overflow-y: auto;
      border: 1px solid #e2e8f0;
      border-radius: 6px;
    }
    table {
      width: 100%;
      border-collapse: collapse;
      font-size: 0.84rem;
    }
    th {
      position: sticky;
      top: 0;
      background: var(--navy);
      color: #ffffff;
      text-align: left;
      padding: 8px 10px;
      font-weight: 600;
      z-index: 1;
    }
    td {
      padding: 7px 10px;
      border-bottom: 1px solid #e2e8f0;
    }
    tr:nth-child(even) td { background: #f8fafc; }
    .badge {
      display: inline-block;
      padding: 2px 8px;
      border-radius: 999px;
      font-size: 0.74rem;
      font-weight: 700;
    }
    .badge-pass { background: #dcfce7; color: #166534; }
    .badge-fail { background: #fee2e2; color: #991b1b; }
    .badge-absent { background: #e2e8f0; color: #334155; }
    .toolbar {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 10px;
      margin-bottom: 10px;
    }
    footer {
      text-align: center;
      color: var(--muted);
      font-size: 0.82rem;
      margin-top: 24px;
    }
  </style>
</head>
<body>
  <header>
    <div class="header-top">
      <div>
        <h1>🎓 Student Performance &amp; Attendance Dashboard</h1>
        <div class="subtitle">Star Schema Warehouse (N = 1,800 Enrollments, 150 Students, 10 Courses, 2 Terms) &bull; Python + SQLite/Oracle PL/SQL + Automated QA</div>
      </div>
      <div class="header-actions">
        <a class="btn btn-light" href="./Student_Performance_Analytical_Report.pdf" target="_blank" rel="noopener">📄 Analytical Report (PDF)</a>
        <a class="btn btn-outline" href="https://github.com/Devansh-ABESEC/2500320100440_Devansh_Singh_data_analytics_project" target="_blank" rel="noopener">💻 GitHub Repo</a>
      </div>
    </div>
  </header>

  <main>
    <section class="filters-card" aria-label="Dashboard Filters">
      <div class="filter-group">
        <label for="f-term">Academic Term</label>
        <select id="f-term"><option value="ALL">All Terms</option></select>
      </div>
      <div class="filter-group">
        <label for="f-dept">Department</label>
        <select id="f-dept"><option value="ALL">All Departments</option></select>
      </div>
      <div class="filter-group">
        <label for="f-sec">Section</label>
        <select id="f-sec"><option value="ALL">All Sections</option></select>
      </div>
      <div class="filter-group">
        <label for="f-course">Course</label>
        <select id="f-course"><option value="ALL">All Courses</option></select>
      </div>
      <div class="filter-group">
        <label for="f-att">Attendance Status</label>
        <select id="f-att">
          <option value="ALL">All (&gt;=75% &amp; &lt;75%)</option>
          <option value="Eligible">Eligible (&gt;=75%)</option>
          <option value="Low Attendance">Low Attendance (&lt;75%)</option>
        </select>
      </div>
      <div>
        <button class="btn btn-secondary" id="btn-reset" type="button" style="width:100%; justify-content:center;">Reset Filters</button>
      </div>
    </section>

    <section class="kpi-grid">
      <div class="kpi-card">
        <div class="kpi-label">Enrollments</div>
        <div class="kpi-value" id="kpi-enrollments">-</div>
        <div class="kpi-delta" id="kpi-students">-</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Average Total Marks</div>
        <div class="kpi-value" id="kpi-marks">-</div>
        <div class="kpi-delta" id="kpi-sum">-</div>
      </div>
      <div class="kpi-card good">
        <div class="kpi-label">Pass Rate</div>
        <div class="kpi-value" id="kpi-pass-rate">-</div>
        <div class="kpi-delta" id="kpi-outcomes">-</div>
      </div>
      <div class="kpi-card warn">
        <div class="kpi-label">Average Attendance</div>
        <div class="kpi-value" id="kpi-att">-</div>
        <div class="kpi-delta" id="kpi-low-att">-</div>
      </div>
    </section>

    <nav class="tabs" role="tablist">
      <button class="tab-btn active" data-tab="tab-overview" type="button">📊 Overview &amp; Trends</button>
      <button class="tab-btn" data-tab="tab-toppers" type="button">🏆 Toppers &amp; Grades</button>
      <button class="tab-btn" data-tab="tab-low-att" type="button">⚠️ Low-Attendance (&lt;75%) Alerts</button>
      <button class="tab-btn" data-tab="tab-qa" type="button">✅ Data Quality &amp; QA Tests</button>
    </nav>

    <section id="tab-overview" class="tab-panel active">
      <div class="panel-card">
        <div id="chart-monthly" style="height:360px;"></div>
      </div>
      <div class="charts-2col">
        <div class="panel-card"><div id="chart-dept" style="height:360px;"></div></div>
        <div class="panel-card"><div id="chart-course" style="height:360px;"></div></div>
      </div>
      <div class="panel-card">
        <div id="chart-bands" style="height:340px;"></div>
      </div>
    </section>

    <section id="tab-toppers" class="tab-panel">
      <div class="charts-2col">
        <div class="panel-card">
          <h3>Course Toppers (Tie-Safe DENSE_RANK &le; 3)</h3>
          <div class="table-wrap">
            <table id="tbl-toppers">
              <thead>
                <tr>
                  <th>Term</th><th>Course</th><th>Rank</th><th>Student ID</th><th>Name</th><th>Dept</th><th>Marks</th><th>Grade</th>
                </tr>
              </thead>
              <tbody></tbody>
            </table>
          </div>
        </div>
        <div class="panel-card">
          <div id="chart-grades" style="height:430px;"></div>
        </div>
      </div>
    </section>

    <section id="tab-low-att" class="tab-panel">
      <div class="charts-2col">
        <div class="panel-card">
          <div id="chart-scatter" style="height:430px;"></div>
        </div>
        <div class="panel-card">
          <div class="toolbar">
            <h3 id="low-att-title" style="margin:0;">Low-Attendance Records (&lt;75%)</h3>
            <button class="btn btn-primary" id="btn-download-csv" type="button">⬇ Download Filtered CSV</button>
          </div>
          <div class="table-wrap">
            <table id="tbl-low-att">
              <thead>
                <tr>
                  <th>ID</th><th>Name</th><th>Dept</th><th>Sec</th><th>Term</th><th>Course</th><th>Att %</th><th>Marks</th><th>Result</th>
                </tr>
              </thead>
              <tbody></tbody>
            </table>
          </div>
        </div>
      </div>
    </section>

    <section id="tab-qa" class="tab-panel">
      <div class="charts-2col">
        <div class="panel-card">
          <h3>Automated Pipeline Verification Tests (8 / 8 PASS)</h3>
          <div class="table-wrap">
            <table id="tbl-tests">
              <thead><tr><th>Test ID</th><th>Status</th><th>Details</th></tr></thead>
              <tbody></tbody>
            </table>
          </div>
        </div>
        <div class="panel-card">
          <h3>Data Quality Cleaning Audit Log (15 Rules)</h3>
          <div class="table-wrap">
            <table id="tbl-dq">
              <thead><tr><th>Issue Detected</th><th>Rule Applied</th><th>Rows Affected</th></tr></thead>
              <tbody></tbody>
            </table>
          </div>
        </div>
      </div>
      <div class="panel-card">
        <h3>20-Student Manual Grade Hand-Check Sample (CS301, 2025-ODD)</h3>
        <div class="table-wrap">
          <table id="tbl-hand20">
            <thead>
              <tr>
                <th>Student ID</th><th>Name</th><th>Dept</th><th>Att %</th><th>Internal</th><th>External</th><th>Total</th><th>Status</th><th>Grade</th><th>Pts</th><th>Dense Rank</th>
              </tr>
            </thead>
            <tbody></tbody>
          </table>
        </div>
      </div>
    </section>

    <footer>
      Built from cleaned star-schema tables (<code>data/clean/fact_student_performance.csv</code>, seed=42) &bull; Reconciled against SQLite &amp; Oracle PL/SQL grading rules.
    </footer>
  </main>

  <script id="warehouse-data" type="application/json">__PAYLOAD_JSON__</script>
  <script>
    const PAYLOAD = JSON.parse(document.getElementById("warehouse-data").textContent);
    const RECORDS = PAYLOAD.records;

    const selTerm = document.getElementById("f-term");
    const selDept = document.getElementById("f-dept");
    const selSec = document.getElementById("f-sec");
    const selCourse = document.getElementById("f-course");
    const selAtt = document.getElementById("f-att");

    function populateSelect(sel, values) {
      values.forEach(v => {
        const opt = document.createElement("option");
        opt.value = v;
        opt.textContent = v;
        sel.appendChild(opt);
      });
    }

    populateSelect(selTerm, [...new Set(RECORDS.map(r => r.term_id))].sort());
    populateSelect(selDept, [...new Set(RECORDS.map(r => r.department))].sort());
    populateSelect(selSec, [...new Set(RECORDS.map(r => r.section))].sort());
    populateSelect(selCourse, [...new Set(RECORDS.map(r => r.course_id))].sort());

    document.querySelectorAll(".tab-btn").forEach(btn => {
      btn.addEventListener("click", () => {
        document.querySelectorAll(".tab-btn").forEach(b => b.classList.remove("active"));
        document.querySelectorAll(".tab-panel").forEach(p => p.classList.remove("active"));
        btn.classList.add("active");
        document.getElementById(btn.dataset.tab).classList.add("active");
        window.dispatchEvent(new Event("resize"));
      });
    });

    function getFiltered() {
      return RECORDS.filter(r =>
        (selTerm.value === "ALL" || r.term_id === selTerm.value) &&
        (selDept.value === "ALL" || r.department === selDept.value) &&
        (selSec.value === "ALL" || r.section === selSec.value) &&
        (selCourse.value === "ALL" || r.course_id === selCourse.value) &&
        (selAtt.value === "ALL" || r.attendance_status === selAtt.value)
      );
    }

    function mean(arr, fn) {
      if (!arr.length) return 0;
      return arr.reduce((acc, x) => acc + fn(x), 0) / arr.length;
    }

    function badgeClass(status) {
      if (status === "Pass" || status === "PASS") return "badge-pass";
      if (status === "Fail" || status === "FAIL") return "badge-fail";
      return "badge-absent";
    }

    function renderAll() {
      const data = getFiltered();
      const total = data.length;
      const uniqStudents = new Set(data.map(r => r.student_id)).size;
      const sumMarks = data.reduce((a, r) => a + r.total_marks, 0);
      const avgMarks = mean(data, r => r.total_marks);
      const passCnt = data.filter(r => r.result_status === "Pass").length;
      const failCnt = data.filter(r => r.result_status === "Fail").length;
      const absCnt = data.filter(r => r.result_status === "Absent").length;
      const passRate = total ? (passCnt / total) * 100 : 0;
      const avgAtt = mean(data, r => r.attendance_pct);
      const lowAtt = data.filter(r => r.attendance_pct < 75);

      document.getElementById("kpi-enrollments").textContent = total.toLocaleString();
      document.getElementById("kpi-students").textContent = `${uniqStudents} unique students`;
      document.getElementById("kpi-marks").textContent = total ? `${avgMarks.toFixed(2)} / 100` : "0.00";
      document.getElementById("kpi-sum").textContent = `Sum: ${sumMarks.toLocaleString(undefined, { maximumFractionDigits: 1 })}`;
      document.getElementById("kpi-pass-rate").textContent = `${passRate.toFixed(2)}%`;
      document.getElementById("kpi-outcomes").textContent = `${passCnt} Pass · ${failCnt} Fail · ${absCnt} Absent`;
      document.getElementById("kpi-att").textContent = `${avgAtt.toFixed(2)}%`;
      document.getElementById("kpi-low-att").textContent = `${lowAtt.length} records below 75%`;

      // 1. Monthly trend
      const months = [...new Set(data.map(r => r.year_month))].sort();
      const mMarks = months.map(m => {
        const sub = data.filter(r => r.year_month === m);
        return +mean(sub, r => r.total_marks).toFixed(2);
      });
      const mAtt = months.map(m => {
        const sub = data.filter(r => r.year_month === m);
        return +mean(sub, r => r.attendance_pct).toFixed(2);
      });
      Plotly.newPlot("chart-monthly", [
        { x: months, y: mMarks, mode: "lines+markers", name: "Avg Total Marks", line: { color: "#1F4E78", width: 3 } },
        { x: months, y: mAtt, mode: "lines+markers", name: "Avg Attendance (%)", line: { color: "#2E8B57", width: 2.5, dash: "dash" } }
      ], {
        title: "Monthly Trend: Average Total Marks vs. Attendance (%)",
        xaxis: { title: "Month (YYYY-MM)" },
        yaxis: { title: "Score / %", range: [45, 95] },
        shapes: [{ type: "line", x0: months[0] || 0, x1: months[months.length - 1] || 1, y0: 75, y1: 75, line: { color: "#D9534F", width: 1.5, dash: "dot" } }],
        margin: { t: 48, r: 20, b: 45, l: 50 }
      }, { responsive: true });

      // 2. Department bar
      const depts = [...new Set(data.map(r => r.department))].sort();
      const dPass = depts.map(d => {
        const sub = data.filter(r => r.department === d);
        return +(100 * sub.filter(r => r.result_status === "Pass").length / sub.length).toFixed(2);
      });
      const dMarks = depts.map(d => +mean(data.filter(r => r.department === d), r => r.total_marks).toFixed(2));
      Plotly.newPlot("chart-dept", [
        { x: depts, y: dPass, type: "bar", name: "Pass Rate (%)", marker: { color: "#1F4E78" } },
        { x: depts, y: dMarks, type: "bar", name: "Avg Total Marks", marker: { color: "#4A90E2" } }
      ], {
        title: "Department Performance: Pass Rate (%) vs. Avg Marks",
        barmode: "group",
        yaxis: { title: "Value", range: [0, 105] },
        margin: { t: 48, r: 16, b: 45, l: 48 }
      }, { responsive: true });

      // 3. Course horizontal bar
      const courses = [...new Set(data.map(r => r.course_id))];
      const courseRows = courses.map(cid => {
        const sub = data.filter(r => r.course_id === cid);
        return {
          label: `${cid} - ${sub[0].course_name.slice(0, 20)}`,
          passRate: +(100 * sub.filter(r => r.result_status === "Pass").length / sub.length).toFixed(2),
          avgMarks: +mean(sub, r => r.total_marks).toFixed(2)
        };
      }).sort((a, b) => a.passRate - b.passRate);

      Plotly.newPlot("chart-course", [{
        type: "bar",
        orientation: "h",
        y: courseRows.map(c => c.label),
        x: courseRows.map(c => c.passRate),
        text: courseRows.map(c => `${c.passRate}% (Avg ${c.avgMarks})`),
        textposition: "outside",
        marker: { color: courseRows.map(c => c.passRate < 85 ? "#D9534F" : c.passRate >= 92 ? "#2E8B57" : "#1F4E78") }
      }], {
        title: "Course-wise Pass Rate (%) & Average Marks",
        xaxis: { title: "Pass Rate (%)", range: [0, 115] },
        margin: { t: 48, r: 20, b: 45, l: 175 }
      }, { responsive: true });

      // 4. Attendance band impact
      const bands = [
        { label: "1. Critical (<60%)", fn: r => r.attendance_pct < 60 },
        { label: "2. Low (60-74.9%)", fn: r => r.attendance_pct >= 60 && r.attendance_pct < 75 },
        { label: "3. Good (75-89.9%)", fn: r => r.attendance_pct >= 75 && r.attendance_pct < 90 },
        { label: "4. Excellent (>=90%)", fn: r => r.attendance_pct >= 90 }
      ];
      const bandRates = bands.map(b => {
        const sub = data.filter(b.fn);
        return sub.length ? +(100 * sub.filter(r => r.result_status === "Pass").length / sub.length).toFixed(2) : 0;
      });
      const bandCounts = bands.map(b => data.filter(b.fn).length);
      Plotly.newPlot("chart-bands", [{
        type: "bar",
        x: bands.map(b => b.label),
        y: bandRates,
        text: bandRates.map((v, i) => `${v}% (n=${bandCounts[i]})`),
        textposition: "outside",
        marker: { color: ["#D9534F", "#F0AD4E", "#1F4E78", "#2E8B57"] }
      }], {
        title: "Attendance Band Impact on Pass Rate (%)",
        yaxis: { title: "Pass Rate (%)", range: [0, 112] },
        margin: { t: 48, r: 20, b: 45, l: 50 }
      }, { responsive: true });

      // 5. Toppers (DENSE_RANK <= 3 per term + course among Present)
      const present = data.filter(r => r.exam_status === "Present");
      const groups = new Map();
      present.forEach(r => {
        const key = `${r.term_id}|${r.course_id}`;
        if (!groups.has(key)) groups.set(key, []);
        groups.get(key).push(r);
      });
      const toppers = [];
      [...groups.keys()].sort().forEach(k => {
        const arr = groups.get(k).slice().sort((a, b) => b.total_marks - a.total_marks || a.student_id.localeCompare(b.student_id));
        let rank = 0;
        let prev = null;
        for (const row of arr) {
          if (prev === null || row.total_marks < prev) {
            rank += 1;
            prev = row.total_marks;
          }
          if (rank > 3) break;
          toppers.push({ ...row, course_rank: rank });
        }
      });
      const tBody = document.querySelector("#tbl-toppers tbody");
      tBody.innerHTML = toppers.map(r =>
        `<tr><td>${r.term_id}</td><td>${r.course_id}</td><td><strong>${r.course_rank}</strong></td><td>${r.student_id}</td><td>${r.student_name}</td><td>${r.department}</td><td>${r.total_marks.toFixed(1)}</td><td><strong>${r.grade}</strong></td></tr>`
      ).join("") || `<tr><td colspan="8">No Present records in selection.</td></tr>`;

      // 6. Grade distribution
      const gradeOrder = ["O", "A+", "A", "B+", "B", "C", "P", "F", "AB"];
      const gradeCounts = gradeOrder.map(g => data.filter(r => r.grade === g).length);
      Plotly.newPlot("chart-grades", [{
        type: "bar",
        x: gradeOrder,
        y: gradeCounts,
        text: gradeCounts,
        textposition: "outside",
        marker: { color: ["#166534", "#2E8B57", "#1F4E78", "#2b6cb0", "#4A90E2", "#64748b", "#94a3b8", "#D9534F", "#475569"] }
      }], {
        title: "Grade Distribution",
        xaxis: { title: "Letter Grade" },
        yaxis: { title: "Enrollments" },
        margin: { t: 48, r: 16, b: 45, l: 48 }
      }, { responsive: true });

      // 7. Scatter (Attendance vs Marks)
      const statuses = [
        { name: "Pass", color: "#2E8B57" },
        { name: "Fail", color: "#D9534F" },
        { name: "Absent", color: "#64748b" }
      ];
      const scatterTraces = statuses.map(st => {
        const sub = data.filter(r => r.result_status === st.name);
        return {
          type: "scatter",
          mode: "markers",
          name: st.name,
          x: sub.map(r => r.attendance_pct),
          y: sub.map(r => r.total_marks),
          text: sub.map(r => `${r.student_id} (${r.student_name}) - ${r.course_id}: ${r.total_marks} [${r.grade}]`),
          marker: { color: st.color, size: 6, opacity: 0.7 }
        };
      });
      Plotly.newPlot("chart-scatter", scatterTraces, {
        title: "Attendance (%) vs. Total Marks",
        xaxis: { title: "Attendance (%)", range: [0, 102] },
        yaxis: { title: "Total Marks", range: [0, 105] },
        shapes: [
          { type: "line", x0: 75, x1: 75, y0: 0, y1: 105, line: { color: "#D9534F", width: 2, dash: "dash" } },
          { type: "line", x0: 0, x1: 102, y0: 40, y1: 40, line: { color: "#1F4E78", width: 1.5, dash: "dot" } }
        ],
        margin: { t: 48, r: 16, b: 45, l: 48 }
      }, { responsive: true });

      // 8. Low-attendance table
      const lowSorted = lowAtt.slice().sort((a, b) => a.attendance_pct - b.attendance_pct || a.student_id.localeCompare(b.student_id));
      document.getElementById("low-att-title").textContent = `Low-Attendance Records (<75%): ${lowSorted.length}`;
      document.querySelector("#tbl-low-att tbody").innerHTML = lowSorted.map(r =>
        `<tr><td>${r.student_id}</td><td>${r.student_name}</td><td>${r.department}</td><td>${r.section}</td><td>${r.term_id}</td><td>${r.course_id}</td><td><strong>${r.attendance_pct.toFixed(2)}%</strong></td><td>${r.total_marks.toFixed(1)}</td><td><span class="badge ${badgeClass(r.result_status)}">${r.result_status}</span></td></tr>`
      ).join("") || `<tr><td colspan="9">No records below 75% in selection.</td></tr>`;

      window._currentLowAtt = lowSorted;
    }

    // Static QA tables
    document.querySelector("#tbl-tests tbody").innerHTML = PAYLOAD.tests.map(t =>
      `<tr><td><code>${t.test_id}</code></td><td><span class="badge ${badgeClass(t.status)}">${t.status}</span></td><td>${t.details}</td></tr>`
    ).join("");
    document.querySelector("#tbl-dq tbody").innerHTML = PAYLOAD.dq_log.map(d =>
      `<tr><td>${d.issue}</td><td>${d.rule_applied}</td><td><strong>${d.rows_affected}</strong></td></tr>`
    ).join("");
    document.querySelector("#tbl-hand20 tbody").innerHTML = PAYLOAD.hand20.map(h =>
      `<tr><td>${h.student_id}</td><td>${h.student_name}</td><td>${h.department}</td><td>${(+h.attendance_pct).toFixed(2)}%</td><td>${h.internal_marks}</td><td>${h.external_marks}</td><td><strong>${h.total_marks}</strong></td><td>${h.exam_status}</td><td><strong>${h.grade}</strong></td><td>${h.grade_points}</td><td>${h.course_dense_rank}</td></tr>`
    ).join("");

    [selTerm, selDept, selSec, selCourse, selAtt].forEach(el => el.addEventListener("change", renderAll));
    document.getElementById("btn-reset").addEventListener("click", () => {
      [selTerm, selDept, selSec, selCourse, selAtt].forEach(el => el.value = "ALL");
      renderAll();
    });

    document.getElementById("btn-download-csv").addEventListener("click", () => {
      const rows = window._currentLowAtt || [];
      const headers = ["student_id","student_name","department","section","term_id","course_id","course_name","attendance_pct","total_marks","grade","result_status"];
      const csv = [headers.join(",")].concat(
        rows.map(r => headers.map(h => `"${String(r[h]).replace(/"/g, '""')}"`).join(","))
      ).join("\\n");
      const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "filtered_low_attendance_students.csv";
      a.click();
      URL.revokeObjectURL(url);
    });

    renderAll();
  </script>
</body>
</html>
"""


def main() -> None:
    """Build site/index.html and copy the analytical PDF into site/."""
    SITE_DIR.mkdir(parents=True, exist_ok=True)

    fact = pd.read_csv(CLEAN_DIR / "fact_student_performance.csv")
    students = pd.read_csv(CLEAN_DIR / "dim_students.csv")
    courses = pd.read_csv(CLEAN_DIR / "dim_courses.csv")
    dates = pd.read_csv(CLEAN_DIR / "dim_date.csv")

    merged = (
        fact.merge(students[["student_id", "student_name", "department", "section"]], on="student_id")
        .merge(courses[["course_id", "course_name"]], on="course_id")
        .merge(dates[["date_key", "year_month"]], on="date_key")
        [
            [
                "student_id",
                "student_name",
                "department",
                "section",
                "term_id",
                "course_id",
                "course_name",
                "year_month",
                "attendance_pct",
                "attendance_status",
                "total_marks",
                "exam_status",
                "grade",
                "result_status",
            ]
        ]
    )

    payload = {
        "records": merged.to_dict(orient="records"),
        "tests": pd.read_csv(REPORTS_DIR / "test_results.csv").to_dict(orient="records"),
        "dq_log": pd.read_csv(REPORTS_DIR / "data_quality_log.csv").to_dict(orient="records"),
        "hand20": pd.read_csv(REPORTS_DIR / "hand_check_20_students.csv").to_dict(orient="records"),
    }

    payload_json = json.dumps(payload, separators=(",", ":")).replace("</", "<\\/")
    html_out = HTML_TEMPLATE.replace("__PAYLOAD_JSON__", payload_json)
    (SITE_DIR / "index.html").write_text(html_out, encoding="utf-8")

    pdf_src = DOCS_DIR / "Student_Performance_Analytical_Report.pdf"
    if pdf_src.exists():
        shutil.copy2(pdf_src, SITE_DIR / "Student_Performance_Analytical_Report.pdf")

    print(f"Built static GitHub Pages site at: {SITE_DIR / 'index.html'} ({(SITE_DIR / 'index.html').stat().st_size} bytes)")


if __name__ == "__main__":
    main()
