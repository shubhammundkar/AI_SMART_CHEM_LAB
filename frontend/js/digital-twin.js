/**
 * SmartChem Lab - Digital Twin Module
 * Coordinates the 3D WebGL laboratory visual layer (Twin3D) with real-time FastAPI telemetry sync.
 * Supports all 8 laboratory equipment stations with dynamic model rendering, interactive selection,
 * live telemetry binding, and graceful 2D fallback if WebGL is unavailable.
 */

const DigitalTwinModule = (() => {
  let equipmentList = [];
  let selectedEquipmentId = "EQ-LAB-01";
  let pollInterval = null;
  let is3DActive = false;

  const TYPE_ICONS = {
    flow_reactor: "beaker",
    jacketed_reactor: "flask-conical",
    microreactor: "activity",
    glass_lined_stirred_tank: "thermometer",
    photochemical_reactor: "activity",
    continuous_stirred_tank: "activity",
    packed_bed_column: "gauge",
    batch_crystallizer: "beaker"
  };

  const TYPE_NAMES = {
    flow_reactor: "Continuous Flow Reactor",
    jacketed_reactor: "Jacketed Stirred Reactor",
    microreactor: "Microreactor Flow System",
    glass_lined_stirred_tank: "Glass-Lined Stirred Tank",
    photochemical_reactor: "Photochemical Hub Reactor",
    continuous_stirred_tank: "Continuous Stirred Tank (CSTR)",
    packed_bed_column: "Packed Bed Adsorption Column",
    batch_crystallizer: "Batch Cooling Crystallizer"
  };

  async function syncWithBackend() {
    if (!window.SmartChemAPI) return;
    try {
      const twin = await window.SmartChemAPI.laboratory.getDigitalTwin();
      if (twin && Array.isArray(twin.equipment)) {
        equipmentList = twin.equipment;

        // If 3D is active, update the Three.js scene
        if (is3DActive && window.Twin3D) {
          window.Twin3D.updateEquipment(equipmentList);
        } else if (!is3DActive) {
          render2DFallback();
        }

        // Populate dropdowns from live equipment list
        populateStationDropdowns(equipmentList);

        // Update selected object panel
        updateDetailPanel();

        // Update last sync timestamp in legend
        const syncLabel = document.getElementById("twin-last-sync");
        if (syncLabel) {
          syncLabel.textContent = `Last synchronization: ${new Date().toLocaleTimeString()}`;
        }

        // Update Active Injected Faults Status Label
        const activeFaults = equipmentList.filter((e) => e.active_fault && e.active_fault !== "NONE");
        const faultLabel = document.getElementById("sim-active-faults-label");
        if (faultLabel) {
          if (activeFaults.length > 0) {
            const summary = activeFaults.map((f) => `${f.equipment_id}: ${f.active_fault}`).join(", ");
            faultLabel.textContent = `Active Faults (${activeFaults.length}): ${summary}`;
            faultLabel.className = "status-pill danger";
          } else {
            faultLabel.textContent = "Active Faults: None";
            faultLabel.className = "status-pill safe";
          }
        }
      }
    } catch (e) {
      console.warn("[DigitalTwinModule] Sync notice:", e);
    }
  }

  function populateStationDropdowns(list) {
    if (!Array.isArray(list) || list.length === 0) return;

    const dropdownIds = ["twin-station-select", "sim-fault-equipment", "wizard-equipment-id"];
    dropdownIds.forEach((id) => {
      const el = document.getElementById(id);
      if (!el) return;

      const currentVal = el.value || selectedEquipmentId;
      if (el.options.length <= 1 || el.options[0].value === "") {
        el.innerHTML = list.map((eq) => {
          const eqId = eq.equipment_id || eq.id;
          const eqName = eq.name || TYPE_NAMES[eq.equipment_type] || eqId;
          return `<option value="${eqId}">${eqId} - ${eqName}</option>`;
        }).join("");

        if (currentVal && list.some((e) => (e.equipment_id || e.id) === currentVal)) {
          el.value = currentVal;
        } else {
          el.value = list[0].equipment_id || list[0].id;
        }
      } else {
        if (id === "twin-station-select" && el.value !== selectedEquipmentId) {
          el.value = selectedEquipmentId;
        }
      }
    });
  }

  function selectObject(id) {
    if (!id) return;
    // Map legacy alias IDs if any
    const aliasMap = {
      reactor: "EQ-LAB-01",
      beaker: "EQ-LAB-02",
      hood: "EQ-LAB-06",
      balance: "EQ-LAB-04",
      sensor: "EQ-LAB-05"
    };
    const mappedId = aliasMap[id] || id;

    selectedEquipmentId = mappedId;

    if (is3DActive && window.Twin3D) {
      window.Twin3D.selectEquipment(mappedId);
    }

    // Keep station selector & fault injection station dropdowns synchronized
    const twinSelect = document.getElementById("twin-station-select");
    if (twinSelect && twinSelect.value !== mappedId) {
      twinSelect.value = mappedId;
    }
    const faultSelect = document.getElementById("sim-fault-equipment");
    if (faultSelect && faultSelect.value !== mappedId) {
      faultSelect.value = mappedId;
    }

    updateDetailPanel();

    // If in 2D fallback, toggle selected classes
    if (!is3DActive) {
      document.querySelectorAll(".twin-fallback-card").forEach((card) => {
        card.classList.toggle("selected", card.getAttribute("data-id") === mappedId);
      });
    }
  }

  function updateDetailPanel() {
    const eq = equipmentList.find((e) => (e.equipment_id || e.id) === selectedEquipmentId) || equipmentList[0];

    const nameEl = document.getElementById("twin-sel-name");
    const typeEl = document.getElementById("twin-sel-type");
    const statusEl = document.getElementById("twin-sel-status");
    const tempEl = document.getElementById("twin-sel-temp");
    const pressEl = document.getElementById("twin-sel-pressure");
    const gasEl = document.getElementById("twin-sel-gas");
    const healthEl = document.getElementById("twin-sel-health");
    const healthBar = document.getElementById("twin-sel-health-bar");
    const iconContainer = document.getElementById("twin-sel-icon-container");

    if (!eq) {
      // Empty state
      if (nameEl) nameEl.textContent = selectedEquipmentId || "--";
      if (typeEl) typeEl.textContent = "--";
      if (statusEl) statusEl.textContent = "Standby";
      if (tempEl) tempEl.textContent = "--";
      if (pressEl) pressEl.textContent = "--";
      if (gasEl) gasEl.textContent = "--";
      if (healthEl) healthEl.textContent = "--%";
      if (healthBar) healthBar.style.width = "0%";
      return;
    }

    const eqType = eq.equipment_type || eq.type || "jacketed_reactor";
    const displayName = eq.name || TYPE_NAMES[eqType] || eq.equipment_id;
    let typeName = TYPE_NAMES[eqType] || eqType.replace(/_/g, " ").toUpperCase();
    const hasActiveFault = eq.active_fault && eq.active_fault !== "NONE";
    const scada = eq.scada || null;

    let statusText = hasActiveFault
      ? `Active Fault (${eq.active_fault})`
      : (eq.status === "RUNNING" ? "Currently Active" : (eq.status || "Operational"));
    let statusClass = hasActiveFault ? "danger" : (eq.status === "RUNNING" ? "online" : "healthy");

    if (scada && scada.active) {
      if (scada.interlock_tripped) {
        statusText = `INTERLOCK TRIPPED · ${scada.interlock_reason || "Safety Cutout"}`;
        statusClass = "danger";
      } else if (scada.vent_valve_open) {
        statusText = `RUNNING · VENT OPEN (${scada.conversion_pct}% conv)`;
        statusClass = "warning";
      } else {
        statusText = `LIVE SCADA (${scada.conversion_pct}% conv)`;
      }
      typeName = `${typeName} · Cooling ${scada.cooling_valve_pct}% · Feed ${scada.feed_pump_pct}%${scada.vent_valve_open ? " · VENT OPEN" : ""}`;
    }
    const iconName = TYPE_ICONS[eqType] || "flask-conical";

    const t = eq.telemetry || {};
    // Extract real telemetry values without hardcoded defaults
    const tempVal = t.temperature_degC != null ? `${Number(t.temperature_degC).toFixed(1)} °C` : (t.temperature != null ? `${Number(t.temperature).toFixed(1)} °C` : "--");

    let pressVal = "--";
    if (t.pressure_kPa != null) {
      const p = Number(t.pressure_kPa);
      pressVal = `${(p > 10.0 ? p / 100.0 : p).toFixed(2)} bar`;
    } else if (t.pressure != null) {
      const p = Number(t.pressure);
      pressVal = `${(p > 10.0 ? p / 100.0 : p).toFixed(2)} bar`;
    }

    const gasVal = t.gas_concentration_ppm != null ? `${Math.round(Number(t.gas_concentration_ppm))} ppm` : (t.gas != null ? `${Math.round(Number(t.gas))} ppm` : "--");

    const healthVal = eq.health_score != null ? Math.round(Number(eq.health_score)) : (eq.health != null ? Math.round(Number(eq.health)) : null);

    if (nameEl) nameEl.textContent = displayName;
    if (typeEl) typeEl.textContent = typeName;
    if (statusEl) {
      statusEl.textContent = statusText;
      statusEl.className = `status-dot ${statusClass}`;
    }

    if (tempEl) tempEl.textContent = tempVal;
    if (pressEl) pressEl.textContent = pressVal;
    if (gasEl) gasEl.textContent = gasVal;

    if (healthEl) healthEl.textContent = healthVal != null ? `${healthVal}%` : "--%";
    if (healthBar) healthBar.style.width = healthVal != null ? `${healthVal}%` : "0%";

    if (iconContainer) {
      iconContainer.innerHTML = `<i data-lucide="${iconName}" style="width: 27px; height: 27px;"></i>`;
      if (window.lucide) window.lucide.createIcons();
    }
  }

  function updateLiveTelemetry(temp, press, gas) {
    const eq = equipmentList.find((e) => (e.equipment_id || e.id) === selectedEquipmentId);
    if (eq) {
      if (!eq.telemetry) eq.telemetry = {};
      if (temp != null) eq.telemetry.temperature_degC = parseFloat(temp);
      if (press != null) eq.telemetry.pressure_kPa = parseFloat(press);
      if (gas != null) eq.telemetry.gas_concentration_ppm = parseFloat(gas);
      updateDetailPanel();
    }
  }

  function render2DFallback() {
    const floor = document.getElementById("digital-lab-floor");
    if (!floor) return;

    floor.innerHTML = `
      <div style="padding: 16px; height: 100%; overflow-y: auto;">
        <div style="margin-bottom: 12px; display: flex; justify-content: space-between; align-items: center;">
          <strong style="font-size: 13px; color: var(--text-main);">Laboratory Equipment Overview (2D Station Matrix)</strong>
          <span style="font-size: 10px; color: var(--text-muted);">8 Physical Units Synchronized</span>
        </div>
        <div style="display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 12px;" id="twin-fallback-grid">
          ${equipmentList.map((eq) => {
            const id = eq.equipment_id || eq.id;
            const isSel = id === selectedEquipmentId;
            const eqType = eq.equipment_type || eq.type || "jacketed_reactor";
            const name = eq.name || TYPE_NAMES[eqType] || id;
            const isRunning = eq.status === "RUNNING";
            const hasFault = eq.active_fault && eq.active_fault !== "NONE";
            const statusClass = hasFault ? "danger" : (isRunning ? "online" : "healthy");

            return `
              <div
                class="twin-fallback-card ${isSel ? 'selected' : ''}"
                data-id="${id}"
                style="padding: 12px; background: #fff; border: 2px solid ${isSel ? '#2563eb' : '#e2e8f0'}; border-radius: 8px; cursor: pointer; transition: all 0.2s;"
                onclick="DigitalTwinModule.selectObject('${id}')"
              >
                <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px;">
                  <span style="font-size: 10px; font-weight: 700; color: #64748b;">${id}</span>
                  <span class="status-badge ${statusClass}" style="font-size: 9px; padding: 2px 6px;">${eq.status || 'IDLE'}</span>
                </div>
                <strong style="display: block; font-size: 12px; color: #1e293b; margin-bottom: 4px;">${name}</strong>
                <span style="display: block; font-size: 10px; color: #64748b; margin-bottom: 8px;">${TYPE_NAMES[eqType] || eqType}</span>
                <div style="display: flex; justify-content: space-between; font-size: 10px; color: #475569; border-top: 1px solid #f1f5f9; padding-top: 6px;">
                  <span>Health: <strong>${eq.health_score || eq.health || 95}%</strong></span>
                  <span>Temp: <strong>${eq.telemetry?.temperature_degC ? eq.telemetry.temperature_degC.toFixed(1) + '°C' : '--'}</strong></span>
                </div>
              </div>
            `;
          }).join("")}
        </div>
      </div>
    `;
  }

  function init() {
    const floor = document.getElementById("digital-lab-floor");
    if (!floor) return;

    // Try initializing 3D visual layer
    if (window.Twin3D) {
      is3DActive = window.Twin3D.init(floor, (id, raw) => {
        selectObject(id);
      });
    }

    if (!is3DActive) {
      console.warn("[DigitalTwinModule] Initializing in clean 2D fallback mode.");
      render2DFallback();
    }

    // Link Station Selector Dropdown
    const stationSelect = document.getElementById("twin-station-select");
    if (stationSelect) {
      stationSelect.addEventListener("change", (e) => {
        selectObject(e.target.value);
      });
    }

    // Link "Open Equipment View" button
    const openDetailsBtn = document.getElementById("twin-open-equipment-btn");
    if (openDetailsBtn) {
      openDetailsBtn.addEventListener("click", () => {
        if (typeof window.showPage === "function") {
          window.showPage("equipment");
          if (window.EquipmentModule && window.EquipmentModule.selectEquipment) {
            window.EquipmentModule.selectEquipment(selectedEquipmentId);
          }
        }
      });
    }

    // Setup Simulation Controls
    const injectBtn = document.getElementById("sim-inject-fault-btn");
    const clearBtn = document.getElementById("sim-clear-faults-btn");
    const tickBtn = document.getElementById("sim-step-tick-btn");
    const statusBar = document.getElementById("sim-fault-status-bar");

    if (injectBtn) {
      injectBtn.addEventListener("click", async () => {
        const eqId = document.getElementById("sim-fault-equipment")?.value || selectedEquipmentId || "EQ-LAB-05";
        const faultType = document.getElementById("sim-fault-type")?.value || "COMBINED_THERMAL_RUNAWAY";
        try {
          if (window.SmartChemAPI) {
            await window.SmartChemAPI.laboratory.injectFault(eqId, faultType);
            await window.SmartChemAPI.laboratory.tickSimulation();
          }
          if (statusBar) {
            statusBar.style.display = "block";
            statusBar.innerHTML = `<span style="color: #b91c1c; font-weight: 600;">Fault Injected:</span> Active fault <strong>${faultType}</strong> triggered on station <strong>${eqId}</strong>.`;
          }
          if (window.showToast) window.showToast(`Fault injected on ${eqId}: ${faultType}`, "warning");
          selectObject(eqId);
          await syncWithBackend();
          if (window.AlertsModule && window.AlertsModule.loadAlerts) {
            window.AlertsModule.loadAlerts();
          }
        } catch (e) {
          if (window.showToast) window.showToast(e.message || "Failed to inject fault.", "error");
        }
      });
    }

    if (clearBtn) {
      clearBtn.addEventListener("click", async () => {
        try {
          if (window.SmartChemAPI) {
            await window.SmartChemAPI.laboratory.clearFaults();
            await window.SmartChemAPI.laboratory.tickSimulation();
          }
          if (statusBar) {
            statusBar.style.display = "block";
            statusBar.innerHTML = `<span style="color: #15803d; font-weight: 600;">Faults Cleared:</span> All simulated hardware faults and sensor drifts removed. Stations returning to nominal baselines.`;
          }
          if (window.showToast) window.showToast("All simulated faults cleared.", "success");
          await syncWithBackend();
          if (window.AlertsModule && window.AlertsModule.loadAlerts) {
            window.AlertsModule.loadAlerts();
          }
        } catch (e) {
          if (window.showToast) window.showToast(e.message || "Failed to clear faults.", "error");
        }
      });
    }

    if (tickBtn) {
      tickBtn.addEventListener("click", async () => {
        try {
          if (window.SmartChemAPI) {
            await window.SmartChemAPI.laboratory.tickSimulation();
          }
          if (window.showToast) window.showToast("Simulation step advanced (10s).", "info");
          await syncWithBackend();
          if (window.AlertsModule && window.AlertsModule.loadAlerts) {
            window.AlertsModule.loadAlerts();
          }
        } catch (e) {
          if (window.showToast) window.showToast(e.message || "Failed to advance simulation tick.", "error");
        }
      });
    }

    // Initial sync and start 3s polling
    syncWithBackend();

    if (!pollInterval) {
      pollInterval = setInterval(syncWithBackend, 3000);
    }
  }

  return {
    init,
    selectObject,
    updateLiveTelemetry,
    syncWithBackend
  };
})();

window.DigitalTwinModule = DigitalTwinModule;
