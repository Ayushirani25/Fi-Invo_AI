/* FinPilot AI SPA */
"use strict";

const $ = (sel) => document.querySelector(sel);
const API = "";

/* ---------- auth ---------- */
const TOKEN = localStorage.getItem("finpilot_token");

if (!TOKEN) {
  location.href = "/login";
}
// Stop running the rest of the script when redirecting to the login page.
if (TOKEN) {
// everything below is wrapped so the early redirect above skips it

const state = {
  invoices: [],
  lastUpload: null, // { invoice_id, status, checks, fields }
};

/* ---------- helpers ---------- */
async function api(path, options = {}) {
  options.headers = { ...(options.headers || {}), Authorization: "Bearer " + TOKEN };
  const res = await fetch(API + path, options);
  let body = null;
  try { body = await res.json(); } catch { /* non-JSON error */ }
  if (res.status === 401) {
    localStorage.removeItem("finpilot_token");
    location.href = "/login";
    throw new Error("Session expired — please sign in again");
  }
  if (!res.ok) {
    const detail = typeof body?.detail === "string"
      ? body.detail
      : body?.detail?.message
        ? `${body.detail.message}: ${(body.detail.fields || []).join(", ")}`
        : res.statusText;
    throw new Error(detail);
  }
  return body;
}

function toast(message, kind = "") {
  const el = $("#toast");
  el.textContent = message;
  el.className = "toast " + kind;
  el.hidden = false;
  clearTimeout(toast._t);
  toast._t = setTimeout(() => { el.hidden = true; }, 3500);
}

function esc(text) {
  const div = document.createElement("div");
  div.textContent = text ?? "";
  return div.innerHTML;
}

function badge(status) {
  return `<span class="badge ${esc(status)}">${esc(status.replace(/_/g, " "))}</span>`;
}

function fmtMoney(value) {
  const n = Number(value);
  return Number.isNaN(n) ? esc(value) : "₹" + n.toLocaleString("en-IN", { minimumFractionDigits: 2 });
}

/* ---------- navigation ---------- */
document.querySelectorAll(".nav-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".nav-btn").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".view").forEach((v) => v.classList.remove("active"));
    btn.classList.add("active");
    $("#view-" + btn.dataset.view).classList.add("active");
    if (btn.dataset.view === "invoices") loadInvoices();
    if (btn.dataset.view === "dashboard") loadDashboard();
  });
});

/* ---------- dashboard ---------- */
const STATUS_COLORS = {
  pending_review: "#f1d97b",
  exception: "#e5484d",
  approved: "#2fbf71",
  rejected: "#9d9179",
  correction_requested: "#9d9179",
};

function drawStatusChart(byStatus) {
  const canvas = $("#chart-status");
  const ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, canvas.width, canvas.height);

  const entries = Object.entries(byStatus);
  if (!entries.length) {
    ctx.fillStyle = "#9d9179";
    ctx.font = "13px system-ui";
    ctx.textAlign = "center";
    ctx.fillText("No invoices yet", canvas.width / 2, canvas.height / 2);
    return;
  }

  const max = Math.max(...entries.map(([, n]) => n));
  const barH = 30, gap = 14;
  const labelW = 130;
  entries.forEach(([status, count], i) => {
    const y = i * (barH + gap) + 8;
    const w = Math.max(4, (count / max) * (canvas.width - labelW - 40));
    ctx.fillStyle = STATUS_COLORS[status] || "#d4af37";
    ctx.beginPath();
    ctx.roundRect(labelW, y, w, barH, 6);
    ctx.fill();
    ctx.fillStyle = "#f3ecda";
    ctx.font = "12px system-ui";
    ctx.textAlign = "right";
    ctx.fillText(status.replace(/_/g, " "), labelW - 10, y + barH / 2 + 4);
    ctx.textAlign = "left";
    ctx.fillText(String(count), labelW + w + 8, y + barH / 2 + 4);
    // subtle gold sheen on top of each bar for the 3D feel
    ctx.fillStyle = "rgba(255, 248, 214, 0.35)";
    ctx.beginPath();
    ctx.roundRect(labelW, y, w, 4, 6);
    ctx.fill();
  });
}

async function loadDashboard() {
  try {
    const stats = await api("/invoices/stats?mine=true");

    // New accounts (no invoices yet) get the getting-started guide instead of empty stats.
    const hasInvoices = stats.total > 0;
    $("#getting-started").hidden = hasInvoices;
    $("#dashboard-stats").hidden = !hasInvoices;
    $("#dashboard-panels").hidden = !hasInvoices;
    if (!hasInvoices) return;

    $("#stat-total").textContent = stats.total;
    $("#stat-approved").textContent = stats.by_status.approved || 0;
    $("#stat-pending").textContent = (stats.by_status.pending_review || 0) + (stats.by_status.correction_requested || 0);
    $("#stat-exception").textContent = (stats.by_status.exception || 0) + (stats.by_status.rejected || 0);
    drawStatusChart(stats.by_status);

    const invoices = await api("/invoices/?mine=true");
    const recent = invoices.slice(0, 6);
    $("#recent-table tbody").innerHTML = recent.map((inv) => `
      <tr>
        <td>${inv.id}</td>
        <td>${esc(inv.invoice_number)}</td>
        <td>${esc(inv.vendor_name)}</td>
        <td>${badge(inv.status)}</td>
      </tr>`).join("") || `<tr><td colspan="4" class="empty">No invoices yet</td></tr>`;
  } catch (err) {
    setApiStatus(false);
    toast(err.message, "error");
  }
}

