(() => {
  const pageSize = 8;
  let allStudents = [];
  let columns = [];
  let currentPage = 1;

  function normalized(value) {
    return String(value || "").toLowerCase().replace(/[^a-z0-9]/g, "");
  }

  function findColumn(aliases) {
    return columns.find((column) => aliases.includes(normalized(column)));
  }

  function activeColumns() {
    const nameColumn = findColumn(["name", "studentname", "fullname", "studentfullname", "nameofstudent"]);
    const rollColumn = findColumn(["rollno", "rollnumber", "id", "studentid"]);
    const marksColumn = findColumn(["marks", "mark", "score", "totalscore"]);
    const otherColumns = columns.filter((column) => ![nameColumn, rollColumn, marksColumn].includes(column));
    return { nameColumn, rollColumn, marksColumn, otherColumns };
  }

  function filteredStudents() {
    const query = (document.getElementById("student-search")?.value || "").trim().toLowerCase();
    const selectedClass = document.getElementById("class-filter")?.value || "all";
    const sort = document.getElementById("sort-students")?.value || "name";
    const rows = allStudents.filter((student) => {
      if (selectedClass !== "all" && student.class_name !== selectedClass) return false;
      if (!query) return true;
      const searchable = [
        student.name,
        student.class_name,
        ...Object.values(student.fields || {}),
      ].join(" ").toLowerCase();
      return searchable.includes(query);
    });
    if (sort === "marks-desc") {
      rows.sort((a, b) => (b.marks ?? -Infinity) - (a.marks ?? -Infinity) || a.name.localeCompare(b.name));
    } else if (sort === "marks-asc") {
      rows.sort((a, b) => (a.marks ?? Infinity) - (b.marks ?? Infinity) || a.name.localeCompare(b.name));
    } else {
      rows.sort((a, b) => a.name.localeCompare(b.name));
    }
    return rows;
  }

  function appendCell(row, value, className = "") {
    const cell = document.createElement("td");
    if (className) cell.className = className;
    cell.textContent = value == null || value === "" ? "—" : String(value);
    row.append(cell);
    return cell;
  }

  function renderTable() {
    const head = document.getElementById("students-head");
    const body = document.getElementById("students-body");
    if (!head || !body) return;
    const { nameColumn, rollColumn, marksColumn, otherColumns } = activeColumns();
    const visibleColumns = [
      ...(nameColumn ? ["Name"] : []),
      ...(rollColumn ? ["Roll No"] : []),
      "Class",
      ...(marksColumn ? ["Marks"] : []),
      ...otherColumns,
    ];
    const header = document.createElement("tr");
    visibleColumns.forEach((column) => {
      const cell = document.createElement("th");
      cell.scope = "col";
      cell.textContent = column;
      header.append(cell);
    });
    head.replaceChildren(header);

    const students = filteredStudents();
    const pages = Math.max(1, Math.ceil(students.length / pageSize));
    currentPage = Math.min(currentPage, pages);
    const first = (currentPage - 1) * pageSize;
    const visible = students.slice(first, first + pageSize);
    body.replaceChildren();

    visible.forEach((student) => {
      const row = document.createElement("tr");
      if (nameColumn) {
        const cell = document.createElement("td");
        const wrapper = document.createElement("div");
        wrapper.className = "student-cell";
        const initial = document.createElement("span");
        initial.className = "student-initial";
        initial.textContent = student.name.trim().charAt(0).toUpperCase() || "?";
        const name = document.createElement("span");
        name.textContent = student.name;
        wrapper.append(initial, name);
        cell.append(wrapper);
        row.append(cell);
      }
      if (rollColumn) appendCell(row, student.roll_no);
      const classCell = appendCell(row, student.class_name);
      const badge = document.createElement("span");
      badge.className = `class-badge${student.class_name === "Class B" ? " class-b" : ""}`;
      badge.textContent = student.class_name;
      classCell.replaceChildren(badge);
      if (marksColumn) {
        const markCell = document.createElement("td");
        if (student.marks == null) {
          markCell.textContent = "Unavailable";
        } else {
          const value = document.createElement("span");
          value.className = "mark-value";
          value.textContent = Number(student.marks).toLocaleString(undefined, { maximumFractionDigits: 2 });
          const meter = document.createElement("span");
          meter.className = "mark-meter";
          const fill = document.createElement("span");
          fill.style.width = `${Math.max(0, Math.min(100, Number(student.marks)))}%`;
          meter.append(fill);
          markCell.append(value, meter);
        }
        row.append(markCell);
      }
      otherColumns.forEach((column) => appendCell(row, student.fields?.[column]));
      body.append(row);
    });

    const empty = document.getElementById("students-empty");
    const table = document.getElementById("students-table");
    empty?.classList.toggle("hidden", students.length > 0);
    table?.classList.toggle("hidden", students.length === 0);
    const count = document.getElementById("records-count");
    if (count) count.textContent = `${students.length} student${students.length === 1 ? "" : "s"}${students.length !== allStudents.length ? " shown" : ""}`;
    const summary = document.getElementById("page-summary");
    if (summary) {
      summary.textContent = students.length
        ? `Showing ${first + 1}–${Math.min(first + pageSize, students.length)} of ${students.length}`
        : "No records to display";
    }
    const pageNumber = document.getElementById("page-number");
    if (pageNumber) pageNumber.textContent = `${currentPage} / ${pages}`;
    const previous = document.getElementById("previous-page");
    const next = document.getElementById("next-page");
    if (previous) previous.disabled = currentPage <= 1;
    if (next) next.disabled = currentPage >= pages;
  }

  window.initStudentIQStudents = async function initStudentIQStudents() {
    const table = document.getElementById("students-table");
    if (!table || table.dataset.loaded) return;
    table.dataset.loaded = "true";
    try {
      const response = await window.StudentIQ.getJson("/api/students");
      allStudents = response.students || [];
      columns = response.columns || [];
      document.getElementById("student-search")?.addEventListener("input", () => {
        currentPage = 1;
        renderTable();
      });
      document.getElementById("class-filter")?.addEventListener("change", () => {
        currentPage = 1;
        renderTable();
      });
      document.getElementById("sort-students")?.addEventListener("change", () => {
        currentPage = 1;
        renderTable();
      });
      document.getElementById("previous-page")?.addEventListener("click", () => {
        currentPage = Math.max(1, currentPage - 1);
        renderTable();
      });
      document.getElementById("next-page")?.addEventListener("click", () => {
        currentPage += 1;
        renderTable();
      });
      renderTable();
      if (window.lucide) window.lucide.createIcons();
    } catch (error) {
      window.StudentIQ.toast(error.message || "Student records could not be loaded.", "error");
      const count = document.getElementById("records-count");
      if (count) count.textContent = "Records unavailable";
    }
  };
})();
