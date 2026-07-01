// Admin candidate list (SPEC 4 step 5, 12, 13): the recruiter's main console.
// Fetches every application once and does all view work (search, multi-select
// status filter, job/decision/date filters, sorting, selection, pagination,
// CSV export) client-side. A failed jobs call must not block the table.
// Dependency-free vanilla JS, RTL.
import { API_BASE } from "./admin-config.js";

// Candidate Lifecycle status -> badge variant (SPEC 14, Appendix A). Key order
// drives the status-filter list (matches CANDIDATE_STATUSES).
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
const STATUS_ORDER = Object.keys(STATUS_BADGE);

const DECISION_LABEL = { continue: "המשך", reject: "דחייה" };

const COLUMNS = [
  { key: "name", label: "מועמד" },
  { key: "job", label: "משרה" },
  { key: "status", label: "סטטוס" },
  { key: "score", label: "ציון", num: true },
  { key: "applied_at", label: "תאריך הגשה", num: true },
  { key: "decision", label: "החלטה" },
];
const PAGE_SIZES = [10, 25, 50, 100];

const SORT_PRESETS = [
  { label: "תאריך הגשה — מהחדש לישן", by: "applied_at", dir: "desc" },
  { label: "תאריך הגשה — מהישן לחדש", by: "applied_at", dir: "asc" },
  { label: "שם — א׳ עד ת׳", by: "name", dir: "asc" },
  { label: "ציון — מהגבוה לנמוך", by: "score", dir: "desc" },
  { label: "סטטוס — א׳ עד ת׳", by: "status", dir: "asc" },
];

// --- Icons (trusted static SVG strings) ---
const ICONS = {
  search:
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.2-3.2"/></svg>',
  chevron: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="m6 9 6 6 6-6"/></svg>',
  sort:
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M8 6h13M8 12h9M8 18h5M4 6l0 12M4 6 2.5 7.5M4 6 5.5 7.5"/></svg>',
  refresh:
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12a9 9 0 1 1-2.6-6.4"/><path d="M21 4v5h-5"/></svg>',
  empty:
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.2-3.2"/><path d="M8.5 11h5"/></svg>',
  download:
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v12"/><path d="m7 11 5 5 5-5"/><path d="M5 21h14"/></svg>',
  x: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="M6 6l12 12M18 6 6 18"/></svg>',
  check: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="m5 12 5 5 9-11"/></svg>',
};

// --- State (allRows/jobs are the API source of truth and never mutate) ---
let allRows = [];
let jobs = [];
const view = {
  q: "",
  statuses: new Set(), // empty => all
  jobId: "all",
  decision: "all", // all | continue | reject | none
  dateFrom: "",
  dateTo: "",
  sortBy: "applied_at",
  sortDir: "desc",
  page: 1,
  pageSize: 25,
};
const selected = new Set(); // candidate_ids
let pendingFocusSort = null;

// --- DOM helpers ---
const container = document.getElementById("candidates");
const countEl = document.getElementById("count");

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function icon(name, className) {
  const span = el("span", className ? `ic ${className}` : "ic");
  span.innerHTML = ICONS[name] || "";
  span.setAttribute("aria-hidden", "true");
  return span;
}

// --- Row accessors (tolerant of field-name variations, SPEC 11) ---
const candidateId = (r) => r.candidate_id || r.id || "";
const rawName = (r) => r.full_name || r.name || r.candidate_name || "";
const rawJobTitle = (r) => r.job_title || r.job || r.title || "";
const rawDecision = (r) => r.last_decision || r.final_decision || "";
const rowScore = (r) => Number(r.current_score ?? r.score);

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

function formatDate(value) {
  if (!value) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return String(value);
  return d.toLocaleDateString("he-IL");
}

function decisionLabel(r) {
  const raw = rawDecision(r);
  return raw ? DECISION_LABEL[raw] || raw : "—";
}

