// Submitted / confirmation screen (SPEC 3, 6): calm confirmation + basic status.
// Never shows scores or internal recruiting info.
import { API_BASE } from "./config.js";

const container = document.getElementById("confirm");

// Friendly, calm Hebrew copy per Candidate Lifecycle status (Appendix A).
// Final/decision statuses stay neutral here — outcomes arrive by email.
const STATUS_TEXT = {
  Applied: "המועמדות נקלטה ונמצאת בבדיקה ראשונית.",
  "Resume Screening In Progress": "אנחנו עוברים על קורות החיים שלכם.",
  "First Interview Pending": "בקרוב נתחיל ריאיון קצר.",
  "First Interview In Progress": "הריאיון בעיצומו.",
  "Executive Interview Pending": "בקרוב נמשיך לשלב הבא.",
  "Executive Interview In Progress": "הריאיון בעיצומו.",
  "Final Decision Pending": "התהליך הושלם, נעדכן אתכם במייל.",
  "Final Human Review Pending": "התהליך הושלם, נעדכן אתכם במייל.",
  "Process Completed": "התהליך הושלם, נעדכן אתכם במייל.",
};

const DEFAULT_STATUS = "המועמדות שלכם נקלטה במערכת.";

function statusText(status) {
  return STATUS_TEXT[status] || DEFAULT_STATUS;
}

function getIdParam() {
  return new URLSearchParams(window.location.search).get("id");
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function renderState(kind, title, message) {
  container.replaceChildren();
  const box = el("div", `state ${kind}`);
  box.appendChild(el("p", "state-title", title));
  if (message) box.appendChild(el("p", "state-msg", message));
  container.appendChild(box);
}

function renderConfirmation(statusMessage) {
  container.replaceChildren();
  const card = el("div", "confirm");

  const mark = el("div", "mark");
  mark.setAttribute("aria-hidden", "true");
  mark.textContent = "✓"; // checkmark
  card.appendChild(mark);

  card.appendChild(el("h1", undefined, "המועמדות התקבלה"));
  card.appendChild(el("p", "status", statusMessage));

  const back = el("a", "back-link", "חזרה לעמוד המשרות");
  back.href = "jobs.html";
  card.appendChild(back);

  container.appendChild(card);
}

async function load() {
  const id = getIdParam();
  if (!id) {
    renderState(
      "error",
      "לא נמצאה מועמדות",
      "הקישור חסר מזהה מועמדות. נסו להגיש שוב מעמוד המשרות."
    );
    container.setAttribute("aria-busy", "false");
    return;
  }

  renderState("loading", "טוען…");
  try {
    const res = await fetch(`${API_BASE}/api/applications/${encodeURIComponent(id)}/state`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const body = await res.json();
    renderConfirmation(statusText(body && body.status));
  } catch (err) {
    // The submission likely succeeded; keep the confirmation reassuring.
    renderConfirmation(DEFAULT_STATUS);
  } finally {
    container.setAttribute("aria-busy", "false");
  }
}

load();
