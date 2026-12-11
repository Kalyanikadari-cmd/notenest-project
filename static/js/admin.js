import { apiFetch, escapeHtml, getFirebaseAuth, renderModeBanner } from "./api.js";

renderModeBanner(document.getElementById("modeBanner"));

let overviewData = null;
const sidebar = document.getElementById("sidebar");

document.getElementById("menuToggle").addEventListener("click", () => {
  sidebar.classList.toggle("open");
});

const titles = {
  overview: "Host / Admin Overview",
  review: "PDF Verification Review Queue",
  reports: "Reported Content Moderation",
  notes: "Monitor All Uploaded Notes",
  students: "Student Accounts",
  upload:"Upload & Verify PDF Notes",
  uploads:"My Uploaded Notes",
};

function switchView(view) {
  document.querySelectorAll("main > section").forEach((s) => s.classList.add("hidden"));
  document.getElementById(`view-${view}`).classList.remove("hidden");
  document.querySelectorAll(".nav-item").forEach((b) => {
    b.classList.toggle("active", b.dataset.view === view);
  });
  document.getElementById("pageTitle").textContent = titles[view] || "Admin Console";
  sidebar.classList.remove("open");
  if (view === "uploads") loadUploads();
}

document.querySelectorAll(".nav-item").forEach((b) => {
  b.addEventListener("click", () => switchView(b.dataset.view));
});
document.querySelectorAll("[data-jump]").forEach((b) => {
  b.addEventListener("click", () => switchView(b.dataset.jump));
});

document.getElementById("logoutBtn").addEventListener("click", async () => {
  const auth = await getFirebaseAuth();
  if (auth) {
    const { signOut } = await import(
      "https://www.gstatic.com/firebasejs/10.14.1/firebase-auth.js"
    );
    await signOut(auth);
  }
  await apiFetch("/api/auth/logout", { method: "POST" });
  window.location.href = "/";
});