// --- View pipeline: filter -> search -> sort ---
function matchesFilters(r) {
  if (view.statuses.size && !view.statuses.has(r.status)) return false;
  if (view.jobId !== "all" && (r.job_id || "") !== view.jobId) return false;
  if (view.decision !== "all") {
    const dec = rawDecision(r);
    if (view.decision === "none" ? dec !== "" : dec !== view.decision) return false;
  }
  if (view.dateFrom || view.dateTo) {
    const t = new Date(r.applied_at ?? r.created_at).getTime();
    if (Number.isNaN(t)) return false;
    if (view.dateFrom && t < new Date(view.dateFrom).getTime()) return false;
    if (view.dateTo && t > new Date(view.dateTo + "T23:59:59").getTime()) return false;
  }
  return true;
}

function matchesQuery(r) {
  if (!view.q) return true;
  return `${rawName(r)} ${rawJobTitle(r)}`.toLowerCase().includes(view.q.toLowerCase());
}

function sortRaw(r, key) {
  switch (key) {
    case "name": return rawName(r);
    case "job": return rawJobTitle(r);
    case "status": return r.status || "";
    case "score": { const n = rowScore(r); return Number.isFinite(n) ? n : null; }
    case "applied_at": { const t = new Date(r.applied_at ?? r.created_at).getTime(); return Number.isNaN(t) ? null : t; }
    case "decision": return rawDecision(r);
    default: return "";
  }
}

const isMissing = (v) => v === null || v === undefined || v === "";

function compareRows(a, b) {
  const av = sortRaw(a, view.sortBy), bv = sortRaw(b, view.sortBy);
  const am = isMissing(av), bm = isMissing(bv);
  if (am && bm) return 0;
  if (am) return 1; // empties always last, either direction
  if (bm) return -1;
  let r = (typeof av === "number" && typeof bv === "number")
    ? av - bv
    : String(av).localeCompare(String(bv), "he");
  return view.sortDir === "asc" ? r : -r;
}

function computeVisible() {
  return allRows.filter((r) => matchesFilters(r) && matchesQuery(r)).sort(compareRows);
}

function hasActiveFilters() {
  return (
    view.q || view.statuses.size || view.jobId !== "all" ||
    view.decision !== "all" || view.dateFrom || view.dateTo
  );
}

// --- Popover manager (one open at a time; closes on outside click / Esc) ---
let openPop = null;
function closePop() {
  if (!openPop) return;
  openPop.panel.remove();
  openPop.btn.setAttribute("aria-expanded", "false");
  openPop = null;
}
document.addEventListener("mousedown", (e) => {
  if (openPop && !openPop.wrap.contains(e.target)) closePop();
});
document.addEventListener("keydown", (e) => { if (e.key === "Escape") closePop(); });

function togglePop(wrap, btn, buildPanel, alignEnd) {
  if (openPop && openPop.btn === btn) { closePop(); return; }
  closePop();
  const panel = el("div", `popover${alignEnd ? " align-end" : ""}`);
  buildPanel(panel);
  wrap.appendChild(panel);
  btn.setAttribute("aria-expanded", "true");
  openPop = { wrap, btn, panel };
}

function filterButton(id, label, buildPanel, alignEnd) {
  const wrap = el("span", "pop-anchor");
  const btn = el("button", "filter-btn");
  btn.type = "button";
  btn.id = id;
  btn.setAttribute("aria-expanded", "false");
  btn.append(el("span", "btn-label", label), icon("chevron", "caret"));
  btn.addEventListener("click", () => togglePop(wrap, btn, buildPanel, alignEnd));
  wrap.appendChild(btn);
  return wrap;
}

// --- Toolbar (built once so the search input keeps focus while typing) ---
function buildToolbar() {
  const bar = el("div", "toolbar");

  const searchBox = el("div", "search-box");
  searchBox.appendChild(icon("search", "search-icon"));
  const search = el("input");
  search.type = "search";
  search.placeholder = "חיפוש לפי שם או משרה…";
  search.value = view.q;
  search.setAttribute("aria-label", "חיפוש מועמדים");
  let timer;
  search.addEventListener("input", () => {
    clearTimeout(timer);
    timer = setTimeout(() => {
      view.q = search.value.trim();
      view.page = 1;
      refresh();
    }, 250);
  });
  searchBox.appendChild(search);
  bar.appendChild(searchBox);

  bar.appendChild(filterButton("f-status", "סטטוס", buildStatusPanel));
  bar.appendChild(filterButton("f-job", "משרה", buildJobPanel));
  bar.appendChild(filterButton("f-date", "תאריך הגשה", buildDatePanel));
  bar.appendChild(filterButton("f-decision", "החלטה", buildDecisionPanel));

  bar.appendChild(el("span", "spacer"));

  const sortWrap = el("span", "pop-anchor");
  const sortBtn = el("button", "filter-btn");
  sortBtn.type = "button";
  sortBtn.setAttribute("aria-expanded", "false");
  sortBtn.append(icon("sort"), el("span", "btn-label", "מיון"), icon("chevron", "caret"));
  sortBtn.addEventListener("click", () => togglePop(sortWrap, sortBtn, buildSortPanel, true));
  sortWrap.appendChild(sortBtn);
  bar.appendChild(sortWrap);

  return bar;
}

