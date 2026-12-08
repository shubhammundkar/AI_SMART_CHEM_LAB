/**
 * SmartChem Lab - Live SCADA / DCS Control Room
 * Real-time interactive reactor control room with AUTO (PID) vs MANUAL mode,
 * cooling/heating valves, feed pump, agitator RPM, vent valve, SIS interlocks,
 * and live 2-second rolling telemetry charts.
 */
window.ScadaModule = (function () {
  let scadaChart = null;
  let reactionsList = [];
  let stationsMap = {};
  let pollTimer = null;

  function getSelectedEquipment() {
    return document.getElementById("scada-eq-select")?.value || "EQ-LAB-01";
  }

  async function fetchState() {
    try {
      const res = await fetch("/api/simulator/scada/state");
      if (!res.ok) return;
      const data = await res.json();
      stationsMap = data.stations || {};

      if (reactionsList.length === 0 && Array.isArray(data.reactions)) {
        reactionsList = data.reactions;
        populateReactionDropdown();
      }
      renderStation();
    } catch (e) {
      // silent poll error
    }
  }

  function populateReactionDropdown() {
    const sel = document.getElementById("scada-rxn-select");
    if (!sel) return;
    sel.innerHTML = reactionsList.map((r) =>
      `<option value="${r.key}">${r.name} (${r.opt_temp_C}°C${r.target_ph != null ? `, pH ${r.target_ph}` : ", Non-Aqueous"})</option>`
    ).join("");
    onReactionSelectChange();
  }

  function onReactionSelectChange() {
    const key = document.getElementById("scada-rxn-select")?.value;
    const rxn = reactionsList.find((r) => r.key === key);
    if (!rxn) return;
    const tempEl = document.getElementById("scada-init-temp");
    const phEl = document.getElementById("scada-init-ph");
    if (tempEl) tempEl.value = rxn.opt_temp_C;
    if (phEl) {
      if (rxn.target_ph != null) {
        phEl.disabled = false;
        phEl.value = rxn.target_ph;
      } else {
        phEl.disabled = true;
        phEl.value = "";
      }
    }
  }

  async function startLiveReaction() {
    const eq = getSelectedEquipment();
    const key = document.getElementById("scada-rxn-select")?.value;
    const initTemp = parseFloat(document.getElementById("scada-init-temp")?.value || "25");
    const phEl = document.getElementById("scada-init-ph");
    const initPh = (phEl && !phEl.disabled && phEl.value !== "") ? parseFloat(phEl.value) : null;
    const initPress = parseFloat(document.getElementById("scada-init-press")?.value || "1.01");

    try {
      const res = await fetch(`/api/simulator/scada/${eq}/start`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          reaction_key: key,
          initial_temp_C: initTemp,
          initial_ph: initPh,
          initial_pressure_bar: initPress,
          mode: "AUTO"
        })
      });
      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.detail || "Failed to start SCADA reaction");
      }
      if (window.showToast) window.showToast(`Live SCADA reaction started on ${eq}`, "success");
      await fetchState();
    } catch (e) {
      if (window.showToast) window.showToast(e.message, "error");
    }
  }

  async function stopLiveReaction() {
    const eq = getSelectedEquipment();
    try {
      await fetch(`/api/simulator/scada/${eq}/stop`, { method: "POST" });
      if (window.showToast) window.showToast(`Emergency Quench executed on ${eq}`, "warning");
      await fetchState();
    } catch (e) {}
  }

  async function sendControlUpdate(patch) {
    const eq = getSelectedEquipment();
    try {
      const res = await fetch(`/api/simulator/scada/${eq}/controls`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(patch)
      });
      if (res.ok) {
        stationsMap[eq] = await res.json();
        renderStation();
      }
    } catch (e) {}
  }

  function renderStation() {
    const eq = getSelectedEquipment();
    const st = stationsMap[eq];
    if (!st) return;

    document.getElementById("scada-rxn-title").textContent = st.active ? st.reaction_name : `${eq} — Idle`;
    document.getElementById("scada-rxn-eq").textContent = st.equation || "Select a reaction and click Start Live Reaction";

    const statePill = document.getElementById("scada-status-pill");
    statePill.textContent = st.active ? "LIVE RUNNING" : "IDLE";
    statePill.style.background = st.active ? "#dcfce7" : "#e2e8f0";
    statePill.style.color = st.active ? "#166534" : "#475569";

    // Interlock banner
    const tripBanner = document.getElementById("scada-interlock-banner");
    if (st.interlock_tripped) {
      tripBanner.style.display = "flex";
      document.getElementById("scada-interlock-msg").textContent = st.interlock_reason || "Safety Interlock Tripped";
    } else {
      tripBanner.style.display = "none";
    }

    // Readouts
    document.getElementById("scada-val-temp").textContent = `${st.live_temp_C} °C`;
    document.getElementById("scada-val-ph").textContent = st.live_pH != null ? st.live_pH : "N/A";
    document.getElementById("scada-val-press").textContent = `${st.live_pressure_bar} bar`;
    document.getElementById("scada-val-gas").textContent = `${st.live_gas_ppm} ppm`;
    document.getElementById("scada-val-conv").textContent = `${st.conversion_pct}%`;
    document.getElementById("scada-conv-bar").style.width = `${st.conversion_pct}%`;

    // Sync control values (avoid fighting user drag if focused)
    const activeEl = document.activeElement?.id;
    document.getElementById("scada-mode-select").value = st.mode;
    if (activeEl !== "scada-ctrl-setpoint") {
      document.getElementById("scada-ctrl-setpoint").value = st.target_temp_C;
      document.getElementById("scada-lbl-setpoint").textContent = `${st.target_temp_C} °C`;
    }
    if (activeEl !== "scada-ctrl-cooling") {
      document.getElementById("scada-ctrl-cooling").value = st.cooling_valve_pct;
      document.getElementById("scada-lbl-cooling").textContent = `${st.cooling_valve_pct}%`;
    }
    if (activeEl !== "scada-ctrl-heating") {
      document.getElementById("scada-ctrl-heating").value = st.heating_power_pct;
      document.getElementById("scada-lbl-heating").textContent = `${st.heating_power_pct}%`;
    }
    if (activeEl !== "scada-ctrl-feed") {
      document.getElementById("scada-ctrl-feed").value = st.feed_pump_pct;
      document.getElementById("scada-lbl-feed").textContent = `${st.feed_pump_pct}%`;
    }
    if (activeEl !== "scada-ctrl-rpm") {
      document.getElementById("scada-ctrl-rpm").value = st.agitator_rpm;
      document.getElementById("scada-lbl-rpm").textContent = `${st.agitator_rpm} RPM`;
    }
    const ventBtn = document.getElementById("scada-ctrl-vent");
    ventBtn.textContent = st.vent_valve_open ? "Vent Valve: OPEN (Click to Close)" : "Vent Valve: CLOSED (Click to Open)";
    ventBtn.style.background = st.vent_valve_open ? "#fef3c7" : "";

    renderChart(st.history || []);
    if (window.Reactor3D) {
      window.Reactor3D.updateFromScada(st);
    }
  }

  function renderChart(history) {
    const canvas = document.getElementById("scada-live-chart");
    if (!canvas || typeof Chart === "undefined") return;
    if (!scadaChart) {
      scadaChart = new Chart(canvas.getContext("2d"), {
        type: "line",
        data: {
          labels: [],
          datasets: [
            { label: "Temp (°C)", data: [], borderColor: "#ef4444", yAxisID: "y", tension: 0.3 },
            { label: "Conversion (%)", data: [], borderColor: "#0ea5e9", yAxisID: "y1", tension: 0.3 },
            { label: "Gas (ppm / 5)", data: [], borderColor: "#eab308", yAxisID: "y1", tension: 0.3 }
          ]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          animation: false,
          scales: {
            y: { type: "linear", position: "left", title: { display: true, text: "Temp (°C)" } },
            y1: { type: "linear", position: "right", min: 0, max: 100, grid: { drawOnChartArea: false }, title: { display: true, text: "Conv % / Gas" } }
          }
        }
      });
    }
    scadaChart.data.labels = history.map((h) => h.time);
    scadaChart.data.datasets[0].data = history.map((h) => h.temp_C);
    scadaChart.data.datasets[1].data = history.map((h) => h.conversion_pct);
    scadaChart.data.datasets[2].data = history.map((h) => Math.round((h.gas_ppm / 5) * 10) / 10);
    scadaChart.update("none");
  }

  function init() {
    if (window.Reactor3D) {
      window.Reactor3D.init("scada-reactor-3d");
    }
    fetchState();
    if (pollTimer) clearInterval(pollTimer);
    pollTimer = setInterval(fetchState, 2000);

    document.getElementById("scada-dose-btn")?.addEventListener("click", () => {
      if (window.Reactor3D) window.Reactor3D.triggerPour(0x38bdf8, 100);
      sendControlUpdate({ feed_pump_pct: 100 });
      if (window.showToast) window.showToast("Dosing reagent stream into reactor vessel...", "info");
    });

    document.getElementById("scada-eq-select")?.addEventListener("change", renderStation);
    document.getElementById("scada-rxn-select")?.addEventListener("change", onReactionSelectChange);
    document.getElementById("scada-start-btn")?.addEventListener("click", startLiveReaction);
    document.getElementById("scada-stop-btn")?.addEventListener("click", stopLiveReaction);
    document.getElementById("scada-reset-interlock-btn")?.addEventListener("click", () => sendControlUpdate({ reset_interlock: true }));
    document.getElementById("scada-mode-select")?.addEventListener("change", (e) => sendControlUpdate({ mode: e.target.value }));
    document.getElementById("scada-ctrl-setpoint")?.addEventListener("change", (e) => sendControlUpdate({ target_temp_C: parseFloat(e.target.value) }));
    document.getElementById("scada-ctrl-cooling")?.addEventListener("change", (e) => sendControlUpdate({ mode: "MANUAL", cooling_valve_pct: parseFloat(e.target.value) }));
    document.getElementById("scada-ctrl-heating")?.addEventListener("change", (e) => sendControlUpdate({ mode: "MANUAL", heating_power_pct: parseFloat(e.target.value) }));
    document.getElementById("scada-ctrl-feed")?.addEventListener("change", (e) => sendControlUpdate({ feed_pump_pct: parseFloat(e.target.value) }));
    document.getElementById("scada-ctrl-rpm")?.addEventListener("change", (e) => sendControlUpdate({ agitator_rpm: parseFloat(e.target.value) }));
    document.getElementById("scada-ctrl-vent")?.addEventListener("click", () => {
      const st = stationsMap[getSelectedEquipment()];
      sendControlUpdate({ vent_valve_open: !(st && st.vent_valve_open) });
    });
  }

  return { init, fetchState };
})();
