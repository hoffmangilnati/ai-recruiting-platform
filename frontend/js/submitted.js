// Submitted / confirmation screen (SPEC 3, 6): calm confirmation + basic status.
// Never shows scores or internal recruiting info.
import { pollAdvance } from "./advance.js";

const container = document.getElementById("confirm");

// Friendly, calm Hebrew copy per Candidate Lifecycle status (Appendix A).
// Final/decision statuses stay neutral here — outcomes arrive by email.
// Outcomes are never revealed to the candidate (SPEC 3.6): every terminal state
// shows the same neutral "process completed" copy.
const DONE_TEXT = "התהליך הושלם, נעדכן אתכם במייל.";
const STATUS_TEXT = {
  Applied: "המועמדות נקלטה ונמצאת בבדיקה ראשונית.",
  "Resume Screening In Progress": "אנחנו עוברים על קורות החיים שלכם.",
  "Final Decision Pending": DONE_TEXT,
  "Final Human Review Pending": DONE_TEXT,
  "Process Completed": DONE_TEXT,
  "Rejected After Screening": DONE_TEXT,
  "Rejected After First Interview": DONE_TEXT,
  Accepted: DONE_TEXT,
  Rejected: DONE_TEXT,
};

const DEFAULT_STATUS = "המועמדות שלכם נקלטה במערכת.";

// Terminal statuses: the process is over for now, so we don't promise a next
// interview step — just that we'll be in touch by email.
const DONE_STATUSES = new Set([
  "Final Decision Pending",
  "Final Human Review Pending",
  "Process Completed",
  "Rejected After Screening",
  "Rejected After First Interview",
  "Accepted",
  "Rejected",
]);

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

// A small "what happens next" list so the candidate knows exactly where they
// are and what to expect — the core onboarding-confirmation reassurance.
function renderNextSteps(isDone) {
  const nav = el("nav", "next-steps");
  nav.setAttribute("aria-label", "מה הלאה");
  nav.appendChild(el("p", "next-steps-title", "מה הלאה?"));

  const list = el("ol", "next-steps-list");
  const steps = isDone
    ? [
        { done: true, text: "קיבלנו את המועמדות שלכם." },
        { done: true, text: "עברנו על הפרטים." },
        { done: false, text: "נעדכן אתכם בהמשך התהליך במייל." },
      ]
    : [
        { done: true, text: "קיבלנו את המועמדות שלכם." },
        { done: false, text: "אנחנו עוברים על קורות החיים — זה ייקח רגע." },
        { done: false, text: "בהמשך נזמין אתכם לריאיון קצר או נעדכן במייל." },
      ];

  for (const step of steps) {
    const li = el("li", `next-step${step.done ? " is-done" : ""}`);
    li.appendChild(el("span", "next-step-mark", step.done ? "✓" : ""));
    li.appendChild(el("span", "next-step-text", step.text));
    list.appendChild(li);
  }
  nav.appendChild(list);
  return nav;
}

function renderConfirmation(status) {
  container.replaceChildren();
  const card = el("div", "confirm");

  const mark = el("div", "mark");
  mark.setAttribute("aria-hidden", "true");
  mark.textContent = "✓"; // checkmark
  card.appendChild(mark);

  card.appendChild(el("h1", undefined, "המועמדות התקבלה!"));
  card.appendChild(el("p", "status", statusText(status)));
  card.appendChild(el("p", "confirm-note", "אפשר לסגור את החלון הזה בכל רגע — שמרנו הכול."));

  card.appendChild(renderNextSteps(DONE_STATUSES.has(status)));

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

  renderState("loading", "המועמדות התקבלה!", "רגע, מכינים לכם את ההמשך…");
  try {
    const state = await pollAdvance(id);
    if (state.interview_id) {
      // The candidate has a live interview to take next.
      window.location.replace(
        `interview.html?id=${encodeURIComponent(state.interview_id)}`
      );
      return;
    }
    renderConfirmation(state.status);
  } catch (err) {
    // The submission likely succeeded; keep the confirmation reassuring.
    renderConfirmation(undefined);
  } finally {
    container.setAttribute("aria-busy", "false");
  }
}

load();
