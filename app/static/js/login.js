/* FinPilot AI — login page logic */
"use strict";

const form = document.getElementById("login-form");
const errorEl = document.getElementById("login-error");
const btn = document.getElementById("login-btn");

// Already signed in? Go straight to the app.
const existing = localStorage.getItem("finpilot_token");
if (existing) {
  fetch("/auth/me", { headers: { Authorization: "Bearer " + existing } })
    .then((r) => { if (r.ok) location.href = "/"; else localStorage.removeItem("finpilot_token"); })
    .catch(() => localStorage.removeItem("finpilot_token"));
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  errorEl.hidden = true;
  btn.disabled = true;
  btn.textContent = "Signing in…";
  try {
    const res = await fetch("/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        username: document.getElementById("username").value.trim(),
        password: document.getElementById("password").value,
      }),
    });
    const body = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(body.detail || "Sign-in failed");
    localStorage.setItem("finpilot_token", body.token);
    localStorage.setItem("finpilot_name", body.name);
    localStorage.setItem("finpilot_role", body.role);
    location.href = "/";
  } catch (err) {
    errorEl.textContent = err.message;
    errorEl.hidden = false;
    btn.disabled = false;
    btn.textContent = "Sign in";
  }
});
