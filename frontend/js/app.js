let publicColleges = [];
let currentLookup = null;
let currentQrOrder = null;
let latestReceipt = null;

async function checkSystemStatus() {
  const statusEl = document.getElementById("system-status");
  try {
    const [healthRes, dbRes] = await Promise.all([
      fetch(`${HEALTH_BASE_URL}/health`),
      fetch(`${HEALTH_BASE_URL}/health/db`),
    ]);
    if (healthRes.ok && dbRes.ok) {
      statusEl.textContent = "API + MySQL Online";
    } else if (healthRes.ok) {
      statusEl.textContent = "API Online";
    } else {
      statusEl.textContent = "API Unavailable";
    }
  } catch {
    statusEl.textContent = "Backend Offline";
  }
}

function renderCollegeDetails(college) {
  const infoBody = document.getElementById("college-info-body");
  if (!college) {
    infoBody.classList.add("hidden");
    return;
  }
  infoBody.classList.remove("hidden");
  document.getElementById("disp-college-name").textContent = college.name;
  document.getElementById("disp-college-code").textContent = college.code;
  document.getElementById("disp-college-email").textContent = college.email || "-";
  document.getElementById("disp-college-phone").textContent = college.phone || "-";
  document.getElementById("disp-college-address").textContent = college.address || "-";

  document.getElementById("disp-college-upi").textContent =
    college.upi_id || `${college.code.toLowerCase()}fees@upi (Configure in Admin)`;
  document.getElementById("disp-college-bank").textContent = college.bank_name || "Not configured";
  document.getElementById("disp-college-acc-name").textContent = college.bank_account_name || college.name;
  document.getElementById("disp-college-acc-no").textContent = college.bank_account_number || "Not configured";
  document.getElementById("disp-college-ifsc").textContent = college.bank_ifsc || "Not configured";
}

