// Admin candidate detail (SPEC 4 step 6, 7.2, 9, 11, 12): the full single-
// candidate profile. Reads ?id, fetches the candidate detail, the AI screening
// report and the audit trail, and renders a header, contact + application
// cards, a (local-only) recruiter-notes card, the screening report and an
// activity timeline. Dependency-free, RTL.
import { API_BASE } from "./admin-config.js";

const content = document.getElementById("content");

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

// Screening recommendation -> badge variant (SPEC 7.2: Continue / Reject).
const REC_BADGE = { continue: "badge-success", Continue: "badge-success", reject: "badge-error", Reject: "badge-error" };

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

function statusBadge(status) {
  return el("span", `badge ${STATUS_BADGE[status] || "badge-neutral"}`, status || "—");
}

function initials(name) {
  const parts = String(name || "").trim().split(/\s+/).filter(Boolean);
  if (!parts.length) return "?";
  if (parts.length === 1) return parts[0].slice(0, 2);
  return parts[0][0] + parts[1][0];
}

function formatScore(value) {
  if (value === null || value === undefined || value === "") return "—";
  const num = Number(value);
  return Number.isFinite(num) ? num.toFixed(1) : String(value);
}

function formatPercent(value) {
  if (value === null || value === undefined || value === "") return "—";
  const num = Number(value);
  if (!Number.isFinite(num)) return String(value);
  const pct = num <= 1 ? num * 100 : num;
  return `${Math.round(pct)}%`;
}

function formatDate(value) {
  if (!value) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return String(value);
  return d.toLocaleDateString("he-IL");
}

function formatDateTime(value) {
  if (!value) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return String(value);
  return d.toLocaleString("he-IL", { dateStyle: "short", timeStyle: "short" });
}

// --- Detail header ---
function renderDetailHead(candidate, application) {
  const app = application || {};
  const head = el("div", "detail-head");
  head.appendChild(el("span", "avatar-lg", initials(candidate.full_name || candidate.name)));

  const who = el("div", "who");
  who.appendChild(el("h1", undefined, candidate.full_name || candidate.name || "פרטי מועמד"));
  const sub = el("p", "sub");
  sub.appendChild(el("span", undefined, app.job_title || app.job || "משרה לא ידועה"));
  sub.appendChild(statusBadge(app.status));
  const applied = el("span", "dot-sep", `הוגש ${formatDate(app.created_at || candidate.created_at)}`);
  sub.appendChild(applied);
  who.appendChild(sub);
  head.appendChild(who);

  const actions = el("div", "head-actions");
  const addNote = el("button", "btn btn-secondary", "הוסף הערה");
  addNote.type = "button";
  addNote.addEventListener("click", () => {
    const area = document.getElementById("notes-area");
    if (area) { area.focus(); area.scrollIntoView({ behavior: "smooth", block: "center" }); }
  });
  actions.appendChild(addNote);

  // Stage transitions need write endpoints the backend doesn't expose yet.
  for (const label of ["מעבר לשלב הבא", "דחייה"]) {
    const btn = el("button", "btn btn-ghost", label);
    btn.type = "button";
    btn.disabled = true;
    btn.title = "דורש endpoint ב-Backend (עדיין לא זמין)";
    actions.appendChild(btn);
  }
  head.appendChild(actions);
  return head;
}

// --- Contact + application cards ---
function defItem(label, value) {
  const wrap = el("div");
  wrap.appendChild(el("dt", undefined, label));
  wrap.appendChild(el("dd", undefined, value || "—"));
  return wrap;
}

function renderContactCard(candidate) {
  const card = el("section", "card");
  card.appendChild(el("h2", undefined, "פרטי קשר"));
  const grid = el("dl", "def-grid");

  const emailItem = el("div");
  emailItem.appendChild(el("dt", undefined, "אימייל"));
  const emailDd = el("dd");
  if (candidate.email) {
    const a = el("a", undefined, candidate.email);
    a.href = `mailto:${candidate.email}`;
    emailDd.appendChild(a);
  } else emailDd.textContent = "—";
  emailItem.appendChild(emailDd);
  grid.appendChild(emailItem);

  grid.appendChild(defItem("טלפון", candidate.phone));
  card.appendChild(grid);
  return card;
}

