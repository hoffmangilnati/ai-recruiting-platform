// Application form screen (SPEC 3): multipart submit to POST /api/applications.
// Onboarding goals: clear form, understandable (Hebrew) errors, client-side
// file validation for the correct formats, and a real upload loading state.
import { API_BASE } from "./config.js";

const form = document.getElementById("apply-form");
const jobIdInput = document.getElementById("job_id");
const banner = document.getElementById("job-banner");
const summary = document.getElementById("form-error");
const submitBtn = document.getElementById("submit-btn");

const fileInput = document.getElementById("resume");
const dropzone = document.getElementById("dropzone");
const dzPrompt = dropzone.querySelector(".dropzone-prompt");
const dzFile = dropzone.querySelector(".dropzone-file");
const dzFileName = dropzone.querySelector(".dropzone-file-name");
const dzFileSize = dropzone.querySelector(".dropzone-file-size");
const dzRemove = dropzone.querySelector(".dropzone-remove");

const autofillNote = document.querySelector(".autofill-note");

const progress = document.querySelector(".upload-progress");
const progressBar = progress.querySelector(".upload-progress-bar");
const progressFill = progress.querySelector(".upload-progress-fill");
const progressLabel = progress.querySelector(".upload-progress-label");

// Fields we try to auto-fill from the CV (best-effort, always editable).
const AUTOFILL_FIELDS = ["full_name", "email", "phone"];

// Must match backend ApplicationService (application_service.py).
const MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024; // 5 MB
const ALLOWED_EXTENSIONS = [".pdf", ".docx"];

// Fields that can carry an inline error message (have an #err-<name> span).
const FIELD_NAMES = [
  "resume",
  "full_name",
  "email",
  "phone",
  "availability",
  "salary_expectation",
  "note",
  "consent",
];

// Backend returns English validation strings (application_service.py). Map the
// known ones to Hebrew and to the field they belong to, so a server-side
// rejection reads in Hebrew inline where possible. Unmapped strings fall back
// to a generic Hebrew summary rather than surfacing raw English.
const BACKEND_ERROR_MAP = {
  "resume file is required": { field: "resume", he: "יש לצרף קובץ קורות חיים." },
  "resume must be a .pdf or .docx file": {
    field: "resume",
    he: "הקובץ חייב להיות מסוג PDF או Word (DOCX).",
  },
  "resume must be at most 5 MB": {
    field: "resume",
    he: "הקובץ גדול מדי. הגודל המרבי להעלאה הוא 5MB.",
  },
  "resume file is invalid or unreadable": {
    field: "resume",
    he: "לא הצלחנו לקרוא את הקובץ. ודאו שהוא תקין (PDF/DOCX) ונסו שוב.",
  },
  "consent is required": {
    field: "consent",
    he: "יש לאשר את עיבוד המידע כדי להמשיך.",
  },
  "full_name is required": { field: "full_name", he: "יש להזין שם מלא." },
  "email is required": { field: "email", he: "יש להזין כתובת אימייל." },
  "phone is required": { field: "phone", he: "יש להזין מספר טלפון." },
  "job_id is required": {
    field: null,
    he: "לא נבחרה משרה. חזרו לעמוד המשרות ובחרו משרה להגשה.",
  },
  "job not found": { field: null, he: "המשרה לא נמצאה. ייתכן שהיא הוסרה." },
  "job is not open": { field: null, he: "המשרה סגורה כרגע לקבלת מועמדויות." },
  "job has no active blueprint": {
    field: null,
    he: "המשרה עדיין לא זמינה להגשה. נסו שוב מאוחר יותר.",
  },
};

function getJobParam() {
  return new URLSearchParams(window.location.search).get("job");
}

function fieldErrorSpan(name) {
  return document.getElementById(`err-${name}`);
}

function setFieldError(name, message) {
  const span = fieldErrorSpan(name);
  if (span) span.textContent = message || "";
}

function clearErrors() {
  summary.hidden = true;
  summary.replaceChildren();
  for (const name of FIELD_NAMES) setFieldError(name, "");
}

function showSummary(messages) {
  summary.replaceChildren();
  if (messages.length === 1) {
    summary.textContent = messages[0];
  } else {
    const list = document.createElement("ul");
    for (const msg of messages) {
      const li = document.createElement("li");
      li.textContent = msg;
      list.appendChild(li);
    }
    summary.appendChild(list);
  }
  summary.hidden = false;
  summary.scrollIntoView({ behavior: "smooth", block: "center" });
}

