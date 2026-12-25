let currentUser = null;
let collegeId = null;
let activeOrder = null;
let allFees = [];
let selectedFeeType = "exam_fee";
let selectedPaymentMethod = "upi";

const FEE_TYPE_CATEGORY_MAP = {
  exam_fee: ["exam", "exam_fee"],
  college_fee: ["tuition", "college", "college_fee"],
  hostel_fee: ["hostel", "hostel_fee"],
};

function loadRazorpayScript() {
  return new Promise((resolve, reject) => {
    if (window.Razorpay) {
      resolve();
      return;
    }
    const script = document.createElement("script");
    script.src = "https://checkout.razorpay.com/v1/checkout.js";
    script.onload = resolve;
    script.onerror = () => reject(new Error("Failed to load Razorpay Checkout SDK."));
    document.body.appendChild(script);
  });
}

async function loadCollegeAndProfile() {
  const [college, profile] = await Promise.all([
    apiRequest(`/colleges/${collegeId}`),
    apiRequest(`/colleges/${collegeId}/students/me`),
  ]);

  document.getElementById("college-header").textContent = `${college.name} (${college.code})`;
  document.getElementById("student-subtitle").textContent =
    `Register No: ${profile.roll_number} | ${profile.department} (Sem ${profile.semester}) | Session: ${profile.academic_year}`;

  document.getElementById("stu-college-name").textContent = `${college.name} (${college.code})`;
  document.getElementById("stu-register-badge").textContent = `Register No: ${profile.roll_number}`;
  document.getElementById("stu-college-email").textContent = college.email || "-";
  document.getElementById("stu-college-phone").textContent = college.phone || "-";
  document.getElementById("stu-college-address").textContent = college.address || "-";
  document.getElementById("stu-college-upi").textContent =
    college.upi_id || `${college.code.toLowerCase()}fees@upi`;
  document.getElementById("stu-college-bank").textContent = college.bank_name || "Not configured";
  document.getElementById("stu-college-acc-no").textContent = college.bank_account_number || "Not configured";
  document.getElementById("stu-college-ifsc").textContent = college.bank_ifsc || "-";

  const semSelect = document.getElementById("select-semester");
  if (profile.semester >= 1 && profile.semester <= 8) {
    semSelect.value = String(profile.semester);
  }
}

function updateFeeMatchHint() {
  const semester = Number(document.getElementById("select-semester").value);
  const categories = FEE_TYPE_CATEGORY_MAP[selectedFeeType] || [selectedFeeType];
  const pending = allFees.filter((f) => f.status === "pending");

  let match = pending.find((f) => {
    const cat = (f.category || "").toLowerCase();
    const title = (f.title || "").toLowerCase();
    return (
      categories.includes(cat) &&
      (title.includes(`sem ${semester}`) || title.includes(`semester ${semester}`))
    );
  });
  if (!match) {
    match = pending.find((f) => categories.includes((f.category || "").toLowerCase()));
  }

  const amountInput = document.getElementById("select-fee-amount");
  const hint = document.getElementById("fee-match-hint");
  if (match) {
    amountInput.value = Number(match.amount).toFixed(2);
    hint.textContent = `Matched assigned fee: "${match.title}" (${formatCurrency(match.amount)}). Click Submit to choose payment method.`;
  } else {
    hint.textContent = "No pre-assigned pending fee found for this selection. Enter the amount and click Submit to continue.";
  }
}

function selectFeeType(feeType) {
  selectedFeeType = feeType;
  document.querySelectorAll("#fee-type-grid .option-card").forEach((btn) => {
    btn.classList.toggle("selected", btn.dataset.feeType === feeType);
  });
  updateFeeMatchHint();
}

function selectPaymentMethod(method) {
  selectedPaymentMethod = method;
  document.querySelectorAll("#payment-method-grid .option-card").forEach((btn) => {
    btn.classList.toggle("selected", btn.dataset.method === method);
  });
  ["upi", "qr_code", "credit_card", "debit_card"].forEach((m) => {
    const panel = document.getElementById(`method-panel-${m}`);
    if (panel) panel.classList.toggle("hidden", m !== method);
  });
}

