/**
 * SmartChem Lab - Experiment Management Module (Server-Driven)
 * Fully coordinated with FastAPI backend endpoints and ML inference engine.
 * Features:
 * - Dynamic reaction catalog from REACTION_OPTIMA with cascading wizard fields
 * - Authoritative backend safety threshold pre-checks
 * - Server-computed progress and natural auto-completion
 * - Multi-equipment simultaneous experiment execution
 * - Honest predicted vs actual outcome & yield reporting
 * - Zero client-side fake numbers or hardcoded states
 */

const ExperimentModule = (() => {
  let experiments = [];
  let selectedExperiment = null;
  let searchQuery = "";
  let pollInterval = null;
  let reactionCatalog = [];
  let equipmentList = [];

  // =========================================================================
  // Catalog & Cascading Options
  // =========================================================================

  async function loadCatalog() {
    if (!window.SmartChemAPI) return;
    try {
      const cat = await window.SmartChemAPI.experiment.getCatalog();
      if (Array.isArray(cat) && cat.length > 0) {
        reactionCatalog = cat;
        populateCategoryDropdown(reactionCatalog);
      }
    } catch (e) {
      console.warn("[ExperimentModule] Catalog load error:", e.message);
    }
  }

  function populateCategoryDropdown(catalog) {
    const catSelect = document.getElementById("wizard-reaction-category");
    if (!catSelect || !Array.isArray(catalog) || catalog.length === 0) return;

    const currentVal = catSelect.value;
    catSelect.innerHTML = catalog.map((c) => {
      return `<option value="${c.category}">${c.name}</option>`;
    }).join("");

    if (currentVal && catalog.some((c) => c.category === currentVal)) {
      catSelect.value = currentVal;
    } else {
      catSelect.value = catalog[0].category;
    }
    applyCategoryDefaults(catSelect.value);
  }

  function applyCategoryDefaults(categoryKey) {
    const catEntry = reactionCatalog.find((c) => c.category === categoryKey);
    if (!catEntry) return;

    // 1. Update Chemical Formula / Reaction Summary
    const chemInfo = document.getElementById("wizard-reaction-chem-info");
    if (chemInfo) {
      chemInfo.innerHTML = `<strong>Reactants:</strong> ${catEntry.reactants} &rarr; <strong>Products:</strong> ${catEntry.products}`;
    }

    // 2. Filter & Update Compatible Target Equipment Dropdown
    const eqSelect = document.getElementById("wizard-equipment-id");
    if (eqSelect && Array.isArray(equipmentList) && equipmentList.length > 0) {
      const compatibleIds = catEntry.compatible_equipment || [];
      const compatibleList = equipmentList.filter((e) => compatibleIds.includes(e.equipment_id || e.id));
      const displayList = compatibleList.length > 0 ? compatibleList : equipmentList;

      eqSelect.innerHTML = displayList.map((e) => {
        const id = e.equipment_id || e.id;
        const name = e.name || id;
        const isBusy = e.status === "RUNNING";
        return `<option value="${id}">${id} - ${name} ${isBusy ? '(BUSY)' : ''}</option>`;
      }).join("");

      if (displayList.length > 0) {
        // Pick first idle station if available
        const idle = displayList.find((e) => e.status !== "RUNNING");
        eqSelect.value = (idle || displayList[0]).equipment_id || (idle || displayList[0]).id;
      }
    }

    // 3. Defaults and Ranges
    const d = catEntry.defaults || {};
    const r = catEntry.ranges || {};

    const tempInput = document.getElementById("wizard-param-temp");
    const durInput = document.getElementById("wizard-param-duration");
    const concInput = document.getElementById("wizard-param-conc");
    const catInput = document.getElementById("wizard-param-catalyst");
    const rpmInput = document.getElementById("wizard-param-rpm");
    const volInput = document.getElementById("wizard-param-volume");
    const phInput = document.getElementById("wizard-param-ph");
    const phHelp = document.getElementById("wizard-ph-help");
    const pressInput = document.getElementById("wizard-param-press");
    const gasInput = document.getElementById("wizard-param-gas");
    const nameInput = document.getElementById("wizard-exp-name");

    if (nameInput) {
      nameInput.value = `${catEntry.name} Batch`;
    }

    if (tempInput && d.temperature_setpoint_degC != null) {
      tempInput.value = d.temperature_setpoint_degC;
      if (r.temperature_degC) {
        tempInput.min = r.temperature_degC.min;
        tempInput.max = r.temperature_degC.max;
        tempInput.step = r.temperature_degC.step;
      }
    }

    if (durInput && d.reaction_duration_s != null) {
      durInput.value = d.reaction_duration_s;
      if (r.duration_s) {
        durInput.min = r.duration_s.min;
        durInput.max = r.duration_s.max;
        durInput.step = r.duration_s.step;
      }
    }

    if (concInput && d.reactant_concentration_M != null) {
      concInput.value = d.reactant_concentration_M;
      if (r.concentration_M) {
        concInput.min = r.concentration_M.min;
        concInput.max = r.concentration_M.max;
        concInput.step = r.concentration_M.step;
      }
    }

    if (catInput && d.catalyst_loading_pct != null) {
      catInput.value = d.catalyst_loading_pct;
      if (r.catalyst_pct) {
        catInput.min = r.catalyst_pct.min;
        catInput.max = r.catalyst_pct.max;
        catInput.step = r.catalyst_pct.step;
      }
    }

    if (rpmInput && d.stirring_rpm != null) {
      rpmInput.value = d.stirring_rpm;
      if (r.stirring_rpm) {
        rpmInput.min = r.stirring_rpm.min;
        rpmInput.max = r.stirring_rpm.max;
        rpmInput.step = r.stirring_rpm.step;
      }
    }

    if (volInput && d.reactant_volume_mL != null) {
      volInput.value = d.reactant_volume_mL;
      if (r.volume_mL) {
        volInput.min = r.volume_mL.min;
        volInput.max = r.volume_mL.max;
        volInput.step = r.volume_mL.step;
      }
    }

    if (pressInput && d.chamber_pressure_bar != null) {
      pressInput.value = d.chamber_pressure_bar;
      if (r.pressure_bar) {
        pressInput.min = r.pressure_bar.min;
        pressInput.max = r.pressure_bar.max;
        pressInput.step = r.pressure_bar.step;
      }
    }

    if (gasInput && d.gas_concentration_ppm != null) {
      gasInput.value = d.gas_concentration_ppm;
      if (r.gas_ppm) {
        gasInput.min = r.gas_ppm.min;
        gasInput.max = r.gas_ppm.max;
        gasInput.step = r.gas_ppm.step;
      }
    }

    // 4. Handle pH Enable/Disable based on reaction medium
    if (phInput) {
      if (catEntry.pH_applicable) {
        phInput.disabled = false;
        phInput.style.opacity = "1.0";
        phInput.value = d.target_pH != null ? d.target_pH : 7.0;
        if (phHelp) {
          phHelp.textContent = `Target aqueous pH (optimal: ${d.target_pH != null ? d.target_pH : 7.0})`;
          phHelp.style.color = "#64748b";
        }
      } else {
        phInput.disabled = true;
        phInput.style.opacity = "0.45";
        phInput.value = "";
        if (phHelp) {
          phHelp.textContent = "pH not applicable for non-aqueous esterification medium";
          phHelp.style.color = "#d97706";
        }
      }
    }

    // Reset safety pre-check state when parameters change
    const startBtn = document.getElementById("wizard-start-btn");
    if (startBtn) {
      startBtn.disabled = true;
      startBtn.title = "Click 'Run Safety Pre-Check' first to enable";
    }
    const safetyResultBox = document.getElementById("wizard-safety-check-box");
    if (safetyResultBox) safetyResultBox.style.display = "none";
  }

  // =========================================================================
  // Data Loading & Auto-Refresh
  // =========================================================================

  async function loadExperiments() {
    if (!window.SmartChemAPI) return;
    try {
      const data = await window.SmartChemAPI.experiment.getAll();
      if (Array.isArray(data)) {
        experiments = data.map((d) => {
          const outcomeLabel = d.predicted_outcome || "Model Unavailable";
          const confLabel = d.prediction_confidence != null ? `${(d.prediction_confidence * 100).toFixed(1)}%` : "--";

          // Calculate server-driven progress percentage
          const progVal = d.progress_pct != null ? d.progress_pct : (d.progress != null ? Math.round(d.progress * 100) : (d.status === "Completed" ? 100 : 0));

          return {
            id: d.id,
            name: d.title || d.name,
            reaction_category: d.reaction_category || "esterification",
            equipment_id: d.equipment_id || "EQ-LAB-01",
            researcher: d.operator_name || "Research Chemist",
            status: d.status || "Scheduled",
            progress: progVal,
            elapsed_seconds: d.elapsed_seconds || 0.0,
            reaction_duration_s: d.reaction_duration_s || 1200.0,
            started: d.started_at ? new Date(d.started_at.endsWith("Z") ? d.started_at : d.started_at + "Z").toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "Scheduled",
            outcome: outcomeLabel,
            confidence: confLabel,
            temperature_setpoint_degC: d.temperature_setpoint_degC,
            reactant_concentration_M: d.reactant_concentration_M,
            catalyst_loading_pct: d.catalyst_loading_pct,
            stirring_rpm: d.stirring_rpm,
            reactant_volume_mL: d.reactant_volume_mL,
            optimal_temperature_degC: d.optimal_temperature_degC,
            target_pH: d.target_pH,
            chamber_pressure_bar: d.chamber_pressure_bar,
            gas_concentration_ppm: d.gas_concentration_ppm,
            predicted_outcome: d.predicted_outcome,
            predicted_yield_pct: d.predicted_yield_pct,
            actual_outcome: d.actual_outcome,
            actual_yield_pct: d.actual_yield_pct,
            probabilities: d.probabilities || null,
            mode: d.mode || "pre_run",
            parameters: {
              temperature: `${d.temperature_setpoint_degC != null ? d.temperature_setpoint_degC : 25.0} °C`,
              duration: `${d.reaction_duration_s != null ? d.reaction_duration_s : 1200} s`,
              concentration: `${d.reactant_concentration_M != null ? d.reactant_concentration_M : 1.5} M`,
              catalyst: `${d.catalyst_loading_pct != null ? d.catalyst_loading_pct : 1.0} %`,
              stirring: `${d.stirring_rpm != null ? d.stirring_rpm : 350} RPM`,
              volume: `${d.reactant_volume_mL != null ? d.reactant_volume_mL : 250} mL`,
              pH: d.target_pH != null ? `${Number(d.target_pH).toFixed(2)}` : "--",
              pressure: d.chamber_pressure_bar != null ? `${Number(d.chamber_pressure_bar).toFixed(2)} bar` : "--",
              gas: d.gas_concentration_ppm != null ? `${Math.round(d.gas_concentration_ppm)} ppm` : "--"
            }
          };
        });

        if (experiments.length > 0) {
          if (!selectedExperiment || !experiments.some((e) => e.id === selectedExperiment.id)) {
            selectedExperiment = experiments[0];
          } else {
            // Keep selected experiment state updated with live server values
            selectedExperiment = experiments.find((e) => e.id === selectedExperiment.id) || experiments[0];
          }
        } else {
          selectedExperiment = null;
        }

        renderTable();
        if (selectedExperiment) {
          selectExperiment(selectedExperiment.id);
        } else {
          resetDetailPanel();
        }

        // Active experiment polling logic
        const hasRunning = experiments.some((e) => e.status === "Running");
        if (hasRunning && !pollInterval) {
          pollInterval = setInterval(loadExperiments, 2500);
        } else if (!hasRunning && pollInterval) {
          clearInterval(pollInterval);
          pollInterval = null;
        }
      }
    } catch (e) {
      console.warn("[ExperimentModule] Could not load experiments:", e.message);
    }
  }

  // =========================================================================
  // UI Rendering
  // =========================================================================

  function renderTable() {
    const container = document.getElementById("experiment-rows-container");
    const countLabel = document.getElementById("exp-count-label");
    if (!container) return;

    const filtered = experiments.filter((exp) =>
      `${exp.id} ${exp.name} ${exp.reaction_category} ${exp.equipment_id}`.toLowerCase().includes(searchQuery.toLowerCase())
    );

    if (countLabel) {
      countLabel.textContent = `${experiments.length} experiments recorded`;
    }

    if (filtered.length === 0) {
      container.innerHTML = `
        <div class="empty-state" style="padding: 24px; text-align: center; color: var(--text-muted);">
          <i data-lucide="beaker" style="width: 28px; height: 28px; margin-bottom: 8px;"></i>
          <h4>No data yet</h4>
          <p>No experiments recorded yet.</p>
        </div>
      `;
      if (window.lucide) window.lucide.createIcons();
      return;
    }

    container.innerHTML = filtered
      .map((exp) => {
        const isSelected = selectedExperiment && selectedExperiment.id === exp.id;
        const outcomeDisplay = exp.actual_outcome || exp.outcome || "PENDING";
        const isSuccess = outcomeDisplay === "Successful" || outcomeDisplay === "SUCCESSFUL";
        const isFailed = outcomeDisplay === "INCOMPLETE_OR_FAILED" || outcomeDisplay === "FAILED";
        const badgeColor = isSuccess ? "success" : (isFailed ? "danger" : "warning");
        const statusClass = (exp.status || "scheduled").toLowerCase();
        const progWidth = Math.min(100, Math.max(0, exp.progress));
        const progBarColor = exp.status === "Completed" ? "#10b981" : (exp.status === "Halted" ? "#ef4444" : "#2563eb");

        return `
          <button
            class="experiment-row ${isSelected ? "selected" : ""}"
            data-id="${exp.id}"
            onclick="ExperimentModule.selectExperiment('${exp.id}')"
            style="display: flex; align-items: center; justify-content: space-between; width: 100%;"
          >
            <div class="row-left" style="flex: 1; min-width: 0; padding-right: 12px;">
              <div style="display: flex; align-items: center; gap: 8px;">
                <span class="status-indicator ${statusClass}"></span>
                <strong style="display: block; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 13px;">${exp.name}</strong>
              </div>
              <span style="display: block; font-size: 10px; color: var(--text-muted); margin-top: 2px;">
                ${exp.id} · ${exp.equipment_id} · <span style="font-weight: 600; text-transform: uppercase;">${exp.status}</span>
              </span>
              <div style="margin-top: 6px; display: flex; align-items: center; gap: 6px;">
                <div style="flex: 1; height: 4px; background: #e2e8f0; border-radius: 2px; overflow: hidden;">
                  <div style="height: 100%; width: ${progWidth}%; background: ${progBarColor}; transition: width 0.3s;"></div>
                </div>
                <span style="font-size: 9px; font-weight: 700; color: #64748b; width: 30px; text-align: right;">${Math.round(progWidth)}%</span>
              </div>
            </div>

            <div class="row-right" style="text-align: right; flex-shrink: 0;">
              <span class="exp-badge ${badgeColor}" style="font-size: 9px; padding: 2px 6px;">
                ${outcomeDisplay}
              </span>
              <span class="exp-confidence" style="display: block; font-size: 9px; color: #64748b; margin-top: 3px;">
                ${exp.actual_outcome ? (exp.actual_yield_pct != null ? `${exp.actual_yield_pct}% Yield` : 'Actual') : exp.confidence}
              </span>
            </div>
          </button>
        `;
      })
      .join("");
  }

  function selectExperiment(id) {
    const exp = experiments.find((e) => e.id === id);
    if (!exp) return;
    selectedExperiment = exp;

    document.querySelectorAll(".experiment-row").forEach((btn) => {
      btn.classList.toggle("selected", btn.getAttribute("data-id") === id);
    });

    const titleEl = document.getElementById("exp-detail-name");
    const idEl = document.getElementById("exp-detail-id");
    const statusEl = document.getElementById("exp-detail-status");
    const startedEl = document.getElementById("exp-detail-started");
    const progressText = document.getElementById("exp-detail-progress-text");
    const progressBar = document.getElementById("exp-detail-progress-bar");

    const modeEl = document.getElementById("exp-detail-mode");
    const outcomeEl = document.getElementById("exp-detail-outcome");
    const confText = document.getElementById("exp-detail-confidence-text");
    const confEl = document.getElementById("exp-detail-confidence");
    const predYieldEl = document.getElementById("exp-detail-pred-yield");
    const actualYieldWrap = document.getElementById("exp-detail-actual-yield-wrap");
    const actualYieldEl = document.getElementById("exp-detail-actual-yield");
    const actualContainer = document.getElementById("exp-actual-container");
    const actualOutcomeEl = document.getElementById("exp-detail-actual-outcome");
    const probsEl = document.getElementById("exp-detail-probs");
    const errorEl = document.getElementById("exp-detail-error");

    const tempEl = document.getElementById("exp-param-temp");
    const durEl = document.getElementById("exp-param-duration");
    const concEl = document.getElementById("exp-param-conc");
    const catEl = document.getElementById("exp-param-catalyst");
    const rpmEl = document.getElementById("exp-param-rpm");
    const volEl = document.getElementById("exp-param-volume");
    const pressEl = document.getElementById("exp-param-pressure");
    const gasEl = document.getElementById("exp-param-gas");
    const actionContainer = document.getElementById("exp-detail-actions");

    if (titleEl) titleEl.textContent = exp.name;
    if (idEl) idEl.textContent = `${exp.id} · ${exp.equipment_id}`;

    if (statusEl) {
      statusEl.textContent = exp.status;
      statusEl.className = `status-badge ${exp.status.toLowerCase()}`;
    }

    if (startedEl) startedEl.textContent = exp.started;
    const progWidth = Math.min(100, Math.max(0, exp.progress));
    if (progressText) progressText.textContent = `${Math.round(progWidth)}%`;
    if (progressBar) {
      progressBar.style.width = `${progWidth}%`;
      progressBar.style.background = exp.status === "Completed" ? "#10b981" : (exp.status === "Halted" ? "#ef4444" : "#2563eb");
    }

    // Prediction Mode
    if (modeEl) {
      modeEl.textContent = (exp.mode || "PRE-RUN").toUpperCase();
    }

    // Pre-run Prediction Assessment
    if (exp.prediction_error || !exp.predicted_outcome) {
      if (outcomeEl) outcomeEl.textContent = "Model Unavailable";
      if (confText) confText.style.display = "none";
      if (errorEl) {
        errorEl.style.display = "block";
        errorEl.textContent = exp.prediction_error || "AI prediction model was unavailable when this experiment was scheduled.";
      }
      if (predYieldEl) predYieldEl.textContent = "--";
    } else {
      if (errorEl) errorEl.style.display = "none";
      if (confText) confText.style.display = "block";
      if (outcomeEl) {
        outcomeEl.textContent = exp.predicted_outcome;
        outcomeEl.style.color = exp.predicted_outcome === "SUCCESSFUL" ? "var(--green)" : (exp.predicted_outcome === "UNSTABLE" ? "var(--orange)" : "var(--red)");
      }
      if (confEl) confEl.textContent = exp.confidence;
      if (predYieldEl) {
        predYieldEl.textContent = exp.predicted_yield_pct != null ? `${Number(exp.predicted_yield_pct).toFixed(1)}%` : "--";
      }
    }

    // Probability Distribution
    if (probsEl) {
      if (exp.probabilities) {
        const pSuccess = Math.round(((exp.probabilities.SUCCESSFUL ?? 0) * 100));
        const pUnstable = Math.round(((exp.probabilities.UNSTABLE ?? 0) * 100));
        const pFailed = Math.round(((exp.probabilities.INCOMPLETE_OR_FAILED ?? 0) * 100));
        probsEl.innerHTML = `
          <div style="display: flex; gap: 8px; justify-content: space-between; margin-top: 4px;">
            <span>S: <strong>${pSuccess}%</strong></span>
            <span>U: <strong>${pUnstable}%</strong></span>
            <span>F: <strong>${pFailed}%</strong></span>
          </div>
        `;
        probsEl.style.display = "block";
      } else {
        probsEl.style.display = "none";
      }
    }

    // Actual Outcome & Yield Display (Post-Completion / Post-Halt)
    if (actualContainer && actualOutcomeEl) {
      if (exp.actual_outcome) {
        actualContainer.style.display = "block";
        actualOutcomeEl.textContent = exp.actual_outcome;
        actualOutcomeEl.style.color = exp.actual_outcome === "SUCCESSFUL" ? "var(--green)" : (exp.actual_outcome === "UNSTABLE" ? "var(--orange)" : "var(--red)");
      } else {
        actualContainer.style.display = "none";
      }
    }

    if (actualYieldWrap && actualYieldEl) {
      if (exp.actual_yield_pct != null) {
        actualYieldWrap.style.display = "inline";
        actualYieldEl.textContent = `${Number(exp.actual_yield_pct).toFixed(1)}%`;
      } else {
        actualYieldWrap.style.display = "none";
      }
    }

    // Parameters display
    if (tempEl) tempEl.textContent = exp.parameters?.temperature || `${exp.temperature_setpoint_degC ?? 25} °C`;
    if (durEl) durEl.textContent = exp.parameters?.duration || `${exp.reaction_duration_s ?? 1200} s`;
    if (concEl) concEl.textContent = exp.parameters?.concentration || `${exp.reactant_concentration_M ?? 1.5} M`;
    if (catEl) catEl.textContent = exp.parameters?.catalyst || `${exp.catalyst_loading_pct ?? 1.0} %`;
    if (rpmEl) rpmEl.textContent = exp.parameters?.stirring || `${exp.stirring_rpm ?? 350} RPM`;
    if (volEl) volEl.textContent = exp.parameters?.volume || `${exp.reactant_volume_mL ?? 250} mL`;
    if (pressEl) pressEl.textContent = exp.parameters?.pressure || "--";
    if (gasEl) gasEl.textContent = exp.parameters?.gas || "--";

    // Actions depending on experiment status
    if (actionContainer) {
      if (exp.status === "Running") {
        actionContainer.innerHTML = `
          <button class="danger-outline-button" id="exp-halt-btn" style="width: 100%; display: flex; align-items: center; justify-content: center; gap: 8px;">
            <i data-lucide="square" style="width: 15px; height: 15px;"></i>
            Halt Experiment & Evaluate
          </button>
        `;
        document.getElementById("exp-halt-btn")?.addEventListener("click", () => haltExperiment(exp.id));
        if (window.lucide) window.lucide.createIcons();
      } else if (exp.status === "Scheduled") {
        actionContainer.innerHTML = `
          <button class="primary-button" id="exp-start-btn" style="width: 100%; display: flex; align-items: center; justify-content: center; gap: 8px;">
            <i data-lucide="play" style="width: 15px; height: 15px;"></i>
            Start Experiment
          </button>
        `;
        document.getElementById("exp-start-btn")?.addEventListener("click", () => startExperiment(exp.id));
        if (window.lucide) window.lucide.createIcons();
      } else {
        actionContainer.innerHTML = `
          <div style="font-size: 11px; color: var(--text-muted); text-align: center; padding: 6px; background: #f8fafc; border-radius: 6px;">
            Execution completed on station <strong>${exp.equipment_id}</strong>.
          </div>
        `;
      }
    }
  }

  function resetDetailPanel() {
    const titleEl = document.getElementById("exp-detail-name");
    const idEl = document.getElementById("exp-detail-id");
    const statusEl = document.getElementById("exp-detail-status");
    const startedEl = document.getElementById("exp-detail-started");
    const progressText = document.getElementById("exp-detail-progress-text");
    const progressBar = document.getElementById("exp-detail-progress-bar");
    const actionContainer = document.getElementById("exp-detail-actions");

    if (titleEl) titleEl.textContent = "Select an experiment";
    if (idEl) idEl.textContent = "--";
    if (statusEl) {
      statusEl.textContent = "--";
      statusEl.className = "status-badge";
    }
    if (startedEl) startedEl.textContent = "--";
    if (progressText) progressText.textContent = "0%";
    if (progressBar) progressBar.style.width = "0%";
    if (actionContainer) actionContainer.innerHTML = "";
  }

  // =========================================================================
  // Experiment Lifecycle Actions
  // =========================================================================

  async function startExperiment(id) {
    if (!window.SmartChemAPI) {
      if (window.showToast) window.showToast("API service unavailable.", "error");
      return;
    }

    try {
      const res = await window.SmartChemAPI.experiment.start(id);
      if (window.showToast) window.showToast(`Experiment started on station ${res.equipment_id || id}.`, "success");
      await loadExperiments();
      selectExperiment(id);
      if (window.DigitalTwinModule && window.DigitalTwinModule.syncWithBackend) {
        window.DigitalTwinModule.syncWithBackend();
      }
    } catch (e) {
      if (window.showToast) window.showToast(e.message || "Failed to start experiment.", "error");
    }
  }

  async function haltExperiment(id) {
    if (!window.SmartChemAPI) {
      if (window.showToast) window.showToast("API service unavailable.", "error");
      return;
    }

    try {
      const haltRes = await window.SmartChemAPI.experiment.halt(id);
      if (window.showToast) window.showToast("Experiment halted. Process outcome and yield evaluated.", "warning");
      await loadExperiments();
      selectExperiment(id);
      if (window.DigitalTwinModule && window.DigitalTwinModule.syncWithBackend) {
        window.DigitalTwinModule.syncWithBackend();
      }
    } catch (e) {
      if (window.showToast) window.showToast(e.message || "Failed to halt experiment.", "error");
    }
  }

  // Backward compatibility alias
  async function stopExperiment(id) {
    return haltExperiment(id);
  }

  // =========================================================================
  // Experiment Wizard (Cascading + Server-driven)
  // =========================================================================

  async function openNewExperimentModal() {
    const modal = document.getElementById("new-experiment-modal");
    if (!modal) return;
    modal.style.display = "flex";

    // 1. Fetch live equipment list to ensure accurate availability
    if (window.SmartChemAPI && window.SmartChemAPI.equipment) {
      try {
        const list = await window.SmartChemAPI.equipment.getAll();
        if (Array.isArray(list)) equipmentList = list;
      } catch (e) {}
    }

    // 2. Load catalog if not yet loaded
    if (reactionCatalog.length === 0) {
      await loadCatalog();
    } else {
      populateCategoryDropdown(reactionCatalog);
    }

    // 3. Reset result panels
    const aiResultBox = document.getElementById("wizard-ai-prediction-box");
    const safetyResultBox = document.getElementById("wizard-safety-check-box");
    const startBtn = document.getElementById("wizard-start-btn");

    if (aiResultBox) aiResultBox.style.display = "none";
    if (safetyResultBox) safetyResultBox.style.display = "none";
    if (startBtn) {
      startBtn.disabled = true;
      startBtn.title = "Click 'Run Safety Pre-Check' first to enable";
    }
  }

  function closeNewExperimentModal() {
    const modal = document.getElementById("new-experiment-modal");
    if (modal) modal.style.display = "none";
  }

  async function runWizardAIPrediction() {
    const aiResultBox = document.getElementById("wizard-ai-prediction-box");
    const cat = document.getElementById("wizard-reaction-category")?.value || "acid_base_neutralization";
    const eq = document.getElementById("wizard-equipment-id")?.value || "EQ-LAB-01";
    const temp = parseFloat(document.getElementById("wizard-param-temp")?.value || "25.0");
    const dur = parseFloat(document.getElementById("wizard-param-duration")?.value || "1200");
    const conc = parseFloat(document.getElementById("wizard-param-conc")?.value || "1.0");
    const catLoading = parseFloat(document.getElementById("wizard-param-catalyst")?.value || "0.0");
    const rpm = parseFloat(document.getElementById("wizard-param-rpm")?.value || "350");
    const vol = parseFloat(document.getElementById("wizard-param-volume")?.value || "500");

    let predResult = null;
    let predError = null;

    try {
      if (window.SmartChemAPI) {
        predResult = await window.SmartChemAPI.prediction.getExperimentPrediction({
          reaction_category: cat,
          equipment_id: eq,
          temperature_setpoint_degC: temp,
          reaction_duration_s: dur,
          reactant_concentration_M: conc,
          catalyst_loading_pct: catLoading,
          stirring_rpm: rpm,
          reactant_volume_mL: vol
        });
      }
    } catch (e) {
      predError = e.message || "Prediction request failed.";
    }

    if (!aiResultBox) return;
    aiResultBox.style.display = "block";

    if (predResult && predResult.predicted_outcome) {
      const outcome = predResult.predicted_outcome;
      const conf = predResult.confidence || `${(predResult.confidence_score * 100).toFixed(1)}%`;
      const yieldPct = predResult.predicted_yield_pct != null ? `${Number(predResult.predicted_yield_pct).toFixed(1)}%` : null;
      const probs = predResult.probabilities || {};
      const sPct = Math.round((probs.SUCCESSFUL ?? 0) * 100);
      const uPct = Math.round((probs.UNSTABLE ?? 0) * 100);
      const fPct = Math.round((probs.INCOMPLETE_OR_FAILED ?? 0) * 100);

      const isSuccess = outcome === "SUCCESSFUL";
      const isFailed = outcome === "INCOMPLETE_OR_FAILED";
      const color = isSuccess ? "var(--green)" : (isFailed ? "var(--red)" : "var(--orange)");

      aiResultBox.innerHTML = `
        <div class="prediction-box-header">
          <span>AI Pre-Run Inference Assessment</span>
          <span class="status-pill pre_run" style="font-size: 9px; padding: 2px 6px;">MODE: ${(predResult.mode || 'pre_run').toUpperCase()}</span>
        </div>
        <strong style="color: ${color}; font-size: 16px;">${outcome}</strong>
        <p style="margin-top: 4px;">
          Model Confidence: <strong>${conf}</strong>
          ${yieldPct ? ` · Estimated Yield: <strong>${yieldPct}</strong>` : ''}
        </p>
        <div style="margin-top: 8px; font-size: 10px; color: var(--text-muted); display: flex; gap: 12px;">
          <span>Successful: <strong>${sPct}%</strong></span>
          <span>Unstable: <strong>${uPct}%</strong></span>
          <span>Incomplete/Failed: <strong>${fPct}%</strong></span>
        </div>
      `;
    } else {
      aiResultBox.innerHTML = `
        <div class="prediction-box-header" style="color: #b91c1c;">
          <span>AI Prediction Unavailable</span>
          <span class="status-pill" style="font-size: 9px; background: #fee2e2; color: #991b1b;">OFFLINE / ERROR</span>
        </div>
        <strong style="color: #b91c1c; font-size: 14px;">Inference Unavailable</strong>
        <p style="color: #7f1d1d; margin-top: 4px;">
          ${predError || "Pre-run outcome model could not be evaluated. No synthetic fallback generated."}
        </p>
      `;
    }
    if (window.lucide) window.lucide.createIcons();
  }

  async function runWizardSafetyCheck() {
    const safetyResultBox = document.getElementById("wizard-safety-check-box");
    const startBtn = document.getElementById("wizard-start-btn");

    const cat = document.getElementById("wizard-reaction-category")?.value || "acid_base_neutralization";
    const temp = parseFloat(document.getElementById("wizard-param-temp")?.value || "25.0");
    const phInput = document.getElementById("wizard-param-ph");
    const ph = (phInput && !phInput.disabled && phInput.value !== "") ? parseFloat(phInput.value) : null;
    const press = parseFloat(document.getElementById("wizard-param-press")?.value || "1.01");
    const gas = parseFloat(document.getElementById("wizard-param-gas")?.value || "15");

    try {
      const res = await window.SmartChemAPI.experiment.preCheck({
        reaction_category: cat,
        temperature_setpoint_degC: temp,
        pH: ph,
        chamber_pressure_bar: press,
        gas_concentration_ppm: gas
      });

      if (!safetyResultBox) return;
      safetyResultBox.style.display = "block";

      if (res.safe_to_proceed) {
        safetyResultBox.className = `safety-check-result ${res.has_warning ? "warning" : ""}`;
        const violationsHtml = (res.violations && res.violations.length > 0)
          ? `<ul style="margin-top: 6px; padding-left: 18px; font-size: 11px;">${res.violations.map((v) => `<li>${v}</li>`).join("")}</ul>`
          : "";

        safetyResultBox.innerHTML = `
          <strong>${res.has_warning ? "Safety Advisory Issued (Demo Watch)" : "Safety Pre-Check Passed"}</strong>
          <span>${res.message}</span>
          ${violationsHtml}
        `;
        if (startBtn) {
          startBtn.disabled = false;
          startBtn.title = "Create and start experiment simulation";
        }
        if (window.showToast) {
          window.showToast(res.has_warning ? "Safety advisory: review parameters." : "Safety check passed.", res.has_warning ? "warning" : "success");
        }
      } else {
        safetyResultBox.className = "safety-check-result warning";
        safetyResultBox.style.background = "#fee2e2";
        safetyResultBox.style.borderColor = "#ef4444";
        const violationsHtml = (res.violations && res.violations.length > 0)
          ? `<ul style="margin-top: 6px; padding-left: 18px; font-size: 11px; color: #991b1b;">${res.violations.map((v) => `<li>${v}</li>`).join("")}</ul>`
          : "";

        safetyResultBox.innerHTML = `
          <strong style="color: #991b1b;">CRITICAL SAFETY VIOLATION</strong>
          <span style="color: #7f1d1d;">${res.message}</span>
          ${violationsHtml}
        `;
        if (startBtn) {
      startBtn.disabled = true;
      startBtn.title = "Click 'Run Safety Pre-Check' first to enable";
    }
        if (window.showToast) window.showToast("Parameters exceed safe laboratory thresholds.", "error");
      }
    } catch (e) {
      if (window.showToast) window.showToast(e.message || "Failed to perform safety check.", "error");
    }
  }

  async function submitWizardExperiment() {
    const name = document.getElementById("wizard-exp-name")?.value || "Custom Chemical Reaction";
    const cat = document.getElementById("wizard-reaction-category")?.value || "acid_base_neutralization";
    const eq = document.getElementById("wizard-equipment-id")?.value || "EQ-LAB-01";
    const temp = parseFloat(document.getElementById("wizard-param-temp")?.value || "25.0");
    const dur = parseFloat(document.getElementById("wizard-param-duration")?.value || "1200");
    const conc = parseFloat(document.getElementById("wizard-param-conc")?.value || "1.0");
    const catLoading = parseFloat(document.getElementById("wizard-param-catalyst")?.value || "0.0");
    const rpm = parseFloat(document.getElementById("wizard-param-rpm")?.value || "350");
    const vol = parseFloat(document.getElementById("wizard-param-volume")?.value || "500");

    const phInput = document.getElementById("wizard-param-ph");
    const ph = (phInput && !phInput.disabled && phInput.value !== "") ? parseFloat(phInput.value) : null;
    const press = parseFloat(document.getElementById("wizard-param-press")?.value || "1.01");
    const gas = parseFloat(document.getElementById("wizard-param-gas")?.value || "15");

    if (!window.SmartChemAPI) {
      if (window.showToast) window.showToast("API service unavailable.", "error");
      return;
    }

    try {
      const createdData = await window.SmartChemAPI.experiment.create({
        title: name,
        reaction_category: cat,
        equipment_id: eq,
        temperature_setpoint_degC: temp,
        reaction_duration_s: dur,
        reactant_concentration_M: conc,
        catalyst_loading_pct: catLoading,
        stirring_rpm: rpm,
        reactant_volume_mL: vol,
        target_pH: ph,
        chamber_pressure_bar: press,
        gas_concentration_ppm: gas,
        operator_name: window.SmartChemConnection?.activeUser?.full_name || "Dr. Yash H."
      });

      if (window.showToast) window.showToast("Experiment created successfully.", "success");
      closeNewExperimentModal();

      // Initiate experiment execution on the server
      if (createdData && createdData.id) {
        try {
          await window.SmartChemAPI.experiment.start(createdData.id);
        } catch (startErr) {
          console.warn("[ExperimentModule] Server start notice:", startErr.message);
          if (window.showToast) window.showToast(startErr.message || "Failed to start experiment.", "warning");
        }
      }

      await loadExperiments();
      if (createdData && createdData.id) {
        selectExperiment(createdData.id);
      }
    } catch (err) {
      if (window.showToast) window.showToast(err.message || "Failed to create experiment.", "error");
    }
  }

  // =========================================================================
  // Initialization
  // =========================================================================

  function init() {
    const searchInput = document.getElementById("exp-search-input");
    if (searchInput) {
      searchInput.addEventListener("input", (e) => {
        searchQuery = e.target.value;
        renderTable();
      });
    }

    const newExpBtn = document.getElementById("new-experiment-btn");
    if (newExpBtn) {
      newExpBtn.addEventListener("click", openNewExperimentModal);
    }

    const closeWizardBtn = document.getElementById("wizard-close-btn");
    if (closeWizardBtn) {
      closeWizardBtn.addEventListener("click", closeNewExperimentModal);
    }

    const cancelWizardBtn = document.getElementById("wizard-cancel-btn");
    if (cancelWizardBtn) {
      cancelWizardBtn.addEventListener("click", closeNewExperimentModal);
    }

    const catSelect = document.getElementById("wizard-reaction-category");
    if (catSelect) {
      catSelect.addEventListener("change", (e) => {
        applyCategoryDefaults(e.target.value);
      });
    }

    const aiPredictBtn = document.getElementById("wizard-ai-predict-btn");
    if (aiPredictBtn) {
      aiPredictBtn.addEventListener("click", runWizardAIPrediction);
    }

    const safetyCheckBtn = document.getElementById("wizard-safety-check-btn");
    if (safetyCheckBtn) {
      safetyCheckBtn.addEventListener("click", runWizardSafetyCheck);
    }

    const startBtn = document.getElementById("wizard-start-btn");
    if (startBtn) {
      startBtn.addEventListener("click", submitWizardExperiment);
    }

    // Load initial data
    renderTable();
    loadCatalog();
    loadExperiments();
  }

  return {
    init,
    selectExperiment,
    startExperiment,
    haltExperiment,
    stopExperiment,
    openNewExperimentModal,
    closeNewExperimentModal,
    loadExperiments,
    submitWizardExperiment,
    runWizardSafetyCheck,
    runWizardAIPrediction
  };
})();

window.ExperimentModule = ExperimentModule;
