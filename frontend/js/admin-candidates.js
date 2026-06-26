// Admin candidate list screen (SPEC 4 step 5, 12, 13): fetch all candidates
// and render a data table with loading / empty / error states. Each row links
// to the candidate detail page. Dependency-free vanilla JS, RTL.
import { API_BASE } from "./admin-config.js";

const container = document.getElementById("candidates");

// Candidate Lifecycle status -> badge variant (SPEC 14, Appendix A).
const STATUS_BADGE = {
  Applied: "badge-info",
  "Resume Screening In Progress": "badge-progress",
  "Awaiting Human Review 1": "badge-warning",
  "Rejected After Screening": "badge-error",
  "First Interview Pending": "badge-info",
  "First Interview In Progress": "badge-progress",
  "Awaiting Human Review 2": "badge-warning",
  "Rejected After First Interview": "badge-error",
  "Executive Interview Pending": "badge-info",
  "Executive Interview In Progress": "badge-progress",
  "Final Decision Pending": "badge-progress",
  "Final Human Review Pending": "badge-warning",
  Accepted: "badge-success",
  Rejected: "badge-error",
  "Process Completed": "badge-neutral",
};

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

function statusBadge(status) {
  const variant = STATUS_BADGE[status] || "badge-neutral";
  return el("span", `badge ${variant}`, status || "—");
}

// Tolerate field-naming variations from the admin API while matching the
// documented data model (SPEC 11): candidates / applications.
function candidateId(row) {
  return row.candidate_id || row.id || "";
}

function jobTitle(row) {
  return row.job_title || row.job || row.title || "—";
}

function formatScore(value) {
  if (value === null || value === undefined || value === "") return "—";
  const num = Number(value);
  return Number.isFinite(num) ? num.toFixed(1) : String(value);
}

function formatDate(value) {
  if (!value) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return String(value);
  // Stable Hebrew date; backend is the source of truth for the raw value.
  return d.toLocaleDateString("he-IL");
}

function lastDecision(row) {
  return row.last_decision || row.final_decision || "—";
}

function buildRow(row) {
  const id = candidateId(row);
  const tr = el("tr", "row-link");

  const nameTd = el("td");
  const link = el("a", "cell-link", row.full_name || row.name || "מועמד");
  link.href = `candidate.html?id=${encodeURIComponent(id)}`;
  nameTd.appendChild(link);
  tr.appendChild(nameTd);

  tr.appendChild(el("td", undefined, jobTitle(row)));

  const statusTd = el("td");
  statusTd.appendChild(statusBadge(row.status));
  tr.appendChild(statusTd);

  tr.appendChild(el("td", "num", formatScore(row.current_score ?? row.score)));
  tr.appendChild(el("td", "num muted", formatDate(row.applied_at ?? row.created_at)));
  tr.appendChild(el("td", "muted", lastDecision(row)));

  // Whole-row navigation for convenience; the name link remains the a11y anchor.
  if (id) {
    tr.addEventListener("click", (event) => {
      if (event.target.closest("a")) return;
      window.location.href = link.href;
    });
  }
  return tr;
}

function renderTable(rows) {
  if (!rows.length) {
    showState(
      "empty",
      "אין מועמדים להצגה",
      "כשמועמדים יגישו מועמדות הם יופיעו כאן."
    );
    return;
  }

  container.replaceChildren();
  const wrap = el("div", "table-wrap");
  const table = el("table", "data");

  const thead = el("thead");
  const headRow = el("tr");
  const headers = ["שם", "משרה", "סטטוס", "ציון", "תאריך הגשה", "החלטה אחרונה"];
  for (const label of headers) headRow.appendChild(el("th", undefined, label));
  thead.appendChild(headRow);
  table.appendChild(thead);

  const tbody = el("tbody");
  for (const row of rows) tbody.appendChild(buildRow(row));
  table.appendChild(tbody);

  wrap.appendChild(table);
  container.appendChild(wrap);
}

async function load() {
  showState("loading", "טוען מועמדים…");
  container.setAttribute("aria-busy", "true");
  try {
    const res = await fetch(`${API_BASE}/api/admin/candidates`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    const rows = Array.isArray(data) ? data : data.candidates || [];
    renderTable(rows);
  } catch (err) {
    showState(
      "error",
      "לא הצלחנו לטעון את רשימת המועמדים",
      "בדקו את החיבור לשרת ונסו לרענן בעוד רגע."
    );
  } finally {
    container.setAttribute("aria-busy", "false");
  }
}

load();
