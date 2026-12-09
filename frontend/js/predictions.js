/**
 * SmartChem Lab - AI Predictions Module
 * Populates all KPI cards, model cards, accuracy chart, and latest prediction log
 * strictly from live FastAPI backend endpoints (/api/predictions, /api/alerts, /api/laboratory/sensors).
 */

const PredictionsModule = (() => {
  let chartInstance = null;
  let pollTimer = null;
  let predictionTrend = [];

  function initChart() {
    const canvas = document.getElementById("predictions-accuracy-chart");
    if (!canvas) return;

    if (chartInstance) {
      chartInstance.destroy();
      chartInstance = null;
    }
    if (typeof Chart === "undefined") return;

    const ctx = canvas.getContext("2d");
    chartInstance = new Chart(ctx, {
      type: "bar",
      data: {
        labels: predictionTrend.map((d) => d.day),
        datasets: [
          {
            label: "Evaluated Score (%)",
            data: predictionTrend.map((d) => d.accuracy),
            backgroundColor: "#2563eb",
            borderRadius: { topLeft: 5, topRight: 5, bottomLeft: 0, bottomRight: 0 },
            borderSkipped: false,
            barThickness: 32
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
            padding: 8,
            cornerRadius: 6,
            displayColors: false,
            callbacks: { label: (c) => `Score: ${c.parsed.y}%` }
          }
        },
        scales: {
          x: { grid: { display: false }, ticks: { color: "#98a2b3", font: { size: 10 } } },
          y: {
            min: 0,
            max: 100,
            grid: { color: "#edf0f4" },
            ticks: { color: "#98a2b3", font: { size: 10 }, callback: (val) => `${val}%` }
          }
        }
      }
    });
  }

  function setCard(prefix, scorePct, resultText) {
    const scoreEl = document.getElementById(`${prefix}-score`);
    const barEl = document.getElementById(`${prefix}-bar`);
    const resEl = document.getElementById(`${prefix}-result`);
    if (scoreEl) scoreEl.textContent = scorePct != null ? `${scorePct.toFixed(1)}%` : "--";
    if (barEl) barEl.style.width = scorePct != null ? `${Math.min(100, Math.max(0, scorePct))}%` : "0%";
    if (resEl) resEl.textContent = resultText || "No runs yet";
  }

  function formatTypeLabel(type) {
    const map = {
      experiment_outcome: "Experiment Outcome",
      anomaly_detection: "Anomaly Detection",
      predictive_maintenance: "Equipment Maintenance",
      gas_forecast: "Gas Monitoring"
    };
    return map[type] || type || "Prediction";
  }

  async function loadPredictionStatus() {
    if (!window.SmartChemAPI) return;
    try {
      const [res, activeAlerts, sensors] = await Promise.all([
        window.SmartChemAPI.prediction.getAll(),
        window.SmartChemAPI.alerts.getAll({ status: "Active" }).catch(() => []),
        window.SmartChemAPI.laboratory.getSensors().catch(() => [])
      ]);

      const recent = Array.isArray(res?.recent_predictions) ? res.recent_predictions : [];
      const meta = res?.model_status?.metadata?.models || {};
      const modelsLoaded = Boolean(res?.model_status?.is_loaded);

      // Header badge
      const statusBadge = document.getElementById("pred-models-status-badge");
      if (statusBadge) {
        statusBadge.querySelector("span").textContent = modelsLoaded ? "Models active" : "Models offline";
      }

      // 1. Overview KPI cards (100% real DB & alert counts)
      const confEl = document.getElementById("pred-overall-confidence");
      if (confEl) {
        if (recent.length > 0) {
          const avgConf = recent.reduce((sum, p) => sum + Number(p.confidence || 0), 0) / recent.length;
          confEl.textContent = `${(avgConf * 100).toFixed(1)}%`;
        } else {
          confEl.textContent = "--";
        }
      }

      const countEl = document.getElementById("pred-total-count");
      if (countEl) countEl.textContent = String(recent.length);

      const riskCount = Array.isArray(activeAlerts) ? activeAlerts.length : 0;
      const riskEl = document.getElementById("pred-active-risks");
      const riskSubEl = document.getElementById("pred-active-risks-sub");
      if (riskEl) riskEl.textContent = String(riskCount).padStart(2, "0");
      if (riskSubEl) {
        riskSubEl.textContent = riskCount === 0 ? "All systems nominal" : `${riskCount} active alert(s) in lab`;
      }

      // 2. Real evaluated test metrics from model_metadata.json
      const outcomeAcc = meta.experiment_outcome?.accuracy != null ? meta.experiment_outcome.accuracy * 100 : null;
      const yieldR2 = meta.yield_prediction?.r2_score != null ? meta.yield_prediction.r2_score * 100 : null;
      const anomAcc = meta.sensor_anomaly?.accuracy != null ? meta.sensor_anomaly.accuracy * 100 : null;
      const maintAuc = meta.predictive_maintenance?.roc_auc != null ? meta.predictive_maintenance.roc_auc * 100 : null;
      const gasR2 = meta.gas_monitoring?.r2_score != null ? meta.gas_monitoring.r2_score * 100 : null;

      const avgScores = [outcomeAcc, anomAcc, maintAuc].filter((v) => v != null);
      const avgAccEl = document.getElementById("pred-avg-accuracy");
      if (avgAccEl) {
        avgAccEl.textContent = avgScores.length > 0
          ? `${(avgScores.reduce((a, b) => a + b, 0) / avgScores.length).toFixed(1)}%`
          : "--";
      }

      // Update Chart from real metadata
      predictionTrend = [
        { day: "Outcome (Acc)", accuracy: outcomeAcc != null ? Math.round(outcomeAcc * 10) / 10 : 0 },
        { day: "Yield (R²)", accuracy: yieldR2 != null ? Math.round(yieldR2 * 10) / 10 : 0 },
        { day: "Anomaly (Acc)", accuracy: anomAcc != null ? Math.round(anomAcc * 10) / 10 : 0 },
        { day: "Maint (AUC)", accuracy: maintAuc != null ? Math.round(maintAuc * 10) / 10 : 0 },
        { day: "Gas (R²)", accuracy: gasR2 != null ? Math.round(gasR2 * 10) / 10 : 0 }
      ];
      if (chartInstance) {
        chartInstance.data.labels = predictionTrend.map((d) => d.day);
        chartInstance.data.datasets[0].data = predictionTrend.map((d) => d.accuracy);
        chartInstance.update();
      }

      // 3. Individual Model Cards (real scores + latest DB prediction / live sensor)
      const latestByType = {};
      recent.forEach((p) => {
        if (!latestByType[p.prediction_type]) latestByType[p.prediction_type] = p;
      });

      const gasSensor = Array.isArray(sensors) ? sensors.find((s) => s.title === "Gas Concentration") : null;
      const gasStatus = latestByType.gas_forecast?.predicted_value || (gasSensor ? `${gasSensor.value} (${gasSensor.state})` : "No data");
      setCard("pred-card-gas", gasR2, gasStatus);

      const anomVal = latestByType.anomaly_detection?.predicted_value;
      setCard("pred-card-anom", anomAcc, anomVal ? (anomVal === "NONE" ? "Normal (NONE)" : anomVal) : "No runs yet");

      const maintVal = latestByType.predictive_maintenance?.predicted_value;
      setCard("pred-card-maint", maintAuc, maintVal || "No runs yet");

      const expVal = latestByType.experiment_outcome?.predicted_value;
      setCard("pred-card-exp", outcomeAcc, expVal || "No runs yet");

      // 4. Latest Predictions list from real DB records
      const listEl = document.getElementById("predictions-latest-list");
      if (listEl) {
        if (recent.length === 0) {
          listEl.innerHTML = `<div style="padding:18px; text-align:center; color:var(--text-muted); font-size:12px;">No predictions logged yet. Run an experiment or Process Simulator to generate live AI inferences.</div>`;
        } else {
          listEl.innerHTML = recent.slice(0, 6).map((p) => {
            const confPct = p.confidence != null ? `${(Number(p.confidence) * 100).toFixed(1)}%` : "--";
            const eq = p.equipment_id ? ` · ${p.equipment_id}` : "";
            const isWarn = String(p.predicted_value || "").match(/FAIL|UNSTABLE|YES|HIGH|RUNAWAY|LEAK|DRIFT/i);
            return `
              <div class="prediction-list-item">
                <div class="prediction-list-icon ${isWarn ? "orange" : "green"}">
                  <i data-lucide="${isWarn ? "alert-triangle" : "beaker"}" style="width: 18px; height: 18px;"></i>
                </div>
                <div>
                  <strong>${formatTypeLabel(p.prediction_type)}${eq}</strong>
                  <span>${p.predicted_value || "--"} · ${confPct}</span>
                </div>
                <i data-lucide="${isWarn ? "alert-triangle" : "check-circle-2"}" class="${isWarn ? "warning-icon" : "success-icon"}" style="width: 17px; height: 17px;"></i>
              </div>
            `;
          }).join("");
          if (window.lucide) window.lucide.createIcons();
        }
      }
    } catch (e) {
      console.warn("[PredictionsModule] Notice:", e);
    }
  }

  function init() {
    initChart();
    loadPredictionStatus();
    if (!pollTimer) {
      pollTimer = setInterval(loadPredictionStatus, 5000);
    }
  }

  return { init, initChart, loadPredictionStatus };
})();

window.PredictionsModule = PredictionsModule;
