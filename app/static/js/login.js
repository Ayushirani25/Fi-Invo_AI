/* FinPilot AI — login / signup page logic */
"use strict";

const loginForm = document.getElementById("login-form");
const signupForm = document.getElementById("signup-form");
const formTitle = document.getElementById("form-title");
const loginHint = document.getElementById("login-hint");
const showSignup = document.getElementById("show-signup");
const showLogin = document.getElementById("show-login");
const modeSwitch = document.getElementById("mode-switch");

function showError(el, msg) {
  el.textContent = msg;
  el.hidden = false;
}

function setMode(mode) {
  const isSignup = mode === "signup";
  loginForm.hidden = isSignup;
  signupForm.hidden = !isSignup;
  formTitle.textContent = isSignup ? "Create your account" : "Sign in";
  loginHint.textContent = isSignup
    ? "Set up a new reviewer account in seconds."
    : "Use your reviewer credentials to continue.";
  showSignup.hidden = isSignup;
  showLogin.hidden = !isSignup;
  loginForm.querySelector(".form-error").hidden = true;
  signupForm.querySelector(".form-error").hidden = true;
}

showSignup.addEventListener("click", (e) => { e.preventDefault(); setMode("signup"); });
showLogin.addEventListener("click", (e) => { e.preventDefault(); setMode("login"); });

// Allow ?mode=signup deep link (e.g. from the dashboard's sign-out state).
if (new URLSearchParams(location.search).get("mode") === "signup") setMode("signup");

// FastAPI validation errors return detail as an array; flatten it for display.
function detailMsg(body, fallback) {
  const d = body.detail;
  if (typeof d === "string") return d;
  if (Array.isArray(d) && d.length && d[0].msg) return d[0].msg;
  return fallback;
}

function signInResponse(body) {
  localStorage.setItem("finpilot_token", body.token);
  localStorage.setItem("finpilot_name", body.name);
  localStorage.setItem("finpilot_role", body.role);
  location.href = "/";
}

// Already signed in? Go straight to the app.
const existing = localStorage.getItem("finpilot_token");
if (existing) {
  fetch("/auth/me", { headers: { Authorization: "Bearer " + existing } })
    .then((r) => { if (r.ok) location.href = "/"; else localStorage.removeItem("finpilot_token"); })
    .catch(() => localStorage.removeItem("finpilot_token"));
}

loginForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const errorEl = document.getElementById("login-error");
  const btn = document.getElementById("login-btn");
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
    if (!res.ok) throw new Error(detailMsg(body, "Sign-in failed"));
    signInResponse(body);
  } catch (err) {
    showError(errorEl, err.message);
    btn.disabled = false;
    btn.textContent = "Sign in";
  }
});

signupForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const errorEl = document.getElementById("signup-error");
  const btn = document.getElementById("signup-btn");
  errorEl.hidden = true;
  btn.disabled = true;
  btn.textContent = "Creating account…";
  try {
    const res = await fetch("/auth/signup", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name: document.getElementById("su-name").value.trim(),
        username: document.getElementById("su-username").value.trim(),
        password: document.getElementById("su-password").value,
      }),
    });
    const body = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(detailMsg(body, "Sign-up failed"));
    signInResponse(body);
  } catch (err) {
    showError(errorEl, err.message);
    btn.disabled = false;
    btn.textContent = "Create account";
  }
});
