# Interview Chat Redesign + Advance-Stall Fix

## Context

Manual end-to-end testing (a real candidate walked through apply → screening →
first interview → executive interview) surfaced two problems:

1. **Advance stalls on first page load.** `submitted.html` and `interview.html`
   each call `POST /api/applications/{id}/advance` exactly once. With the real
   LLM screening/evaluation engines, a single pipeline step can take several
   seconds, so the first call often returns before the session has reached the
   next candidate-facing step (an open interview, or a terminal status). The
   candidate is left staring at a static "we're reviewing your resume" message
   until they manually reload the page.
2. **The interview screen isn't a chat.** `SPEC.md` (rows 5, 17, 90, 159) calls
   this screen a "צ'אט טקסטואלי" whose transcript is the Q&A log. The current
   `interview.html` shows exactly one question at a time and replaces it on
   every submit — there is no visible running conversation, so it reads as a
   repeating form rather than a chat.

This spec covers both fixes together since they touch the same two screens.

## Scope

**In scope:**
- Poll `/advance` instead of calling it once, on both `submitted.html` and
  `interview.html`.
- Redesign `interview.html` to render prior Q&A turns as a growing,
  conversational transcript (approved mockup: speaker-labeled rows, soft
  per-speaker background tint, active question highlighted with the live
  timer) instead of replacing the single question card.
- New backend endpoint to serve the Q&A history reached so far.
- Demo blueprint questions in Hebrew (already shipped as blueprint version 3
  for job `46ce5291-ba64-4beb-94fa-ad5dfd16236c` — done ahead of this spec at
  the user's request, verified via a live test interview).

**Out of scope (explicitly deferred by the user's own choice earlier in this
session):** dynamic/LLM-generated follow-up questions. Questions stay fixed
per the Blueprint, one at a time, 3-minute timer, no going back — only the
*presentation* changes to look like a chat.

## Design

### 1. Advance polling (`submitted.js`, `interview.js`)

Both files currently do a single `fetch(.../advance)`. Extract the shared
logic into a new `frontend/js/advance.js`:

```
pollAdvance(applicationId, { intervalMs = 1500, timeoutMs = 30000 }) -> Promise<state>
```

- Calls `POST /advance`, checks the response: stop and resolve if
  `state.interview_id` is set (open interview) or `state.current_step ===
  "completed"` (terminal — both fields the endpoint already returns via
  `orchestration_service.state()` / `application_service.get_state()`, no
  backend change needed here).
- Otherwise wait `intervalMs` and call again.
- If `timeoutMs` elapses with no stop condition, resolve with the last state
  anyway — callers already have a "we'll email you" fallback message for this
  case, so this isn't a new error path, just a bound on how long the spinner
  runs before giving up.

`submitted.js` and `interview.js` swap their one-shot fetch for
`pollAdvance(...)`, keeping their existing loading copy and redirect/render
logic unchanged.

### 2. Chat transcript

**Backend** — `backend/app/routes/interviews.py` gets one new route:

```
GET /api/interviews/<interview_id>/transcript
```

Returns the Q&A log for questions already served (using the existing
`transcript()` helper in `interview_service.py`, filtered to
`item.order <= interview.current_index` so a not-yet-reached question's text
is never sent early). Shape per item: `{order, question, answer, answered}`
(reuses the existing helper's shape; `answer` is `null` for a timed-out
question).

**Frontend** — `interview.html` / `interview.js`:

- On load, fetch both the transcript and the current question (existing
  `next-question` call), render prior turns as dimmed conversation rows above
  the active turn (per the approved mockup: speaker label + soft background
  tint, brand-teal for the candidate, neutral gray for the interviewer).
- The active turn keeps the existing timer + textarea + "שלח ועבור" button,
  now styled as the highlighted bottom row instead of a standalone card.
- After a successful submit, append the just-finished turn to the in-memory
  list locally (no refetch needed) before rendering the next question.
- A timed-out question renders its row with a "לא נענתה בזמן" badge
  (`--warning` token) instead of an empty answer, so a skipped question reads
  as a deliberate state, not a rendering bug.
- A page refresh mid-interview re-fetches the transcript from the server, so
  history is always server-truth (matches SPEC line 325: refresh restores
  state from the server, never from local memory).
- `candidate.css` gains styles for the transcript rows (speaker label, tint
  backgrounds, active-row highlight); no new JS dependency.

### 3. Hebrew demo questions (already done)

Blueprint version 3 for the demo job replaces the two English question texts
with Hebrew equivalents. No further work here — noted for completeness since
it was part of the same testing session.

## Error handling

- `pollAdvance` timeout → existing fallback copy, no new UI state.
- Transcript fetch failure on interview load → same existing "לא הצלחנו לטעון
  את הריאיון" error state `interview.js` already has; the new transcript call
  joins the same try/catch as the existing `next-question` call.
- Timed-out question → visible badge in the transcript (see above), not an
  error state — it's an expected outcome the SPEC already models
  (`answered: false`).

## Testing

- Backend: unit tests for `GET /transcript` — returns only served items,
  correct shape for an answered vs. timed-out item, 404 for unknown interview
  id.
- Frontend: no existing JS test harness in this repo; verified manually via a
  full candidate walkthrough in Chrome (apply → screening → first interview →
  executive interview), as already done once for the current design in this
  session — repeated after implementation.
