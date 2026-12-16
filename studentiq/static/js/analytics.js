(() => {
  let analyticsData = null;
  let activeClass = "Class A";

  const formatMark = (value) => value == null ? "—" : Number(value).toFixed(value % 1 ? 2 : 0);

  function statCard(icon, label, value, note, tone) {
    const card = document.createElement("article");
    card.className = "stat-card";
    card.innerHTML = `<div class="stat-card-top"><span class="stat-icon ${tone}"><i data-lucide="${icon}"></i></span></div><span class="stat-label"></span><strong class="stat-value"></strong><div class="stat-footnote"></div>`;
    card.querySelector(".stat-label").textContent = label;
    card.querySelector(".stat-value").textContent = value;
    card.querySelector(".stat-footnote").textContent = note;
    return card;
  }

  function renderClass(className) {
    if (!analyticsData) return;
    const info = analyticsData.classes?.[className];
    if (!info) return;
    activeClass = className;
    document.querySelectorAll("[data-class-tab]").forEach((tab) => {
      const active = tab.dataset.classTab === className;
      tab.classList.toggle("active", active);
      tab.setAttribute("aria-selected", String(active));
    });
    const title = document.getElementById("analytics-class-title");
    const subtitle = document.getElementById("analytics-class-subtitle");
    const count = document.getElementById("analytics-class-count");
    if (title) title.textContent = className;
    if (subtitle) subtitle.textContent = `${info.marked_count} students with marks available in this class.`;
    if (count) count.textContent = info.count;

    const stats = document.getElementById("class-analytics-stats");
    if (stats) {
      stats.replaceChildren(
        statCard("chart-no-axes-combined", "Average marks", formatMark(info.average_mark), "Across available marks", "blue-icon"),
        statCard("arrow-up-wide-narrow", "Highest mark", formatMark(info.highest_mark), "Top recorded score", "green-icon"),
        statCard("arrow-down-wide-narrow", "Lowest mark", formatMark(info.lowest_mark), "Lowest recorded score", "amber-icon"),
      );
    }

    const topList = document.getElementById("class-top-students");
    if (topList) {
      topList.replaceChildren();
      if (!info.top_five?.length) {
        topList.textContent = "No marks are available for this class.";
      } else {
        info.top_five.forEach((student, index) => {
          const row = document.createElement("div");
          row.className = "top-student-row";
          const rank = document.createElement("span");
          rank.className = `rank-number${index === 0 ? " rank-1" : ""}`;
          rank.textContent = String(index + 1).padStart(2, "0");
          const copy = document.createElement("div");
          copy.className = "student-row-copy";
          const name = document.createElement("strong");
          name.textContent = student.student_name;
          const label = document.createElement("span");
          label.textContent = className;
          copy.append(name, label);
          const mark = document.createElement("span");
          mark.className = "score-chip";
          mark.textContent = formatMark(student.marks);
          row.append(rank, copy, mark);
          topList.append(row);
        });
      }
    }

    const canvas = document.getElementById("class-marks-chart");
    if (canvas && window.Chart) {
      window.StudentIQ.charts.classMarks?.destroy();
      window.StudentIQ.charts.classMarks = new Chart(canvas, {
        type: "bar",
        data: {
          labels: info.marks_distribution.labels,
          datasets: [{
            label: "Students",
            data: info.marks_distribution.values,
            backgroundColor: ["#c2cdfa", "#97a9f6", "#748cf0", "#8d7ce9", "#b487e5", "#aab5c7"],
            borderRadius: 6,
            maxBarThickness: 45,
          }],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { display: false },
            tooltip: { backgroundColor: "#17223a", padding: 11, cornerRadius: 8 },
          },
          scales: {
            x: { grid: { display: false }, ticks: { color: "#8792a7", font: { family: "DM Sans", size: 9 } }, border: { display: false } },
            y: { beginAtZero: true, ticks: { precision: 0, color: "#98a2b3", font: { family: "DM Sans", size: 9 } }, grid: { color: "rgba(133,148,174,.12)" }, border: { display: false } },
          },
        },
      });
    }
    if (window.lucide) window.lucide.createIcons();
  }

  window.initStudentIQAnalytics = async function initStudentIQAnalytics() {
    const banner = document.getElementById("class-analytics-banner");
    if (!banner || banner.dataset.loaded) return;
    banner.dataset.loaded = "true";
    try {
      analyticsData = await window.StudentIQ.getJson("/api/analytics");
      document.querySelectorAll("[data-class-tab]").forEach((button) => {
        button.addEventListener("click", () => renderClass(button.dataset.classTab));
      });
      renderClass(activeClass);
    } catch (error) {
      window.StudentIQ.toast(error.message || "Class analytics could not be loaded.", "error");
    }
  };
})();
