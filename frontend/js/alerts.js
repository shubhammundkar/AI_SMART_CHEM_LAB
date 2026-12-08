/**
 * SmartChem Lab - Safety Alerts Module
 * Manages active safety alerts, acknowledging/dismissing alerts, and real-time badge counts.
 * Synchronized with the FastAPI Safety Monitoring Engine and MySQL alerts table.
 */

const AlertsModule = (() => {
  let alerts = [];
  let currentFilter = "All";
  let pollInterval = null;

  function getActiveCount() {
    return alerts.filter((a) => a.status === "Active").length;
  }

  function updateCounts() {
    const activeCount = getActiveCount();
    const headingCountEl = document.getElementById("alerts-active-count");
    const topbarBadgeEl = document.getElementById("topbar-alert-badge");
    const highCountEl = document.getElementById("alert-high-count");
    const medCountEl = document.getElementById("alert-med-count");
    const lowCountEl = document.getElementById("alert-low-count");

    if (headingCountEl) headingCountEl.textContent = `${activeCount} active alerts`;
    if (topbarBadgeEl) {
      topbarBadgeEl.textContent = activeCount;
      topbarBadgeEl.style.display = activeCount > 0 ? "grid" : "none";
    }

    if (highCountEl) highCountEl.textContent = alerts.filter((a) => a.severity.toLowerCase() === "high" || a.severity.toLowerCase() === "critical").length;
    if (medCountEl) medCountEl.textContent = alerts.filter((a) => a.severity.toLowerCase() === "medium" || a.severity.toLowerCase() === "warning").length;
    if (lowCountEl) lowCountEl.textContent = alerts.filter((a) => a.severity.toLowerCase() === "low" || a.severity.toLowerCase() === "info").length;
  }

  async function loadAlerts() {
    if (!window.SmartChemAPI) return;
    try {
      const data = await window.SmartChemAPI.alerts.getAll();
      if (Array.isArray(data)) {
        alerts = data.map((a) => ({
          id: a.id,
          severity: a.severity === "CRITICAL" ? "High" : (a.severity === "WARNING" ? "Medium" : "Low"),
          title: a.category || "Safety Alert",
          description: a.message || "",
          source: a.equipment_id || "Lab Zone A",
          time: a.created_at ? new Date(a.created_at.endsWith("Z") ? a.created_at : a.created_at + "Z").toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "Recently",
          status: a.status || "Active"
        }));
        renderAlerts();
      }
    } catch (e) {
      console.warn("[AlertsModule] Could not fetch alerts:", e.message);
    }
  }

  function renderAlerts() {
    const container = document.getElementById("alerts-list-container");
    if (!container) return;

    const filtered = currentFilter === "All"
      ? alerts
      : alerts.filter((a) => a.severity.toLowerCase() === currentFilter.toLowerCase());

    if (filtered.length === 0) {
      container.innerHTML = `
        <div class="empty-state">
          <i data-lucide="check-circle-2" style="width: 32px; height: 32px;"></i>
          <h3>No data yet</h3>
          <p>No safety alerts recorded for the selected filter.</p>
        </div>
      `;
      if (window.lucide) window.lucide.createIcons();
      updateCounts();
      return;
    }

    container.innerHTML = filtered
      .map((alert) => {
        const sevClass = alert.severity.toLowerCase();
        const isAck = alert.status === "Acknowledged";
        const iconName =
          alert.severity === "High"
            ? "alert-octagon"
            : alert.severity === "Medium"
            ? "alert-triangle"
            : "bell";

        return `
          <div class="alert-item ${sevClass} ${isAck ? "acknowledged" : ""}" data-id="${alert.id}">
            <div class="alert-icon ${sevClass}">
              <i data-lucide="${iconName}" style="width: 20px; height: 20px;"></i>
            </div>

            <div class="alert-content">
              <div class="alert-title-row">
                <h4>${alert.title}</h4>
                <span class="severity-label ${sevClass}">${alert.severity}</span>
              </div>

              <p>${alert.description}</p>

              <div class="alert-meta">
                <span>
                  <i data-lucide="wind" style="width: 14px; height: 14px;"></i>
                  ${alert.source}
                </span>

                <span>
                  <i data-lucide="clock-3" style="width: 14px; height: 14px;"></i>
                  ${alert.time}
                </span>

                <span>${alert.status}</span>
              </div>
            </div>

            <div class="alert-actions">
              ${
                !isAck
                  ? `
                <button class="acknowledge-button" data-ack="${alert.id}" title="Acknowledge">
                  <i data-lucide="check" style="width: 17px; height: 17px;"></i>
                </button>
              `
                  : ""
              }

              <button class="dismiss-button" data-dismiss="${alert.id}" title="Dismiss">
                <i data-lucide="x" style="width: 17px; height: 17px;"></i>
              </button>
            </div>
          </div>
        `;
      })
      .join("");

    container.querySelectorAll("[data-ack]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const id = btn.getAttribute("data-ack");
        acknowledgeAlert(id);
      });
    });

    container.querySelectorAll("[data-dismiss]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const id = btn.getAttribute("data-dismiss");
        dismissAlert(id);
      });
    });

    if (window.lucide) window.lucide.createIcons();
    updateCounts();
  }

  async function acknowledgeAlert(id) {
    if (!window.SmartChemAPI) {
      if (window.showToast) window.showToast("API service unavailable.", "error");
      return;
    }
    try {
      await window.SmartChemAPI.alerts.acknowledge(id);
      if (window.showToast) window.showToast("Alert acknowledged successfully.", "success");
      await loadAlerts();
    } catch (err) {
      if (window.showToast) window.showToast(err.message || "Failed to acknowledge alert.", "error");
    }
  }

  async function dismissAlert(id) {
    if (!window.SmartChemAPI) {
      if (window.showToast) window.showToast("API service unavailable.", "error");
      return;
    }
    try {
      await window.SmartChemAPI.alerts.dismiss(id);
      if (window.showToast) window.showToast("Alert dismissed successfully.", "success");
      await loadAlerts();
    } catch (err) {
      if (window.showToast) window.showToast(err.message || "Failed to dismiss alert.", "error");
    }
  }

  function addAlert(alertData) {
    loadAlerts();
  }

  function init() {
    document.querySelectorAll(".alert-tab").forEach((tab) => {
      tab.addEventListener("click", () => {
        document.querySelectorAll(".alert-tab").forEach((t) => t.classList.remove("active"));
        tab.classList.add("active");
        currentFilter = tab.getAttribute("data-filter") || "All";
        renderAlerts();
      });
    });

    renderAlerts();
    loadAlerts();

    if (!pollInterval) {
      pollInterval = setInterval(loadAlerts, 3000);
    }
  }

  return {
    init,
    acknowledgeAlert,
    dismissAlert,
    addAlert,
    getActiveCount,
    loadAlerts
  };
})();

window.AlertsModule = AlertsModule;
