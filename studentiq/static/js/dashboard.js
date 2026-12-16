(() => {
  const formatMark = (value) => value == null ? "—" : Number(value).toFixed(value % 1 ? 2 : 0);

  function createStatCard({ icon, label, value, note, color, background }) {
    const card = document.createElement("article");
    card.className = "stat-card";
    card.style.setProperty("--stat-color", color);
    card.style.setProperty("--stat-bg", background);
    card.innerHTML = `
      <div class="stat-card-top"><span class="stat-icon"><i data-lucide="${icon}"></i></span><span class="stat-change">From your records</span></div>
      <span class="stat-label"></span><strong class="stat-value"></strong><div class="stat-footnote"></div>`;
    card.querySelector(".stat-label").textContent = label;
    card.querySelector(".stat-value").textContent = value;
    card.querySelector(".stat-footnote").textContent = note;
    return card;
  }

  function renderTopStudents(students) {
    const container = document.getElementById("dashboard-top-students");
    if (!container) return;
    container.replaceChildren();
    if (!students.length) {
      container.textContent = "No marks are available in the loaded records.";
      return;
    }
    students.forEach((student, index) => {
      const row = document.createElement("div");
      row.className = "top-student-row";
      const rank = document.createElement("span");
      rank.className = `rank-number${index === 0 ? " rank-1" : ""}`;
      rank.textContent = String(index + 1).padStart(2, "0");
      const copy = document.createElement("div");
      copy.className = "student-row-copy";
      const name = document.createElement("strong");
      name.textContent = student.student_name;
      const className = document.createElement("span");
      className.textContent = student.class_name;
      copy.append(name, className);
      const mark = document.createElement("span");
      mark.className = "score-chip";
      mark.textContent = formatMark(student.marks);
      row.append(rank, copy, mark);
      container.append(row);
    });
  }

  function chartOptions() {
    return {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { labels: { color: "#7f8ba1", usePointStyle: true, boxWidth: 7, boxHeight: 7, padding: 17, font: { family: "DM Sans", size: 10 } } },
        tooltip: { backgroundColor: "#17223a", padding: 11, titleFont: { family: "DM Sans", size: 11 }, bodyFont: { family: "DM Sans", size: 10 }, cornerRadius: 8 },
      },
      scales: {
        x: { grid: { display: false }, ticks: { color: "#8792a7", font: { family: "DM Sans", size: 9 } }, border: { display: false } },
        y: { beginAtZero: true, grid: { color: "rgba(133,148,174,.12)" }, ticks: { color: "#98a2b3", font: { family: "DM Sans", size: 9 }, precision: 0 }, border: { display: false } },
      },
    };
  }

  function renderCharts(data) {
    if (!window.Chart) {
      window.StudentIQ.toast("Charts could not load. Check the browser connection.", "error");
      return;
    }
    Object.values(window.StudentIQ.charts).forEach((chart) => chart?.destroy());
    window.StudentIQ.charts = {};
    const classNames = Object.keys(data.classes);
    const averages = classNames.map((name) => data.classes[name].average_mark ?? 0);
    const comparison = document.getElementById("class-comparison-chart");
    if (comparison) {
      window.StudentIQ.charts.dashboardComparison = new Chart(comparison, {
        type: "bar",
        data: { labels: classNames, datasets: [{ data: averages, backgroundColor: ["rgba(91,120,240,.85)", "rgba(147,112,231,.82)"], borderRadius: 8, maxBarThickness: 50 }] },
        options: { ...chartOptions(), plugins: { ...chartOptions().plugins, legend: { display: false } }, scales: { ...chartOptions().scales, y: { ...chartOptions().scales.y, suggestedMax: 100 } } },
      });
    }
    const classDistribution = document.getElementById("class-distribution-chart");
    if (classDistribution) {
      window.StudentIQ.charts.dashboardClassDistribution = new Chart(classDistribution, {
        type: "doughnut",
        data: { labels: data.class_distribution.labels, datasets: [{ data: data.class_distribution.values, backgroundColor: ["#647ff0", "#a080ea"], borderColor: "#fff", borderWidth: 4, hoverOffset: 6 }] },
        options: { responsive: true, maintainAspectRatio: false, cutout: "72%", plugins: { legend: { position: "bottom", labels: { color: "#7f8ba1", usePointStyle: true, boxWidth: 7, padding: 18, font: { family: "DM Sans", size: 10 } } } } },
      });
    }
    const marks = document.getElementById("marks-distribution-chart");
    if (marks) {
      window.StudentIQ.charts.dashboardMarks = new Chart(marks, {
        type: "bar",
        data: { labels: data.marks_distribution.labels, datasets: [{ label: "Students", data: data.marks_distribution.values, backgroundColor: ["#b8c5fa", "#8ea3f8", "#718af0", "#8b82eb", "#b58be6", "#aab5c7"], borderRadius: 6, maxBarThickness: 42 }] },
        options: { ...chartOptions(), plugins: { ...chartOptions().plugins, legend: { display: false } } },
      });
    }
  }

  window.initStudentIQDashboard = async function initStudentIQDashboard() {
    const container = document.getElementById("dashboard-stats");
    if (!container) return;
    try {
      const data = await window.StudentIQ.getJson("/api/dashboard");
      container.replaceChildren(
        createStatCard({ icon: "users-round", label: "Total students", value: data.total_students, note: "Across both classes", color: "#5b78f0", background: "#edf1ff" }),
        createStatCard({ icon: "graduation-cap", label: "Class A students", value: data.class_a_students, note: "Students in Class A", color: "#3d9bce", background: "#eaf7fc" }),
        createStatCard({ icon: "book-open-check", label: "Class B students", value: data.class_b_students, note: "Students in Class B", color: "#8a6ce7", background: "#f2edff" }),
        createStatCard({ icon: "chart-no-axes-combined", label: "Overall average marks", value: formatMark(data.average_marks), note: `${data.total_students} student records analyzed`, color: "#27a984", background: "#e9f8f2" }),
      );
      renderTopStudents(data.top_five || []);
      renderCharts(data);
      if (window.lucide) window.lucide.createIcons();
    } catch (error) {
      container.innerHTML = "";
      const message = document.createElement("p");
      message.className = "empty-message";
      message.textContent = error.message || "Dashboard data could not be loaded.";
      container.append(message);
      window.StudentIQ.toast(message.textContent, "error");
    }
  };
})();
