import { apiFetch, escapeHtml, getFirebaseAuth, renderModeBanner } from "./api.js";

renderModeBanner(document.getElementById("modeBanner"));

let currentUser = null;
let reportTargetNoteId = null;

const sidebar = document.getElementById("sidebar");
document.getElementById("menuToggle").addEventListener("click", () => {
  sidebar.classList.toggle("open");
});

const viewTitles = {
  dashboard: "Student Dashboard",
  discover: "Discover Notes",
  saved: "Saved Notes",
};

function switchView(viewName) {
  document.querySelectorAll("main > section").forEach((sec) => sec.classList.add("hidden"));
  document.getElementById(`view-${viewName}`).classList.remove("hidden");
  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.view === viewName);
  });
  document.getElementById("pageTitle").textContent = viewTitles[viewName] || "NoteNest";
  sidebar.classList.remove("open");

  if (viewName === "dashboard") loadDashboard();
  if (viewName === "discover") loadDiscover();
  if (viewName === "saved") loadSaved();
}

document.querySelectorAll(".nav-item").forEach((btn) => {
  btn.addEventListener("click", () => switchView(btn.dataset.view));
});
document.querySelectorAll("[data-jump]").forEach((btn) => {
  btn.addEventListener("click", () => switchView(btn.dataset.jump));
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

function renderStars(note) {
  const avg = note.rating_avg || 0;
  let starsHtml = '<div class="stars" title="Rate this note">';
  for (let i = 1; i <= 5; i++) {
    const filled = i <= Math.round(avg) ? "filled" : "";
    starsHtml += `<button type="button" class="star-btn ${filled}" data-rate="${i}" data-note="${note.id}" aria-label="Rate ${i} stars">&#9733;</button>`;
  }
  starsHtml += "</div>";
  const label =
    note.rating_count > 0
      ? `${note.rating_avg} (${note.rating_count} ${note.rating_count === 1 ? "rating" : "ratings"})`
      : "No ratings yet";
  return { starsHtml, label };
}

function renderNoteCard(note, { showStatus = false, allowDelete = false } = {}) {
  const { starsHtml, label } = renderStars(note);
  const samplePill = note.is_sample ? '<span class="pill sample">Sample</span>' : "";
  const statusPill = showStatus
    ? `<span class="pill ${note.status}">${escapeHtml(note.status.replace("_", " "))}</span>`
    : "";

  const reasonsHtml =
    showStatus && note.review_reasons && note.review_reasons.length
      ? `<div class="alert warn" style="margin: 8px 0 0; font-size: 0.8rem;">
           <strong>Review Note:</strong> ${escapeHtml(note.review_reasons.join(" "))}
         </div>`
      : "";

  return `
    <article class="note-card">
      <div>
        <div class="note-meta-top">
          <span class="pill">${escapeHtml(note.subject)}</span>
          <div style="display:flex; gap:6px; align-items:center;">
            ${samplePill}
            ${statusPill}
          </div>
        </div>
        <h3>${escapeHtml(note.title)}</h3>
        <div class="note-sub">${escapeHtml(note.semester)} · Unit ${note.unit} · By ${escapeHtml(note.uploader_name)}</div>
        ${note.description ? `<p class="note-desc">${escapeHtml(note.description)}</p>` : ""}
        ${reasonsHtml}
      </div>

      <div>
        <div class="note-rating-row">
          ${starsHtml}
          <span>${escapeHtml(label)} · ${note.downloads} dl</span>
        </div>
        
<div class="note-actions" style="margin-top: 10px;">
  <a class="btn btn-soft btn-sm" href="/api/notes/${note.id}/file" target="_blank" rel="noopener">View PDF</a>
  <a class="btn btn-primary btn-sm" href="/api/notes/${note.id}/file?download=1">Download</a>

  <button type="button" class="btn btn-outline btn-sm" data-summarize="${note.id}">
    ✨ AI Summarize
  </button>

  <button type="button" class="btn btn-outline btn-sm" data-save="${note.id}">
    ${note.saved ? "Saved" : "Save"}
  </button>
  ${
    allowDelete
      ? `<button type="button" class="btn btn-danger btn-sm" data-delete="${note.id}">Delete</button>`
      : `<button type="button" class="btn btn-outline btn-sm" data-report="${note.id}" data-title="${escapeHtml(note.title)}">Report</button>`
  }
</div>
<div class="ai-summary hidden" data-summary="${note.id}">
  <div class="ai-summary-header">
    <div>
      <span class="ai-summary-tag">NOTENEST AI</span>
      <h2>✨ Smart Summary</h2>
      <p>Your notes, simplified for learning.</p>
    </div>

    <button type="button"
      data-close-summary="${note.id}"
      class="ai-summary-close"
      aria-label="Close summary">✕</button>
  </div>

  <div class="ai-summary-content"></div>
</div>
</div>
    </article>
  `;
}
function formatSummary(text) {
  const lines = escapeHtml(text).split(/\r?\n/);
  let html = "";
  let inList = false;

  function formatBold(line) {
    return line.replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>");
  }

  lines.forEach((line) => {
    line = line.trim();

    if (/^#{1,3}\s*\d*\.?\s*/.test(line) && line.startsWith("#")) {
      if (inList) {
        html += "</ul>";
        inList = false;
      }
     html += `<h3>${formatBold(line.replace(/^#{1,3}\s*/, ""))}</h3>`;
    } else if (/^[*-]\s+/.test(line)) {
      if (!inList) {
        html += "<ul>";
        inList = true;
      }
      html += `<li>${formatBold(line.replace(/^[*-]\s+/, ""))}</li>`;
    } else if (!line) {
      if (inList) {
        html += "</ul>";
        inList = false;
      }
    } else {
      if (inList) {
        html += "</ul>";
        inList = false;
      }
      html += `<p>${formatBold(line)}</p>`;
    }
  });

  if (inList) html += "</ul>";

  return html;
}
function bindCardActions(container, reloadFn) {
  container.querySelectorAll("[data-rate]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const noteId = btn.dataset.note;
      const rating = Number(btn.dataset.rate);
      const res = await apiFetch(`/api/notes/${noteId}/rate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ rating }),
      });
      if (res.ok) reloadFn();
    });
  });
  container.querySelectorAll("[data-close-summary]").forEach((btn) => {
  btn.addEventListener("click", () => {
    const noteId = btn.dataset.closeSummary;
    const summaryBox = container.querySelector(`[data-summary="${noteId}"]`);
    summaryBox.classList.add("hidden");
  });
});
container.querySelectorAll("[data-summarize]").forEach((btn) => {
  btn.addEventListener("click", async () => {
    const noteId = btn.dataset.summarize;
    const summaryBox = container.querySelector(`[data-summary="${noteId}"]`);

    btn.disabled = true;
    btn.textContent = "Summarizing...";

    summaryBox.classList.remove("hidden");
    summaryBox.querySelector(".ai-summary-content").textContent =
  "Generating your summary. Please wait...";

    try {
      const res = await apiFetch(`/api/notes/${noteId}/summarize`, {
        method: "POST",
      });
      const data = await res.json();

      if (!res.ok) {
        summaryBox.querySelector(".ai-summary-content").textContent =
  data.error || "Could not summarize this PDF.";
        return;
      }

      summaryBox.querySelector(".ai-summary-content").innerHTML =
  formatSummary(data.summary);
    } catch (error) {
      summaryBox.querySelector(".ai-summary-content").textContent =
  "Something went wrong. Please try again.";
    } finally {
      btn.disabled = false;
      btn.textContent = "✨ AI Summarize";
    }
  });
});
  container.querySelectorAll("[data-save]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const noteId = btn.dataset.save;
      const res = await apiFetch(`/api/notes/${noteId}/save`, { method: "POST" });
      if (res.ok) reloadFn();
    });
  });

  container.querySelectorAll("[data-delete]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      if (!confirm("Delete this uploaded note permanently?")) return;
      const res = await apiFetch(`/api/notes/${btn.dataset.delete}`, { method: "DELETE" });
      if (res.ok) reloadFn();
    });
  });

  container.querySelectorAll("[data-report]").forEach((btn) => {
    btn.addEventListener("click", () => {
      reportTargetNoteId = btn.dataset.report;
      document.getElementById("reportNoteTitle").textContent = `Note: ${btn.dataset.title}`;
      document.getElementById("reportReason").value = "";
      document.getElementById("reportModal").classList.remove("hidden");
    });
  });
}

function renderGrid(containerId, notes, opts, reloadFn, emptyMsg) {
  const el = document.getElementById(containerId);
  if (!notes || notes.length === 0) {
    el.innerHTML = `<div class="empty-state" style="grid-column: 1 / -1;">${escapeHtml(emptyMsg)}</div>`;
    return;
  }
  el.innerHTML = notes.map((n) => renderNoteCard(n, opts)).join("");
  bindCardActions(el, reloadFn);
}

async function loadDashboard() {
  const res = await apiFetch("/api/student/dashboard");
  if (!res.ok) return;
  const data = await res.json();

  const stats = data.stats;
  document.getElementById("studentStats").innerHTML = `
    <div class="stat-card"><div class="stat-label">Available Notes</div><div class="stat-value">${stats.available_notes}</div></div>
    <div class="stat-card"><div class="stat-label">Needs Review</div><div class="stat-value">${stats.needs_review_uploads}</div></div>
    <div class="stat-card"><div class="stat-label">Saved Notes</div><div class="stat-value">${stats.saved_count}</div></div>
  `;

  renderGrid("highlyRatedGrid", data.highly_rated, {}, loadDashboard, "No rated notes yet. Rate a note to help peers!");
  renderGrid("recommendedGrid", data.recommended, {}, loadDashboard, "No recommendations available yet.");
  renderGrid("popularGrid", data.popular_recent, {}, loadDashboard, "No notes published yet.");

  const actEl = document.getElementById("activityList");
  if (!data.activities || data.activities.length === 0) {
    actEl.innerHTML = '<div style="color:var(--muted); font-size:0.9rem;">No recent activity yet.</div>';
  } else {
    actEl.innerHTML = data.activities
      .map(
        (a) => `<div class="activity-item"><span>${escapeHtml(a.message)}</span><span style="color:var(--muted); font-size:0.8rem;">${escapeHtml(a.subject || "")}</span></div>`
      )
      .join("");
  }
}

async function loadDiscover() {
  const params = new URLSearchParams({
    q: document.getElementById("filterQ").value.trim(),
    subject: document.getElementById("filterSubject").value,
    semester: document.getElementById("filterSemester").value,
    unit: document.getElementById("filterUnit").value,
  });
  const res = await apiFetch(`/api/notes?${params.toString()}`);
  if (!res.ok) return;
  const data = await res.json();
  renderGrid(
    "discoverGrid",
    data.notes,
    {},
    loadDiscover,
    "No notes matched your search filters. Try clearing a filter."
  );
}

document.getElementById("applyFiltersBtn").addEventListener("click", loadDiscover);
document.getElementById("filterQ").addEventListener("keydown", (e) => {
  if (e.key === "Enter") loadDiscover();
});

async function loadSaved() {
  const res = await apiFetch("/api/notes?saved=true");
  if (!res.ok) return;
  const data = await res.json();
  renderGrid(
    "savedGrid",
    data.notes,
    {},
    loadSaved,
    "No saved notes yet. Click 'Save' on any note card to bookmark it."
  );
}
// Report Modal
document.getElementById("cancelReportBtn").addEventListener("click", () => {
  document.getElementById("reportModal").classList.add("hidden");
});

document.getElementById("submitReportBtn").addEventListener("click", async () => {
  const reason = document.getElementById("reportReason").value.trim();
  if (reason.length < 5) {
    alert("Please enter a brief reason (at least 5 characters).");
    return;
  }
  const res = await apiFetch(`/api/notes/${reportTargetNoteId}/report`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ reason }),
  });
  if (res.ok) {
    document.getElementById("reportModal").classList.add("hidden");
    alert("Thank you. Your report has been sent to the Host/Admin moderation queue.");
  }
});

// Init auth guard
(async function init() {
  const res = await apiFetch("/api/auth/me");
  if (!res.ok) {
    window.location.href = "/";
    return;
  }
  const data = await res.json();
  currentUser = data.user;
  if (!currentUser) {
    window.location.href = "/";
    return;
  }
  if (currentUser.role === "admin") {
    window.location.href = "/admin";
    return;
  }
  document.getElementById("studentName").textContent = currentUser.name;
  document.getElementById("studentMeta").textContent = `${currentUser.semester} · ${currentUser.department}`;
  document.getElementById("welcomeHeading").textContent = `Welcome back, ${currentUser.name.split(" ")[0]}`;
  loadDashboard();
})();