function buildStatusPanel(panel) {
  panel.appendChild(el("p", "pop-title", "סינון לפי סטטוס"));
  for (const status of STATUS_ORDER) {
    const item = el("label", "check-item");
    const cb = el("input");
    cb.type = "checkbox";
    cb.checked = view.statuses.has(status);
    cb.addEventListener("change", () => {
      if (cb.checked) view.statuses.add(status); else view.statuses.delete(status);
      view.page = 1;
      refresh(); // keep popover open for multi-select
    });
    const badge = el("span", `badge ${STATUS_BADGE[status] || "badge-neutral"}`, status);
    item.append(cb, badge);
    panel.appendChild(item);
  }
}

function buildJobPanel(panel) {
  panel.appendChild(el("p", "pop-title", "סינון לפי משרה"));
  const opts = [{ id: "all", title: "כל המשרות" }, ...jobs.map((j) => ({ id: j.id, title: j.title || j.id }))];
  for (const opt of opts) {
    const item = el("div", "menu-item" + (view.jobId === opt.id ? " is-selected" : ""));
    item.setAttribute("role", "button");
    item.tabIndex = 0;
    item.appendChild(el("span", undefined, opt.title));
    if (view.jobId === opt.id) item.appendChild(icon("check", "check"));
    const pick = () => { view.jobId = opt.id; view.page = 1; closePop(); refresh(); };
    item.addEventListener("click", pick);
    item.addEventListener("keydown", (e) => { if (e.key === "Enter") pick(); });
    panel.appendChild(item);
  }
}

function buildDecisionPanel(panel) {
  panel.appendChild(el("p", "pop-title", "סינון לפי החלטה"));
  const opts = [
    { v: "all", label: "כל ההחלטות" },
    { v: "continue", label: "המשך" },
    { v: "reject", label: "דחייה" },
    { v: "none", label: "ללא ציון עדיין" },
  ];
  for (const opt of opts) {
    const item = el("div", "menu-item" + (view.decision === opt.v ? " is-selected" : ""));
    item.setAttribute("role", "button");
    item.tabIndex = 0;
    item.appendChild(el("span", undefined, opt.label));
    if (view.decision === opt.v) item.appendChild(icon("check", "check"));
    const pick = () => { view.decision = opt.v; view.page = 1; closePop(); refresh(); };
    item.addEventListener("click", pick);
    item.addEventListener("keydown", (e) => { if (e.key === "Enter") pick(); });
    panel.appendChild(item);
  }
}

function buildDatePanel(panel) {
  panel.appendChild(el("p", "pop-title", "טווח תאריך הגשה"));
  const box = el("div", "date-range");
  const from = el("label", undefined, "מתאריך");
  const fromIn = el("input"); fromIn.type = "date"; fromIn.value = view.dateFrom;
  from.appendChild(fromIn);
  const to = el("label", undefined, "עד תאריך");
  const toIn = el("input"); toIn.type = "date"; toIn.value = view.dateTo;
  to.appendChild(toIn);
  box.append(from, to);
  panel.appendChild(box);

  const actions = el("div", "pop-actions");
  const clear = el("button", "clear-all", "איפוס");
  clear.type = "button";
  clear.addEventListener("click", () => {
    view.dateFrom = ""; view.dateTo = ""; view.page = 1; closePop(); refresh();
  });
  const apply = el("button", "btn btn-primary", "החל");
  apply.type = "button";
  apply.style.padding = "0.4rem 0.9rem";
  apply.addEventListener("click", () => {
    view.dateFrom = fromIn.value; view.dateTo = toIn.value; view.page = 1; closePop(); refresh();
  });
  actions.append(clear, apply);
  panel.appendChild(actions);
}

