/**
 * SmartChem Lab - Industrial Chemical Process Simulator
 * Lets operators charge custom chemicals, run stoichiometry/kinetics/wastage
 * simulations, inspect Chart.js thermal/conversion curves, and deploy to live reactors.
 */
window.SimulatorModule = (function () {
  let inventory = [];
  let chargedReagents = [];
  let simChart = null;
  let lastResult = null;

  const PRESETS = {
    neutralization: {
      reagents: [
        { formula: "HCl", amount: 250, unit: "mL", concentration_M: 1.0 },
        { formula: "NaOH", amount: 250, unit: "mL", concentration_M: 1.0 }
      ],
      temperature_C: 27.5, pressure_bar: 1.01, stirring_rpm: 350, catalyst_pct: 0, duration_s: 180, cooling_jacket_pct: 40
    },
    wastage_demo: {
      reagents: [
        { formula: "HCl", amount: 400, unit: "mL", concentration_M: 2.0 },
        { formula: "NaOH", amount: 150, unit: "mL", concentration_M: 1.0 }
      ],
      temperature_C: 48.0, pressure_bar: 1.01, stirring_rpm: 200, catalyst_pct: 0, duration_s: 160, cooling_jacket_pct: 20
    },
    esterification: {
      reagents: [
        { formula: "CH3COOH", amount: 150, unit: "mL", concentration_M: 2.0 },
        { formula: "C2H5OH", amount: 150, unit: "mL", concentration_M: 2.0 }
      ],
      temperature_C: 58.0, pressure_bar: 1.01, stirring_rpm: 500, catalyst_pct: 2.5, duration_s: 1200, cooling_jacket_pct: 50
    },
    peroxide: {
      reagents: [
        { formula: "H2O2", amount: 300, unit: "mL", concentration_M: 1.5 },
        { formula: "MnO2", amount: 5, unit: "g", concentration_M: 1.0 }
      ],
      temperature_C: 36.0, pressure_bar: 1.05, stirring_rpm: 450, catalyst_pct: 1.5, duration_s: 400, cooling_jacket_pct: 60
    },
    hazard_demo: {
      reagents: [
        { formula: "KMnO4", amount: 100, unit: "mL", concentration_M: 1.0 },
        { formula: "C2H5OH", amount: 200, unit: "mL", concentration_M: 2.0 }
      ],
      temperature_C: 75.0, pressure_bar: 1.5, stirring_rpm: 400, catalyst_pct: 0, duration_s: 300, cooling_jacket_pct: 10
    }
  };

  async function loadInventory() {
    try {
      const res = await fetch("/api/simulator/chemicals");
      if (!res.ok) return;
      const data = await res.json();
      inventory = data.chemicals || [];
      const sel = document.getElementById("sim-chem-select");
      if (sel && inventory.length > 0) {
        sel.innerHTML = inventory.map((c) =>
          `<option value="${c.formula}">${c.formula} — ${c.name} (${c.hazard})</option>`
        ).join("") + `<option value="__CUSTOM__">+ Custom Chemical Formula...</option>`;
      }
    } catch (e) {
      console.warn("[Simulator] Failed to load chemical inventory:", e);
    }
  }

  function onChemSelectChange() {
    const sel = document.getElementById("sim-chem-select");
    const customRow = document.getElementById("sim-custom-chem-row");
    const concInput = document.getElementById("sim-chem-conc");
    if (!sel) return;
    if (sel.value === "__CUSTOM__") {
      if (customRow) customRow.style.display = "grid";
    } else {
      if (customRow) customRow.style.display = "none";
      const spec = inventory.find((c) => c.formula === sel.value);
      if (spec && concInput) concInput.value = spec.default_conc_M;
    }
  }

  function addReagentFromForm() {
    const sel = document.getElementById("sim-chem-select");
    const amount = parseFloat(document.getElementById("sim-chem-amount")?.value || "100");
    const unit = document.getElementById("sim-chem-unit")?.value || "mL";
    const conc = parseFloat(document.getElementById("sim-chem-conc")?.value || "1.0");

    if (!sel || isNaN(amount) || amount <= 0) {
      if (window.showToast) window.showToast("Enter a valid reagent amount > 0.", "warning");
      return;
    }

    let formula = sel.value;
    let name = formula;
    let molarMass = null;

    if (formula === "__CUSTOM__") {
      formula = (document.getElementById("sim-custom-formula")?.value || "").trim();
      name = (document.getElementById("sim-custom-name")?.value || formula).trim();
      molarMass = parseFloat(document.getElementById("sim-custom-mw")?.value || "50");
      if (!formula) {
        if (window.showToast) window.showToast("Enter a custom chemical formula.", "warning");
        return;
      }
    } else {
      const spec = inventory.find((c) => c.formula === formula);
      if (spec) {
        name = spec.name;
        molarMass = spec.molar_mass;
      }
    }

    chargedReagents.push({
      formula,
      name,
      amount,
      unit,
      concentration_M: conc,
      molar_mass: molarMass
    });
    renderReagentList();
  }

  function removeReagent(idx) {
    chargedReagents.splice(idx, 1);
    renderReagentList();
  }

  function renderReagentList() {
    const container = document.getElementById("sim-reagent-list");
    if (!container) return;
    if (chargedReagents.length === 0) {
      container.innerHTML = `<div style="padding: 12px; text-align: center; color: var(--text-muted); font-size: 12px; border: 1px dashed var(--border); border-radius: 8px;">No reagents charged yet. Add chemicals above or pick a preset.</div>`;
      return;
    }
    container.innerHTML = chargedReagents.map((r, idx) => `
      <div style="display:flex; justify-content:space-between; align-items:center; padding:8px 10px; background:var(--bg); border:1px solid var(--border); border-radius:8px; margin-bottom:6px; font-size:12px;">
        <div>
          <strong>${r.formula}</strong> <span style="color:var(--text-muted);">(${r.name || r.formula})</span>
          <div style="font-size:11px; color:var(--text-muted);">${r.amount} ${r.unit}${r.unit === "mL" ? ` @ ${r.concentration_M} M` : ""}</div>
        </div>
        <button type="button" class="outline-button" style="padding:4px 8px; font-size:11px;" onclick="window.SimulatorModule.removeReagent(${idx})">Remove</button>
      </div>
    `).join("");
  }

  function applyPreset(key) {
    const p = PRESETS[key];
    if (!p) return;
    chargedReagents = p.reagents.map((r) => {
      const spec = inventory.find((c) => c.formula === r.formula);
      return { ...r, name: spec ? spec.name : r.formula, molar_mass: spec ? spec.molar_mass : 50 };
    });
    document.getElementById("sim-temp").value = p.temperature_C;
    document.getElementById("sim-pressure").value = p.pressure_bar;
    document.getElementById("sim-rpm").value = p.stirring_rpm;
    document.getElementById("sim-catalyst").value = p.catalyst_pct;
    document.getElementById("sim-duration").value = p.duration_s;
    document.getElementById("sim-cooling").value = p.cooling_jacket_pct;
    renderReagentList();
    runSimulation();
  }

  async function runSimulation() {
    if (chargedReagents.length === 0) {
      if (window.showToast) window.showToast("Add at least one chemical reagent first.", "warning");
      return;
    }
    const payload = {
      reagents: chargedReagents,
      temperature_C: parseFloat(document.getElementById("sim-temp")?.value || "25"),
      pressure_bar: parseFloat(document.getElementById("sim-pressure")?.value || "1.01"),
      stirring_rpm: parseFloat(document.getElementById("sim-rpm")?.value || "350"),
      catalyst_pct: parseFloat(document.getElementById("sim-catalyst")?.value || "0"),
      duration_s: parseFloat(document.getElementById("sim-duration")?.value || "300"),
      cooling_jacket_pct: parseFloat(document.getElementById("sim-cooling")?.value || "40"),
      equipment_id: document.getElementById("sim-equipment")?.value || "EQ-LAB-01"
    };

    try {
      const res = await fetch("/api/simulator/mix", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Simulation failed");
      lastResult = { payload, data };
      renderResults(data);
    } catch (e) {
      if (window.showToast) window.showToast(e.message || "Simulation failed", "error");
    }
  }

  function renderResults(d) {
    const emptyEl = document.getElementById("sim-results-empty");
    const panelEl = document.getElementById("sim-results-panel");
    if (emptyEl) emptyEl.style.display = "none";
    if (panelEl) panelEl.style.display = "block";

    document.getElementById("sim-res-title").textContent = d.reaction_name;
    document.getElementById("sim-res-equation").textContent = d.equation;

    const badge = document.getElementById("sim-res-safety-badge");
    badge.textContent = d.safety_level;
    badge.style.background = d.safety_level === "SAFE" ? "#dcfce7" : (d.safety_level === "HAZARDOUS" ? "#fee2e2" : "#fef3c7");
    badge.style.color = d.safety_level === "SAFE" ? "#166534" : (d.safety_level === "HAZARDOUS" ? "#991b1b" : "#92400e");

    document.getElementById("sim-kpi-limiting").textContent = d.limiting_reagent;
    document.getElementById("sim-kpi-yield").textContent = `${d.yield_pct}% (${d.actual_yield_g} g)`;
    document.getElementById("sim-kpi-wastage").textContent = `${d.wastage_pct}%`;
    document.getElementById("sim-kpi-heat").textContent = `${d.heat_released_kj} kJ (Peak ${d.peak_temperature_C} °C)`;
    document.getElementById("sim-kpi-ph").textContent = d.equilibrium_pH != null ? d.equilibrium_pH : "N/A (Non-Aqueous)";
    document.getElementById("sim-kpi-gas").textContent = `${d.gas_evolved_L} L (${d.gas_ppm} ppm)`;

    const aiBox = document.getElementById("sim-ai-forecast");
    if (d.ai_forecast && d.ai_forecast.predicted_outcome) {
      const conf = ((d.ai_forecast.confidence || 0) * 100).toFixed(1);
      aiBox.innerHTML = `<strong>ML Digital Twin Forecast:</strong> ${d.ai_forecast.predicted_outcome} (${conf}% confidence)`;
      aiBox.style.display = "block";
    } else {
      aiBox.style.display = "none";
    }

    const recList = document.getElementById("sim-recommendations");
    recList.innerHTML = (d.recommendations || []).map((r) => `<li style="margin-bottom:4px;">${r}</li>`).join("");

    const tbody = document.getElementById("sim-mass-balance-body");
    tbody.innerHTML = (d.mass_balance || []).map((row) => `
      <tr>
        <td><strong>${row.formula}</strong> <span style="color:var(--text-muted); font-size:11px;">${row.name}</span></td>
        <td>${row.initial_mol} mol</td>
        <td>${row.consumed_mol} mol</td>
        <td>${row.remaining_mol} mol (${row.remaining_g} g)</td>
        <td><span class="status-pill" style="font-size:10px;">${row.status}</span></td>
      </tr>
    `).join("");

    renderChart(d.time_series || []);
  }

  function renderChart(series) {
    const canvas = document.getElementById("sim-kinetics-chart");
    if (!canvas || typeof Chart === "undefined") return;
    if (simChart) simChart.destroy();

    simChart = new Chart(canvas.getContext("2d"), {
      type: "line",
      data: {
        labels: series.map((s) => `${s.t_s}s`),
        datasets: [
          {
            label: "Conversion (%)",
            data: series.map((s) => s.conversion_pct),
            borderColor: "#0ea5e9",
            backgroundColor: "rgba(14,165,233,0.12)",
            yAxisID: "y",
            tension: 0.35,
            fill: true
          },
          {
            label: "Reactor Temp (°C)",
            data: series.map((s) => s.temperature_C),
            borderColor: "#f97316",
            yAxisID: "y1",
            tension: 0.35
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          y: { type: "linear", position: "left", min: 0, max: 100, title: { display: true, text: "Conversion %" } },
          y1: { type: "linear", position: "right", grid: { drawOnChartArea: false }, title: { display: true, text: "Temp (°C)" } }
        }
      }
    });
  }

  async function deployToReactor() {
    if (!lastResult) return;
    if (!window.SmartChemAPI) return;
    const { payload, data } = lastResult;
    try {
      const created = await window.SmartChemAPI.experiment.create({
        title: `Sim: ${data.reaction_name}`,
        reaction_category: data.reaction_category,
        equipment_id: payload.equipment_id,
        temperature_setpoint_degC: payload.temperature_C,
        reaction_duration_s: payload.duration_s,
        reactant_concentration_M: payload.reagents[0]?.concentration_M || 1.0,
        catalyst_loading_pct: payload.catalyst_pct,
        stirring_rpm: payload.stirring_rpm,
        reactant_volume_mL: payload.reagents.reduce((s, r) => s + (r.unit === "mL" ? r.amount : 50), 0),
        target_pH: data.equilibrium_pH,
        chamber_pressure_bar: payload.pressure_bar,
        gas_concentration_ppm: data.gas_ppm,
        operator_name: window.SmartChemConnection?.activeUser?.full_name || "Process Operator"
      });
      if (created && created.id) {
        await window.SmartChemAPI.experiment.start(created.id);
        if (window.showToast) window.showToast(`Deployed ${created.id} to ${payload.equipment_id}!`, "success");
      }
    } catch (e) {
      if (window.showToast) window.showToast(e.message || "Sign in as admin/chemist to deploy to live reactor.", "warning");
    }
  }

  async function emergencyQuench() {
    const eq = document.getElementById("sim-equipment")?.value || "EQ-LAB-01";
    try {
      const token = localStorage.getItem("smartchem_token");
      const res = await fetch(`/api/simulator/control/${eq}/quench`, {
        method: "POST",
        headers: token ? { Authorization: `Bearer ${token}` } : {}
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Quench requires login");
      if (window.showToast) window.showToast(data.message, "success");
    } catch (e) {
      if (window.showToast) window.showToast(e.message, "warning");
    }
  }

  function init() {
    loadInventory().then(() => {
      if (chargedReagents.length === 0) applyPreset("neutralization");
    });
    document.getElementById("sim-chem-select")?.addEventListener("change", onChemSelectChange);
    document.getElementById("sim-add-reagent-btn")?.addEventListener("click", addReagentFromForm);
    document.getElementById("sim-run-btn")?.addEventListener("click", runSimulation);
    document.getElementById("sim-deploy-btn")?.addEventListener("click", deployToReactor);
    document.getElementById("sim-quench-btn")?.addEventListener("click", emergencyQuench);
  }

  return { init, applyPreset, removeReagent, runSimulation };
})();
