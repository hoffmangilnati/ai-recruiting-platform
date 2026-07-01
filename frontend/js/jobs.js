// Job listing screen (SPEC 3, 13): fetch open jobs and render with states.
import { API_BASE } from "./config.js";

const container = document.getElementById("jobs");

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function showState(kind, title, message) {
  container.replaceChildren();
  const box = el("div", `state ${kind}`);
  box.appendChild(el("p", "state-title", title));
  if (message) box.appendChild(el("p", "state-msg", message));
  container.appendChild(box);
}

function jobDescription(job) {
  // Short description from the public job payload; tolerate field naming.
  return job.description || job.role_purpose || "";
}

// Optional meta chips shown when the public payload carries them (tolerant of
// missing fields — the list still renders fine without any).
function jobTags(job) {
  return [job.professional_domain, job.seniority_level, job.location].filter(
    (v) => typeof v === "string" && v.trim()
  );
}

function renderJobs(jobs) {
  if (!jobs.length) {
    showState(
      "empty",
      "אין כרגע משרות פתוחות",
      "תודה על ההתעניינות, נשמח לראותכם שוב בקרוב."
    );
    return;
  }

  container.replaceChildren();
  const list = el("ul", "job-list");
  for (const job of jobs) {
    const item = el("li", "job-card");
    item.appendChild(el("h2", "job-title", job.title || "משרה"));

    const tags = jobTags(job);
    if (tags.length) {
      const meta = el("ul", "job-meta");
      for (const tag of tags) meta.appendChild(el("li", "job-tag", tag));
      item.appendChild(meta);
    }

    const desc = jobDescription(job);
    if (desc) item.appendChild(el("p", "job-desc", desc));

    const link = el("a", "btn btn-primary job-cta");
    link.href = `apply.html?job=${encodeURIComponent(job.id)}`;
    link.append("להגשת מועמדות");
    link.appendChild(el("span", "arrow", "←"));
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
      "בדקו את החיבור לרשת ונסו שוב בעוד רגע."
    );
  } finally {
    container.setAttribute("aria-busy", "false");
  }
}

load();