function buildSortPanel(panel) {
  panel.appendChild(el("p", "pop-title", "מיין לפי"));
  for (const preset of SORT_PRESETS) {
    const active = view.sortBy === preset.by && view.sortDir === preset.dir;
    const item = el("div", "menu-item" + (active ? " is-selected" : ""));
    item.setAttribute("role", "button");
    item.tabIndex = 0;
    item.appendChild(el("span", undefined, preset.label));
    if (active) item.appendChild(icon("check", "check"));
    const pick = () => {
      view.sortBy = preset.by; view.sortDir = preset.dir; view.page = 1; closePop(); refresh();
    };
    item.addEventListener("click", pick);
    item.addEventListener("keydown", (e) => { if (e.key === "Enter") pick(); });
    panel.appendChild(item);
  }
}

// Reflect active state on the filter trigger buttons.
function updateFilterButtons() {
  const setState = (id, active, count) => {
    const btn = document.getElementById(id);
    if (!btn) return;
    btn.classList.toggle("is-active", !!active);
    let badge = btn.querySelector(".filter-count");
    if (count) {
      if (!badge) { badge = el("span", "filter-count"); btn.insertBefore(badge, btn.querySelector(".caret")); }
      badge.textContent = String(count);
    } else if (badge) {
      badge.remove();
    }
  };
  setState("f-status", view.statuses.size, view.statuses.size);
  setState("f-job", view.jobId !== "all");
  setState("f-date", view.dateFrom || view.dateTo);
  setState("f-decision", view.decision !== "all");
}

// --- Active filter chips ---
function renderChips() {
  const host = document.getElementById("active-filters");
  if (!host) return;
  host.replaceChildren();
  const chips = [];

  const addChip = (label, onRemove) => {
    const chip = el("span", "chip");
    chip.appendChild(el("span", undefined, label));
    const x = el("button", "chip-x");
    x.type = "button";
    x.setAttribute("aria-label", `הסר ${label}`);
    x.appendChild(icon("x"));
    x.addEventListener("click", () => { onRemove(); view.page = 1; refresh(); });
    chip.appendChild(x);
    chips.push(chip);
  };

  for (const status of view.statuses) {
    addChip(status, () => view.statuses.delete(status));
  }
  if (view.jobId !== "all") {
    const job = jobs.find((j) => j.id === view.jobId);
    addChip(`משרה: ${job ? job.title : view.jobId}`, () => (view.jobId = "all"));
  }
  if (view.decision !== "all") {
    const map = { continue: "המשך", reject: "דחייה", none: "ללא ציון" };
    addChip(`החלטה: ${map[view.decision]}`, () => (view.decision = "all"));
  }
  if (view.dateFrom || view.dateTo) {
    const label = `תאריך: ${view.dateFrom ? formatDate(view.dateFrom) : "…"} – ${view.dateTo ? formatDate(view.dateTo) : "…"}`;
    addChip(label, () => { view.dateFrom = ""; view.dateTo = ""; });
  }

  if (!chips.length) return;
  for (const c of chips) host.appendChild(c);
  const clearAll = el("button", "clear-all", "נקה הכול");
  clearAll.type = "button";
  clearAll.addEventListener("click", () => {
    view.statuses.clear(); view.jobId = "all"; view.decision = "all";
    view.dateFrom = ""; view.dateTo = ""; view.q = "";
    const s = container.querySelector('.search-box input');
    if (s) s.value = "";
    view.page = 1; refresh();
  });
  host.appendChild(clearAll);
}

// --- Table ---
function sortIndicator(key) {
  if (view.sortBy !== key) return "↕";
  return view.sortDir === "asc" ? "▲" : "▼";
}