async function loadPublicColleges() {
  try {
    const data = await apiRequest("/public/colleges", { skipAuthRedirect: true });
    publicColleges = data.colleges || [];
    const collegeSelect = document.getElementById("public-college-select");
    const sessionSelect = document.getElementById("public-session-select");
    const noCollegesAlert = document.getElementById("no-colleges-alert");

    if (publicColleges.length === 0) {
      noCollegesAlert.classList.remove("hidden");
      collegeSelect.innerHTML = '<option value="">No active colleges yet</option>';
      renderCollegeDetails(null);
    } else {
      noCollegesAlert.classList.add("hidden");
      collegeSelect.innerHTML = publicColleges
        .map((c) => `<option value="${c.id}">${escapeHtml(c.name)} (${escapeHtml(c.code)})</option>`)
        .join("");
      renderCollegeDetails(publicColleges[0]);
    }

    const sessions = data.sessions && data.sessions.length > 0 ? data.sessions : ["2026-2027"];
    sessionSelect.innerHTML =
      sessions.map((s) => `<option value="${escapeHtml(s)}">${escapeHtml(s)}</option>`).join("") +
      '<option value="all">All Sessions</option>';
    document.getElementById("lookup-session-display").value = sessionSelect.value;
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function lookupStudentFees() {
  const collegeId = Number(document.getElementById("public-college-select").value);
  const rollNumber = document.getElementById("lookup-roll").value.trim();
  const session = document.getElementById("public-session-select").value;

  if (!collegeId) {
    showToast("Please select a college first.", "error");
    return;
  }
  if (!rollNumber) {
    showToast("Please enter a Student Register Number.", "error");
    return;
  }

  try {
    const query = new URLSearchParams({
      college_id: String(collegeId),
      roll_number: rollNumber,
      academic_year: session,
    });
    const data = await apiRequest(`/public/lookup?${query.toString()}`, { skipAuthRedirect: true });
    currentLookup = data;
    renderStudentResults(data);

    // Automatically display QR Code for the first pending fee in this session
    const firstPending = (data.fees || []).find((f) => f.status === "pending");
    if (firstPending) {
      await showQrForFee(firstPending.id, false);
    } else {
      document.getElementById("qr-payment-section").classList.add("hidden");
    }
  } catch (err) {
    document.getElementById("student-result-section").classList.add("hidden");
    document.getElementById("qr-payment-section").classList.add("hidden");
    document.getElementById("student-receipts-section").classList.add("hidden");
    showToast(err.message, "error");
  }
}

function renderStudentResults(data) {
  const stuSection = document.getElementById("student-result-section");
  stuSection.classList.remove("hidden");

  document.getElementById("res-roll").textContent = data.student.roll_number;
  document.getElementById("res-name").textContent = data.student.full_name;
  document.getElementById("res-meta").textContent =
    `${data.student.department} | Semester ${data.student.semester} | Fee Session: ${data.academic_year || data.student.academic_year}`;
  document.getElementById("res-email").textContent = data.student.email;

  const feesTbody = document.getElementById("public-fees-tbody");
  if (!data.fees || data.fees.length === 0) {
    feesTbody.innerHTML = '<tr><td colspan="7" class="muted">No fees found for this fee session.</td></tr>';
  } else {
    feesTbody.innerHTML = data.fees
      .map((f) => {
        const badgeClass = f.status === "paid" ? "badge-ok" : f.status === "pending" ? "badge-warn" : "badge-error";
        const actionHtml =
          f.status === "pending"
            ? `<button class="btn btn-primary btn-sm" type="button" onclick="showQrForFee(${f.id})">Pay Now (QR Code)</button>`
            : '<span class="muted">Paid</span>';
        return `
        <tr>
          <td><strong>${escapeHtml(f.title)}</strong></td>
          <td>${escapeHtml(f.category)}</td>
          <td>${escapeHtml(f.academic_year)}</td>
          <td>${escapeHtml(f.due_date)}</td>
          <td>${formatCurrency(f.amount)}</td>
          <td><span class="badge ${badgeClass}">${escapeHtml(f.status.toUpperCase())}</span></td>
          <td>${actionHtml}</td>
        </tr>`;
      })
      .join("");
  }

  const receiptsSection = document.getElementById("student-receipts-section");
  const receiptsTbody = document.getElementById("public-receipts-tbody");
  if (data.receipts && data.receipts.length > 0) {
    receiptsSection.classList.remove("hidden");
    receiptsTbody.innerHTML = data.receipts
      .map(
        (r) => `
        <tr>
          <td><strong>${escapeHtml(r.receipt_number)}</strong></td>
          <td>${escapeHtml(r.fee_title)}</td>
          <td>${formatCurrency(r.amount_paid)}</td>
          <td><code>${escapeHtml(r.gateway_payment_id || "-")}</code></td>
          <td>${r.email_sent ? '<span class="badge badge-ok">Sent to Mail</span>' : '<span class="badge badge-warn">Saved Locally</span>'}</td>
          <td>
            <button class="btn btn-primary btn-sm" type="button" onclick="downloadPublicPdf(${r.id}, '${escapeHtml(r.receipt_number)}')">Download PDF</button>
          </td>
        </tr>`
      )
      .join("");
  } else {
    receiptsSection.classList.add("hidden");
  }
}

async function showQrForFee(feeId, scrollIntoView = true) {
  if (!currentLookup) return;
  try {
    const order = await apiRequest("/public/create-qr-order", {
      method: "POST",
      skipAuthRedirect: true,
      body: JSON.stringify({
        college_id: currentLookup.college.id,
        roll_number: currentLookup.student.roll_number,
        fee_id: feeId,
      }),
    });
    currentQrOrder = order;

    document.getElementById("qr-fee-title").textContent = order.fee_title;
    document.getElementById("qr-amount").textContent = formatCurrency(order.amount);
    document.getElementById("qr-image").src = order.qr_image_data_url;
    document.getElementById("qr-order-id").textContent = order.order_id;
    document.getElementById("qr-upi-link").href = order.upi_uri;

    document.getElementById("qr-bank-college").textContent = order.college.name;
    document.getElementById("qr-bank-upi").textContent =
      order.college.upi_id || `${order.college.code.toLowerCase()}fees@upi`;
    document.getElementById("qr-bank-name").textContent = order.college.bank_name || "College Settlement Bank";
    document.getElementById("qr-bank-acc-name").textContent = order.college.bank_account_name || order.college.name;
    document.getElementById("qr-bank-acc-no").textContent = order.college.bank_account_number || "Configured in Admin";
    document.getElementById("qr-bank-ifsc").textContent = order.college.bank_ifsc || "-";

    const rzpBtn = document.getElementById("razorpay-pay-btn");
    if (order.mode === "razorpay" && order.key_id) {
      rzpBtn.classList.remove("hidden");
    } else {
      rzpBtn.classList.add("hidden");
    }

    document.getElementById("qr-payment-section").classList.remove("hidden");
    if (scrollIntoView) {
      document.getElementById("qr-payment-section").scrollIntoView({ behavior: "smooth" });
    }
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function verifyAndIssueReceipt(gatewayPaymentId = null, gatewaySignature = null, method = "upi_qr") {
  if (!currentQrOrder) return;
  try {
    const res = await apiRequest("/public/verify-payment", {
      method: "POST",
      skipAuthRedirect: true,
      body: JSON.stringify({
        college_id: currentQrOrder.college.id,
        roll_number: currentQrOrder.roll_number,
        payment_id: currentQrOrder.payment_id,
        gateway_order_id: currentQrOrder.order_id,
        gateway_payment_id: gatewayPaymentId || null,
        gateway_signature: gatewaySignature || null,
        payment_method: method,
      }),
    });

    latestReceipt = res.receipt;
    document.getElementById("qr-payment-section").classList.add("hidden");
    const successSection = document.getElementById("receipt-success-section");
    successSection.classList.remove("hidden");
    document.getElementById("receipt-success-banner").innerHTML =
      `<strong>Payment Successful!</strong> ${escapeHtml(res.message)}<br><strong>Mail Status:</strong> ${escapeHtml(res.email_status)}`;
    document.getElementById("receipt-summary-text").textContent =
      `Receipt ${res.receipt.receipt_number} | ${formatCurrency(res.receipt.amount_paid)} | Student: ${res.receipt.student_name} (${res.receipt.roll_number})`;

    showToast("Payment recorded & E-Receipt generated!", "ok");
    await lookupStudentFees();
  } catch (err) {
    showToast(err.message, "error");
  }
}

function loadRazorpayScript() {
  return new Promise((resolve, reject) => {
    if (window.Razorpay) {
      resolve();
      return;
    }
    const script = document.createElement("script");
    script.src = "https://checkout.razorpay.com/v1/checkout.js";
    script.onload = resolve;
    script.onerror = () => reject(new Error("Failed to load Razorpay Checkout."));
    document.body.appendChild(script);
  });
}

async function downloadPublicPdf(receiptId, receiptNumber) {
  if (!currentLookup) return;
  const q = new URLSearchParams({
    college_id: String(currentLookup.college.id),
    roll_number: currentLookup.student.roll_number,
  });
  const response = await fetch(`${API_BASE_URL}/public/receipts/${receiptId}/download?${q.toString()}`);
  if (!response.ok) {
    showToast("Could not download PDF receipt.", "error");
    return;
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

document.addEventListener("DOMContentLoaded", () => {
  checkSystemStatus();
  loadPublicColleges();

  document.getElementById("public-college-select").addEventListener("change", (e) => {
    const selectedId = Number(e.target.value);
    const college = publicColleges.find((c) => c.id === selectedId);
    renderCollegeDetails(college || null);
    document.getElementById("student-result-section").classList.add("hidden");
    document.getElementById("qr-payment-section").classList.add("hidden");
    document.getElementById("student-receipts-section").classList.add("hidden");
  });

  document.getElementById("public-session-select").addEventListener("change", (e) => {
    document.getElementById("lookup-session-display").value = e.target.value;
  });

  document.getElementById("lookup-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    await lookupStudentFees();
  });

  document.getElementById("confirm-qr-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const utr = document.getElementById("qr-utr").value.trim();
    await verifyAndIssueReceipt(utr || null, null, "upi_qr");
  });

  document.getElementById("razorpay-pay-btn").addEventListener("click", async () => {
    if (!currentQrOrder || !currentQrOrder.key_id) return;
    try {
      await loadRazorpayScript();
      const rzp = new window.Razorpay({
        key: currentQrOrder.key_id,
        amount: currentQrOrder.amount_paise,
        currency: currentQrOrder.currency,
        name: currentQrOrder.college.name,
        description: currentQrOrder.fee_title,
        order_id: currentQrOrder.order_id,
        prefill: {
          name: currentQrOrder.student_name,
          email: currentQrOrder.student_email,
        },
        handler: async function (response) {
          await verifyAndIssueReceipt(
            response.razorpay_payment_id,
            response.razorpay_signature,
            "razorpay"
          );
        },
      });
      rzp.open();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.getElementById("download-latest-receipt-btn").addEventListener("click", async () => {
    if (!latestReceipt) return;
    await downloadPublicPdf(latestReceipt.id, latestReceipt.receipt_number);
  });
});
