// Admin Final Review screen (SPEC 4.7, 7.6, 12, decision 2): reads ?id (an
// application id), shows the final decision, screening + interview reports and
// transcripts, and — for a borderline candidate — Accept / Reject buttons that
// record the human (HITL #3) decision. Dependency-free vanilla JS, RTL.
import { API_BASE } from "./admin-config.js";

const content = document.getElementById("content");
const pageTitle = document.getElementById("page-title");

const OUTCOME_LABEL = {
  accepted: "התקבל",
  rejected: "נדחה",
  borderline: "גבולי — דרושה הכרעה",
};
const OUTCOME_BADGE = {
  accepted: "badge-success",
  rejected: "badge-error",
  borderline: "badge-warning",
};
const STAGE_LABEL = { first: "ריאיון ראשון", executive: "ריאיון מנהלים" };

function getIdParam() {
  return new URLSearchParams(window.location.search).get("id");
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function showState(kind, title, message) {
  content.replaceChildren();
  const box = el("div", `state ${kind}`);
  box.appendChild(el("p", "state-title", title));
  if (message) box.appendChild(el("p", "state-msg", message));
  content.appendChild(box);
}

function fmtScore(v) {
  if (v === null || v === undefined || v === "") return "—";
  const n = Number(v);
  return Number.isFinite(n) ? n.toFixed(2) : String(v);
}

function fmtPercent(v) {
  if (v === null || v === undefined || v === "") return "—";
  const n = Number(v);
  if (!Number.isFinite(n)) return String(v);
  return `${Math.round((n <= 1 ? n * 100 : n))}%`;
}

function scoreBox(label, value, extra) {
  const box = el("div", `score-box${extra ? ` ${extra}` : ""}`);
  box.appendChild(el("span", "label", label));
  box.appendChild(el("span", "value", fmtScore(value)));
  return box;
}

// --- decision card (with HITL #3 actions for borderline) -------------------

function renderDecisionCard(applicationId, decision) {
  const card = el("section", "card");
  card.appendChild(el("h2", undefined, "החלטה סופית"));

  if (!decision) {
    card.appendChild(el("p", "section-note", "טרם חושבה החלטה סופית למועמד זה."));
    return card;
  }

  const meta = el("div", "report-meta");
  const variant = OUTCOME_BADGE[decision.outcome] || "badge-neutral";
  meta.appendChild(
    el("span", `badge ${variant}`, OUTCOME_LABEL[decision.outcome] || decision.outcome)
  );
  meta.appendChild(
    el("span", "section-note", decision.decided_by === "human" ? "הוכרע ע\"י אדם" : decision.decided_by === "auto" ? "אוטומטי" : "ממתין להכרעה")
  );
  if (decision.partial_info) {
    meta.appendChild(el("span", "badge badge-warning", "מידע חלקי"));
  }
  card.appendChild(meta);

  const scores = el("div", "score-row");
  scores.appendChild(scoreBox("ציון סופי", decision.final_score, "total"));
  const conf = el("div", "score-box");
  conf.appendChild(el("span", "label", "ביטחון (הסכמת סוכנים)"));
  conf.appendChild(el("span", "value", fmtPercent(decision.confidence)));
  scores.appendChild(conf);
  card.appendChild(scores);

  // Per-stage breakdown (SPEC 12 Final Decision Report).
  const stages = (decision.summary && decision.summary.stage_scores) || {};
  if (Object.keys(stages).length) {
    const row = el("div", "score-row");
    if ("screening" in stages) row.appendChild(scoreBox("סינון", stages.screening));
    if ("first" in stages) row.appendChild(scoreBox("ריאיון 1", stages.first));
    if ("executive" in stages) row.appendChild(scoreBox("ריאיון מנהלים", stages.executive));
    card.appendChild(row);
  }

  if (decision.outcome === "borderline") {
    card.appendChild(renderHumanActions(applicationId));
  }
  return card;
}

function renderHumanActions(applicationId) {
  const actions = el("div", "decision-actions");
  actions.appendChild(
    el("p", "section-note", "מקרה גבול — נדרשת הכרעה אנושית:")
  );
  const accept = el("button", "btn btn-primary", "קבלה");
  accept.type = "button";
  accept.addEventListener("click", () => decide(applicationId, "accept"));
  const reject = el("button", "btn btn-danger", "דחייה");
  reject.type = "button";
  reject.addEventListener("click", () => decide(applicationId, "reject"));
  const wrap = el("div", "btn-row");
  wrap.appendChild(accept);
  wrap.appendChild(reject);
  actions.appendChild(wrap);
  return actions;
}

async function decide(applicationId, decision) {
  try {
    const res = await fetch(
      `${API_BASE}/api/admin/applications/${encodeURIComponent(applicationId)}/decision`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ decision }),
      }
    );
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    await load(); // refresh the whole bundle to reflect the resolved decision
  } catch (err) {
    showState(
      "error",
      "לא הצלחנו לשמור את ההחלטה",
      "בדקו את החיבור ונסו שוב בעוד רגע."
    );
  }
}

// --- candidate message (draft -> edit -> send) -----------------------------