/* ---------- getting-started guide ---------- */
$("#gs-upload-btn").addEventListener("click", () => {
  document.querySelector('.nav-btn[data-view="upload"]').click();
});

/* ---------- upload & review ---------- */
const dropzone = $("#dropzone");
const fileInput = $("#file-input");

dropzone.addEventListener("click", () => fileInput.click());
dropzone.addEventListener("dragover", (e) => { e.preventDefault(); dropzone.classList.add("drag"); });
dropzone.addEventListener("dragleave", () => dropzone.classList.remove("drag"));
dropzone.addEventListener("drop", (e) => {
  e.preventDefault();
  dropzone.classList.remove("drag");
  if (e.dataTransfer.files.length) handleFile(e.dataTransfer.files[0]);
});
fileInput.addEventListener("change", () => {
  if (fileInput.files.length) handleFile(fileInput.files[0]);
  fileInput.value = "";
});

async function handleFile(file) {
  if (file.type && file.type !== "application/pdf") {
    toast("Only PDF files are allowed", "error");
    return;
  }
  const resultEl = $("#upload-result");
  resultEl.hidden = false;
  resultEl.textContent = "Processing…";
  $("#review-panel").hidden = true;

  try {
    const form = new FormData();
    form.append("file", file, file.name);
    const result = await api("/workflow/process", { method: "POST", body: form });
    state.lastUpload = result;
    const okChecks = result.checks.filter((c) => c.passed).length;
    resultEl.innerHTML = `
      <strong>Invoice #${result.invoice_id}</strong> — ${badge(result.status)}<br/>
      <span class="muted">${okChecks}/${result.checks.length} checks passed · ${esc(file.name)}</span>`;
    renderReview(result);
    loadDashboard();
  } catch (err) {
    resultEl.innerHTML = `<span class="badge fail">Error</span> <span>${esc(err.message)}</span>`;
    toast(err.message, "error");
  }
}

function renderReview(result) {
  $("#review-panel").hidden = false;
  const okCount = result.checks.filter((c) => c.passed).length;
  $("#review-summary").innerHTML = `
    <p style="font-size:15px">
      Invoice <strong>#${result.invoice_id}</strong> · ${badge(result.status)}<br/>
      <span class="muted">${okCount}/${result.checks.length} checks passed</span>
    </p>`;
  $("#checks-table tbody").innerHTML = result.checks.map((c) => `
    <tr>
      <td>${esc(c.check)}</td>
      <td><span class="badge ${c.passed ? "pass" : "fail"}">${c.passed ? "PASS" : "FAIL"}</span></td>
      <td>${esc(c.message)}</td>
    </tr>`).join("");
  $("#fields-table").innerHTML = Object.entries(result.fields || {}).map(([k, v]) => `
    <tr><td>${esc(k)}</td><td>${esc(v ?? "—")}</td></tr>`).join("");
}

$("#submit-review").addEventListener("click", async () => {
  // The reviewer is always the signed-in user; the server verifies it against the token.
  const reviewer = localStorage.getItem("finpilot_name") || "";
  if (!reviewer) { toast("Not signed in — please sign in again", "error"); return; }
  if (!state.lastUpload) { toast("Upload an invoice first", "error"); return; }
  try {
    await api(`/workflow/${state.lastUpload.invoice_id}/review`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        action: $("#action").value,
        reviewer,
        note: $("#note").value.trim(),
      }),
    });
    toast("Review saved", "success");
    $("#review-panel").hidden = true;
    $("#upload-result").hidden = true;
    $("#note").value = "";
    loadDashboard();
  } catch (err) {
    toast(err.message, "error");
  }
});

/* ---------- invoices table ---------- */
async function loadInvoices() {
  try {
    const status = $("#filter-status").value;
    state.invoices = await api("/invoices/" + (status ? "?status=" + encodeURIComponent(status) : ""));
    renderInvoices(state.invoices);
  } catch (err) {
    toast(err.message, "error");
  }
}

