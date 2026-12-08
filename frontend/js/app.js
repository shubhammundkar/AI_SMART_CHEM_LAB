/**
 * SmartChem Lab - Main Application Shell & Router
 * Manages SPA page navigation, responsive sidebar, breadcrumbs, user authentication state,
 * login/logout lifecycle, and module initialization.
 */

const pageTitles = {
  dashboard: "Dashboard",
  "digital-twin": "Digital Twin",
  experiments: "Experiments",
  simulator: "Process Simulator",
  scada: "Live SCADA",
  equipment: "Equipment",
  predictions: "AI Predictions",
  alerts: "Safety Alerts",
  reports: "Reports"
};

let currentPage = "dashboard";

function showPage(pageId) {
  if (!pageTitles[pageId]) {
    pageId = "dashboard";
  }

  currentPage = pageId;

  // 1. Update navigation items
  document.querySelectorAll(".nav-item").forEach((btn) => {
    const target = btn.getAttribute("data-page");
    const isActive = target === pageId;
    btn.classList.toggle("active", isActive);

    // Update Chevron
    const existingChevron = btn.querySelector(".nav-chevron");
    if (isActive && !existingChevron) {
      const chevron = document.createElement("i");
      chevron.setAttribute("data-lucide", "chevron-right");
      chevron.className = "nav-chevron";
      chevron.style.width = "16px";
      chevron.style.height = "16px";
      btn.appendChild(chevron);
    } else if (!isActive && existingChevron) {
      existingChevron.remove();
    }
  });

  // 2. Update Breadcrumb
  const breadcrumbEl = document.getElementById("breadcrumb-current");
  if (breadcrumbEl) {
    breadcrumbEl.textContent = pageTitles[pageId];
  }

  // 3. Switch active page view
  document.querySelectorAll(".page-view").forEach((view) => {
    view.classList.remove("active");
  });

  const activeView = document.getElementById(`view-${pageId}`);
  if (activeView) {
    activeView.classList.add("active");
  }

  // 4. Close mobile sidebar if open
  closeSidebar();

  // 5. Recreate icons
  if (window.lucide) {
    window.lucide.createIcons();
  }

  // 6. Refresh charts or 3D viewport if view has canvas
  if (pageId === "dashboard" && window.DashboardModule) {
    setTimeout(() => window.DashboardModule.initChart(), 50);
  } else if (pageId === "predictions" && window.PredictionsModule) {
    setTimeout(() => window.PredictionsModule.initChart(), 50);
  } else if (pageId === "digital-twin") {
    setTimeout(() => {
      if (window.Twin3D && typeof window.Twin3D.onResize === "function") {
        window.Twin3D.onResize();
      }
      if (window.DigitalTwinModule && typeof window.DigitalTwinModule.syncWithBackend === "function") {
        window.DigitalTwinModule.syncWithBackend();
      }
    }, 50);
  } else if (pageId === "scada") {
    setTimeout(() => {
      if (window.Reactor3D) {
        window.Reactor3D.init("scada-reactor-3d");
        window.Reactor3D.onResize();
      }
    }, 50);
  }

  // Scroll to top of main content
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function openSidebar() {
  const sidebar = document.getElementById("app-sidebar");
  const overlay = document.getElementById("sidebar-overlay");
  if (sidebar) sidebar.classList.add("sidebar-open");
  if (overlay) overlay.style.display = "block";
}

function closeSidebar() {
  const sidebar = document.getElementById("app-sidebar");
  const overlay = document.getElementById("sidebar-overlay");
  if (sidebar) sidebar.classList.remove("sidebar-open");
  if (overlay) overlay.style.display = "none";
}

// -----------------------------------------------------------------------------
// Authentication & Topbar User Management
// -----------------------------------------------------------------------------
function updateAuthUI() {
  const container = document.getElementById("user-auth-widget");
  if (!container) return;

  const token = localStorage.getItem("smartchem_token");
  const user = window.SmartChemConnection?.activeUser;

  if (token && user) {
    const initials = user.full_name
      ? user.full_name.split(" ").map((n) => n[0]).join("").toUpperCase().slice(0, 2)
      : (user.username || "US").slice(0, 2).toUpperCase();

    container.innerHTML = `
      <div class="user-profile-badge">
        <div class="user-avatar" id="topbar-user-avatar">${initials}</div>
        <div class="user-meta">
          <strong id="topbar-username">${user.username}</strong>
          <small id="topbar-user-role">${user.role || "Chemist"}</small>
        </div>
        <button id="topbar-logout-btn" class="logout-btn" title="Sign Out" type="button">
          <i data-lucide="log-out" style="width: 14px; height: 14px;"></i>
          <span>Sign Out</span>
        </button>
      </div>
    `;

    const logoutBtn = document.getElementById("topbar-logout-btn");
    if (logoutBtn) {
      logoutBtn.addEventListener("click", handleLogout);
    }
  } else {
    container.innerHTML = `
      <button id="topbar-login-btn" class="topbar-signin-btn" type="button">
        <i data-lucide="log-in" style="width: 15px; height: 15px;"></i>
        <span>Sign In</span>
      </button>
    `;

    const loginBtn = document.getElementById("topbar-login-btn");
    if (loginBtn) {
      loginBtn.addEventListener("click", () => showLoginModal());
    }
  }

  if (window.lucide) {
    window.lucide.createIcons();
  }
}

async function checkAuthState() {
  const token = localStorage.getItem("smartchem_token");
  if (!token) {
    window.SmartChemConnection.activeUser = null;
    updateAuthUI();
    return;
  }

  try {
    const profile = await window.SmartChemAPI.auth.profile();
    window.SmartChemConnection.activeUser = profile;
    updateAuthUI();
  } catch (err) {
    localStorage.removeItem("smartchem_token");
    window.SmartChemConnection.activeUser = null;
    updateAuthUI();
  }
}

async function handleLogout() {
  try {
    if (window.SmartChemAPI && window.SmartChemAPI.auth) {
      await window.SmartChemAPI.auth.logout();
    }
  } catch (e) {}

  localStorage.removeItem("smartchem_token");
  if (window.SmartChemConnection) {
    window.SmartChemConnection.activeUser = null;
  }
  updateAuthUI();
  if (window.showToast) {
    window.showToast("Signed out successfully.", "info");
  }
}

function showLoginModal() {
  const modal = document.getElementById("login-modal");
  if (modal) {
    modal.style.display = "flex";
    const userInp = document.getElementById("login-username");
    if (userInp) setTimeout(() => userInp.focus(), 100);
    const errEl = document.getElementById("login-error-msg");
    if (errEl) errEl.style.display = "none";
  }
}

function closeLoginModal() {
  const modal = document.getElementById("login-modal");
  if (modal) {
    modal.style.display = "none";
  }
}

async function handleLoginSubmit(e) {
  if (e) e.preventDefault();
  const username = document.getElementById("login-username")?.value?.trim();
  const password = document.getElementById("login-password")?.value;
  const errEl = document.getElementById("login-error-msg");

  if (!username || !password) {
    if (errEl) {
      errEl.textContent = "Please enter both username and password.";
      errEl.style.display = "block";
    }
    return;
  }

  try {
    const res = await window.SmartChemAPI.auth.login({ username, password });
    if (res && (res.token || res.access_token)) {
      closeLoginModal();
      updateAuthUI();
      if (window.showToast) {
        window.showToast(`Welcome back, ${res.user?.username || username}!`, "success");
      }
      // Refresh active modules
      if (window.AlertsModule && window.AlertsModule.loadAlerts) window.AlertsModule.loadAlerts();
      if (window.ExperimentModule && window.ExperimentModule.loadExperiments) window.ExperimentModule.loadExperiments();
      if (window.ReportsModule && window.ReportsModule.loadReports) window.ReportsModule.loadReports();
      if (window.DigitalTwinModule && window.DigitalTwinModule.syncWithBackend) window.DigitalTwinModule.syncWithBackend();
    } else {
      const msg = res?.error || "Invalid username or password.";
      if (errEl) {
        errEl.textContent = msg;
        errEl.style.display = "block";
      }
      if (window.showToast) {
        window.showToast(msg, "error");
      }
    }
  } catch (err) {
    const msg = err.message || "Login failed. Please check credentials.";
    if (errEl) {
      errEl.textContent = msg;
      errEl.style.display = "block";
    }
    if (window.showToast) {
      window.showToast(msg, "error");
    }
  }
}

// Global hook triggered by apiRequest on 401 Unauthorized
window.onAuthExpired = function (detail) {
  updateAuthUI();
  showLoginModal();
  if (window.showToast) {
    window.showToast(detail || "Authentication required. Please sign in.", "error");
  }
};

// Global initialization
document.addEventListener("DOMContentLoaded", () => {
  // Mobile drawer events
  const menuBtn = document.getElementById("mobile-menu-btn");
  const closeBtn = document.getElementById("mobile-sidebar-close");
  const overlay = document.getElementById("sidebar-overlay");

  if (menuBtn) menuBtn.addEventListener("click", openSidebar);
  if (closeBtn) closeBtn.addEventListener("click", closeSidebar);
  if (overlay) overlay.addEventListener("click", closeSidebar);

  // Topbar Alerts button
  const topbarAlertsBtn = document.getElementById("topbar-alerts-btn");
  if (topbarAlertsBtn) {
    topbarAlertsBtn.addEventListener("click", () => showPage("alerts"));
  }

  // Navigation clicks
  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.addEventListener("click", () => {
      const page = btn.getAttribute("data-page");
      if (page) showPage(page);
    });
  });

  // Login Modal Event Listeners
  const loginForm = document.getElementById("login-form");
  const loginSubmitBtn = document.getElementById("login-submit-btn");
  const loginCloseBtn = document.getElementById("login-close-btn");
  const loginCancelBtn = document.getElementById("login-cancel-btn");
  const loginModal = document.getElementById("login-modal");
  const loginFillDemoBtn = document.getElementById("login-fill-demo-btn");

  if (loginForm) loginForm.addEventListener("submit", handleLoginSubmit);
  if (loginSubmitBtn) loginSubmitBtn.addEventListener("click", handleLoginSubmit);
  if (loginCloseBtn) loginCloseBtn.addEventListener("click", closeLoginModal);
  if (loginCancelBtn) loginCancelBtn.addEventListener("click", closeLoginModal);
  if (loginModal) {
    loginModal.addEventListener("click", (e) => {
      if (e.target === loginModal) closeLoginModal();
    });
  }
  if (loginFillDemoBtn) {
    loginFillDemoBtn.addEventListener("click", () => {
      const uInp = document.getElementById("login-username");
      const pInp = document.getElementById("login-password");
      if (uInp) uInp.value = "admin";
      if (pInp) pInp.value = "Password@123";
    });
  }

  // Check auth state and populate topbar
  checkAuthState();

  // Initialize individual feature modules
  if (window.DashboardModule) window.DashboardModule.init();
  if (window.DigitalTwinModule) window.DigitalTwinModule.init();
  if (window.ExperimentModule) window.ExperimentModule.init();
  if (window.EquipmentModule) window.EquipmentModule.init();
  if (window.PredictionsModule) window.PredictionsModule.init();
  if (window.AlertsModule) window.AlertsModule.init();
  if (window.ReportsModule) window.ReportsModule.init();
  if (window.SimulatorModule) window.SimulatorModule.init();
  if (window.ScadaModule) window.ScadaModule.init();

  // Show initial page
  showPage("dashboard");

  // Re-render Lucide icons
  if (window.lucide) {
    window.lucide.createIcons();
  }
});

// Expose globally
window.showPage = showPage;
window.showLoginModal = showLoginModal;
window.closeLoginModal = closeLoginModal;
window.handleLoginSubmit = handleLoginSubmit;
window.handleLogout = handleLogout;
window.checkAuthState = checkAuthState;