function renderMessageCard(applicationId, decision, message) {
  // Only meaningful once a final outcome exists (accepted / rejected).
  if (!decision || decision.outcome === "borderline") return null;

  const card = el("section", "card");
  card.appendChild(el("h2", undefined, "הודעה למועמד"));

  if (message && message.status === "sent") {
    card.appendChild(el("span", "badge badge-success", "נשלחה"));
    const body = el("pre", "message-body");
    body.textContent = message.body;
    card.appendChild(body);
    return card;
  }

  if (!message) {
    card.appendChild(
      el("p", "section-note", "טרם נוצרה טיוטה. צרו טיוטה לאישור ושליחה.")
    );
    const gen = el("button", "btn btn-primary", "יצירת טיוטה");
    gen.type = "button";
    gen.addEventListener("click", () => generateDraft(applicationId));
    card.appendChild(gen);
    return card;
  }

  // Draft: editable body + send / regenerate.
  const typeLabel = message.type === "accept" ? "קבלה" : "דחייה";
  card.appendChild(el("p", "section-note", `סוג ההודעה: ${typeLabel}`));
  const textarea = el("textarea", "message-edit");
  textarea.rows = 8;
  textarea.value = message.body;
  card.appendChild(textarea);

  const row = el("div", "btn-row");
  const send = el("button", "btn btn-primary", "אישור ושליחה");
  send.type = "button";
  send.addEventListener("click", () => sendMessage(applicationId, textarea.value));
  const regen = el("button", "btn btn-secondary", "יצירה מחדש");
  regen.type = "button";
  regen.addEventListener("click", () => generateDraft(applicationId));
  row.appendChild(send);
  row.appendChild(regen);
  card.appendChild(row);
  return card;
}

async function generateDraft(applicationId) {
  try {
    const res = await fetch(
      `${API_BASE}/api/admin/applications/${encodeURIComponent(applicationId)}/message`,
      { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" }
    );
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    await load();
  } catch (err) {
    showState("error", "לא הצלחנו ליצור טיוטה", "נסו שוב בעוד רגע.");
  }
}

async function sendMessage(applicationId, body) {
  try {
    const res = await fetch(
      `${API_BASE}/api/admin/applications/${encodeURIComponent(applicationId)}/message/send`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ body }),
      }
    );
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    await load();
  } catch (err) {
    showState("error", "לא הצלחנו לשלוח את ההודעה", "נסו שוב בעוד רגע.");
  }
}

// --- candidate / screening / interview cards -------------------------------

function renderCandidateCard(candidate, application) {
  const card = el("section", "card");
  card.appendChild(el("h2", undefined, "פרטי המועמד"));
  const grid = el("dl", "def-grid");
  const add = (label, value) => {
    const w = el("div");
    w.appendChild(el("dt", undefined, label));
    w.appendChild(el("dd", undefined, value || "—"));
    grid.appendChild(w);
  };
  add("שם מלא", candidate && candidate.full_name);
  add("אימייל", candidate && candidate.email);
  add("טלפון", candidate && candidate.phone);
  add("משרה", application && application.job_title);
  add("סטטוס", application && application.status);
  card.appendChild(grid);
  return card;
}

function renderScreeningCard(report) {
  const card = el("section", "card");
  card.appendChild(el("h2", undefined, "דוח סינון (Crew #1)"));
  if (!report) {
    card.appendChild(el("p", "section-note", "אין דוח סינון."));
    return card;
  }
  const scores = el("div", "score-row");
  scores.appendChild(scoreBox("HR", report.hr_score));
  scores.appendChild(scoreBox("מקצועי", report.senior_score));
  scores.appendChild(scoreBox("כולל", report.total_score, "total"));
  card.appendChild(scores);
  return card;
}

function renderInterviewCard(interview) {
  const card = el("section", "card");
  card.appendChild(
    el("h2", undefined, STAGE_LABEL[interview.stage] || interview.stage)
  );

  const evals = el("div", "score-row");
  for (const ev of interview.evaluations || []) {
    evals.appendChild(scoreBox(ev.agent_name, ev.overall_score));
  }
  if ((interview.evaluations || []).length) card.appendChild(evals);
  if (interview.partial) {
    card.appendChild(el("span", "badge badge-warning", "מידע חלקי"));
  }

  // Transcript (SPEC 11): question -> answer (No Answer when unanswered).
  const list = el("ol", "transcript");
  for (const turn of interview.transcript || []) {
    const li = el("li");
    li.appendChild(el("p", "q", turn.question));
    li.appendChild(
      el("p", turn.answered ? "a" : "a no-answer", turn.answered ? turn.answer : "לא נענתה")
    );
    list.appendChild(li);
  }
  card.appendChild(list);
  return card;
}

// --- load ------------------------------------------------------------------

async function load() {
  const id = getIdParam();
  if (!id) {
    showState("error", "לא נמצא מזהה מועמדות", "הקישור חסר מזהה. חזרו לרשימה.");
    content.setAttribute("aria-busy", "false");
    return;
  }

  showState("loading", "טוען סקירה…");
  content.setAttribute("aria-busy", "true");
  try {
    const res = await fetch(
      `${API_BASE}/api/admin/applications/${encodeURIComponent(id)}/final-review`
    );
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();

    pageTitle.textContent =
      (data.candidate && data.candidate.full_name) || "סקירה סופית";

    content.replaceChildren();
    content.appendChild(renderDecisionCard(id, data.final_decision));
    const messageCard = renderMessageCard(id, data.final_decision, data.message);
    if (messageCard) content.appendChild(messageCard);
    content.appendChild(renderCandidateCard(data.candidate, data.application));
    content.appendChild(renderScreeningCard(data.screening_report));
    for (const interview of data.interviews || []) {
      content.appendChild(renderInterviewCard(interview));
    }
  } catch (err) {
    showState(
      "error",
      "לא הצלחנו לטעון את הסקירה",
      "בדקו את החיבור לשרת ונסו לרענן בעוד רגע."
    );
  } finally {
    content.setAttribute("aria-busy", "false");
  }
}

load();
