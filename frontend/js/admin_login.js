async function loadAdminSetupStatus() {
  try {
    const data = await apiRequest("/auth/setup-status", { skipAuthRedirect: true });
    const bootstrapCard = document.getElementById("bootstrap-card");
    if (!data.has_super_admin) {
      bootstrapCard.classList.remove("hidden");
    } else {
      bootstrapCard.classList.add("hidden");
    }
  } catch (err) {
    showToast(err.message, "error");
  }
}

function checkExistingAdminSession() {
  const user = getUser();
  const token = getToken();
  const banner = document.getElementById("active-session-banner");
  if (!user || !token) return;
  if (user.role !== "super_admin" && user.role !== "college_admin") return;

  banner.classList.remove("hidden");
  document.getElementById("active-session-text").textContent =
    `${user.full_name} (${user.email}) — Role: ${user.role.replace("_", " ").toUpperCase()}`;

  document.getElementById("go-dashboard-btn").onclick = () => {
    window.location.href = getDashboardPath(user.role);
  };
  document.getElementById("signout-admin-btn").onclick = () => {
    clearSession();
    banner.classList.add("hidden");
    showToast("Signed out of Admin Portal.", "info");
  };
}

document.addEventListener("DOMContentLoaded", () => {
  checkExistingAdminSession();
  loadAdminSetupStatus();

  document.getElementById("bootstrap-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const data = await apiRequest("/auth/bootstrap-super-admin", {
        method: "POST",
        skipAuthRedirect: true,
        body: JSON.stringify({
          full_name: document.getElementById("boot-name").value.trim(),
          email: document.getElementById("boot-email").value.trim(),
          password: document.getElementById("boot-password").value,
        }),
      });
      saveSession(data.access_token, data.user);
      window.location.href = getDashboardPath(data.user.role);
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.getElementById("admin-login-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const data = await apiRequest("/auth/login", {
        method: "POST",
        skipAuthRedirect: true,
        body: JSON.stringify({
          email: document.getElementById("admin-email").value.trim(),
          password: document.getElementById("admin-password").value,
        }),
      });

      if (data.user.role === "student") {
        showToast("This account is a Student account. Please use the Student Portal.", "error");
        return;
      }

      saveSession(data.access_token, data.user);
      window.location.href = getDashboardPath(data.user.role);
    } catch (err) {
      showToast(err.message, "error");
    }
  });
});
