let currentUser = null;
let collegeId = null;

async function loadCollegeStats() {
  const stats = await apiRequest(`/colleges/${collegeId}/stats`);
  document.getElementById("college-title").textContent = `${stats.college_name} (${stats.college_code})`;
  document.getElementById("stat-students").textContent = stats.total_students;
  document.getElementById("stat-pending-count").textContent = stats.pending_fees_count;
  document.getElementById("stat-pending-amt").textContent = formatCurrency(stats.pending_fees_amount);
  document.getElementById("stat-collected").textContent = formatCurrency(stats.total_collected);
}

async function loadStudents() {
  const students = await apiRequest(`/colleges/${collegeId}/students`);
  const tbody = document.getElementById("students-tbody");
  const select = document.getElementById("fee-student");

  if (students.length === 0) {
    tbody.innerHTML = '<tr><td colspan="6" class="muted">No students added yet.</td></tr>';
    select.innerHTML = '<option value="">Add a student first</option>';
    return;
  }

  tbody.innerHTML = students
    .map(
      (s) => `
      <tr>
        <td><strong>${escapeHtml(s.roll_number)}</strong></td>
        <td>${escapeHtml(s.full_name)}</td>
        <td>${escapeHtml(s.email)}</td>
        <td>${escapeHtml(s.department)}</td>
        <td>Sem ${s.semester}</td>
        <td>${escapeHtml(s.academic_year)}</td>
      </tr>`
    )
    .join("");

  select.innerHTML =
    '<option value="">-- Select Student --</option>' +
    students
      .map((s) => `<option value="${s.id}">${escapeHtml(s.full_name)} (${escapeHtml(s.roll_number)})</option>`)
      .join("");
}

async function loadFees() {
  const fees = await apiRequest(`/colleges/${collegeId}/fees`);
  const tbody = document.getElementById("fees-tbody");
  if (fees.length === 0) {
    tbody.innerHTML = '<tr><td colspan="8" class="muted">No fee records assigned yet.</td></tr>';
    return;
  }
  tbody.innerHTML = fees
    .map((f) => {
      const badgeClass = f.status === "paid" ? "badge-ok" : f.status === "pending" ? "badge-warn" : "badge-error";
      const deleteBtn =
        f.status !== "paid"
          ? `<button class="btn btn-danger btn-sm" type="button" onclick="removeFee(${f.id})">Delete</button>`
          : '<span class="muted">Locked</span>';
      return `
      <tr>
        <td>${escapeHtml(f.student_name || "Unassigned")}</td>
        <td>${escapeHtml(f.student_roll_number || "-")}</td>
        <td><strong>${escapeHtml(f.title)}</strong></td>
        <td>${escapeHtml(f.category)}</td>
        <td>${formatCurrency(f.amount)}</td>
        <td>${escapeHtml(f.due_date)}</td>
        <td><span class="badge ${badgeClass}">${escapeHtml(f.status.toUpperCase())}</span></td>
        <td>${deleteBtn}</td>
      </tr>`;
    })
    .join("");
}

async function loadReceipts() {
  const receipts = await apiRequest(`/colleges/${collegeId}/receipts`);
  const tbody = document.getElementById("receipts-tbody");
  if (receipts.length === 0) {
    tbody.innerHTML = '<tr><td colspan="7" class="muted">No payments or receipts yet.</td></tr>';
    return;
  }
  tbody.innerHTML = receipts
    .map(
      (r) => `
      <tr>
        <td><strong>${escapeHtml(r.receipt_number)}</strong></td>
        <td>${escapeHtml(r.student_name)} (${escapeHtml(r.roll_number)})</td>
        <td>${escapeHtml(r.fee_title)}</td>
        <td>${formatCurrency(r.amount_paid)}</td>
        <td><code>${escapeHtml(r.gateway_payment_id || "-")}</code></td>
        <td>${
          r.email_sent
            ? '<span class="badge badge-ok">Sent</span>'
            : '<span class="badge badge-warn">Not Sent</span>'
        }</td>
        <td style="display:flex; gap:0.4rem; flex-wrap:wrap;">
          <button class="btn btn-primary btn-sm" type="button" onclick="handleDownload(${r.id}, '${escapeHtml(r.receipt_number)}')">PDF</button>
          <button class="btn btn-outline btn-sm" type="button" onclick="handleResend(${r.id})">Resend Email</button>
        </td>
      </tr>`
    )
    .join("");
}

