/**
 * SmartChem Lab - Global Toast Notification System
 * Displays clear, non-intrusive feedback toasts for all user actions,
 * mutations, and server error responses.
 */

(function () {
  window.__toastHistory = [];

  function escapeHtml(str) {
    if (typeof str !== "string") str = String(str ?? "");
    return str
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  function getToastContainer() {
    let container = document.getElementById("toast-container");
    if (!container) {
      container = document.createElement("div");
      container.id = "toast-container";
      container.className = "toast-container";
      container.setAttribute("aria-live", "polite");
      document.body.appendChild(container);
    }
    return container;
  }

  function showToast(message, type = "info", duration = 4000) {
    try {
      window.__toastHistory.push({ message, type, time: Date.now() });
    } catch (e) {}

    const container = getToastContainer();

    const toast = document.createElement("div");
    toast.className = `toast toast-${type}`;

    let iconName = "info";
    if (type === "success") iconName = "check-circle-2";
    else if (type === "error") iconName = "alert-octagon";
    else if (type === "warning") iconName = "alert-triangle";

    toast.innerHTML = `
      <div class="toast-icon">
        <i data-lucide="${iconName}" style="width: 18px; height: 18px;"></i>
      </div>
      <div class="toast-content">
        <div class="toast-message">${escapeHtml(message)}</div>
      </div>
      <button class="toast-close" title="Dismiss" type="button">
        <i data-lucide="x" style="width: 14px; height: 14px;"></i>
      </button>
    `;

    const closeBtn = toast.querySelector(".toast-close");
    if (closeBtn) {
      closeBtn.addEventListener("click", () => {
        dismissToast(toast);
      });
    }

    container.appendChild(toast);

    if (window.lucide && typeof window.lucide.createIcons === "function") {
      window.lucide.createIcons();
    }

    if (duration > 0) {
      setTimeout(() => {
        dismissToast(toast);
      }, duration);
    }

    return toast;
  }

  function dismissToast(toast) {
    if (!toast || !toast.parentElement) return;
    toast.classList.add("toast-hiding");
    setTimeout(() => {
      if (toast.parentElement) {
        toast.remove();
      }
    }, 250);
  }

  window.showToast = showToast;
})();
