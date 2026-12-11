import { FIREBASE_CONFIG, isFirebaseClientConfigured } from "./firebase-config.js";

let fbAuthInstance = null;

export async function getFirebaseAuth() {
  if (!isFirebaseClientConfigured()) return null;
  if (fbAuthInstance) return fbAuthInstance;
  const { initializeApp } = await import(
    "https://www.gstatic.com/firebasejs/10.14.1/firebase-app.js"
  );
  const { getAuth } = await import(
    "https://www.gstatic.com/firebasejs/10.14.1/firebase-auth.js"
  );
  const app = initializeApp(FIREBASE_CONFIG);
  fbAuthInstance = getAuth(app);
  return fbAuthInstance;
}

export async function apiFetch(url, options = {}) {
  const headers = new Headers(options.headers || {});
  const auth = await getFirebaseAuth();
  if (auth && auth.currentUser) {
    const token = await auth.currentUser.getIdToken();
    headers.set("Authorization", `Bearer ${token}`);
  }
  const res = await fetch(url, {
    ...options,
    headers,
    credentials: "same-origin",
  });
  return res;
}

export async function renderModeBanner(el) {
  if (!el) return;
  try {
    const res = await fetch("/api/config/status");
    const data = await res.json();
    if (data.firebase_enabled) {
      el.className = "mode-banner live";
      el.innerHTML =
        "<strong>Firebase Cloud Mode Active</strong> · Connected to Firebase Auth, Cloud Firestore, and Firebase Storage.";
    } else {
      el.className = "mode-banner";
      el.innerHTML =
        '<span><strong>Demo Mode (Local Store)</strong> · Realistic sample notes are labeled <em>Sample</em>. Add Firebase credentials in <code>.env</code> and <code>static/js/firebase-config.js</code> for live cloud storage.</span>';
    }
  } catch {
    el.classList.add("hidden");
  }
}

export function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}
