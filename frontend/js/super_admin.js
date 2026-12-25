let currentUser = null;

async function loadStats() {
  const stats = await apiRequest("/colleges/stats/platform");
  document.getElementById("stat-colleges").textContent = stats.total_colleges;
  document.getElementById("stat-active-colleges").textContent = stats.active_colleges;
  document.getElementById("stat-admins").textContent = stats.total_college_admins;
  document.getElementById("stat-students").textContent = stats.total_students;
  document.getElementById("stat-revenue").textContent = formatCurrency(stats.total_revenue);
}

async function loadColleges() {
  const colleges = await apiRequest("/colleges");
  const tbody = document.getElementById("colleges-tbody");
  const select = document.getElementById("adm-college");

  if (colleges.length === 0) {
    tbody.innerHTML = '<tr><td colspan="6" class="muted">No colleges registered yet.</td></tr>';
    select.innerHTML = '<option value="">No colleges available</option>';
    return;
  }

  tbody.innerHTML = colleges
    .map(
      (c) => `
      <tr>
        <td>${c.id}</td>
        <td><strong>${escapeHtml(c.name)}</strong></td>
        <td><span class="badge badge-info">${escapeHtml(c.code)}</span></td>
        <td>${escapeHtml(c.email)}</td>
        <td>${
          c.is_active
            ? '<span class="badge badge-ok">Active</span>'
            : '<span class="badge badge-error">Inactive</span>'
        }</td>
        <td>
          <button class="btn btn-outline btn-sm" type="button" onclick="toggleCollegeStatus(${c.id}, ${!c.is_active})">
            ${c.is_active ? "Deactivate" : "Activate"}
          </button>
        </td>
      </tr>`
    )
    .join("");

  select.innerHTML =
    '<option value="">-- Choose College --</option>' +
    colleges
      .map((c) => `<option value="${c.id}">${escapeHtml(c.name)} (${escapeHtml(c.code)})</option>`)
      .join("");
}

async function loadAdmins() {
  const admins = await apiRequest("/auth/college-admins");
  const tbody = document.getElementById("admins-tbody");
  if (admins.length === 0) {
    tbody.innerHTML = '<tr><td colspan="4" class="muted">No college admins created yet.</td></tr>';
    return;
  }
  tbody.innerHTML = admins
    .map(
      (a) => `
      <tr>
        <td><strong>${escapeHtml(a.full_name)}</strong></td>
        <td>${escapeHtml(a.email)}</td>
        <td>${escapeHtml(a.college_name || "")} (${escapeHtml(a.college_code || "")})</td>
        <td><span class="badge ${a.is_active ? "badge-ok" : "badge-error"}">${a.is_active ? "Active" : "Inactive"}</span></td>
      </tr>`
    )
    .join("");
}

async function toggleCollegeStatus(collegeId, nextActive) {
  try {
    await apiRequest(`/colleges/${collegeId}`, {
      method: "PATCH",
      body: JSON.stringify({ is_active: nextActive }),
    });
    showToast("College status updated.", "ok");
    await refreshAll();
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function refreshAll() {
  await Promise.all([loadStats(), loadColleges(), loadAdmins()]);
}

document.addEventListener("DOMContentLoaded", async () => {
  currentUser = requireAuth("super_admin");
  if (!currentUser) return;

  document.getElementById("user-badge").textContent = `${currentUser.full_name} (Super Admin)`;
  wireLogoutButton();
  wireTabs();

  try {
    await refreshAll();
  } catch (err) {
    showToast(err.message, "error");
  }

  document.getElementById("create-college-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await apiRequest("/colleges", {
        method: "POST",
        body: JSON.stringify({
          name: document.getElementById("col-name").value.trim(),
          code: document.getElementById("col-code").value.trim(),
          email: document.getElementById("col-email").value.trim(),
          phone: document.getElementById("col-phone").value.trim() || null,
          address: document.getElementById("col-address").value.trim() || null,
          upi_id: document.getElementById("col-upi").value.trim() || null,
          bank_name: document.getElementById("col-bank-name").value.trim() || null,
          bank_account_name: document.getElementById("col-acc-name").value.trim() || null,
          bank_account_number: document.getElementById("col-acc-no").value.trim() || null,
          bank_ifsc: document.getElementById("col-ifsc").value.trim() || null,
        }),
      });
      e.target.reset();
      showToast("College registered successfully.", "ok");
      await refreshAll();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.getElementById("create-admin-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await apiRequest("/auth/college-admins", {
        method: "POST",
        body: JSON.stringify({
          college_id: Number(document.getElementById("adm-college").value),
          full_name: document.getElementById("adm-name").value.trim(),
          email: document.getElementById("adm-email").value.trim(),
          password: document.getElementById("adm-password").value,
        }),
      });
      e.target.reset();
      showToast("College Admin account created.", "ok");
      await refreshAll();
    } catch (err) {
      showToast(err.message, "error");
    }
  });
});
