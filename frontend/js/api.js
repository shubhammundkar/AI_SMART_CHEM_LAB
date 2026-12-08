/**
 * SmartChem Lab - Centralized API Service Layer
 * Connects the frontend to the FastAPI backend with token authentication,
 * explicit connection status tracking, and strict error handling.
 */

const API_BASE_URL = window.SMARTCHEM_API_URL || (
  window.location.protocol.startsWith("http")
    ? `${window.location.origin}/api`
    : "http://localhost:8000/api"
);

// Connection state tracking
window.SmartChemConnection = {
  isBackendOnline: false,
  lastError: null,
  activeUser: null
};

function getAuthHeader() {
  const token = localStorage.getItem("smartchem_token");
  return token ? { Authorization: `Bearer ${token}` } : {};
}

/**
 * Robust fetch wrapper.
 * Prioritizes real backend responses. Never masks auth or mutation errors with fake data.
 */
async function apiRequest(endpoint, options = {}) {
  const url = `${API_BASE_URL}${endpoint}`;
  const config = {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...getAuthHeader(),
      ...(options.headers || {})
    }
  };

  if (!config.body && config.method && config.method !== "GET" && config.method !== "HEAD") {
    config.body = "{}";
  }

  try {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 20000);
    config.signal = controller.signal;

    const response = await fetch(url, config);
    clearTimeout(timeoutId);

    window.SmartChemConnection.isBackendOnline = true;
    window.SmartChemConnection.lastError = null;

    if (!response.ok) {
      let errDetail = `Server error ${response.status}`;
      try {
        const errJson = await response.json();
        errDetail = errJson.detail || errJson.message || errDetail;
      } catch (e) {}

      // Handle 401 Unauthorized globally: clear token and notify UI
      if (response.status === 401) {
        localStorage.removeItem("smartchem_token");
        window.SmartChemConnection.activeUser = null;
        if (typeof window.onAuthExpired === "function") {
          window.onAuthExpired(errDetail);
        }
        throw new Error(errDetail);
      }

      console.warn(`[API] ${endpoint} returned status ${response.status}: ${errDetail}`);
      throw new Error(errDetail);
    }

    // Handle 204 No Content
    if (response.status === 204) {
      return null;
    }

    return await response.json();
  } catch (err) {
    if (err.name === "AbortError") {
      window.SmartChemConnection.isBackendOnline = false;
      window.SmartChemConnection.lastError = "Request timed out.";
      throw new Error("Request timed out connecting to SmartChem server.");
    }

    if (!window.SmartChemConnection.lastError) {
      window.SmartChemConnection.lastError = err.message;
    }
    throw err;
  }
}

// -----------------------------------------------------------------------------
// Authentication API
// -----------------------------------------------------------------------------
const authAPI = {
  login: async (credentials) => {
    const res = await apiRequest("/auth/login", {
      method: "POST",
      body: JSON.stringify(credentials)
    });
    if (res && (res.token || res.access_token)) {
      const token = res.token || res.access_token;
      localStorage.setItem("smartchem_token", token);
      window.SmartChemConnection.activeUser = res.user;
    }
    return res;
  },

  register: async (userData) => {
    const res = await apiRequest("/auth/register", {
      method: "POST",
      body: JSON.stringify(userData)
    });
    if (res && (res.token || res.access_token)) {
      const token = res.token || res.access_token;
      localStorage.setItem("smartchem_token", token);
      window.SmartChemConnection.activeUser = res.user;
    }
    return res;
  },

  logout: async () => {
    localStorage.removeItem("smartchem_token");
    window.SmartChemConnection.activeUser = null;
    try {
      return await apiRequest("/auth/logout", { method: "POST" });
    } catch (err) {
      return { success: true };
    }
  },

  profile: async () => {
    return await apiRequest("/auth/profile");
  }
};

// -----------------------------------------------------------------------------
// Laboratory & Telemetry API
// -----------------------------------------------------------------------------
const laboratoryAPI = {
  getStatus: async () => {
    return apiRequest("/laboratory/status");
  },

  getSensors: async () => {
    return apiRequest("/laboratory/sensors");
  },

  getSensorHistory: async (params) => {
    return apiRequest("/laboratory/sensors/history");
  },

  getDigitalTwin: async () => {
    return apiRequest("/laboratory/digital-twin");
  },

  tickSimulation: async () => {
    return apiRequest("/laboratory/simulate/tick", { method: "POST" });
  },

  injectFault: async (equipmentId, faultType) => {
    return apiRequest("/laboratory/simulate/inject-fault", {
      method: "POST",
      body: JSON.stringify({ equipment_id: equipmentId, fault_type: faultType })
    });
  },

  resetFaults: async () => {
    return apiRequest("/laboratory/simulate/reset", { method: "POST" });
  },

  clearFaults: async () => {
    return apiRequest("/laboratory/simulate/clear-faults", { method: "POST" });
  }
};

