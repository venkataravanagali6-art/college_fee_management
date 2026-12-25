const IS_LOCAL_HOST =
  window.location.hostname === "127.0.0.1" ||
  window.location.hostname === "localhost";
const HEALTH_BASE_URL = IS_LOCAL_HOST ? "http://127.0.0.1:8000" : "";
const API_BASE_URL = `${HEALTH_BASE_URL}/api/v1`;

const TOKEN_KEY = "college_fee_token";
const USER_KEY = "college_fee_user";

function saveSession(token, user) {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

function getUser() {
  const raw = localStorage.getItem(USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

function clearSession() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

function getLoginPath(role) {
  if (role === "super_admin" || role === "college_admin") {
    return "/pages/admin/login.html";
  }
  return "/pages/login.html";
}

function getDashboardPath(role) {
  if (role === "super_admin") return "/pages/super_admin/dashboard.html";
  if (role === "college_admin") return "/pages/college_admin/dashboard.html";
  return "/pages/student/dashboard.html";
}

function requireAuth(expectedRole) {
  const token = getToken();
  const user = getUser();
  if (!token || !user) {
    window.location.href = getLoginPath(expectedRole);
    return null;
  }
  if (expectedRole && user.role !== expectedRole) {
    window.location.href = getDashboardPath(user.role);
    return null;
  }
  return user;
}

function escapeHtml(value) {
  if (value === null || value === undefined) return "";
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function formatCurrency(amount) {
  const num = Number(amount || 0);
  return "₹" + num.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function showToast(message, type = "info") {
  let toast = document.getElementById("app-toast");
  if (!toast) {
    toast = document.createElement("div");
    toast.id = "app-toast";
    toast.className = "toast";
    document.body.appendChild(toast);
  }
  toast.textContent = message;
  toast.className = `toast show ${type}`;
  clearTimeout(window.__toastTimer);
  window.__toastTimer = setTimeout(() => {
    toast.classList.remove("show");
  }, 4000);
}

async function apiRequest(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  const token = getToken();
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  if (options.body && !(options.body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
  });

  if (response.status === 401 && !options.skipAuthRedirect) {
    const user = getUser();
    const redirectPath = getLoginPath(user ? user.role : null);
    clearSession();
    window.location.href = redirectPath;
    throw new Error("Session expired. Please sign in again.");
  }

  if (response.status === 204) {
    return null;
  }

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.detail || `Request failed (${response.status})`);
  }
  return data;
}

async function downloadReceiptPdf(collegeId, receiptId, receiptNumber) {
  const token = getToken();
  const response = await fetch(
    `${API_BASE_URL}/colleges/${collegeId}/receipts/${receiptId}/download`,
    {
      headers: { Authorization: `Bearer ${token}` },
    }
  );
  if (!response.ok) {
    throw new Error("Could not download PDF receipt.");
  }
  const blob = await response.blob();
  const url = window.URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `${receiptNumber}.pdf`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(url);
}

function wireLogoutButton() {
  const btn = document.getElementById("logout-btn");
  if (btn) {
    btn.addEventListener("click", () => {
      const user = getUser();
      const redirectPath = getLoginPath(user ? user.role : null);
      clearSession();
      window.location.href = redirectPath;
    });
  }
}

function wireTabs() {
  const buttons = document.querySelectorAll(".tab-btn");
  buttons.forEach((btn) => {
    btn.addEventListener("click", () => {
      const targetId = btn.dataset.tab;
      buttons.forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      const panel = document.getElementById(targetId);
      if (panel) panel.classList.add("active");
    });
  });
}
