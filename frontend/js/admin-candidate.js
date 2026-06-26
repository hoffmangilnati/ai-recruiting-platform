// Admin candidate detail screen (SPEC 4 step 6, 7.2, 9, 11, 12): reads ?id,
// fetches the candidate detail + the AI reports, and renders candidate info and
// the screening report (HR / Senior / total scores, recommendation, confidence,
// strengths / weaknesses / gaps, reason codes, quotes). Dependency-free, RTL.
import { API_BASE } from "./admin-config.js";

const content = document.getElementById("content");
const pageTitle = document.getElementById("page-title");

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
const REC_BADGE = {
  continue: "badge-success",
  Continue: "badge-success",
  reject: "badge-error",
  Reject: "badge-error",
};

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
  const variant = STATUS_BADGE[status] || "badge-neutral";
  return el("span", `badge ${variant}`, status || "—");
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
  // Confidence (SPEC 7.6) is a 0..1 agreement score; show it as a percentage.
  const pct = num <= 1 ? num * 100 : num;
  return `${Math.round(pct)}%`;
}

// --- Candidate info card (SPEC 4 step 6, 11) ---

function defItem(label, value) {
  const wrap = el("div");
  wrap.appendChild(el("dt", undefined, label));
  wrap.appendChild(el("dd", undefined, value || "—"));
  return wrap;
}

function renderCandidateCard(candidate) {
  const card = el("section", "card");
  card.appendChild(el("h2", undefined, "פרטי המועמד"));

  const grid = el("dl", "def-grid");
  grid.appendChild(defItem("שם מלא", candidate.full_name || candidate.name));
  grid.appendChild(defItem("אימייל", candidate.email));
  grid.appendChild(defItem("טלפון", candidate.phone));
  grid.appendChild(defItem("משרה", candidate.job_title || candidate.job));

  const statusWrap = el("div");
  statusWrap.appendChild(el("dt", undefined, "סטטוס"));
  const statusDd = el("dd");
  statusDd.appendChild(statusBadge(candidate.status));
  statusWrap.appendChild(statusDd);
  grid.appendChild(statusWrap);

  card.appendChild(grid);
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
  const variant = REC_BADGE[rec] || "badge-neutral";
  return el("span", `badge ${variant}`, String(rec));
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
  for (const item of arr) {
    ul.appendChild(el("li", undefined, typeof item === "string" ? item : String(item)));
  }
  block.appendChild(ul);
  return block;
}

function reasonCodeText(code) {
  if (typeof code === "string") return code;
  if (code && typeof code === "object") {
    return [code.code, code.description].filter(Boolean).join(" — ") || JSON.stringify(code);
  }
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

  // Scores: HR, Senior, total (SPEC 7.2 / 7.6).
  const scores = el("div", "score-row");
  scores.appendChild(scoreBox("ציון HR", report.hr_score));
  scores.appendChild(scoreBox("ציון מקצועי", report.senior_score));
  scores.appendChild(scoreBox("ציון כולל", report.total_score ?? report.score, "total"));
  card.appendChild(scores);

  // Recommendation + confidence meta.
  const meta = el("div", "report-meta");
  meta.appendChild(el("span", "section-note", "המלצה:"));
  meta.appendChild(recommendationBadge(report.recommendation));
  meta.appendChild(el("span", "section-note", "ביטחון (הסכמה בין הסוכנים):"));
  meta.appendChild(el("span", "badge badge-neutral", formatPercent(report.confidence)));
  if (report.partial_info || report.partial) {
    meta.appendChild(el("span", "badge badge-warning", "מידע חלקי"));
  }
  card.appendChild(meta);

  // Explanation / reason for the recommendation (SPEC 7.2).
  const reason = report.reason || report.explanation;
  if (reason) {
    card.appendChild(el("h3", undefined, "נימוק ההמלצה"));
    card.appendChild(el("p", "section-note", String(reason)));
  }

  // Strengths / weaknesses / gaps (SPEC 7.2).
  const lists = el("div", "lists-grid");
  lists.appendChild(listBlock("חוזקות", report.strengths));
  lists.appendChild(listBlock("חולשות", report.weaknesses));
  lists.appendChild(listBlock("פערים", report.gaps));
  card.appendChild(lists);

  // Missing must-haves (hard-gate signal, SPEC 7.6).
  const missing = report.missing_must ?? report.missing_must_haves;
  if (Array.isArray(missing) && missing.length) {
    card.appendChild(el("h3", undefined, "דרישות חובה חסרות"));
    const ul = el("ul", "tag-list");
    for (const m of missing) ul.appendChild(el("li", undefined, typeof m === "string" ? m : String(m)));
    card.appendChild(ul);
  }

  // Reason codes (SPEC 8, 9).
  const codes = report.reason_codes;
  card.appendChild(el("h3", undefined, "Reason Codes"));
  if (Array.isArray(codes) && codes.length) {
    const ul = el("ul", "code-list");
    for (const code of codes) {
      ul.appendChild(el("li", "code-chip", reasonCodeText(code)));
    }
    card.appendChild(ul);
  } else {
    card.appendChild(el("p", "section-note", "אין Reason Codes."));
  }

  // Quotes backing the evaluation (SPEC 9: every score backed by a quote).
  const quotes = report.quotes;
  card.appendChild(el("h3", undefined, "ציטוטים מקורות החיים"));
  if (Array.isArray(quotes) && quotes.length) {
    const ul = el("ul", "quote-list");
    for (const q of quotes) {
      const li = el("li");
      const block = el("blockquote", undefined, quoteText(q));
      li.appendChild(block);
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

// --- Data loading ---

// The detail endpoint may nest the application + screening report, or return a
// flat shape. Tolerate both while matching the documented API (SPEC 12).
function pickApplicationId(candidate) {
  return (
    candidate.application_id ||
    (candidate.application && candidate.application.id) ||
    candidate.id ||
    ""
  );
}

function pickScreeningReport(detail, reports) {
  // Prefer the dedicated reports endpoint; fall back to a nested field.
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

    // Reports are a secondary concern — a missing/failed reports call must not
    // hide the candidate info that already loaded.
    let reports = null;
    const appId = pickApplicationId(candidate) || pickApplicationId(detail);
    if (appId) {
      try {
        reports = await fetchJson(
          `${API_BASE}/api/admin/applications/${encodeURIComponent(appId)}/reports`
        );
      } catch (err) {
        reports = null;
      }
    }

    pageTitle.textContent = candidate.full_name || candidate.name || "פרטי מועמד";

    content.replaceChildren();
    content.appendChild(renderCandidateCard(candidate));

    const report = pickScreeningReport(detail, reports);
    content.appendChild(report ? renderReportCard(report) : renderNoReport());
  } catch (err) {
    showState(
      "error",
      "לא הצלחנו לטעון את פרטי המועמד",
      "בדקו את החיבור לשרת ונסו לרענן בעוד רגע."
    );
  } finally {
    content.setAttribute("aria-busy", "false");
  }
}

load();
