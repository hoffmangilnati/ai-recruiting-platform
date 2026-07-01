// Candidate dashboard (SPEC 3): smart single-form intake.
// Quick path — drop a CV, POST /api/resumes/prefill, auto-fill the fields.
// Full path — type everything manually. Either way it submits the same
// multipart POST /api/applications (resume + fields + consent).
import { API_BASE } from "./config.js";

const form = document.getElementById("apply-form");
const jobSelect = document.getElementById("job_id");
const banner = document.getElementById("job-banner");
const summary = document.getElementById("form-error");
const submitBtn = document.getElementById("submit-btn");
const sourceInput = document.getElementById("source");

const resumeInput = document.getElementById("resume");
const dropzone = document.getElementById("dropzone");
const filechip = document.getElementById("filechip");
const filenameEl = document.getElementById("filename");
const filechipRemove = document.getElementById("filechip-remove");
const extractEl = document.getElementById("extract");

// Fields that can carry an inline error message (have an #err-<name> span).
// Keyed by the names the backend returns in a 400 body.
const FIELD_NAMES = [
  "resume",
  "full_name",
  "email",
  "phone",
  "job_id",
  "availability",
  "salary_expectation",
  "note",
  "consent",
];

function getJobParam() {
  return new URLSearchParams(window.location.search).get("job");
}

function clearErrors() {
  summary.hidden = true;
  summary.replaceChildren();
  for (const name of FIELD_NAMES) {
    const span = document.getElementById(`err-${name}`);
    if (span) span.textContent = "";
  }
}

function showSummary(messages) {
  summary.replaceChildren();
  if (messages.length === 1) {
    summary.textContent = messages[0];
  } else {
    const list = document.createElement("ul");
    for (const msg of messages) {
      const li = document.createElement("li");
      li.textContent = msg;
      list.appendChild(li);
    }
    summary.appendChild(list);
  }
  summary.hidden = false;
  summary.scrollIntoView({ behavior: "smooth", block: "center" });
}

// Map a 400 body to inline field errors + a summary. Tolerates either
// {errors: {field: msg}} or {errors: ["msg", ...]} shapes.
function showErrors(body) {
  clearErrors();
  const errors = body && body.errors;
  if (errors && !Array.isArray(errors) && typeof errors === "object") {
    const leftovers = [];
    for (const [field, message] of Object.entries(errors)) {
      const text = Array.isArray(message) ? message.join(" ") : String(message);
      const span = document.getElementById(`err-${field}`);
      if (span) span.textContent = text;
      else leftovers.push(text);
    }
    if (leftovers.length) showSummary(leftovers);
    return;
  }

  const list = Array.isArray(errors) ? errors : ["שליחת הטופס נכשלה, בדקו את הפרטים ונסו שוב."];
  showSummary(list.map(String));
}

