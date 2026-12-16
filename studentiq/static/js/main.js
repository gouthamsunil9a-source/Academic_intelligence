(() => {
  const pageLabels = {
    dashboard: "Dashboard",
    chat: "AI Chat Assistant",
    students: "Student Records",
    analytics: "Class Analytics",
    reports: "Performance Reports",
    about: "About Project",
  };

  function updateNavigation(page) {
    document.querySelectorAll("[data-page-link]").forEach((link) => {
      const active = link.dataset.pageLink === page;
      link.classList.toggle("active", active);
      if (active) link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    });
    const breadcrumb = document.getElementById("breadcrumb-current");
    if (breadcrumb) breadcrumb.textContent = pageLabels[page] || "StudentIQ";
    document.title = `${pageLabels[page] || "StudentIQ"} · StudentIQ`;
  }

  const app = {
    charts: {},
    toast(message, type = "success") {
      const region = document.getElementById("toast-region");
      if (!region) return;
      const toast = document.createElement("div");
      toast.className = `toast${type === "error" ? " error" : ""}`;
      const icon = document.createElement("i");
      icon.dataset.lucide = type === "error" ? "circle-alert" : "circle-check";
      const text = document.createElement("span");
      text.textContent = message;
      toast.append(icon, text);
      region.append(toast);
      if (window.lucide) window.lucide.createIcons({ root: toast });
      window.setTimeout(() => {
        toast.classList.add("toast-leaving");
        window.setTimeout(() => toast.remove(), 220);
      }, 3600);
    },
    async getJson(url) {
      const response = await fetch(url, { headers: { Accept: "application/json" } });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(data.error || `Request failed (${response.status})`);
      }
      return data;
    },
    setPage(page, path, push = true) {
      document.body.dataset.page = page;
      updateNavigation(page);
      if (push) history.pushState({ page }, "", path);
      document.body.classList.remove("mobile-sidebar-open");
      window.scrollTo({ top: 0, behavior: "smooth" });
      if (window.lucide) window.lucide.createIcons();
      this.initPage(page);
    },
    async navigate(path, push = true) {
      try {
        const response = await fetch(path, {
          headers: { "X-StudentIQ-Navigation": "1" },
        });
        if (!response.ok) throw new Error(`Page request failed (${response.status})`);
        const html = await response.text();
        const pageDocument = new DOMParser().parseFromString(html, "text/html");
        const pageContent = pageDocument.getElementById("page-content");
        if (!pageContent) throw new Error("Page content was not returned.");
        const currentContent = document.getElementById("page-content");
        currentContent.innerHTML = pageContent.innerHTML;
        const page = pageDocument.body.dataset.page || "dashboard";
        this.setPage(page, path, push);
      } catch (error) {
        console.error("Page navigation failed:", error);
        window.location.assign(path);
      }
    },
    initPage(page) {
      const initializers = {
        dashboard: window.initStudentIQDashboard,
        chat: window.initStudentIQChat,
        students: window.initStudentIQStudents,
        analytics: window.initStudentIQAnalytics,
        reports: window.initStudentIQReports,
      };
      if (initializers[page]) initializers[page]();
      if (window.lucide) window.lucide.createIcons();
    },
    async updateHealth() {
      try {
        const status = await this.getJson("/api/health");
        const services = {
          ollama_connected: status.ollama_connected,
          embedding_model: status.embedding_model?.available,
          chat_model: status.chat_model?.available,
        };
        Object.entries(services).forEach(([key, available]) => {
          const row = document.querySelector(`[data-health="${key}"]`);
          if (!row) return;
          row.classList.toggle("online", Boolean(available));
          row.classList.toggle("offline", !available);
          const label = row.querySelector(".service-state");
          if (label) label.textContent = available ? "Connected" : "Offline";
        });
        const overall = document.getElementById("health-overall");
        if (overall) {
          overall.textContent = status.chat_ready ? "Ready" : "Limited";
          overall.classList.toggle("health-ready", Boolean(status.chat_ready));
        }
      } catch (error) {
        document.querySelectorAll(".service-row").forEach((row) => {
          row.classList.remove("online");
          row.classList.add("offline");
          const label = row.querySelector(".service-state");
          if (label) label.textContent = "Unavailable";
        });
        console.warn("Could not refresh service health:", error);
      }
    },
  };

  window.StudentIQ = app;

  function initializeShell() {
    updateNavigation(document.body.dataset.page || "dashboard");
    const collapsed = localStorage.getItem("studentiq-sidebar-collapsed") === "true";
    if (collapsed && window.matchMedia("(min-width: 901px)").matches) {
      document.body.classList.add("sidebar-collapsed");
    }
    const darkMode = localStorage.getItem("studentiq-dark-mode") === "true";
    document.body.classList.toggle("dark-mode", darkMode);

    document.getElementById("sidebar-collapse")?.addEventListener("click", () => {
      document.body.classList.toggle("sidebar-collapsed");
      localStorage.setItem(
        "studentiq-sidebar-collapsed",
        String(document.body.classList.contains("sidebar-collapsed")),
      );
    });
    document.getElementById("mobile-menu-button")?.addEventListener("click", () => {
      document.body.classList.add("mobile-sidebar-open");
    });
    document.getElementById("mobile-scrim")?.addEventListener("click", () => {
      document.body.classList.remove("mobile-sidebar-open");
    });
    document.getElementById("theme-toggle")?.addEventListener("click", () => {
      document.body.classList.toggle("dark-mode");
      localStorage.setItem(
        "studentiq-dark-mode",
        String(document.body.classList.contains("dark-mode")),
      );
      if (window.lucide) window.lucide.createIcons();
    });
    document.addEventListener("click", (event) => {
      const link = event.target.closest("a[data-nav]");
      if (!link || event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      const target = new URL(link.href, window.location.href);
      if (target.origin !== window.location.origin) return;
      event.preventDefault();
      app.navigate(target.pathname);
    });
    window.addEventListener("popstate", () => app.navigate(window.location.pathname, false));

    const now = new Date();
    const today = document.getElementById("today-label");
    if (today) today.textContent = new Intl.DateTimeFormat(undefined, { weekday: "short", month: "short", day: "numeric" }).format(now);
    const year = document.getElementById("footer-year");
    if (year) year.textContent = `© ${now.getFullYear()}`;

    app.updateHealth();
    window.setInterval(() => app.updateHealth(), 45000);
    app.initPage(document.body.dataset.page || "dashboard");
  }

  if (document.readyState !== "complete") {
    document.addEventListener("DOMContentLoaded", initializeShell, { once: true });
  } else {
    initializeShell();
  }
})();
