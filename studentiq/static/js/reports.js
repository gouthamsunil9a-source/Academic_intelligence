(() => {
  const formatMark = (value) => value == null ? "—" : Number(value).toFixed(value % 1 ? 2 : 0);

  function createReportStat(label, value, note) {
    const card = document.createElement("article");
    card.className = "report-stat";
    const title = document.createElement("span");
    title.className = "report-stat-label";
    title.textContent = label;
    const amount = document.createElement("strong");
    amount.className = "report-stat-value";
    amount.textContent = value;
    const description = document.createElement("div");
    description.className = "report-stat-sub";
    description.textContent = note;
    card.append(title, amount, description);
    return card;
  }

  function renderRankList(targetId, students) {
    const target = document.getElementById(targetId);
    if (!target) return;
    target.replaceChildren();
    if (!students?.length) {
      target.textContent = "Mark data is not available.";
      return;
    }
    students.forEach((student, index) => {
      const row = document.createElement("div");
      row.className = "report-rank-row";
      const rank = document.createElement("span");
      rank.className = `rank-number${index === 0 ? " rank-1" : ""}`;
      rank.textContent = String(index + 1).padStart(2, "0");
      const copy = document.createElement("div");
      copy.className = "report-rank-copy";
      const name = document.createElement("strong");
      name.textContent = student.student_name;
      const className = document.createElement("span");
      className.textContent = student.class_name;
      copy.append(name, className);
      const score = document.createElement("span");
      score.className = "report-rank-score";
      score.textContent = formatMark(student.marks);
      row.append(rank, copy, score);
      target.append(row);
    });
  }

  function renderComparison(classes) {
    const target = document.getElementById("report-class-comparison");
    if (!target) return;
    target.replaceChildren();
    const highestAverage = Math.max(
      1,
      ...Object.values(classes).map((item) => item.average_mark || 0),
    );
    Object.entries(classes).forEach(([name, info]) => {
      const row = document.createElement("div");
      row.className = "comparison-row";
      const label = document.createElement("span");
      label.textContent = name;
      const track = document.createElement("span");
      track.className = "comparison-track";
      const fill = document.createElement("span");
      fill.style.width = `${Math.max(0, Math.min(100, (info.average_mark || 0) / highestAverage * 100))}%`;
      track.append(fill);
      const score = document.createElement("strong");
      score.textContent = formatMark(info.average_mark);
      row.append(label, track, score);
      target.append(row);
    });
  }

  function renderDistribution(data) {
    const canvas = document.getElementById("report-marks-chart");
    if (!canvas || !window.Chart) return;
    window.StudentIQ.charts.reportMarks?.destroy();
    window.StudentIQ.charts.reportMarks = new Chart(canvas, {
      type: "bar",
      data: {
        labels: data.marks_distribution.labels,
        datasets: [{
          label: "Students",
          data: data.marks_distribution.values,
          backgroundColor: ["#c2cdfa", "#97a9f6", "#748cf0", "#8d7ce9", "#b487e5", "#aab5c7"],
          borderRadius: 6,
          maxBarThickness: 48,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false }, tooltip: { backgroundColor: "#17223a", padding: 11, cornerRadius: 8 } },
        scales: {
          x: { grid: { display: false }, ticks: { color: "#8792a7", font: { family: "DM Sans", size: 9 } }, border: { display: false } },
          y: { beginAtZero: true, ticks: { precision: 0, color: "#98a2b3", font: { family: "DM Sans", size: 9 } }, grid: { color: "rgba(133,148,174,.12)" }, border: { display: false } },
        },
      },
    });
  }

  window.initStudentIQReports = async function initStudentIQReports() {
    const target = document.getElementById("report-summary-grid");
    if (!target || target.dataset.loaded) return;
    target.dataset.loaded = "true";
    try {
      const data = await window.StudentIQ.getJson("/api/analytics");
      target.replaceChildren(
        createReportStat("Total students", data.total_students, "Across Class A and Class B"),
        createReportStat("Average marks", formatMark(data.average_mark), `${data.marked_students} records with marks`),
        createReportStat("Highest mark", formatMark(data.highest_mark), "Top recorded student score"),
        createReportStat("Lowest mark", formatMark(data.lowest_mark), "Lowest recorded student score"),
      );
      renderRankList("report-highest", data.top_five);
      renderRankList("report-lowest", data.lowest_five);
      renderComparison(data.classes);
      renderDistribution(data);
    } catch (error) {
      window.StudentIQ.toast(error.message || "Performance report could not be loaded.", "error");
    }
  };
})();