async function moderateNote(noteId, action) {
  const res = await apiFetch(`/api/admin/notes/${noteId}/moderate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ action }),
  });
  if (res.ok) loadOverview();
}

async function resolveReport(reportId, action) {
  const res = await apiFetch(`/api/admin/reports/${reportId}/resolve`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ action }),
  });
  if (res.ok) loadOverview();
}

async function toggleStudentStatus(uid, nextStatus) {
  const res = await apiFetch(`/api/admin/users/${uid}/status`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ status: nextStatus }),
  });
  if (res.ok) loadOverview();
}

function renderReviewCards(containerId, items) {
  const el = document.getElementById(containerId);
  if (!items.length) {
    el.innerHTML =
      '<div class="empty-state" style="grid-column:1 / -1;">No uncertain uploads waiting for review.</div>';
    return;
  }
  el.innerHTML = items
    .map(
      (n) => `
    <article class="note-card">
      <div>
        <div class="note-meta-top">
          <span class="pill">${escapeHtml(n.subject)}</span>
          <span class="pill needs_review">Needs Review</span>
        </div>
        <h3>${escapeHtml(n.title)}</h3>
        <div class="note-sub">${escapeHtml(n.semester)} · Unit ${n.unit} · File: <code>${escapeHtml(n.filename)}</code></div>
        <div class="note-sub">Uploaded by ${escapeHtml(n.uploader_name)}</div>
        ${
          n.review_reasons && n.review_reasons.length
            ? `<div class="alert warn" style="margin: 10px 0 0; font-size: 0.82rem;">
                 <strong>Flagged Reasons:</strong>
                 <ul style="margin: 4px 0 0 16px;">${n.review_reasons.map((r) => `<li>${escapeHtml(r)}</li>`).join("")}</ul>
               </div>`
            : ""
        }
        ${
          n.extracted_preview
            ? `<p class="note-desc" style="font-size:0.8rem;"><strong>Extracted text preview:</strong> "${escapeHtml(n.extracted_preview)}..."</p>`
            : ""
        }
      </div>
      <div class="note-actions" style="margin-top: 10px;">
        <a class="btn btn-soft btn-sm" href="/api/notes/${n.id}/file" target="_blank" rel="noopener">Inspect PDF</a>
        <button type="button" class="btn btn-primary btn-sm" data-mod="approve" data-id="${n.id}">Approve</button>
        <button type="button" class="btn btn-outline btn-sm" data-mod="reject" data-id="${n.id}">Reject</button>
        <button type="button" class="btn btn-danger btn-sm" data-mod="remove" data-id="${n.id}">Remove</button>
      </div>
    </article>
  `
    )
    .join("");

  el.querySelectorAll("[data-mod]").forEach((btn) => {
    btn.addEventListener("click", () => moderateNote(btn.dataset.id, btn.dataset.mod));
  });
}

function renderReports(reports) {
  const wrap = document.getElementById("reportsTableWrap");
  if (!reports.length) {
    wrap.innerHTML = '<div class="empty-state">No content reports submitted.</div>';
    return;
  }
  wrap.innerHTML = `
    <table>
      <thead>
        <tr>
          <th>Note</th>
          <th>Reported By</th>
          <th>Reason</th>
          <th>Status</th>
          <th>Actions</th>
        </tr>
      </thead>
      <tbody>
        ${reports
          .map(
            (r) => `
          <tr>
            <td><strong>${escapeHtml(r.note_title)}</strong> ${r.is_sample ? '<span class="pill sample">Sample</span>' : ""}</td>
            <td>${escapeHtml(r.reported_by_name)}</td>
            <td>${escapeHtml(r.reason)}</td>
            <td><span class="pill ${r.status === "open" ? "needs_review" : "published"}">${escapeHtml(r.status)}</span></td>
            <td>
              ${
                r.status === "open"
                  ? `<div style="display:flex; gap:6px; flex-wrap:wrap;">
                       <a class="btn btn-soft btn-sm" href="/api/notes/${r.note_id}/file" target="_blank" rel="noopener">View PDF</a>
                       <button type="button" class="btn btn-outline btn-sm" data-rep="dismiss" data-id="${r.id}">Dismiss</button>
                       <button type="button" class="btn btn-danger btn-sm" data-rep="remove_note" data-id="${r.id}">Remove Note</button>
                     </div>`
                  : `<span style="color:var(--muted); font-size:0.82rem;">Resolved (${escapeHtml(r.resolution || "done")})</span>`
              }
            </td>
          </tr>
        `
          )
          .join("")}
      </tbody>
    </table>
  `;
  wrap.querySelectorAll("[data-rep]").forEach((b) => {
    b.addEventListener("click", () => resolveReport(b.dataset.id, b.dataset.rep));
  });
}

function renderAllNotes(notes) {
  const wrap = document.getElementById("allNotesTableWrap");
  wrap.innerHTML = `
    <table>
      <thead>
        <tr>
          <th>Title</th>
          <th>Subject / Sem / Unit</th>
          <th>Uploader</th>
          <th>Status</th>
          <th>Downloads</th>
          <th>Actions</th>
        </tr>
      </thead>
      <tbody>
        ${notes
          .map(
            (n) => `
          <tr>
            <td><strong>${escapeHtml(n.title)}</strong> ${n.is_sample ? '<span class="pill sample">Sample</span>' : ""}</td>
            <td>${escapeHtml(n.subject)} · ${escapeHtml(n.semester)} · U${n.unit}</td>
            <td>${escapeHtml(n.uploader_name)}</td>
            <td><span class="pill ${n.status}">${escapeHtml(n.status.replace("_", " "))}</span></td>
            <td>${n.downloads}</td>
            <td>
              <div style="display:flex; gap:6px; flex-wrap:wrap;">
                <a class="btn btn-soft btn-sm" href="/api/notes/${n.id}/file" target="_blank" rel="noopener">View</a>
                ${
                  n.status !== "published"
                    ? `<button type="button" class="btn btn-primary btn-sm" data-mod="approve" data-id="${n.id}">Approve</button>`
                    : ""
                }
                <button type="button" class="btn btn-danger btn-sm" data-mod="remove" data-id="${n.id}">Remove</button>
              </div>
            </td>
          </tr>
        `
          )
          .join("")}
      </tbody>
    </table>
  `;
  wrap.querySelectorAll("[data-mod]").forEach((b) => {
    b.addEventListener("click", () => moderateNote(b.dataset.id, b.dataset.mod));
  });
}

function renderStudents(students) {
  const wrap = document.getElementById("studentsTableWrap");
  if (!students.length) {
    wrap.innerHTML = '<div class="empty-state">No registered students yet.</div>';
    return;
  }
  wrap.innerHTML = `
    <table>
      <thead>
        <tr>
          <th>Name</th>
          <th>Email</th>
          <th>Semester</th>
          <th>Department</th>
          <th>Status</th>
          <th>Action</th>
        </tr>
      </thead>
      <tbody>
        ${students
          .map(
            (s) => `
          <tr>
            <td><strong>${escapeHtml(s.name)}</strong></td>
            <td>${escapeHtml(s.email)}</td>
            <td>${escapeHtml(s.semester)}</td>
            <td>${escapeHtml(s.department)}</td>
            <td><span class="pill ${s.status === "active" ? "published" : "rejected"}">${escapeHtml(s.status)}</span></td>
            <td>
              <button type="button" class="btn btn-outline btn-sm" data-user-toggle="${s.uid}" data-next="${
              s.status === "active" ? "suspended" : "active"
            }">
                ${s.status === "active" ? "Suspend" : "Activate"}
              </button>
            </td>
          </tr>
        `
          )
          .join("")}
      </tbody>
    </table>
  `;
  wrap.querySelectorAll("[data-user-toggle]").forEach((b) => {
    b.addEventListener("click", () => toggleStudentStatus(b.dataset.userToggle, b.dataset.next));
  });
}

async function loadOverview() {
  const res = await apiFetch("/api/admin/overview");
  if (res.status === 403 || res.status === 401) {
    window.location.href = "/";
    return;
  }
  overviewData = await res.json();
  const s = overviewData.stats;

  document.getElementById("adminStats").innerHTML = `
    <div class="stat-card"><div class="stat-label">Registered Students</div><div class="stat-value">${s.total_students}</div></div>
    <div class="stat-card"><div class="stat-label">Published Notes</div><div class="stat-value">${s.published_notes}</div></div>
    <div class="stat-card"><div class="stat-label">Needs Review Queue</div><div class="stat-value">${s.needs_review_count}</div></div>
    <div class="stat-card"><div class="stat-label">Open Reports</div><div class="stat-value">${s.open_reports_count}</div></div>
    <div class="stat-card"><div class="stat-label">Total Downloads</div><div class="stat-value">${s.total_downloads}</div></div>
  `;

  renderReviewCards("overviewQueueGrid", overviewData.review_queue.slice(0, 4));
  renderReviewCards("fullReviewGrid", overviewData.review_queue);
  renderReports(overviewData.reports);
  renderAllNotes(overviewData.all_notes);
  renderStudents(overviewData.students);
}
async function loadUploads() {
  const res = await apiFetch("/api/notes?mine=true");
  if (!res.ok) return;
  const data = await res.json();
  const grid = document.getElementById("myUploadsGrid");
  if (!data.notes || !data.notes.length) {
    grid.innerHTML = `<div class="empty-state">You haven't uploaded any notes yet.</div>`;
    return;
  }
  grid.innerHTML = data.notes
    .map(
      (n) => `
      <div class="panel-card">
        <div style="display:flex; justify-content:space-between; align-items:center; gap:8px;">
          <strong>${escapeHtml(n.title)}</strong>
          <span class="pill">${escapeHtml(n.status || "published")}</span>
        </div>
        <p style="color:var(--muted); font-size:0.9rem; margin:6px 0;">
          ${escapeHtml(n.subject)} • Sem ${escapeHtml(String(n.semester))} • Unit ${escapeHtml(String(n.unit))}
        </p>
        <div style="display:flex; gap:8px; margin-top:10px;">
          <a class="btn btn-soft btn-sm" href="/api/notes/${n.id}/file" target="_blank">Open PDF</a>
          <button type="button" class="btn btn-danger btn-sm" data-del-upload="${n.id}">Delete</button>
        </div>
      </div>`
    )
    .join("");

  grid.querySelectorAll("[data-del-upload]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      if (!confirm("Delete this uploaded PDF?")) return;
      const delRes = await apiFetch(`/api/notes/${btn.dataset.delUpload}`, { method: "DELETE" });
      if (delRes.ok) {
        loadUploads();
        loadOverview();
      }
    });
  });
}

