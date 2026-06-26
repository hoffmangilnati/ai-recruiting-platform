// Application form screen (SPEC 3): multipart submit to POST /api/applications.
import { API_BASE } from "./config.js";

const form = document.getElementById("apply-form");
const jobIdInput = document.getElementById("job_id");
const banner = document.getElementById("job-banner");
const summary = document.getElementById("form-error");
const submitBtn = document.getElementById("submit-btn");

// Fields that can carry an inline error message (have an #err-<name> span).
const FIELD_NAMES = [
  "resume",
  "full_name",
  "email",
  "phone",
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

async function loadJobBanner(jobId) {
  try {
    const res = await fetch(`${API_BASE}/api/jobs/${encodeURIComponent(jobId)}`);
    if (!res.ok) return;
    const job = await res.json();
    if (job && job.title) {
      banner.replaceChildren();
      banner.append("הגשת מועמדות למשרה: ");
      const strong = document.createElement("strong");
      strong.textContent = job.title;
      banner.appendChild(strong);
      banner.hidden = false;
    }
  } catch (err) {
    // Banner is a nicety; failing to load it must not block the form.
  }
}

async function handleSubmit(event) {
  event.preventDefault();
  clearErrors();

  // Client-side guard for the required consent (HTML required also enforces).
  if (!form.consent.checked) {
    document.getElementById("err-consent").textContent =
      "יש לאשר את עיבוד המידע כדי להמשיך.";
    form.consent.focus();
    return;
  }

  const data = new FormData(form);
  data.set("consent", "true");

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

function init() {
  const jobId = getJobParam();
  if (!jobId) {
    form.hidden = true;
    showSummary([
      "לא נבחרה משרה. חזרו לעמוד המשרות ובחרו משרה להגשה.",
    ]);
    return;
  }
  jobIdInput.value = jobId;
  loadJobBanner(jobId);
  form.addEventListener("submit", handleSubmit);
}

init();