// ---- Jobs dropdown (SPEC 3.1) --------------------------------------------
async function loadJobs(preselectId) {
  try {
    const res = await fetch(`${API_BASE}/api/jobs`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    const jobs = Array.isArray(data) ? data : data.jobs || [];
    for (const job of jobs) {
      const opt = document.createElement("option");
      opt.value = job.id;
      opt.textContent = job.title || "משרה";
      jobSelect.appendChild(opt);
    }
    if (preselectId && jobs.some((j) => j.id === preselectId)) {
      jobSelect.value = preselectId;
      showBanner(jobs.find((j) => j.id === preselectId));
    }
  } catch (err) {
    // Non-fatal: the candidate can still see the (empty) select; surface a hint.
    showSummary(["לא הצלחנו לטעון את רשימת המשרות. רעננו את הדף ונסו שוב."]);
  }
}

function showBanner(job) {
  if (!job || !job.title) return;
  banner.replaceChildren();
  banner.append("הגשת מועמדות למשרה: ");
  const strong = document.createElement("strong");
  strong.textContent = job.title;
  banner.appendChild(strong);
  banner.hidden = false;
}

// ---- Resume prefill (quick path) -----------------------------------------
function setBadge(name, shown) {
  const badge = document.getElementById(`badge-${name}`);
  if (badge) badge.hidden = !shown;
}

function applyFilled(id, value) {
  if (!value) return false;
  const el = document.getElementById(id);
  if (!el || el.value.trim()) return false; // never overwrite what the user typed
  el.value = value;
  el.classList.add("filled");
  return true;
}

// Split an extracted "full name" into first + last (first token vs the rest).
function fillName(fullName) {
  const parts = String(fullName || "").trim().split(/\s+/).filter(Boolean);
  if (!parts.length) return;
  const first = parts.shift();
  const last = parts.join(" ");
  if (applyFilled("first_name", first)) setBadge("first_name", true);
  if (last && applyFilled("last_name", last)) setBadge("last_name", true);
}

function fillFromResume(fields) {
  let any = false;
  if (fields.full_name) {
    fillName(fields.full_name);
    any = true;
  }
  if (applyFilled("email", fields.email)) {
    setBadge("email", true);
    any = true;
  }
  if (applyFilled("phone", fields.phone)) {
    setBadge("phone", true);
    any = true;
  }
  if (any) sourceInput.value = "cv";
}

async function handleFile(file) {
  if (!file) return;
  clearErrors();
  filenameEl.textContent = file.name;
  filechip.hidden = false;
  extractEl.hidden = false;

  const data = new FormData();
  data.append("resume", file);
  try {
    const res = await fetch(`${API_BASE}/api/resumes/prefill`, {
      method: "POST",
      body: data,
    });
    if (res.status === 200) {
      const body = await res.json().catch(() => ({}));
      fillFromResume(body.fields || {});
    } else if (res.status === 400) {
      const body = await res.json().catch(() => ({}));
      const msg = (body.errors && body.errors[0]) || "הקובץ אינו תקין.";
      document.getElementById("err-resume").textContent =
        "לא הצלחנו לקרוא את הקובץ (" + msg + "). אפשר להעלות קובץ אחר או למלא ידנית.";
      clearFile();
    }
    // Other statuses: keep the file, let the candidate fill manually.
  } catch (err) {
    // Network/CORS: prefill is a convenience — the candidate can still submit.
  } finally {
    extractEl.hidden = true;
  }
}

function clearFile() {
  resumeInput.value = "";
  filechip.hidden = true;
  filenameEl.textContent = "";
}

// ---- Optional-fields accordion -------------------------------------------
function toggleOptional() {
  const btn = document.getElementById("optional-toggle");
  const panel = document.getElementById("optional-panel");
  const open = btn.getAttribute("aria-expanded") === "true";
  btn.setAttribute("aria-expanded", String(!open));
  btn.classList.toggle("open", !open);
  panel.hidden = open;
}

// ---- Submit --------------------------------------------------------------
async function handleSubmit(event) {
  event.preventDefault();
  clearErrors();

  if (!form.consent.checked) {
    document.getElementById("err-consent").textContent =
      "יש לאשר את עיבוד המידע כדי להמשיך.";
    form.consent.focus();
    return;
  }

  const data = new FormData(form);
  data.set("consent", "true");
  // Merge the two name inputs into the single full_name the backend expects.
  const first = (data.get("first_name") || "").toString().trim();
  const last = (data.get("last_name") || "").toString().trim();
  data.set("full_name", [first, last].filter(Boolean).join(" "));
  data.delete("first_name");
  data.delete("last_name");

  submitBtn.disabled = true;
  submitBtn.textContent = "שולח…";

  try {
    const res = await fetch(`${API_BASE}/api/applications`, {
      method: "POST",
      body: data,
    });

    if (res.status === 201) {
      const body = await res.json().catch(() => ({}));
      const id = body.id || body.application_id;
      window.location.href = `submitted.html?id=${encodeURIComponent(id || "")}`;
      return;
    }

    if (res.status === 400) {
      const body = await res.json().catch(() => ({}));
      showErrors(body);
      return;
    }

    throw new Error(`HTTP ${res.status}`);
  } catch (err) {
    showSummary(["משהו השתבש בשליחה. בדקו את החיבור ונסו שוב בעוד רגע."]);
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = "שליחת מועמדות";
  }
}

// ---- Wiring --------------------------------------------------------------
function initDropzone() {
  resumeInput.addEventListener("change", () => {
    if (resumeInput.files && resumeInput.files[0]) handleFile(resumeInput.files[0]);
  });
  filechipRemove.addEventListener("click", clearFile);

  ["dragenter", "dragover"].forEach((ev) =>
    dropzone.addEventListener(ev, (e) => {
      e.preventDefault();
      dropzone.classList.add("dragover");
    })
  );
  ["dragleave", "drop"].forEach((ev) =>
    dropzone.addEventListener(ev, (e) => {
      e.preventDefault();
      dropzone.classList.remove("dragover");
    })
  );
  dropzone.addEventListener("drop", (e) => {
    const file = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
    if (!file) return;
    // Reflect the dropped file into the input so it's part of the submit form.
    try {
      const dt = new DataTransfer();
      dt.items.add(file);
      resumeInput.files = dt.files;
    } catch (_e) {
      /* DataTransfer unsupported: prefill still runs from the file directly */
    }
    handleFile(file);
  });
}

function init() {
  loadJobs(getJobParam());
  initDropzone();
  document
    .getElementById("optional-toggle")
    .addEventListener("click", toggleOptional);
  form.addEventListener("submit", handleSubmit);
}

init();