function renderApplicationCard(application) {
  const app = application || {};
  const card = el("section", "card");
  card.appendChild(el("h2", undefined, "פרטי המועמדות"));
  const grid = el("dl", "def-grid");
  grid.appendChild(defItem("משרה", app.job_title || app.job));

  const statusWrap = el("div");
  statusWrap.appendChild(el("dt", undefined, "סטטוס"));
  const statusDd = el("dd");
  statusDd.appendChild(statusBadge(app.status));
  statusWrap.appendChild(statusDd);
  grid.appendChild(statusWrap);

  grid.appendChild(defItem("תאריך הגשה", formatDate(app.created_at)));
  grid.appendChild(defItem("זמינות", app.availability));
  grid.appendChild(defItem("ציפיית שכר", app.salary_expectation));
  grid.appendChild(defItem("תאריך הסכמה", formatDateTime(app.consent_at)));
  card.appendChild(grid);

  if (app.note) {
    card.appendChild(el("h3", undefined, "הערת המועמד בהגשה"));
    card.appendChild(el("p", "section-note", app.note));
  }
  return card;
}

// --- Recruiter notes (local-only; no backend endpoint exists yet) ---
function renderNotesCard(candidateId) {
  const card = el("section", "card");
  const h2 = el("h2", undefined, "הערות מגייס");
  h2.appendChild(el("span", "notes-hint", "מקומי בדפדפן בלבד"));
  card.appendChild(h2);

  const key = `recruiter-notes:${candidateId}`;
  const area = el("textarea", "notes-area");
  area.id = "notes-area";
  area.placeholder = "רשמו כאן הערות פנימיות על המועמד…";
  try { area.value = localStorage.getItem(key) || ""; } catch (e) { /* storage blocked */ }
  card.appendChild(area);

  const foot = el("div", "notes-foot");
  const saveBtn = el("button", "btn btn-secondary", "שמירה");
  saveBtn.type = "button";
  const status = el("span", "notes-status");
  const save = () => {
    try { localStorage.setItem(key, area.value); status.textContent = "נשמר ✓"; }
    catch (e) { status.textContent = "לא ניתן לשמור בדפדפן"; }
    setTimeout(() => (status.textContent = ""), 2000);
  };
  saveBtn.addEventListener("click", save);
  let t;
  area.addEventListener("input", () => { clearTimeout(t); t = setTimeout(save, 800); });
  foot.append(saveBtn, status);
  card.appendChild(foot);
  return card;
}

// --- Screening report (SPEC 7.2, 9) ---
function scoreBox(label, value, extraClass) {
  const box = el("div", `score-box${extraClass ? ` ${extraClass}` : ""}`);
  box.appendChild(el("span", "label", label));
  box.appendChild(el("span", "value", formatScore(value)));
  return box;
}

function recommendationBadge(rec) {
  if (!rec) return el("span", "badge badge-neutral", "—");
  return el("span", `badge ${REC_BADGE[rec] || "badge-neutral"}`, String(rec));
}

function listBlock(title, items) {
  const block = el("div", "list-block");
  block.appendChild(el("h3", undefined, title));
  const arr = Array.isArray(items) ? items : [];
  if (!arr.length) {
    const ul = el("ul", "tag-list is-empty");
    ul.appendChild(el("li", undefined, "אין נתונים"));
    block.appendChild(ul);
    return block;
  }
  const ul = el("ul", "tag-list");
  for (const item of arr) ul.appendChild(el("li", undefined, typeof item === "string" ? item : String(item)));
  block.appendChild(ul);
  return block;
}

