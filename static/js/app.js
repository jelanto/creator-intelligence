// Creator Intelligence — small client-side helpers
(function () {
  // Mobile sidebar toggle
  const btn = document.querySelector("[data-toggle-sidebar]");
  const sidebar = document.getElementById("sidebar");
  if (btn && sidebar) {
    btn.addEventListener("click", () => sidebar.classList.toggle("open"));
    document.addEventListener("click", (e) => {
      if (sidebar.classList.contains("open") && !sidebar.contains(e.target) && e.target !== btn) {
        sidebar.classList.remove("open");
      }
    });
  }

  // Show the loading overlay while a video is being analysed
  const form = document.querySelector("[data-loading-form]");
  const loading = document.getElementById("loading");
  if (form && loading) {
    form.addEventListener("submit", () => {
      loading.hidden = false;
      form.querySelector("button[type=submit]").disabled = true;
    });
  }

  // OTP field: digits only
  const otp = document.querySelector(".otp-input");
  if (otp) {
    otp.addEventListener("input", () => { otp.value = otp.value.replace(/\D/g, "").slice(0, 6); });
  }

  // Instant filter for the history table (the form still works without JavaScript)
  const filter = document.querySelector("[data-filter-table]");
  if (filter) {
    const table = document.getElementById(filter.dataset.filterTable);
    filter.addEventListener("input", () => {
      const q = filter.value.trim().toLowerCase();
      if (!table) return;
      table.querySelectorAll("tbody tr").forEach((tr) => {
        tr.hidden = q && !tr.textContent.toLowerCase().includes(q);
      });
    });
  }

  // Fade out flash messages after a few seconds
  document.querySelectorAll(".flash.success, .flash.info").forEach((el) => {
    setTimeout(() => { el.style.transition = "opacity .4s"; el.style.opacity = "0"; setTimeout(() => el.remove(), 400); }, 5000);
  });
})();
