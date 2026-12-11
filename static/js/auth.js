import { apiFetch, getFirebaseAuth, renderModeBanner } from "./api.js";
import { isFirebaseClientConfigured } from "./firebase-config.js";

const modeBanner = document.getElementById("modeBanner");
renderModeBanner(modeBanner);

const tabLogin = document.getElementById("tabStudentLogin");
const tabRegister = document.getElementById("tabStudentRegister");
const studentLoginForm = document.getElementById("studentLoginForm");
const studentRegisterForm = document.getElementById("studentRegisterForm");
const adminLoginForm = document.getElementById("adminLoginForm");
const studentAlert = document.getElementById("studentAlert");
const adminAlert = document.getElementById("adminAlert");

function showAlert(el, msg, type = "error") {
  el.textContent = msg;
  el.className = `alert ${type}`;
}

function clearAlert(el) {
  el.className = "alert hidden";
  el.textContent = "";
}

tabLogin.addEventListener("click", () => {
  tabLogin.classList.add("active");
  tabRegister.classList.remove("active");
  studentLoginForm.classList.remove("hidden");
  studentRegisterForm.classList.add("hidden");
  clearAlert(studentAlert);
});

tabRegister.addEventListener("click", () => {
  tabRegister.classList.add("active");
  tabLogin.classList.remove("active");
  studentRegisterForm.classList.remove("hidden");
  studentLoginForm.classList.add("hidden");
  clearAlert(studentAlert);
});

document.getElementById("fillStudentDemo").addEventListener("click", () => {
  tabLogin.click();
  document.getElementById("stuLoginEmail").value = "student@notenest.edu";
  document.getElementById("stuLoginPassword").value = "Student@123";
});

document.getElementById("fillAdminDemo").addEventListener("click", () => {
  document.getElementById("adminEmail").value = "admin@notenest.edu";
  document.getElementById("adminPassword").value = "Admin@123";
});

async function handleLogin(email, password, portal, alertEl) {
  clearAlert(alertEl);
  try {
    let idToken = null;
    if (isFirebaseClientConfigured()) {
      const { signInWithEmailAndPassword } = await import(
        "https://www.gstatic.com/firebasejs/10.14.1/firebase-auth.js"
      );
      const auth = await getFirebaseAuth();
      const cred = await signInWithEmailAndPassword(auth, email, password);
      idToken = await cred.user.getIdToken();
    }

    const res = await apiFetch("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Portal": portal },
      body: JSON.stringify({ email, password, portal, id_token: idToken }),
    });
    const data = await res.json();
    if (!res.ok) {
      showAlert(alertEl, data.error || "Sign in failed.");
      return;
    }
    window.location.href = data.user.role === "admin" ? "/admin" : "/student";
  } catch (err) {
    showAlert(alertEl, err.message || "Unable to sign in.");
  }
}

studentLoginForm.addEventListener("submit", (e) => {
  e.preventDefault();
  handleLogin(
    document.getElementById("stuLoginEmail").value.trim(),
    document.getElementById("stuLoginPassword").value,
    "student",
    studentAlert
  );
});

adminLoginForm.addEventListener("submit", (e) => {
  e.preventDefault();
  handleLogin(
    document.getElementById("adminEmail").value.trim(),
    document.getElementById("adminPassword").value,
    "admin",
    adminAlert
  );
});

studentRegisterForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  clearAlert(studentAlert);

  const name = document.getElementById("regName").value.trim();
  const email = document.getElementById("regEmail").value.trim();
  const password = document.getElementById("regPassword").value;
  const semester = document.getElementById("regSemester").value;
  const department = document.getElementById("regDepartment").value.trim();
  const subject = document.getElementById("regSubject").value;

  try {
    let idToken = null;
    if (isFirebaseClientConfigured()) {
      const { createUserWithEmailAndPassword, updateProfile } = await import(
        "https://www.gstatic.com/firebasejs/10.14.1/firebase-auth.js"
      );
      const auth = await getFirebaseAuth();
      const cred = await createUserWithEmailAndPassword(auth, email, password);
      await updateProfile(cred.user, { displayName: name });
      idToken = await cred.user.getIdToken();
    }

    const res = await apiFetch("/api/auth/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name,
        email,
        password,
        semester,
        department,
        followed_subjects: [subject],
        id_token: idToken,
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      showAlert(studentAlert, data.error || "Registration failed.");
      return;
    }
    window.location.href = "/student";
  } catch (err) {
    showAlert(studentAlert, err.message || "Registration failed.");
  }
});