async function removeFee(feeId) {
  try {
    await apiRequest(`/colleges/${collegeId}/fees/${feeId}`, { method: "DELETE" });
    showToast("Fee deleted.", "info");
    await refreshAll();
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function handleDownload(receiptId, receiptNumber) {
  try {
    await downloadReceiptPdf(collegeId, receiptId, receiptNumber);
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function handleResend(receiptId) {
  try {
    const res = await apiRequest(`/colleges/${collegeId}/receipts/${receiptId}/resend-email`, {
      method: "POST",
    });
    showToast(res.detail, res.email_sent ? "ok" : "info");
    await loadReceipts();
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function loadCollegeBankDetails() {
  const college = await apiRequest(`/colleges/${collegeId}`);
  document.getElementById("bank-upi").value = college.upi_id || "";
  document.getElementById("bank-name").value = college.bank_name || "";
  document.getElementById("bank-acc-name").value = college.bank_account_name || "";
  document.getElementById("bank-acc-no").value = college.bank_account_number || "";
  document.getElementById("bank-ifsc").value = college.bank_ifsc || "";
}

async function refreshAll() {
  await Promise.all([loadCollegeStats(), loadStudents(), loadFees(), loadReceipts(), loadCollegeBankDetails()]);
}

document.addEventListener("DOMContentLoaded", async () => {
  currentUser = requireAuth("college_admin");
  if (!currentUser) return;

  collegeId = currentUser.college_id;
  document.getElementById("user-badge").textContent = `${currentUser.full_name} (Admin)`;
  wireLogoutButton();
  wireTabs();

  const defaultDue = new Date(Date.now() + 14 * 86400000).toISOString().split("T")[0];
  document.getElementById("fee-due").value = defaultDue;
  document.getElementById("bulk-due").value = defaultDue;

  try {
    await refreshAll();
  } catch (err) {
    showToast(err.message, "error");
  }

  document.getElementById("add-student-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await apiRequest(`/colleges/${collegeId}/students`, {
        method: "POST",
        body: JSON.stringify({
          roll_number: document.getElementById("stu-roll").value.trim(),
          full_name: document.getElementById("stu-name").value.trim(),
          email: document.getElementById("stu-email").value.trim(),
          phone: document.getElementById("stu-phone").value.trim() || null,
          department: document.getElementById("stu-dept").value.trim(),
          semester: Number(document.getElementById("stu-sem").value),
          academic_year: document.getElementById("stu-year").value.trim(),
          password: document.getElementById("stu-password").value,
        }),
      });
      e.target.reset();
      showToast("Student added with login access.", "ok");
      await refreshAll();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.getElementById("add-fee-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await apiRequest(`/colleges/${collegeId}/fees`, {
        method: "POST",
        body: JSON.stringify({
          student_id: Number(document.getElementById("fee-student").value),
          title: document.getElementById("fee-title").value.trim(),
          category: document.getElementById("fee-cat").value,
          amount: document.getElementById("fee-amount").value,
          due_date: document.getElementById("fee-due").value,
          academic_year: document.getElementById("fee-year").value.trim(),
        }),
      });
      e.target.reset();
      document.getElementById("fee-due").value = defaultDue;
      document.getElementById("fee-year").value = "2026-2027";
      showToast("Fee assigned successfully.", "ok");
      await refreshAll();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.getElementById("bulk-fee-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const dept = document.getElementById("bulk-dept").value.trim();
    const semRaw = document.getElementById("bulk-sem").value;
    try {
      const created = await apiRequest(`/colleges/${collegeId}/fees/bulk`, {
        method: "POST",
        body: JSON.stringify({
          title: document.getElementById("bulk-title").value.trim(),
          category: document.getElementById("bulk-cat").value,
          amount: document.getElementById("bulk-amount").value,
          due_date: document.getElementById("bulk-due").value,
          academic_year: document.getElementById("bulk-year").value.trim(),
          department: dept || null,
          semester: semRaw ? Number(semRaw) : null,
        }),
      });
      e.target.reset();
      document.getElementById("bulk-due").value = defaultDue;
      document.getElementById("bulk-year").value = "2026-2027";
      showToast(`Assigned fee to ${created.length} student(s).`, "ok");
      await refreshAll();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.getElementById("bank-details-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await apiRequest(`/colleges/${collegeId}/bank-details`, {
        method: "PATCH",
        body: JSON.stringify({
          upi_id: document.getElementById("bank-upi").value.trim() || null,
          bank_name: document.getElementById("bank-name").value.trim() || null,
          bank_account_name: document.getElementById("bank-acc-name").value.trim() || null,
          bank_account_number: document.getElementById("bank-acc-no").value.trim() || null,
          bank_ifsc: document.getElementById("bank-ifsc").value.trim() || null,
        }),
      });
      showToast("College Bank & UPI details saved.", "ok");
      await loadCollegeBankDetails();
    } catch (err) {
      showToast(err.message, "error");
    }
  });
});