function renderInvoices(list) {
  const q = $("#search").value.trim().toLowerCase();
  const filtered = q
    ? list.filter((inv) =>
        [inv.invoice_number, inv.vendor_name, inv.gstin, String(inv.id)]
          .some((v) => String(v || "").toLowerCase().includes(q)))
    : list;
  $("#invoices-table tbody").innerHTML = filtered.map((inv) => `
    <tr data-id="${inv.id}" style="cursor:pointer">
      <td>${inv.id}</td>
      <td>${esc(inv.invoice_number)}</td>
      <td>${esc(inv.vendor_name)}</td>
      <td>${esc(inv.gstin || "—")}</td>
      <td>${esc(inv.invoice_date)}</td>
      <td>${fmtMoney(inv.total_amount)}</td>
      <td>${fmtMoney(inv.tax_amount)}</td>
      <td>${badge(inv.status)}</td>
      <td>›</td>
    </tr>`).join("") || `<tr><td colspan="9" class="empty">No invoices found</td></tr>`;
}

$("#filter-status").addEventListener("change", loadInvoices);
$("#refresh-btn").addEventListener("click", loadInvoices);
$("#search").addEventListener("input", () => renderInvoices(state.invoices));

$("#invoices-table").addEventListener("click", (e) => {
  const row = e.target.closest("tr[data-id]");
  if (row) openDrawer(Number(row.dataset.id));
});

/* ---------- detail drawer ---------- */
async function openDrawer(id) {
  const backdrop = $("#drawer-backdrop");
  $("#drawer-title").textContent = "Invoice #" + id;
  $("#drawer-body").innerHTML = `<p class="empty">Loading…</p>`;
  backdrop.hidden = false;

  try {
    const [inv, checks, history] = await Promise.all([
      api("/invoices/" + id),
      api(`/workflow/${id}/checks`),
      api(`/workflow/${id}/history`),
    ]);
    let explain = null;
    if (checks.some((c) => !c.passed)) {
      try { explain = await api(`/workflow/${id}/explain`); } catch { /* optional */ }
    }
    $("#drawer-body").innerHTML = `
      <table class="tbl kv">
        <tr><td>Invoice #</td><td>${esc(inv.invoice_number)}</td></tr>
        <tr><td>Vendor</td><td>${esc(inv.vendor_name)}</td></tr>
        <tr><td>GSTIN</td><td>${esc(inv.gstin || "—")}</td></tr>
        <tr><td>Date</td><td>${esc(inv.invoice_date)}</td></tr>
        <tr><td>Total</td><td>${fmtMoney(inv.total_amount)}</td></tr>
        <tr><td>Tax</td><td>${fmtMoney(inv.tax_amount)}</td></tr>
        <tr><td>Status</td><td>${badge(inv.status)}</td></tr>
      </table>
      <h4>Checks</h4>
      <table class="tbl">
        ${checks.map((c) => `
          <tr>
            <td>${esc(c.check)}</td>
            <td><span class="badge ${c.passed ? "pass" : "fail"}">${c.passed ? "PASS" : "FAIL"}</span></td>
            <td>${esc(c.message)}</td>
          </tr>`).join("")}
      </table>
      ${explain ? `<h4>AI Explanation <span class="muted">(${esc(explain.source)})</span></h4><p style="font-size:13px;line-height:1.6">${esc(explain.explanation)}</p>` : ""}
      <h4>Audit Trail</h4>
      <table class="tbl">
        ${history.map((h) => `
          <tr>
            <td>${badge(h.action)}</td>
            <td>${esc(h.actor)}</td>
            <td>${esc(h.note || "—")}</td>
            <td class="muted">${esc(String(h.at).replace("T", " ").slice(0, 19))}</td>
          </tr>`).join("") || `<tr><td class="empty">No history</td></tr>`}
      </table>`;
  } catch (err) {
    $("#drawer-body").innerHTML = `<p class="empty">${esc(err.message)}</p>`;
  }
}

$("#drawer-close").addEventListener("click", () => { $("#drawer-backdrop").hidden = true; });
$("#drawer-backdrop").addEventListener("click", (e) => {
  if (e.target === e.currentTarget) $("#drawer-backdrop").hidden = true;
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") $("#drawer-backdrop").hidden = true;
});

/* ---------- health ---------- */
function setApiStatus(online) {
  const el = $("#api-status");
  el.textContent = online ? "● API online" : "● API offline";
  el.className = "api-status " + (online ? "online" : "offline");
}

async function ping() {
  try {
    await api("/health");
    setApiStatus(true);
  } catch {
    setApiStatus(false);
  }
}

/* ---------- init ---------- */
// Show the signed-in reviewer in the (read-only) field and wire logout
$("#user-chip").hidden = false;
$("#user-name").textContent = localStorage.getItem("finpilot_name") || "";
const signedInName = localStorage.getItem("finpilot_name");
if (signedInName) $("#reviewer").value = signedInName;
$("#reviewer").readOnly = true;

$("#logout-btn").addEventListener("click", async () => {
  try { await api("/auth/logout", { method: "POST" }); } catch { /* token already dead */ }
  localStorage.clear();
  location.href = "/login";
});

loadDashboard();
ping();
setInterval(ping, 15000);

} // end TOKEN guard