function buildHead(pageRows) {
  const thead = el("thead");
  const tr = el("tr");

  const checkTh = el("th", "col-check");
  const selectAll = el("input");
  selectAll.type = "checkbox";
  selectAll.setAttribute("aria-label", "בחר את כל המועמדים בעמוד");
  const pageIds = pageRows.map(candidateId);
  const selCount = pageIds.filter((id) => selected.has(id)).length;
  selectAll.checked = selCount > 0 && selCount === pageIds.length;
  selectAll.indeterminate = selCount > 0 && selCount < pageIds.length;
  selectAll.addEventListener("change", () => {
    if (selectAll.checked) pageIds.forEach((id) => selected.add(id));
    else pageIds.forEach((id) => selected.delete(id));
    refresh();
  });
  checkTh.appendChild(selectAll);
  tr.appendChild(checkTh);

  for (const col of COLUMNS) {
    const th = el("th", "sortable");
    const active = view.sortBy === col.key;
    th.setAttribute("aria-sort", active ? (view.sortDir === "asc" ? "ascending" : "descending") : "none");
    const btn = el("button", "th-sort");
    btn.type = "button";
    btn.dataset.key = col.key;
    btn.append(el("span", undefined, col.label), el("span", "arrow", sortIndicator(col.key)));
    btn.addEventListener("click", () => {
      if (view.sortBy === col.key) view.sortDir = view.sortDir === "asc" ? "desc" : "asc";
      else { view.sortBy = col.key; view.sortDir = "asc"; }
      view.page = 1;
      pendingFocusSort = col.key;
      refresh();
    });
    th.appendChild(btn);
    tr.appendChild(th);
  }
  thead.appendChild(tr);
  return thead;
}

function scorePill(r) {
  const n = rowScore(r);
  if (!Number.isFinite(n)) return el("span", "muted", "—");
  const cls = n >= 3.5 ? "good" : n <= 2.5 ? "low" : "";
  return el("span", `score-pill${cls ? " " + cls : ""}`, n.toFixed(1));
}

function buildRow(r) {
  const id = candidateId(r);
  const tr = el("tr", "row-link");
  if (selected.has(id)) tr.classList.add("is-selected");

  const checkTd = el("td", "col-check");
  const cb = el("input");
  cb.type = "checkbox";
  cb.checked = selected.has(id);
  cb.setAttribute("aria-label", `בחר את ${rawName(r) || "המועמד"}`);
  cb.addEventListener("click", (e) => e.stopPropagation());
  cb.addEventListener("change", () => {
    if (cb.checked) selected.add(id); else selected.delete(id);
    refresh();
  });
  checkTd.appendChild(cb);
  tr.appendChild(checkTd);

  const nameTd = el("td");
  const cell = el("div", "cand-cell");
  cell.appendChild(el("span", "avatar", initials(rawName(r))));
  const link = el("a", "cell-link", rawName(r) || "מועמד");
  link.href = `candidate.html?id=${encodeURIComponent(id)}`;
  cell.appendChild(link);
  nameTd.appendChild(cell);
  tr.appendChild(nameTd);

  tr.appendChild(el("td", undefined, rawJobTitle(r) || "—"));

  const statusTd = el("td");
  statusTd.appendChild(el("span", `badge ${STATUS_BADGE[r.status] || "badge-neutral"}`, r.status || "—"));
  tr.appendChild(statusTd);

  const scoreTd = el("td", "num");
  scoreTd.appendChild(scorePill(r));
  tr.appendChild(scoreTd);

  tr.appendChild(el("td", "num muted", formatDate(r.applied_at ?? r.created_at)));
  tr.appendChild(el("td", "muted", decisionLabel(r)));

  if (id) {
    tr.addEventListener("click", (e) => {
      // Let the name link, checkbox and any control handle their own clicks; only
      // a plain primary-button click on the row navigates (no modifier hijack).
      if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      if (e.target.closest("a, input, button, label")) return;
      window.location.href = link.href;
    });
  }
  return tr;
}