function reasonCodeText(code) {
  if (typeof code === "string") return code;
  if (code && typeof code === "object") return [code.code, code.description].filter(Boolean).join(" — ") || JSON.stringify(code);
  return String(code);
}

function quoteText(quote) {
  if (typeof quote === "string") return quote;
  if (quote && typeof quote === "object") return quote.text || quote.quote || JSON.stringify(quote);
  return String(quote);
}

function renderReportCard(report) {
  const card = el("section", "card");
  card.appendChild(el("h2", undefined, "דוח סינון (Crew #1)"));

  const scores = el("div", "score-row");
  scores.appendChild(scoreBox("ציון HR", report.hr_score));
  scores.appendChild(scoreBox("ציון מקצועי", report.senior_score));
  scores.appendChild(scoreBox("ציון כולל", report.total_score ?? report.score, "total"));
  card.appendChild(scores);

  const meta = el("div", "report-meta");
  meta.appendChild(el("span", "section-note", "המלצה:"));
  meta.appendChild(recommendationBadge(report.recommendation));
  meta.appendChild(el("span", "section-note", "ביטחון (הסכמה בין הסוכנים):"));
  meta.appendChild(el("span", "badge badge-neutral no-dot", formatPercent(report.confidence)));
  if (report.partial_info || report.partial) meta.appendChild(el("span", "badge badge-warning", "מידע חלקי"));
  card.appendChild(meta);

  const reason = report.reason || report.explanation;
  if (reason) {
    card.appendChild(el("h3", undefined, "נימוק ההמלצה"));
    card.appendChild(el("p", "section-note", String(reason)));
  }

  const lists = el("div", "lists-grid");
  lists.appendChild(listBlock("חוזקות", report.strengths));
  lists.appendChild(listBlock("חולשות", report.weaknesses));
  lists.appendChild(listBlock("פערים", report.gaps));
  card.appendChild(lists);

  const missing = report.missing_must ?? report.missing_must_haves;
  if (Array.isArray(missing) && missing.length) {
    card.appendChild(el("h3", undefined, "דרישות חובה חסרות"));
    const ul = el("ul", "tag-list");
    for (const m of missing) ul.appendChild(el("li", undefined, typeof m === "string" ? m : String(m)));
    card.appendChild(ul);
  }

  const codes = report.reason_codes;
  card.appendChild(el("h3", undefined, "Reason Codes"));
  if (Array.isArray(codes) && codes.length) {
    const ul = el("ul", "code-list");
    for (const code of codes) ul.appendChild(el("li", "code-chip", reasonCodeText(code)));
    card.appendChild(ul);
  } else {
    card.appendChild(el("p", "section-note", "אין Reason Codes."));
  }

  const quotes = report.quotes;
  card.appendChild(el("h3", undefined, "ציטוטים מקורות החיים"));
  if (Array.isArray(quotes) && quotes.length) {
    const ul = el("ul", "quote-list");
    for (const q of quotes) {
      const li = el("li");
      li.appendChild(el("blockquote", undefined, quoteText(q)));
      ul.appendChild(li);
    }
    card.appendChild(ul);
  } else {
    card.appendChild(el("p", "section-note", "אין ציטוטים."));
  }
  return card;
}

function renderNoReport() {
  const card = el("section", "card");
  card.appendChild(el("h2", undefined, "דוח סינון (Crew #1)"));
  card.appendChild(el("p", "section-note", "טרם הופק דוח סינון למועמד זה."));
  return card;
}

// --- Activity timeline (SPEC 12, 17): append-only audit trail, newest first ---
const ACTION_LABEL = {
  application_received: "מועמדות התקבלה",
  screening_completed: "סינון קורות חיים הושלם",
  first_interview_completed: "ריאיון ראשון הושלם",
  executive_interview_completed: "ריאיון בכיר הושלם",
  final_decision: "החלטה סופית",
  human_review: "בדיקה אנושית",
  message_sent: "הודעה נשלחה למועמד",
};

