async function loadSetupStatus() {
  try {
    const data = await apiRequest("/auth/setup-status", { skipAuthRedirect: true });
    const bootstrapCard = document.getElementById("bootstrap-card");
    if (!data.has_super_admin) {
      bootstrapCard.classList.remove("hidden");
    } else {
      bootstrapCard.classList.add("hidden");
    }

    const select = document.getElementById("reg-college");
    if (data.colleges.length === 0) {
      select.innerHTML = '<option value="">No active colleges yet (ask Super Admin to add one)</option>';
    } else {
      select.innerHTML =
        '<option value="">-- Choose your college --</option>' +
        data.colleges
          .map((c) => `<option value="${c.id}">${escapeHtml(c.name)} (${escapeHtml(c.code)})</option>`)
          .join("");
    }
  } catch (err) {
    showToast(err.message, "error");
  }
}

function checkExistingSession() {
  const user = getUser();
  const token = getToken();
  const banner = document.getElementById("active-session-banner");
  if (!user || !token) return;

  banner.classList.remove("hidden");
  document.getElementById("active-session-text").textContent =
    `${user.full_name} (${user.email}) — Role: ${user.role.replace("_", " ").toUpperCase()}`;

  document.getElementById("go-dashboard-btn").onclick = () => {
    window.location.href = getDashboardPath(user.role);
  };
  document.getElementById("signout-home-btn").onclick = () => {
    clearSession();
    banner.classList.add("hidden");
    showToast("Signed out.", "info");
  };
}

document.addEventListener("DOMContentLoaded", () => {
  wireTabs();
  checkExistingSession();
  loadSetupStatus();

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

  document.getElementById("login-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const data = await apiRequest("/auth/login", {
        method: "POST",
        skipAuthRedirect: true,
        body: JSON.stringify({
          email: document.getElementById("login-email").value.trim(),
          password: document.getElementById("login-password").value,
        }),
      });
      saveSession(data.access_token, data.user);
      window.location.href = getDashboardPath(data.user.role);
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.getElementById("student-register-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const collegeId = Number(document.getElementById("reg-college").value);
    if (!collegeId) {
      showToast("Please select a college.", "error");
      return;
    }
    try {
      const data = await apiRequest("/auth/register-student", {
        method: "POST",
        skipAuthRedirect: true,
        body: JSON.stringify({
          college_id: collegeId,
          roll_number: document.getElementById("reg-roll").value.trim(),
          full_name: document.getElementById("reg-name").value.trim(),
          email: document.getElementById("reg-email").value.trim(),
          phone: document.getElementById("reg-phone").value.trim() || null,
          department: document.getElementById("reg-dept").value.trim(),
          semester: Number(document.getElementById("reg-sem").value),
          academic_year: document.getElementById("reg-year").value.trim(),
          password: document.getElementById("reg-password").value,
        }),
      });
      saveSession(data.access_token, data.user);
      window.location.href = getDashboardPath(data.user.role);
    } catch (err) {
      showToast(err.message, "error");
    }
  });
});