function buildPagination(total, totalPages) {
  const nav = el("nav", "pagination");
  nav.setAttribute("aria-label", "עימוד");

  const prev = el("button", "page-btn", "› הקודם");
  prev.type = "button";
  prev.disabled = view.page <= 1;
  prev.addEventListener("click", () => { view.page = Math.max(1, view.page - 1); refresh(); });
  nav.appendChild(prev);

  nav.appendChild(el("span", "page-info", `עמוד ${view.page} מתוך ${totalPages}`));

  const next = el("button", "page-btn", "הבא ‹");
  next.type = "button";
  next.disabled = view.page >= totalPages;
  next.addEventListener("click", () => { view.page = Math.min(totalPages, view.page + 1); refresh(); });
  nav.appendChild(next);

  const sizeWrap = el("div", "page-size");
  const sizeLabel = el("label", undefined, "שורות לעמוד:");
  const sizeSel = el("select");
  sizeSel.id = "page-size-sel";
  sizeLabel.setAttribute("for", sizeSel.id);
  for (const s of PAGE_SIZES) sizeSel.appendChild(new Option(String(s), String(s)));
  sizeSel.value = String(view.pageSize);
  sizeSel.addEventListener("change", () => { view.pageSize = Number(sizeSel.value); view.page = 1; refresh(); });
  sizeWrap.append(sizeLabel, sizeSel);
  nav.appendChild(sizeWrap);

  return nav;
}

// --- Bulk-actions bar ---
function buildBulkBar() {
  const bar = el("div", "bulk-bar");
  bar.appendChild(el("span", "bulk-count", `${selected.size} נבחרו`));

  const exportBtn = el("button", "bulk-btn");
  exportBtn.type = "button";
  exportBtn.append(icon("download"), el("span", undefined, "ייצוא CSV"));
  exportBtn.addEventListener("click", exportSelectedCsv);
  bar.appendChild(exportBtn);

  // Status change / delete need write endpoints the backend doesn't expose yet.
  const statusBtn = el("button", "bulk-btn");
  statusBtn.type = "button";
  statusBtn.disabled = true;
  statusBtn.title = "דורש endpoint ב-Backend (עדיין לא זמין)";
  statusBtn.textContent = "שינוי סטטוס";
  bar.appendChild(statusBtn);

  bar.appendChild(el("span", "spacer"));

  const clear = el("button", "bulk-btn ghost", "בטל בחירה");
  clear.type = "button";
  clear.addEventListener("click", () => { selected.clear(); refresh(); });
  bar.appendChild(clear);

  return bar;
}