// Move keyboard focus to the first field that has an error, so the candidate is
// taken straight to what needs fixing (WCAG: error identification + focus).
function focusFirstError(fieldsInOrder) {
  for (const name of fieldsInOrder) {
    if (fieldErrorSpan(name)?.textContent) {
      const control = name === "resume" ? fileInput : form.elements[name];
      if (control && typeof control.focus === "function") {
        control.focus({ preventScroll: false });
      }
      return;
    }
  }
}

// --- File helpers ---------------------------------------------------------

function fileExtension(name) {
  const dot = name.lastIndexOf(".");
  return dot >= 0 ? name.slice(dot).toLowerCase() : "";
}

function formatSize(bytes) {
  if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)}MB`;
  if (bytes >= 1024) return `${Math.round(bytes / 1024)}KB`;
  return `${bytes} bytes`;
}

// Client-side mirror of the backend file rules; returns a Hebrew error or null.
function validateFile(file) {
  if (!file) return "יש לצרף קובץ קורות חיים.";
  if (!ALLOWED_EXTENSIONS.includes(fileExtension(file.name))) {
    return "הקובץ חייב להיות מסוג PDF או Word (DOCX).";
  }
  if (file.size > MAX_FILE_SIZE_BYTES) {
    return "הקובץ גדול מדי. הגודל המרבי להעלאה הוא 5MB.";
  }
  if (file.size === 0) {
    return "הקובץ ריק. בחרו קובץ קורות חיים תקין.";
  }
  return null;
}

function showSelectedFile(file) {
  dzFileName.textContent = file.name;
  dzFileSize.textContent = formatSize(file.size);
  dzPrompt.hidden = true;
  dzFile.hidden = false;
  dropzone.dataset.state = "filled";
}

function clearSelectedFile() {
  fileInput.value = "";
  dzFile.hidden = true;
  dzPrompt.hidden = false;
  dropzone.dataset.state = "idle";
  hideAutofillNote();
  for (const name of AUTOFILL_FIELDS) {
    form.elements[name]?.classList.remove("is-autofilled");
  }
}

// Validate a just-picked file, update the dropzone, and set/clear its error.
// Returns true when the file is valid and kept.
function handleFileSelection(file) {
  const error = validateFile(file);
  if (error) {
    clearSelectedFile();
    dropzone.dataset.state = "error";
    setFieldError("resume", error);
    return false;
  }
  setFieldError("resume", "");
  showSelectedFile(file);
  prefillFromResume(file); // fire-and-forget; best-effort
  return true;
}

// --- CV auto-fill (best-effort, client-side) ------------------------------
// Reads text from the uploaded CV and pre-fills empty personal fields. Any
// failure (offline, blocked CDN, odd file) is swallowed — autofill never
// blocks the applicant, who can always type the details in.

const EMAIL_RE_EXTRACT = /[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/;

function setAutofillNote(text, loading) {
  autofillNote.textContent = text;
  autofillNote.classList.toggle("is-loading", Boolean(loading));
  autofillNote.hidden = false;
}

function hideAutofillNote() {
  autofillNote.hidden = true;
  autofillNote.classList.remove("is-loading");
}

async function extractPdfText(file) {
  const pdfjs = await import(
    "https://cdn.jsdelivr.net/npm/pdfjs-dist@4/build/pdf.min.mjs"
  );
  pdfjs.GlobalWorkerOptions.workerSrc =
    "https://cdn.jsdelivr.net/npm/pdfjs-dist@4/build/pdf.worker.min.mjs";
  const data = new Uint8Array(await file.arrayBuffer());
  const pdf = await pdfjs.getDocument({ data }).promise;
  let text = "";
  const pages = Math.min(pdf.numPages, 3); // contact info lives on page 1
  for (let i = 1; i <= pages; i++) {
    const content = await (await pdf.getPage(i)).getTextContent();
    for (const item of content.items) {
      text += item.str + (item.hasEOL ? "\n" : " ");
    }
    text += "\n";
  }
  return text;
}

async function extractDocxText(file) {
  const { default: JSZip } = await import(
    "https://cdn.jsdelivr.net/npm/jszip@3/+esm"
  );
  const zip = await JSZip.loadAsync(await file.arrayBuffer());
  const entry = zip.file("word/document.xml");
  if (!entry) return "";
  const xml = await entry.async("string");
  return xml
    .replace(/<\/w:p>/g, "\n")
    .replace(/<w:tab\/?>/g, " ")
    .replace(/<[^>]+>/g, "")
    .replace(/&amp;/g, "&")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&quot;/g, '"')
    .replace(/&#39;|&apos;/g, "'");
}

function extractPhone(text) {
  const candidates = text.match(/[+(]?\d[\d\s()\-.]{7,}\d/g) || [];
  for (const c of candidates) {
    const digits = c.replace(/\D/g, "");
    if (digits.length >= 9 && digits.length <= 13) return c.trim();
  }
  return "";
}

// Best-effort name: an early line of 2–4 letter-only words, no digits/@.
function extractName(text) {
  const skip = /(קורות|חיים|resume|cv|curriculum vitae|@|\d)/i;
  const lines = text.split("\n").map((l) => l.trim()).filter(Boolean);
  for (const line of lines.slice(0, 8)) {
    if (skip.test(line) || line.length > 40) continue;
    const words = line.split(/\s+/);
    if (words.length < 2 || words.length > 4) continue;
    if (/^[A-Za-z֐-׿'.\-\s]+$/.test(line)) return line;
  }
  return "";
}

async function prefillFromResume(file) {
  setAutofillNote("קוראים את הפרטים מקורות החיים…", true);
  try {
    const ext = fileExtension(file.name);
    let text = "";
    if (ext === ".pdf") text = await extractPdfText(file);
    else if (ext === ".docx") text = await extractDocxText(file);

    const found = {
      full_name: extractName(text),
      email: (text.match(EMAIL_RE_EXTRACT) || [""])[0],
      phone: extractPhone(text),
    };

    let filled = 0;
    for (const name of AUTOFILL_FIELDS) {
      const input = form.elements[name];
      if (found[name] && input && !input.value.trim()) {
        input.value = found[name];
        input.classList.add("is-autofilled");
        setFieldError(name, "");
        filled += 1;
      }
    }

    if (filled) {
      setAutofillNote(
        "מילאנו עבורכם פרטים מקורות החיים — בדקו ותקנו במידת הצורך.",
        false
      );
    } else {
      hideAutofillNote();
    }
  } catch (err) {
    hideAutofillNote(); // best-effort only; never blocks the applicant
  }
}

// --- Upload progress state ------------------------------------------------

function setProgress(percent, label) {
  const pct = Math.max(0, Math.min(100, Math.round(percent)));
  progressFill.style.width = `${pct}%`;
  progressBar.setAttribute("aria-valuenow", String(pct));
  if (label !== undefined) progressLabel.textContent = label;
}

function startUploadingState() {
  clearErrors();
  form.setAttribute("aria-busy", "true");
  for (const el of form.elements) el.disabled = true;
  submitBtn.textContent = "שולח…";
  progress.hidden = false;
  setProgress(0, "מעלה קובץ… 0%");
}

function endUploadingState() {
  form.removeAttribute("aria-busy");
  for (const el of form.elements) el.disabled = false;
  submitBtn.textContent = "שליחת מועמדות";
  progress.hidden = true;
  setProgress(0, "");
}

// --- Backend error mapping ------------------------------------------------

// Map a 400 body to inline Hebrew field errors + a summary. Backend sends
// {errors: ["english", ...]}; also tolerate a field-keyed {errors: {field: msg}}.
function showErrors(body) {
  clearErrors();
  const errors = body && body.errors;
  const leftovers = [];

  if (errors && !Array.isArray(errors) && typeof errors === "object") {
    for (const [field, message] of Object.entries(errors)) {
      const text = Array.isArray(message) ? message.join(" ") : String(message);
      if (fieldErrorSpan(field)) setFieldError(field, text);
      else leftovers.push(text);
    }
  } else if (Array.isArray(errors) && errors.length) {
    for (const raw of errors) {
      const mapped = BACKEND_ERROR_MAP[String(raw).trim()];
      if (mapped && mapped.field) setFieldError(mapped.field, mapped.he);
      else leftovers.push(mapped ? mapped.he : String(raw));
    }
  } else {
    leftovers.push("שליחת הטופס נכשלה. בדקו את הפרטים ונסו שוב.");
  }

  if (leftovers.length) showSummary(leftovers);
  focusFirstError(FIELD_NAMES);
}

// --- Client-side validation ----------------------------------------------

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function validateForm() {
  clearErrors();
  const values = {
    full_name: form.full_name.value.trim(),
    email: form.email.value.trim(),
    phone: form.phone.value.trim(),
  };

  if (!values.full_name) setFieldError("full_name", "יש להזין שם מלא.");
  if (!values.email) setFieldError("email", "יש להזין כתובת אימייל.");
  else if (!EMAIL_RE.test(values.email))
    setFieldError("email", "כתובת האימייל אינה תקינה.");

  if (!values.phone) setFieldError("phone", "יש להזין מספר טלפון.");
  else if ((values.phone.match(/\d/g) || []).length < 7)
    setFieldError("phone", "מספר הטלפון אינו תקין.");

  const fileError = validateFile(fileInput.files[0]);
  if (fileError) {
    setFieldError("resume", fileError);
    if (dropzone.dataset.state !== "filled") dropzone.dataset.state = "error";
  }

  if (!form.consent.checked)
    setFieldError("consent", "יש לאשר את עיבוד המידע כדי להמשיך.");

  const hasError = FIELD_NAMES.some((n) => fieldErrorSpan(n)?.textContent);
  if (hasError) focusFirstError(FIELD_NAMES);
  return !hasError;
}

// --- Submit ---------------------------------------------------------------

// XMLHttpRequest (not fetch) so we can drive a real upload progress bar.
function uploadApplication(data) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_BASE}/api/applications`);

    xhr.upload.addEventListener("progress", (event) => {
      if (!event.lengthComputable) return;
      const percent = (event.loaded / event.total) * 100;
      setProgress(
        percent,
        percent >= 100 ? "מעבד את הבקשה…" : `מעלה קובץ… ${Math.round(percent)}%`
      );
    });
    // Upload finished; the server may still be processing (parsing the CV).
    xhr.upload.addEventListener("load", () => setProgress(100, "מעבד את הבקשה…"));

    xhr.addEventListener("load", () => {
      let body = {};
      try {
        body = JSON.parse(xhr.responseText || "{}");
      } catch (err) {
        // Non-JSON body: leave as {}.
      }
      resolve({ status: xhr.status, body });
    });
    xhr.addEventListener("error", () => reject(new Error("network error")));
    xhr.addEventListener("timeout", () => reject(new Error("timeout")));

    xhr.send(data);
  });
}