function renderFeesTable() {
  const selectedSession = document.getElementById("stu-session-filter").value;
  const filtered =
    selectedSession === "all"
      ? allFees
      : allFees.filter((f) => f.academic_year === selectedSession);

  let pendingTotal = 0;
  let paidTotal = 0;
  filtered.forEach((f) => {
    if (f.status === "pending") pendingTotal += Number(f.amount || 0);
    if (f.status === "paid") paidTotal += Number(f.amount || 0);
  });
  document.getElementById("stat-due").textContent = formatCurrency(pendingTotal);
  document.getElementById("stat-paid").textContent = formatCurrency(paidTotal);

  const tbody = document.getElementById("student-fees-tbody");
  if (filtered.length === 0) {
    tbody.innerHTML = '<tr><td colspan="7" class="muted">No fees assigned yet. Click <strong>Pay Fee</strong> above to pay Exam Fee, College Fee, or Hostel Fee.</td></tr>';
    return;
  }

  tbody.innerHTML = filtered
    .map((f) => {
      const badgeClass = f.status === "paid" ? "badge-ok" : f.status === "pending" ? "badge-warn" : "badge-error";
      const actionHtml =
        f.status === "pending"
          ? `<button class="btn btn-primary btn-sm" type="button" onclick="startPayment(${f.id})">Pay Now</button>`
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

async function loadMyFees() {
  allFees = await apiRequest(`/colleges/${collegeId}/fees`);
  const sessions = Array.from(new Set(allFees.map((f) => f.academic_year).filter(Boolean)));
  const select = document.getElementById("stu-session-filter");
  const prev = select.value;
  select.innerHTML =
    '<option value="all">All Fee Sessions</option>' +
    sessions.map((s) => `<option value="${escapeHtml(s)}">${escapeHtml(s)}</option>`).join("");
  if (prev && (prev === "all" || sessions.includes(prev))) {
    select.value = prev;
  }
  renderFeesTable();
  updateFeeMatchHint();
}

async function loadMyReceipts() {
  const receipts = await apiRequest(`/colleges/${collegeId}/receipts`);
  document.getElementById("stat-receipts").textContent = receipts.length;
  const tbody = document.getElementById("student-receipts-tbody");

  if (receipts.length === 0) {
    tbody.innerHTML = '<tr><td colspan="6" class="muted">No e-receipts generated yet.</td></tr>';
    return;
  }

  tbody.innerHTML = receipts
    .map(
      (r) => `
      <tr>
        <td><strong>${escapeHtml(r.receipt_number)}</strong></td>
        <td>${escapeHtml(r.fee_title)}</td>
        <td>${formatCurrency(r.amount_paid)}</td>
        <td><code>${escapeHtml(r.gateway_payment_id || "-")}</code></td>
        <td>${
          r.email_sent
            ? '<span class="badge badge-ok">Sent to Mail</span>'
            : '<span class="badge badge-warn">Saved Locally</span>'
        }</td>
        <td style="display:flex; gap:0.4rem; flex-wrap:wrap;">
          <button class="btn btn-primary btn-sm" type="button" onclick="handleDownload(${r.id}, '${escapeHtml(r.receipt_number)}')">Download PDF</button>
          <button class="btn btn-outline btn-sm" type="button" onclick="handleResend(${r.id})">Resend Email</button>
        </td>
      </tr>`
    )
    .join("");
}

function showPaymentMethodsSection(order) {
  activeOrder = order;
  document.getElementById("pm-order-title").textContent = order.fee_title;
  document.getElementById("pm-order-meta").textContent =
    `Order Ref: ${order.order_id} | College: ${order.college_name} | Receipt Email: ${order.student_email}`;
  document.getElementById("pm-order-amount").textContent = formatCurrency(order.amount);

  // UPI panel
  document.getElementById("pm-college-upi").textContent = order.college_upi_id;
  document.getElementById("pm-college-bank").textContent = order.bank_name || "College Settlement Bank";
  document.getElementById("pm-college-ifsc").textContent = order.bank_ifsc || "-";
  document.getElementById("pm-upi-intent-link").href = order.upi_uri;

  // QR Code panel
  document.getElementById("pm-qr-image").src = order.qr_image_data_url;
  document.getElementById("pm-qr-order-id").textContent = order.order_id;
  document.getElementById("pm-qr-upi").textContent = order.college_upi_id;
  document.getElementById("pm-qr-bank").textContent = order.bank_name || "College Settlement Bank";
  document.getElementById("pm-qr-acc-name").textContent = order.bank_account_name || order.college_name;
  document.getElementById("pm-qr-acc-no").textContent = order.bank_account_number || "Configured in Admin";
  document.getElementById("pm-qr-ifsc").textContent = order.bank_ifsc || "-";

  const rzpBtn = document.getElementById("stu-razorpay-btn");
  if (order.mode === "razorpay" && order.key_id) {
    rzpBtn.classList.remove("hidden");
  } else {
    rzpBtn.classList.add("hidden");
  }

  selectPaymentMethod(selectedPaymentMethod);
  document.getElementById("pay-fee-selection-section").classList.add("hidden");
  const section = document.getElementById("payment-methods-section");
  section.classList.remove("hidden");
  section.scrollIntoView({ behavior: "smooth" });
}

function hidePaymentSections() {
  activeOrder = null;
  document.getElementById("pay-fee-selection-section").classList.add("hidden");
  document.getElementById("payment-methods-section").classList.add("hidden");
}

async function startPayment(feeId) {
  try {
    const order = await apiRequest(`/colleges/${collegeId}/payments/create-order`, {
      method: "POST",
      body: JSON.stringify({ fee_id: feeId }),
    });
    showPaymentMethodsSection(order);
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function completeVerification(payload) {
  try {
    const res = await apiRequest(`/colleges/${collegeId}/payments/verify`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
    hidePaymentSections();
    showToast(`${res.message} (${res.receipt.receipt_number}) — ${res.email_status}`, "ok");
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
    await loadMyReceipts();
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function refreshAll() {
  await Promise.all([loadCollegeAndProfile(), loadMyFees(), loadMyReceipts()]);
}

document.addEventListener("DOMContentLoaded", async () => {
  currentUser = requireAuth("student");
  if (!currentUser) return;

  collegeId = currentUser.college_id;
  document.getElementById("user-badge").textContent = currentUser.full_name;
  wireLogoutButton();

  // Open/Close Pay Fee selection form
  document.getElementById("open-pay-fee-btn").addEventListener("click", () => {
    document.getElementById("payment-methods-section").classList.add("hidden");
    const sel = document.getElementById("pay-fee-selection-section");
    sel.classList.remove("hidden");
    updateFeeMatchHint();
    sel.scrollIntoView({ behavior: "smooth" });
  });
  document.getElementById("close-pay-fee-btn").addEventListener("click", hidePaymentSections);
  document.getElementById("pm-cancel-btn").addEventListener("click", hidePaymentSections);

  // Fee type cards
  document.querySelectorAll("#fee-type-grid .option-card").forEach((btn) => {
    btn.addEventListener("click", () => selectFeeType(btn.dataset.feeType));
  });
  document.getElementById("select-semester").addEventListener("change", updateFeeMatchHint);

  // Payment method cards
  document.querySelectorAll("#payment-method-grid .option-card").forEach((btn) => {
    btn.addEventListener("click", () => selectPaymentMethod(btn.dataset.method));
  });

  // Step 1 Submit -> Create Order -> Show Payment Methods
  document.getElementById("fee-selection-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const semester = Number(document.getElementById("select-semester").value);
    const amountVal = document.getElementById("select-fee-amount").value;
    try {
      const order = await apiRequest(`/colleges/${collegeId}/payments/initiate-student-fee`, {
        method: "POST",
        body: JSON.stringify({
          fee_type: selectedFeeType,
          semester,
          amount: amountVal ? Number(amountVal) : null,
        }),
      });
      showPaymentMethodsSection(order);
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  // Step 2 Confirm Payment
  document.getElementById("complete-payment-btn").addEventListener("click", async () => {
    if (!activeOrder) return;
    let refId = null;
    if (selectedPaymentMethod === "upi") {
      refId = document.getElementById("upi-utr").value.trim() || null;
    } else if (selectedPaymentMethod === "qr_code") {
      refId = document.getElementById("qr-utr-input").value.trim() || null;
    } else if (selectedPaymentMethod === "credit_card") {
      const num = document.getElementById("cc-number").value.replace(/\s+/g, "");
      if (num && num.length < 12) {
        showToast("Please enter a valid credit card number.", "error");
        return;
      }
      refId = num ? `CC_XXXX_${num.slice(-4)}` : null;
    } else if (selectedPaymentMethod === "debit_card") {
      const num = document.getElementById("dc-number").value.replace(/\s+/g, "");
      if (num && num.length < 12) {
        showToast("Please enter a valid debit card number.", "error");
        return;
      }
      refId = num ? `DC_XXXX_${num.slice(-4)}` : null;
    }

    await completeVerification({
      payment_id: activeOrder.payment_id,
      gateway_order_id: activeOrder.order_id,
      gateway_payment_id: refId,
      payment_method: selectedPaymentMethod,
    });
  });

  document.getElementById("stu-razorpay-btn").addEventListener("click", async () => {
    if (!activeOrder || !activeOrder.key_id) return;
    try {
      await loadRazorpayScript();
      const options = {
        key: activeOrder.key_id,
        amount: activeOrder.amount_paise,
        currency: activeOrder.currency,
        name: activeOrder.college_name,
        description: activeOrder.fee_title,
        order_id: activeOrder.order_id,
        prefill: {
          name: activeOrder.student_name,
          email: activeOrder.student_email,
          contact: activeOrder.student_phone || "",
        },
        handler: async function (response) {
          await completeVerification({
            payment_id: activeOrder.payment_id,
            gateway_order_id: response.razorpay_order_id,
            gateway_payment_id: response.razorpay_payment_id,
            gateway_signature: response.razorpay_signature,
            payment_method: "razorpay",
          });
        },
      };
      const rzp = new window.Razorpay(options);
      rzp.open();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.getElementById("stu-session-filter").addEventListener("change", renderFeesTable);

  try {
    await refreshAll();
  } catch (err) {
    showToast(err.message, "error");
  }
});