function exportSelectedCsv() {
  const rows = allRows.filter((r) => selected.has(candidateId(r)));
  if (!rows.length) return;
  const header = ["שם", "משרה", "סטטוס", "ציון", "תאריך הגשה", "החלטה"];
  const esc = (v) => `"${String(v ?? "").replace(/"/g, '""')}"`;
  const lines = [header.map(esc).join(",")];
  for (const r of rows) {
    lines.push([
      rawName(r), rawJobTitle(r), r.status || "",
      formatScore(rowScore(r)), formatDate(r.applied_at ?? r.created_at), decisionLabel(r),
    ].map(esc).join(","));
  }
  // BOM so Excel reads the Hebrew as UTF-8.
  const blob = new Blob(["﻿" + lines.join("\r\n")], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = el("a");
  a.href = url;
  a.download = `candidates-${new Date().toISOString().slice(0, 10)}.csv`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

// --- Results region (re-rendered on every view change) ---
function renderResults() {
  const results = document.getElementById("results");
  if (!results) return;
  results.replaceChildren();

  const visible = computeVisible();
  const total = visible.length;

  const meta = el("p", "result-meta");
  results.appendChild(meta);

  if (!total) {
    meta.textContent = "";
    results.appendChild(emptyMatchesState());
    return;
  }

  const totalPages = Math.max(1, Math.ceil(total / view.pageSize));
  if (view.page > totalPages) view.page = totalPages;
  const start = (view.page - 1) * view.pageSize;
  const pageRows = visible.slice(start, start + view.pageSize);
  meta.textContent = `מציג ${start + 1}–${start + pageRows.length} מתוך ${total} מועמדים`;

  const wrap = el("div", "table-wrap");
  const scroll = el("div", "table-scroll");
  const table = el("table", "data");
  table.appendChild(buildHead(pageRows));
  const tbody = el("tbody");
  for (const r of pageRows) tbody.appendChild(buildRow(r));
  table.appendChild(tbody);
  scroll.appendChild(table);
  wrap.appendChild(scroll);
  wrap.appendChild(buildPagination(total, totalPages));
  results.appendChild(wrap);

  if (selected.size) results.appendChild(buildBulkBar());

  if (pendingFocusSort) {
    const btn = table.querySelector(`.th-sort[data-key="${pendingFocusSort}"]`);
    if (btn) btn.focus();
    pendingFocusSort = null;
  }
}

function emptyMatchesState() {
  const box = el("div", "state empty");
  box.appendChild(icon("empty", "state-icon"));
  box.appendChild(el("p", "state-title", "לא נמצאו מועמדים תואמים"));
  box.appendChild(el("p", "state-msg", "אף מועמד לא תואם לחיפוש או לסינון הנוכחי. נסו להרחיב את הקריטריונים."));
  const cta = el("div", "state-cta");
  const clearBtn = el("button", "btn btn-secondary", "נקה סינון");
  clearBtn.type = "button";
  clearBtn.addEventListener("click", () => {
    view.statuses.clear(); view.jobId = "all"; view.decision = "all";
    view.dateFrom = ""; view.dateTo = ""; view.q = "";
    const s = container.querySelector(".search-box input");
    if (s) s.value = "";
    view.page = 1; refresh();
  });
  cta.appendChild(clearBtn);
  box.appendChild(cta);
  return box;
}

// Central re-render for everything downstream of `view`/`selected`.
function refresh() {
  renderChips();
  updateFilterButtons();
  renderResults();
}

// --- Shell + states ---
function renderShell() {
  container.replaceChildren();
  if (countEl) countEl.textContent = String(allRows.length);

  if (!allRows.length) {
    container.appendChild(emptyNoCandidates());
    return;
  }
  container.appendChild(buildToolbar());
  const chips = el("div", "active-filters");
  chips.id = "active-filters";
  container.appendChild(chips);
  const results = el("div");
  results.id = "results";
  container.appendChild(results);
  refresh();
}

function emptyNoCandidates() {
  const box = el("div", "state empty");
  box.appendChild(icon("empty", "state-icon"));
  box.appendChild(el("p", "state-title", "אין מועמדים עדיין"));
  box.appendChild(el("p", "state-msg", "כשמועמדים יגישו מועמדות הם יופיעו כאן."));
  return box;
}

function showSkeleton() {
  container.replaceChildren();
  const wrap = el("div", "skeleton-table");
  for (let i = 0; i < 8; i++) {
    const row = el("div", "skeleton-row");
    row.appendChild(el("span", "sk circle"));
    row.appendChild(el("span", "sk grow"));
    row.appendChild(el("span", "sk w-md"));
    row.appendChild(el("span", "sk w-sm"));
    row.appendChild(el("span", "sk w-sm"));
    wrap.appendChild(row);
  }
  container.appendChild(wrap);
}

function showError() {
  container.replaceChildren();
  const box = el("div", "state error");
  box.appendChild(el("p", "state-title", "לא הצלחנו לטעון את רשימת המועמדים"));
  box.appendChild(el("p", "state-msg", "בדקו את החיבור לשרת ונסו לרענן בעוד רגע."));
  const cta = el("div", "state-cta");
  const retry = el("button", "btn btn-secondary", "נסו שוב");
  retry.type = "button";
  retry.addEventListener("click", load);
  cta.appendChild(retry);
  box.appendChild(cta);
  container.appendChild(box);
}

async function fetchJson(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

async function load() {
  showSkeleton();
  container.setAttribute("aria-busy", "true");
  try {
    const [candidates, jobList] = await Promise.all([
      fetchJson(`${API_BASE}/api/admin/candidates`),
      fetchJson(`${API_BASE}/api/admin/jobs`).catch(() => []),
    ]);
    allRows = Array.isArray(candidates) ? candidates : candidates.candidates || [];
    jobs = Array.isArray(jobList) ? jobList : jobList.jobs || [];
    // Drop selections for rows that no longer exist.
    const ids = new Set(allRows.map(candidateId));
    for (const id of [...selected]) if (!ids.has(id)) selected.delete(id);
    renderShell();
  } catch (err) {
    showError();
  } finally {
    container.setAttribute("aria-busy", "false");
  }
}

const refreshBtn = document.getElementById("refresh");
if (refreshBtn) refreshBtn.addEventListener("click", load);

load();
