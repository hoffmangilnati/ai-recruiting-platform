// Candidate interview chat screen (SPEC 3.4, 7.3, 16): one fixed question at a
// time, a 3-minute countdown, auto-advance on timeout, no going back. The server
// is the source of truth for the timer — every answer/timeout returns the next
// state, and on load we pull the current state (which restores correctly after a
// refresh). Dependency-free vanilla JS, RTL.
import { API_BASE } from "./config.js";

const container = document.getElementById("interview");

let tickHandle = null; // active countdown interval
let busy = false; // guards against double-submit / submit-during-timeout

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
  stopTimer();
  container.replaceChildren();
  const box = el("div", `state ${kind}`);
  box.appendChild(el("p", "state-title", title));
  if (message) box.appendChild(el("p", "state-msg", message));
  container.appendChild(box);
}

function stopTimer() {
  if (tickHandle !== null) {
    clearInterval(tickHandle);
    tickHandle = null;
  }
}

function formatClock(seconds) {
  const s = Math.max(0, Math.floor(seconds));
  const mm = String(Math.floor(s / 60)).padStart(2, "0");
  const ss = String(s % 60).padStart(2, "0");
  return `${mm}:${ss}`;
}

async function postJson(path, body) {
  const res = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body || {}),
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

// --- rendering -------------------------------------------------------------

function renderQuestion(interviewId, state) {
  stopTimer();
  container.replaceChildren();
  container.setAttribute("aria-busy", "false");

  const card = el("section", "card interview-card");

  const meta = el("div", "interview-meta");
  meta.appendChild(
    el(
      "span",
      "q-counter",
      `שאלה ${state.question_number} מתוך ${state.total_questions}`
    )
  );
  const timer = el("span", "q-timer");
  meta.appendChild(timer);
  card.appendChild(meta);

  card.appendChild(el("p", "q-text", state.text));

  const textarea = el("textarea", "answer-input");
  textarea.rows = 6;
  textarea.placeholder = "כתבו את תשובתכם כאן…";
  textarea.setAttribute("aria-label", "תשובה");
  card.appendChild(textarea);

  const submit = el("button", "btn btn-primary", "שלח ועבור");
  submit.type = "button";
  submit.addEventListener("click", () =>
    submitAnswer(interviewId, textarea.value)
  );
  card.appendChild(submit);

  container.appendChild(card);
  textarea.focus();

  startCountdown(interviewId, timer, state.remaining_seconds);
}

function startCountdown(interviewId, timerEl, remainingSeconds) {
  // Anchor on wall-clock so the display stays correct even if ticks are delayed.
  const deadline = Date.now() + Math.max(0, remainingSeconds) * 1000;

  const paint = () => {
    const left = (deadline - Date.now()) / 1000;
    timerEl.textContent = formatClock(left);
    timerEl.classList.toggle("is-urgent", left <= 30);
    if (left <= 0) {
      stopTimer();
      handleTimeout(interviewId);
    }
  };
  paint();
  tickHandle = setInterval(paint, 250);
}

function renderDone(state) {
  stopTimer();
  container.replaceChildren();
  container.setAttribute("aria-busy", "false");

  const card = el("div", "confirm");
  const mark = el("div", "mark");
  mark.setAttribute("aria-hidden", "true");
  mark.textContent = "✓";
  card.appendChild(mark);
  card.appendChild(el("h1", undefined, "השלב הושלם"));
  card.appendChild(
    el(
      "p",
      "status",
      "תודה! קיבלנו את תשובותיכם. נמשיך מכאן ונעדכן אתכם בהמשך."
    )
  );
  container.appendChild(card);
}

function applyState(interviewId, state) {
  if (state && state.status === "In Progress") {
    renderQuestion(interviewId, state);
  } else {
    // The interview is delivered: advance the continuous session to the next
    // stage (which evaluates this interview) and navigate accordingly.
    advanceAndNavigate(state && state.application_id);
  }
}

async function advanceAndNavigate(applicationId) {
  stopTimer();
  if (!applicationId) {
    renderDone();
    return;
  }
  showState("loading", "ממשיכים…");
  try {
    const res = await fetch(
      `${API_BASE}/api/applications/${encodeURIComponent(applicationId)}/advance`,
      { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" }
    );
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const next = await res.json();
    if (next.interview_id) {
      window.location.replace(
        `interview.html?id=${encodeURIComponent(next.interview_id)}`
      );
    } else {
      // No more interviews — show the neutral completion screen.
      window.location.replace(
        `submitted.html?id=${encodeURIComponent(applicationId)}`
      );
    }
  } catch (err) {
    renderDone(); // fallback: a reassuring completion message
  }
}

// --- actions ---------------------------------------------------------------

async function submitAnswer(interviewId, answerText) {
  if (busy) return;
  busy = true;
  stopTimer();
  try {
    const next = await postJson(`/api/interviews/${interviewId}/answers`, {
      answer_text: answerText,
    });
    applyState(interviewId, next);
  } catch (err) {
    showState(
      "error",
      "לא הצלחנו לשלוח את התשובה",
      "בדקו את החיבור ונסו שוב בעוד רגע."
    );
  } finally {
    busy = false;
  }
}

async function handleTimeout(interviewId) {
  if (busy) return;
  busy = true;
  try {
    const next = await postJson(`/api/interviews/${interviewId}/timeout`, {});
    applyState(interviewId, next);
  } catch (err) {
    showState(
      "error",
      "אירעה תקלה זמנית",
      "בדקו את החיבור ונסו לרענן בעוד רגע."
    );
  } finally {
    busy = false;
  }
}

async function load() {
  const interviewId = getIdParam();
  if (!interviewId) {
    showState(
      "error",
      "לא נמצא מזהה ריאיון",
      "הקישור חסר מזהה. חזרו ונסו שוב מתוך התהליך."
    );
    return;
  }

  showState("loading", "טוען את הריאיון…");
  try {
    const res = await fetch(
      `${API_BASE}/api/interviews/${encodeURIComponent(interviewId)}/next-question`
    );
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    applyState(interviewId, await res.json());
  } catch (err) {
    showState(
      "error",
      "לא הצלחנו לטעון את הריאיון",
      "בדקו את החיבור לשרת ונסו לרענן בעוד רגע."
    );
  }
}

load();
