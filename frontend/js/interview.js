// Candidate interview chat screen (SPEC 3.4, 7.3, 16): fixed questions from
// the Blueprint, one active question at a time with a 3-minute countdown,
// auto-advance on timeout, no going back. Prior turns render as a growing
// transcript above the active question (SPEC 5, 17: this screen is a chat
// whose transcript is the Q&A log). The server is the source of truth for
// the timer and the transcript — every answer/timeout returns the next
// state, and a refresh re-fetches the transcript so history is never lost.
import { API_BASE } from "./config.js";
import { pollAdvance } from "./advance.js";

const container = document.getElementById("interview");

let tickHandle = null; // active countdown interval
let busy = false; // guards against double-submit / submit-during-timeout
let history = []; // Q&A turns reached so far, in question order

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

async function getJson(path) {
  const res = await fetch(`${API_BASE}${path}`);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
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

function renderHistoryTurn(turn, total) {
  const fragment = document.createDocumentFragment();

  const qRow = el("div", "transcript-row transcript-row-question");
  qRow.appendChild(
    el(
      "div",
      "turn-label turn-label-interviewer",
      `המראיין · שאלה ${turn.order + 1} מתוך ${total}`
    )
  );
  qRow.appendChild(el("p", "turn-text", turn.question));
  fragment.appendChild(qRow);

  const aRow = el("div", "transcript-row transcript-row-answer");
  aRow.appendChild(el("div", "turn-label turn-label-candidate", "התשובה שלכם"));
  if (turn.answered) {
    aRow.appendChild(el("p", "turn-text turn-answer", turn.answer));
  } else {
    aRow.appendChild(el("span", "turn-badge", "לא נענתה בזמן"));
  }
  fragment.appendChild(aRow);

  return fragment;
}

function renderActiveRow(interviewId, state) {
  const row = el("div", "transcript-row transcript-row-active");

  const meta = el("div", "interview-meta");
  meta.appendChild(
    el(
      "span",
      "turn-label turn-label-interviewer",
      `המראיין · שאלה ${state.question_number} מתוך ${state.total_questions} · פעילה`
    )
  );
  const timer = el("span", "q-timer");
  meta.appendChild(timer);
  row.appendChild(meta);

  row.appendChild(el("p", "turn-text turn-text-active", state.text));

  const textarea = el("textarea", "answer-input");
  textarea.rows = 6;
  textarea.placeholder = "כתבו את תשובתכם כאן…";
  textarea.setAttribute("aria-label", "תשובה");
  row.appendChild(textarea);

  const submit = el("button", "btn btn-primary", "שלח ועבור");
  submit.type = "button";
  submit.addEventListener("click", () =>
    submitAnswer(interviewId, state, textarea.value)
  );
  row.appendChild(submit);

  return { row, textarea, timer };
}

function renderTranscript(interviewId, state) {
  stopTimer();
  container.replaceChildren();
  container.setAttribute("aria-busy", "false");

  const list = el("div", "transcript");
  for (const turn of history) {
    list.appendChild(renderHistoryTurn(turn, state.total_questions));
  }

  const active = renderActiveRow(interviewId, state);
  list.appendChild(active.row);

  container.appendChild(list);
  active.textarea.focus();

  startCountdown(interviewId, active.timer, state.remaining_seconds, state);
}

function startCountdown(interviewId, timerEl, remainingSeconds, questionState) {
  // Anchor on wall-clock so the display stays correct even if ticks are delayed.
  const deadline = Date.now() + Math.max(0, remainingSeconds) * 1000;

  const paint = () => {
    const left = (deadline - Date.now()) / 1000;
    timerEl.textContent = formatClock(left);
    timerEl.classList.toggle("is-urgent", left <= 30);
    if (left <= 0) {
      stopTimer();
      handleTimeout(interviewId, questionState);
    }
  };
  paint();
  tickHandle = setInterval(paint, 250);
}

function renderDone() {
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
    renderTranscript(interviewId, state);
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
    const next = await pollAdvance(applicationId);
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

function appendAnswered(questionState, answerText) {
  const text = answerText.trim();
  history.push({
    order: questionState.question_number - 1,
    question: questionState.text,
    answer: text || null,
    answered: Boolean(text),
  });
}

async function submitAnswer(interviewId, questionState, answerText) {
  if (busy) return;
  busy = true;
  stopTimer();
  try {
    const next = await postJson(`/api/interviews/${interviewId}/answers`, {
      answer_text: answerText,
    });
    appendAnswered(questionState, answerText);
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

async function handleTimeout(interviewId, questionState) {
  if (busy) return;
  busy = true;
  try {
    const next = await postJson(`/api/interviews/${interviewId}/timeout`, {});
    appendAnswered(questionState, "");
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
    const [state, transcriptBody] = await Promise.all([
      getJson(`/api/interviews/${encodeURIComponent(interviewId)}/next-question`),
      getJson(`/api/interviews/${encodeURIComponent(interviewId)}/transcript`),
    ]);
    // The server's transcript is "reached so far" (SPEC 5, 17), which — while
    // the interview is in progress — includes the current active question
    // itself (unanswered). That one is rendered separately by the active row
    // below, so drop it here; otherwise it would double-render as a bogus
    // "not answered in time" history turn on every load/refresh.
    history =
      state && state.status === "In Progress"
        ? transcriptBody.transcript.slice(0, -1)
        : transcriptBody.transcript;
    applyState(interviewId, state);
  } catch (err) {
    showState(
      "error",
      "לא הצלחנו לטעון את הריאיון",
      "בדקו את החיבור לשרת ונסו לרענן בעוד רגע."
    );
  }
}

load();