function actionLabel(log) {
  return ACTION_LABEL[log.action] || log.action || log.stage || "פעולה";
}

function timelineMeta(log) {
  return [log.stage, log.crew, log.agent, log.model].filter(Boolean).join(" · ");
}

function renderTimelineCard(logs) {
  const card = el("section", "card");
  card.appendChild(el("h2", undefined, "היסטוריית פעולות"));
  const arr = Array.isArray(logs) ? logs.slice() : [];
  if (!arr.length) {
    card.appendChild(el("p", "section-note", "אין פעולות מתועדות עדיין."));
    return card;
  }
  arr.sort((a, b) => new Date(b.ts).getTime() - new Date(a.ts).getTime());
  const list = el("ol", "timeline");
  for (const log of arr) {
    const li = el("li");
    li.appendChild(el("span", "tl-action", actionLabel(log)));
    const meta = timelineMeta(log);
    if (meta) li.appendChild(el("p", "tl-meta", meta));
    const time = el("time", undefined, formatDateTime(log.ts));
    if (log.ts) time.setAttribute("datetime", String(log.ts));
    li.appendChild(time);
    list.appendChild(li);
  }
  card.appendChild(list);
  return card;
}

// --- Data loading ---
function pickApplicationId(candidate) {
  return candidate.application_id || (candidate.application && candidate.application.id) || candidate.id || "";
}

function pickScreeningReport(detail, reports) {
  if (reports) {
    if (Array.isArray(reports)) return reports.find((r) => r && (r.hr_score !== undefined || r.total_score !== undefined)) || reports[0];
    if (reports.screening) return reports.screening;
    if (reports.screening_report) return reports.screening_report;
    if (Array.isArray(reports.reports)) return reports.reports[0];
    if (reports.hr_score !== undefined || reports.total_score !== undefined) return reports;
  }
  return detail.screening_report || detail.screening || null;
}

async function fetchJson(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

async function load() {
  const id = getIdParam();
  if (!id) {
    showState("error", "לא נמצא מזהה מועמד", "הקישור חסר מזהה. חזרו לרשימת המועמדים ובחרו מועמד.");
    content.setAttribute("aria-busy", "false");
    return;
  }

  showState("loading", "טוען פרטי מועמד…");
  content.setAttribute("aria-busy", "true");

  try {
    const detail = await fetchJson(`${API_BASE}/api/admin/candidates/${encodeURIComponent(id)}`);
    const candidate = detail.candidate || detail;
    const application = detail.application || null;

    let reports = null, auditLogs = null;
    const appId = (application && application.id) || pickApplicationId(candidate) || pickApplicationId(detail);
    if (appId) {
      [reports, auditLogs] = await Promise.all([
        fetchJson(`${API_BASE}/api/admin/applications/${encodeURIComponent(appId)}/reports`).catch(() => null),
        fetchJson(`${API_BASE}/api/admin/audit?application_id=${encodeURIComponent(appId)}`).catch(() => null),
      ]);
    }

    document.title = `${candidate.full_name || candidate.name || "מועמד"} | ניהול גיוס`;

    content.replaceChildren();
    content.appendChild(renderDetailHead(candidate, application));

    const grid = el("div", "card-grid");
    grid.appendChild(renderContactCard(candidate));
    grid.appendChild(renderApplicationCard(application));
    content.appendChild(grid);

    content.appendChild(renderNotesCard(id));

    const report = pickScreeningReport(detail, reports);
    content.appendChild(report ? renderReportCard(report) : renderNoReport());

    content.appendChild(renderTimelineCard(auditLogs));
  } catch (err) {
    showState("error", "לא הצלחנו לטעון את פרטי המועמד", "בדקו את החיבור לשרת ונסו לרענן בעוד רגע.");
  } finally {
    content.setAttribute("aria-busy", "false");
  }
}

load();
