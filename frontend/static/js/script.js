(function () {
  const errorBox = document.getElementById("app-error");

  function showError(message) {
    if (!errorBox) return;
    errorBox.textContent = message;
    errorBox.hidden = false;
  }

  async function getJson(url) {
    const response = await fetch(url, { headers: { Accept: "application/json" } });
    const body = await response.json();
    if (!response.ok) {
      throw new Error(body.error || `Request failed (${response.status})`);
    }
    return body;
  }

  function formatNumber(value, digits) {
    const number = Number(value);
    if (!Number.isFinite(number)) return "--";
    return number.toLocaleString(undefined, {
      minimumFractionDigits: digits === undefined ? 2 : digits,
      maximumFractionDigits: digits === undefined ? 2 : digits
    });
  }

  function setText(id, value) {
    const node = document.getElementById(id);
    if (node) node.textContent = value;
  }

  function formatTimestamp(value) {
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? String(value) : date.toLocaleString();
  }

  window.EnergyApp = {
    getJson,
    formatNumber,
    formatTimestamp,
    setText,
    showError
  };

  document.addEventListener("DOMContentLoaded", function () {
    const sidebar = document.getElementById("sidebar");
    const toggle = document.getElementById("menu-toggle");
    const scrim = document.getElementById("sidebar-scrim");
    if (!sidebar || !toggle || !scrim) return;

    function closeMenu() {
      sidebar.classList.remove("open");
      scrim.classList.remove("visible");
      scrim.hidden = true;
      toggle.setAttribute("aria-expanded", "false");
    }

    toggle.addEventListener("click", function () {
      const isOpen = sidebar.classList.toggle("open");
      scrim.hidden = !isOpen;
      scrim.classList.toggle("visible", isOpen);
      toggle.setAttribute("aria-expanded", String(isOpen));
    });
    scrim.addEventListener("click", closeMenu);
    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape") closeMenu();
    });
  });
})();
