/**
 * SmartChem Lab - Dashboard Module
 * Manages overview stats, live sensor widgets, Chart.js trend chart, and safety summary.
 * Connects to live backend telemetry and digital twin streams without hard-coded fake data.
 */

const DashboardModule = (() => {
  let chartInstance = null;
  let pollInterval = null;
  let sensorData = [];
  let cachedRunningExps = [];
  let cachedActiveScada = [];

  function initChart() {
    const canvas = document.getElementById("dashboard-sensor-chart");
    if (!canvas) return;

    if (chartInstance) {
      chartInstance.destroy();
      chartInstance = null;
    }

    if (typeof Chart === "undefined") {
      console.warn("Chart.js not loaded yet.");
      return;
    }

    const ctx = canvas.getContext("2d");
    const gradient = ctx.createLinearGradient(0, 0, 0, 230);
    gradient.addColorStop(0, "rgba(37, 99, 235, 0.25)");
    gradient.addColorStop(1, "rgba(37, 99, 235, 0.0)");

    const labels = sensorData.length > 0 ? sensorData.map((d) => d.time) : [];
    const temps = sensorData.length > 0 ? sensorData.map((d) => d.temperature) : [];

    chartInstance = new Chart(ctx, {
      type: "line",
      data: {
        labels: labels,
        datasets: [
          {
            label: "Temperature (°C)",
            data: temps,
            borderColor: "#2563eb",
            backgroundColor: gradient,
            borderWidth: 2,
            fill: true,
            tension: 0.35,
            pointBackgroundColor: "#2563eb",
            pointRadius: 3,
            pointHoverRadius: 6
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: {
            backgroundColor: "#111827",
            titleFont: { size: 11, family: "Inter, sans-serif" },
            bodyFont: { size: 11, family: "Inter, sans-serif" },
            padding: 8,
            cornerRadius: 6,
            displayColors: false,
            callbacks: {
              label: (context) => `Temperature: ${context.parsed.y} °C`
            }
          }
        },
        scales: {
          x: {
            grid: {
              color: "#edf0f4",
              tickLength: 6
            },
            ticks: {
              color: "#98a2b3",
              font: { size: 10, family: "Inter, sans-serif" }
            }
          },
          y: {
            grid: {
              color: "#edf0f4"
            },
            ticks: {
              color: "#98a2b3",
              font: { size: 10, family: "Inter, sans-serif" }
            },
            suggestedMin: 18,
            suggestedMax: 35
          }
        }
      }
    });
  }

  function updateSensors(temp, humidity, gas, pressure, badges) {
    if (temp !== undefined) {
      const el = document.getElementById("dash-sensor-temp");
      if (el) el.textContent = temp;
    }
    if (humidity !== undefined) {
      const el = document.getElementById("dash-sensor-humidity");
      if (el) el.textContent = humidity;
    }
    if (gas !== undefined) {
      const el = document.getElementById("dash-sensor-gas");
      if (el) el.textContent = gas;
    }
    if (pressure !== undefined) {
      const el = document.getElementById("dash-sensor-pressure");
      if (el) el.textContent = pressure;
    }

    if (badges) {
      const cards = document.querySelectorAll(".sensor-card");
      if (cards.length >= 4) {
        if (badges.temp) {
          const b = cards[0].querySelector(".safe-badge");
          if (b) {
            b.textContent = badges.temp;
            b.className = `safe-badge ${badges.temp.toLowerCase()}`;
          }
        }
        if (badges.humidity) {
          const b = cards[1].querySelector(".safe-badge");
          if (b) {
            b.textContent = badges.humidity;
            b.className = `safe-badge ${badges.humidity.toLowerCase()}`;
          }
        }
        if (badges.gas) {
          const b = cards[2].querySelector(".safe-badge");
          if (b) {
            b.textContent = badges.gas;
            b.className = `safe-badge ${badges.gas.toLowerCase()}`;
          }
        }
        if (badges.pressure) {
          const b = cards[3].querySelector(".safe-badge");
          if (b) {
            b.textContent = badges.pressure;
            b.className = `safe-badge ${badges.pressure.toLowerCase()}`;
          }
        }
      }
    }
  }

  async function fetchLiveDashboard() {
    if (!window.SmartChemAPI) return;

    try {
      // 1. Fetch live primary sensors (aggregated across all stations)
      const sensors = await window.SmartChemAPI.laboratory.getSensors();
      const badges = {};
      if (Array.isArray(sensors)) {
        sensors.forEach((s) => {
          if (s.title === "Temperature") {
            updateSensors(s.value, undefined, undefined, undefined, null);
            badges.temp = s.state;
          }
          if (s.title === "Humidity") {
            updateSensors(undefined, s.value, undefined, undefined, null);
            badges.humidity = s.state;
          }
          if (s.title === "Gas Concentration") {
            updateSensors(undefined, undefined, s.value, undefined, null);
            badges.gas = s.state;
          }
          if (s.title === "Pressure") {
            updateSensors(undefined, undefined, undefined, s.value, null);
            badges.pressure = s.state;
          }
        });
        updateSensors(undefined, undefined, undefined, undefined, badges);
      }

      // 2. Fetch sensor telemetry history for Chart.js
      const history = await window.SmartChemAPI.laboratory.getSensorHistory();
      if (Array.isArray(history)) {
        sensorData = history;
        if (chartInstance) {
          if (sensorData.length > 0) {
            chartInstance.data.labels = sensorData.map((d) => d.time);
            chartInstance.data.datasets[0].data = sensorData.map((d) => d.temperature);
          } else {
            chartInstance.data.labels = [];
            chartInstance.data.datasets[0].data = [];
          }
          chartInstance.update();
        }
      }

      // 3. Update overview stats: experiments, equipment, predictions, alerts
      const expFetcher = (window.SmartChemAPI.experiment?.getAll || window.SmartChemAPI.experiments?.list || window.SmartChemAPI.experiment?.list);
      const equipFetcher = (window.SmartChemAPI.equipment?.getAll || window.SmartChemAPI.equipment?.list);
      const predFetcher = (window.SmartChemAPI.prediction?.getHistory || window.SmartChemAPI.predictions?.list || window.SmartChemAPI.prediction?.list);
      const alertFetcher = (window.SmartChemAPI.alerts?.getAll || window.SmartChemAPI.alerts?.list);

      const [exps, equips, preds, activeAlerts, scadaState] = await Promise.all([
        expFetcher ? expFetcher.call(window.SmartChemAPI.experiment || window.SmartChemAPI.experiments).catch(() => []) : [],
        equipFetcher ? equipFetcher.call(window.SmartChemAPI.equipment).catch(() => []) : [],
        predFetcher ? predFetcher.call(window.SmartChemAPI.prediction || window.SmartChemAPI.predictions, { limit: 100 }).catch(() => []) : [],
        alertFetcher ? alertFetcher.call(window.SmartChemAPI.alerts, { status: "Active" }).catch(() => []) : [],
        fetch("/api/simulator/scada/state").then((r) => (r.ok ? r.json() : null)).catch(() => null)
      ]);

      // Active / Running experiments + Live SCADA reactions (case-insensitive)
      const runningExps = exps.filter((e) => String(e.status || "").toLowerCase() === "running");
      const completedExps = exps.filter((e) => String(e.status || "").toLowerCase() === "completed");
      const activeScadaList = scadaState && scadaState.stations
        ? Object.values(scadaState.stations).filter((s) => s.active)
        : [];
      cachedRunningExps = runningExps;
      cachedActiveScada = activeScadaList;
      const activeScada = activeScadaList.length;
      const totalLive = runningExps.length + activeScada;

      const elActiveExp = document.getElementById("dash-stat-active-exp");
      const elActiveExpSub = document.getElementById("dash-stat-active-exp-sub");
      if (elActiveExp) elActiveExp.textContent = String(totalLive).padStart(2, "0");
      if (elActiveExpSub) {
        elActiveExpSub.textContent = activeScada > 0
          ? `${runningExps.length} exp · ${activeScada} SCADA · Click to manage`
          : `${runningExps.length} running · Click to manage`;
      }

      const modal = document.getElementById("active-experiments-modal");
      if (modal && modal.style.display === "flex") {
        renderActiveExperimentsModal();
      }

      const elCompExp = document.getElementById("dash-stat-completed-exp");
      if (elCompExp) elCompExp.textContent = String(completedExps.length);

      // AI Predictions Average Confidence
      const elAiPred = document.getElementById("dash-stat-ai-predictions");
      if (elAiPred) {
        if (preds.length > 0) {
          const avgConf = preds.reduce((acc, p) => acc + (p.confidence || 0.85), 0) / preds.length;
          elAiPred.textContent = `${(avgConf * 100).toFixed(1)}%`;
        } else {
          elAiPred.textContent = "--";
        }
      }

      // Equipment Health Average
      const elEquipHealth = document.getElementById("dash-stat-equipment-health");
      if (elEquipHealth && equips.length > 0) {
        const avgHealth = Math.round(equips.reduce((acc, eq) => acc + (eq.health_score || 100), 0) / equips.length);
        elEquipHealth.textContent = `${avgHealth}%`;
      }

      // Safety Overview Section
      const critAlerts = activeAlerts.filter((a) => a.severity === "CRITICAL").length;
      const warnAlerts = activeAlerts.filter((a) => a.severity === "WARNING").length;
      const totalActiveAlerts = activeAlerts.length;

      const elSafetyScore = document.getElementById("dash-safety-score");
      const elSafetyTitle = document.getElementById("dash-safety-title");
      const elSafetyDesc = document.getElementById("dash-safety-desc");
      const elSafetyAlertsCount = document.getElementById("dash-safety-alerts-count");

      const safetyScore = Math.max(10, 100 - (critAlerts * 25) - (warnAlerts * 10));
      if (elSafetyScore) elSafetyScore.textContent = String(safetyScore);
      if (elSafetyAlertsCount) elSafetyAlertsCount.textContent = String(totalActiveAlerts).padStart(2, "0");

      if (elSafetyTitle && elSafetyDesc) {
        if (critAlerts > 0) {
          elSafetyTitle.textContent = "Critical Hazard";
          elSafetyDesc.textContent = `${critAlerts} critical alert(s) require immediate laboratory intervention.`;
        } else if (warnAlerts > 0) {
          elSafetyTitle.textContent = "Caution";
          elSafetyDesc.textContent = `${warnAlerts} advisory alert(s) require engineering attention.`;
        } else {
          elSafetyTitle.textContent = "Optimal";
          elSafetyDesc.textContent = "Laboratory is operating safely within nominal bounds.";
        }
      }

      // Safety list indicators
      const gasDot = document.getElementById("dash-safety-gas-dot");
      const gasStatus = document.getElementById("dash-safety-gas-status");
      if (badges.gas) {
        if (gasStatus) gasStatus.textContent = badges.gas;
        if (gasDot) gasDot.className = `status-dot ${badges.gas === 'Safe' ? 'online' : (badges.gas === 'Warning' ? 'warning' : 'critical')}`;
      }

      const tempDot = document.getElementById("dash-safety-temp-dot");
      const tempStatus = document.getElementById("dash-safety-temp-status");
      if (badges.temp) {
        if (tempStatus) tempStatus.textContent = badges.temp;
        if (tempDot) tempDot.className = `status-dot ${badges.temp === 'Normal' ? 'online' : 'critical'}`;
      }

      const equipDot = document.getElementById("dash-safety-equip-dot");
      const equipStatus = document.getElementById("dash-safety-equip-status");
      if (equips.length > 0) {
        const hasUnhealthy = equips.some((eq) => eq.health_score < 70);
        if (equipStatus) equipStatus.textContent = hasUnhealthy ? "Attention" : "Healthy";
        if (equipDot) equipDot.className = `status-dot ${hasUnhealthy ? 'warning' : 'online'}`;
      }

      const alertsDot = document.getElementById("dash-safety-alerts-dot");
      if (alertsDot) {
        alertsDot.className = `status-dot ${totalActiveAlerts === 0 ? 'online' : (critAlerts > 0 ? 'critical' : 'warning')}`;
      }

    } catch (e) {
      console.warn("[Dashboard] Live polling notice:", e);
    }
  }

  function renderActiveExperimentsModal() {
    const body = document.getElementById("active-exp-modal-body");
    if (!body) return;
    const rows = [];

    cachedRunningExps.forEach((exp) => {
      rows.push(`
        <div style="display:flex; justify-content:space-between; align-items:center; gap:12px; padding:12px; border:1px solid var(--border); border-radius:10px; margin-bottom:10px;">
          <div>
            <div style="display:flex; align-items:center; gap:8px; margin-bottom:4px;">
              <span class="status-pill online" style="font-size:10px;">Batch Experiment</span>
              <strong>${exp.equipment_id}</strong>
              <span style="color:var(--text-muted); font-size:12px;">${exp.id}</span>
            </div>
            <div style="font-size:13px; font-weight:600;">${exp.title || exp.reaction_category}</div>
            <div style="font-size:11px; color:var(--text-muted);">Temp: ${exp.temperature_setpoint_degC} °C · Progress: ${exp.progress_pct ?? 0}%</div>
          </div>
          <button type="button" class="outline-button" style="border-color:#ef4444; color:#b91c1c; padding:6px 12px; font-size:12px;"
            onclick="window.DashboardModule.terminateExperiment('${exp.id}')">Stop &amp; Delete</button>
        </div>
      `);
    });

    cachedActiveScada.forEach((st) => {
      rows.push(`
        <div style="display:flex; justify-content:space-between; align-items:center; gap:12px; padding:12px; border:1px solid var(--border); border-radius:10px; margin-bottom:10px;">
          <div>
            <div style="display:flex; align-items:center; gap:8px; margin-bottom:4px;">
              <span class="status-pill" style="font-size:10px; background:#e0f2fe; color:#0369a1;">Live SCADA</span>
              <strong>${st.equipment_id}</strong>
              ${st.interlock_tripped ? `<span class="status-pill danger" style="font-size:10px;">INTERLOCK TRIPPED</span>` : ""}
            </div>
            <div style="font-size:13px; font-weight:600;">${st.reaction_name}</div>
            <div style="font-size:11px; color:var(--text-muted);">Temp: ${st.live_temp_C} °C · pH: ${st.live_pH ?? "N/A"} · Conv: ${st.conversion_pct}%</div>
          </div>
          <button type="button" class="outline-button" style="border-color:#ef4444; color:#b91c1c; padding:6px 12px; font-size:12px;"
            onclick="window.DashboardModule.terminateScada('${st.equipment_id}')">Stop / Remove</button>
        </div>
      `);
    });

    if (rows.length === 0) {
      body.innerHTML = `<div style="text-align:center; padding:32px; color:var(--text-muted); font-size:13px;">No experiments or SCADA reactions are currently running. All 8 lab stations are free.</div>`;
    } else {
      body.innerHTML = rows.join("");
    }
  }

  function openActiveExperimentsModal() {
    const modal = document.getElementById("active-experiments-modal");
    if (!modal) return;
    modal.style.display = "flex";
    fetchLiveDashboard().then(renderActiveExperimentsModal);
  }

  function closeActiveExperimentsModal() {
    const modal = document.getElementById("active-experiments-modal");
    if (modal) modal.style.display = "none";
  }

  async function terminateExperiment(expId) {
    try {
      const token = localStorage.getItem("smartchem_token");
      if (!token) {
        if (window.showToast) window.showToast("Sign in (admin/chemist) to stop & delete batch experiments.", "warning");
        return;
      }
      await fetch(`/api/experiments/${expId}/halt`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` }
      });
      const delRes = await fetch(`/api/experiments/${expId}`, {
        method: "DELETE",
        headers: { Authorization: `Bearer ${token}` }
      });
      if (!delRes.ok) {
        const err = await delRes.json().catch(() => ({}));
        throw new Error(err.detail || "Failed to delete experiment");
      }
      if (window.showToast) window.showToast(`Stopped & deleted experiment ${expId}.`, "success");
      await fetchLiveDashboard();
      renderActiveExperimentsModal();
    } catch (e) {
      if (window.showToast) window.showToast(e.message, "error");
    }
  }

  async function terminateScada(equipmentId) {
    try {
      const res = await fetch(`/api/simulator/scada/${equipmentId}/stop`, { method: "POST" });
      if (!res.ok) throw new Error("Failed to stop SCADA reaction");
      if (window.showToast) window.showToast(`Stopped Live SCADA reaction on ${equipmentId}.`, "success");
      await fetchLiveDashboard();
      renderActiveExperimentsModal();
    } catch (e) {
      if (window.showToast) window.showToast(e.message, "error");
    }
  }

  function init() {
    initChart();
    fetchLiveDashboard();

    if (!pollInterval) {
      pollInterval = setInterval(fetchLiveDashboard, 3000);
    }

    document.getElementById("dash-card-active-exp")?.addEventListener("click", openActiveExperimentsModal);
    document.getElementById("active-exp-modal-close")?.addEventListener("click", closeActiveExperimentsModal);
    document.getElementById("active-exp-modal-close-btn")?.addEventListener("click", closeActiveExperimentsModal);

    const viewAlertsBtn = document.getElementById("dash-view-alerts-btn");
    if (viewAlertsBtn) {
      viewAlertsBtn.addEventListener("click", () => {
        if (typeof window.showPage === "function") {
          window.showPage("alerts");
        }
      });
    }
  }

  return {
    init,
    initChart,
    updateSensors,
    fetchLiveDashboard,
    terminateExperiment,
    terminateScada
  };
})();

window.DashboardModule = DashboardModule;