async function handleSubmit(event) {
  event.preventDefault();
  if (!validateForm()) return;

  const data = new FormData(form);
  data.set("consent", "true");

  startUploadingState();
  try {
    const { status, body } = await uploadApplication(data);

    if (status === 201) {
      const id = body.id || body.application_id;
      window.location.href = `submitted.html?id=${encodeURIComponent(id || "")}`;
      return;
    }

    endUploadingState();
    if (status === 400) {
      showErrors(body);
      return;
    }
    showSummary(["שליחת הטופס נכשלה. נסו שוב בעוד רגע."]);
  } catch (err) {
    endUploadingState();
    showSummary(["משהו השתבש בשליחה. בדקו את החיבור ונסו שוב בעוד רגע."]);
  }
}

// --- Dropzone wiring ------------------------------------------------------

function wireDropzone() {
  fileInput.addEventListener("change", () => {
    if (fileInput.files.length) handleFileSelection(fileInput.files[0]);
    else clearSelectedFile();
  });

  dzRemove.addEventListener("click", () => {
    clearSelectedFile();
    setFieldError("resume", "");
    fileInput.focus();
  });

  // Drag & drop onto the whole dropzone.
  const stop = (e) => {
    e.preventDefault();
    e.stopPropagation();
  };
  ["dragenter", "dragover"].forEach((type) =>
    dropzone.addEventListener(type, (e) => {
      stop(e);
      if (dropzone.dataset.state !== "filled") dropzone.dataset.state = "dragover";
    })
  );
  ["dragleave", "dragend"].forEach((type) =>
    dropzone.addEventListener(type, (e) => {
      stop(e);
      if (dropzone.dataset.state === "dragover") dropzone.dataset.state = "idle";
    })
  );
  dropzone.addEventListener("drop", (e) => {
    stop(e);
    const file = e.dataTransfer?.files?.[0];
    if (!file) return;
    // Reflect the dropped file into the native input so it submits normally.
    const dt = new DataTransfer();
    dt.items.add(file);
    fileInput.files = dt.files;
    handleFileSelection(file);
  });
}

async function loadJobBanner(jobId) {
  try {
    const res = await fetch(`${API_BASE}/api/jobs/${encodeURIComponent(jobId)}`);
    if (!res.ok) return;
    const job = await res.json();
    if (job && job.title) {
      banner.replaceChildren();
      banner.append("הגשת מועמדות למשרה: ");
      const strong = document.createElement("strong");
      strong.textContent = job.title;
      banner.appendChild(strong);
      banner.hidden = false;
    }
  } catch (err) {
    // Banner is a nicety; failing to load it must not block the form.
  }
}

function init() {
  const jobId = getJobParam();
  if (!jobId) {
    form.hidden = true;
    showSummary(["לא נבחרה משרה. חזרו לעמוד המשרות ובחרו משרה להגשה."]);
    return;
  }
  jobIdInput.value = jobId;
  loadJobBanner(jobId);
  wireDropzone();
  // Once the applicant edits an auto-filled field, drop the "from CV" styling.
  for (const name of AUTOFILL_FIELDS) {
    form.elements[name]?.addEventListener("input", (e) =>
      e.target.classList.remove("is-autofilled")
    );
  }
  form.addEventListener("submit", handleSubmit);
}

init();