// -----------------------------------------------------------------------------
// Experiments API
// -----------------------------------------------------------------------------
const experimentAPI = {
  getCatalog: async () => {
    return apiRequest("/experiments/catalog");
  },

  preCheck: async (params) => {
    return apiRequest("/experiments/pre-check", {
      method: "POST",
      body: JSON.stringify(params)
    });
  },

  getAll: async (params) => {
    return apiRequest("/experiments");
  },

  getById: async (id) => {
    return apiRequest(`/experiments/${id}`);
  },

  create: async (data) => {
    return apiRequest("/experiments", {
      method: "POST",
      body: JSON.stringify(data)
    });
  },

  start: async (id) => {
    return apiRequest(`/experiments/${id}/start`, { method: "POST" });
  },

  stop: async (id) => {
    return apiRequest(`/experiments/${id}/stop`, { method: "POST" });
  },

  halt: async (id) => {
    return apiRequest(`/experiments/${id}/halt`, { method: "POST" });
  },

  delete: async (id) => {
    return apiRequest(`/experiments/${id}`, { method: "DELETE" });
  }
};

// -----------------------------------------------------------------------------
// Equipment API
// -----------------------------------------------------------------------------
const equipmentAPI = {
  getAll: async () => {
    return apiRequest("/equipment");
  },

  getById: async (id) => {
    return apiRequest(`/equipment/${id}`);
  },

  getHealth: async (id) => {
    return apiRequest(`/equipment/${id}/health`);
  },

  getMaintenanceHistory: async (id) => {
    return apiRequest(`/equipment/${id}/maintenance`);
  }
};

// -----------------------------------------------------------------------------
// AI Predictions API
// -----------------------------------------------------------------------------
const predictionAPI = {
  getAll: async () => {
    return apiRequest("/predictions");
  },

  getExperimentPrediction: async (data) => {
    return apiRequest("/predictions/experiment", {
      method: "POST",
      body: JSON.stringify(data)
    });
  },

  getAnomalyPrediction: async (data) => {
    return apiRequest("/predictions/anomaly", {
      method: "POST",
      body: JSON.stringify(data)
    });
  },

  getMaintenancePrediction: async (data) => {
    return apiRequest("/predictions/maintenance", {
      method: "POST",
      body: JSON.stringify(data)
    });
  },

  getGasPrediction: async (data) => {
    return apiRequest("/predictions/gas", {
      method: "POST",
      body: JSON.stringify(data)
    });
  }
};

// -----------------------------------------------------------------------------
// Safety Alerts API
// -----------------------------------------------------------------------------
const alertsAPI = {
  getAll: async (params) => {
    return apiRequest("/alerts");
  },

  acknowledge: async (id) => {
    return apiRequest(`/alerts/${id}/acknowledge`, { method: "PATCH" });
  },

  resolve: async (id) => {
    return apiRequest(`/alerts/${id}/resolve`, { method: "PATCH" });
  },

  dismiss: async (id) => {
    return apiRequest(`/alerts/${id}`, { method: "DELETE" });
  }
};

// -----------------------------------------------------------------------------
// Reports API
// -----------------------------------------------------------------------------
const reportsAPI = {
  getAll: async () => {
    return apiRequest("/reports");
  },

  getById: async (id) => {
    return apiRequest(`/reports/${id}`);
  },

  generate: async (data) => {
    return apiRequest("/reports/generate", {
      method: "POST",
      body: JSON.stringify(data)
    });
  },

  downloadUrl: (id) => `${API_BASE_URL}/reports/${id}/download`
};

// Convenient method aliases
laboratoryAPI.advanceTick = laboratoryAPI.tickSimulation;
experimentAPI.list = experimentAPI.getAll;
equipmentAPI.list = equipmentAPI.getAll;
predictionAPI.list = predictionAPI.getAll;
predictionAPI.getHistory = predictionAPI.getAll;
alertsAPI.list = alertsAPI.getAll;
reportsAPI.list = reportsAPI.getAll;

// Attach globally
window.SmartChemAPI = {
  auth: authAPI,
  laboratory: laboratoryAPI,
  experiment: experimentAPI,
  experiments: experimentAPI,
  equipment: equipmentAPI,
  prediction: predictionAPI,
  predictions: predictionAPI,
  alerts: alertsAPI,
  reports: reportsAPI
};