// Upload & Verification
document.getElementById("uploadForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const alertEl = document.getElementById("uploadAlert");
  const resultEl = document.getElementById("verificationResult");
  const btn = document.getElementById("uploadSubmitBtn");

  alertEl.className = "alert hidden";
  resultEl.classList.add("hidden");

  const fileInput = document.getElementById("upFile");
  if (!fileInput.files.length) return;

  const formData = new FormData();
  formData.append("title", document.getElementById("upTitle").value.trim());
  formData.append("subject", document.getElementById("upSubject").value.trim());
  formData.append("semester", document.getElementById("upSemester").value);
  formData.append("unit", document.getElementById("upUnit").value);
  formData.append("description", document.getElementById("upDesc").value.trim());
  formData.append("file", fileInput.files[0]);

  btn.disabled = true;
  btn.textContent = "Verifying PDF...";

  try {
    const res = await apiFetch("/api/notes/upload", {
      method: "POST",
      body: formData,
    });
    const data = await res.json();
    if (!res.ok) {
      alertEl.textContent = data.error || "Upload failed.";
      alertEl.className = "alert error";
      return;
    }

    const v = data.verification;
    const isPub = v.status === "published";
    alertEl.className = isPub ? "alert success" : "alert info";
    alertEl.textContent = isPub
      ? "Verified & Published! Your notes are now live."
      : "Uploaded! Your notes have been placed in the review queue.";

    resultEl.innerHTML = `
      <h4 style="margin-top:0;">PDF Verification Report (${v.score}/100) — ${v.status.toUpperCase()}</h4>
      <p style="margin:6px 0; color:var(--muted);">${v.summary || ""}</p>
    `;
    resultEl.classList.remove("hidden");

    document.getElementById("uploadForm").reset();
    loadOverview();
  } catch (err) {
    alertEl.textContent = "Network error while uploading PDF.";
    alertEl.className = "alert error";
  } finally {
    btn.disabled = false;
    btn.textContent = "Upload & Verify";
  }
});
(async function init() {
  const res = await apiFetch("/api/auth/me");
  if (!res.ok) {
    window.location.href = "/";
    return;
  }
  const data = await res.json();
  if (!data.user || data.user.role !== "admin") {
    window.location.href = "/student";
    return;
  }
  document.getElementById("adminName").textContent = data.user.name;
  document.getElementById("adminEmailDisplay").textContent = data.user.email;
  loadOverview();
})();
