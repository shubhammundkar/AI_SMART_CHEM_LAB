/**
 * SmartChem Lab - AI Predictions Module
 * Predictive model confidence, recent model outputs, and model accuracy Bar chart using Chart.js.
 * Connects to live FastAPI model evaluation endpoints and metadata.
 */

const PredictionsModule = (() => {
  let chartInstance = null;

  let predictionTrend = [
    { day: "Outcome", accuracy: 81.6 },
    { day: "Yield", accuracy: 61.1 },
    { day: "Anomaly", accuracy: 99.1 },
    { day: "Maint (AUC)", accuracy: 92.7 },
    { day: "Gas (R²)", accuracy: 59.9 }
  ];

  function initChart() {
    const canvas = document.getElementById("predictions-accuracy-chart");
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

    chartInstance = new Chart(ctx, {
      type: "bar",
      data: {
        labels: predictionTrend.map((d) => d.day),
        datasets: [
          {
            label: "Accuracy / ROC-AUC (%)",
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
            titleFont: { size: 11, family: "Inter, sans-serif" },
            bodyFont: { size: 11, family: "Inter, sans-serif" },
            padding: 8,
            cornerRadius: 6,
            displayColors: false,
            callbacks: {
              label: (context) => `Validation Score: ${context.parsed.y}%`
            }
          }
        },
        scales: {
          x: {
            grid: { display: false },
            ticks: {
              color: "#98a2b3",
              font: { size: 10, family: "Inter, sans-serif" }
            }
          },
          y: {
            min: 50,
            max: 100,
            grid: {
              color: "#edf0f4"
            },
            ticks: {
              stepSize: 5,
              color: "#98a2b3",
              font: { size: 10, family: "Inter, sans-serif" },
              callback: (val) => `${val}%`
            }
          }
        }
      }
    });
  }

  async function loadPredictionStatus() {
    if (!window.SmartChemAPI) return;
    try {
      const res = await window.SmartChemAPI.prediction.getAll();
      if (res && res.model_status && res.model_status.metadata && res.model_status.metadata.models) {
        const meta = res.model_status.metadata.models;
        predictionTrend = [
          { day: "Outcome", accuracy: Math.round(((meta.experiment_outcome?.accuracy || 0.816) * 1000)) / 10 },
          { day: "Yield", accuracy: Math.round(((meta.yield_prediction?.r2_score || 0.611) * 1000)) / 10 },
          { day: "Anomaly", accuracy: Math.round(((meta.sensor_anomaly?.accuracy || 0.991) * 1000)) / 10 },
          { day: "Maint (AUC)", accuracy: Math.round(((meta.predictive_maintenance?.roc_auc || 0.927) * 1000)) / 10 },
          { day: "Gas (R²)", accuracy: Math.round(((meta.gas_monitoring?.r2_score || 0.599) * 1000)) / 10 }
        ];
        if (chartInstance) {
          chartInstance.data.labels = predictionTrend.map((d) => d.day);
          chartInstance.data.datasets[0].data = predictionTrend.map((d) => d.accuracy);
          chartInstance.update();
        }
      }
    } catch (e) {
      console.warn("[PredictionsModule] Notice:", e);
    }
  }

  function init() {
    initChart();
    loadPredictionStatus();
  }

  return {
    init,
    initChart,
    loadPredictionStatus
  };
})();

window.PredictionsModule = PredictionsModule;
