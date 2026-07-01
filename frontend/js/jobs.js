// Job listing screen (SPEC 3, 13): fetch open jobs and render with states.
import { API_BASE } from "./config.js";

const container = document.getElementById("jobs");

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function showState(kind, title, message, action) {
  container.replaceChildren();
  const box = el("div", `state ${kind}`);
  box.appendChild(el("p", "state-title", title));
  if (message) box.appendChild(el("p", "state-msg", message));
  // Optional forward action so a candidate is never stuck without a path to the
  // application form (e.g. empty list or a load error).
  if (action) {
    const link = el("a", "btn btn-primary", action.label);
    link.href = action.href;
    link.style.marginTop = "1.25rem";
    box.appendChild(link);
  }
  container.appendChild(box);
}

// Every dead-end state offers a way to the application form (apply.html).
const APPLY_ACTION = { label: "להגשת מועמדות", href: "apply.html" };

function jobDescription(job) {
  // Short description from the public job payload; tolerate field naming.
  return job.description || job.role_purpose || "";
}

function renderJobs(jobs) {
  if (!jobs.length) {
    showState(
      "empty",
      "אין כרגע משרות פתוחות",
      "תודה על ההתעניינות, נשמח לראותכם שוב בקרוב.",
      APPLY_ACTION
    );
    return;
  }

  container.replaceChildren();
  const list = el("ul", "job-list");
  for (const job of jobs) {
    const item = el("li", "job-card");
    item.appendChild(el("h2", "job-title", job.title || "משרה"));

    const desc = jobDescription(job);
    if (desc) item.appendChild(el("p", "job-desc", desc));

    const link = el("a", "btn btn-primary", "להגשת מועמדות");
    link.href = `apply.html?job=${encodeURIComponent(job.id)}`;
    item.appendChild(link);

    list.appendChild(item);
  }
  container.appendChild(list);
}

async function load() {
  showState("loading", "טוען משרות…");
  container.setAttribute("aria-busy", "true");
  try {
    const res = await fetch(`${API_BASE}/api/jobs`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    const jobs = Array.isArray(data) ? data : data.jobs || [];
    renderJobs(jobs);
  } catch (err) {
    showState(
      "error",
      "לא הצלחנו לטעון את המשרות",
      "בדקו את החיבור לרשת ונסו שוב בעוד רגע.",
      APPLY_ACTION
    );
  } finally {
    container.setAttribute("aria-busy", "false");
  }
}

load();
