# AI Recruiting Platform — מסמך אפיון מלא (Specification)

> מסמך מוצר ברמת אפיון לפני פיתוח. **אין קוד.** השפה: עברית (RTL). מקור-אמת לתהליך גיוס: **Job Blueprint** מגוּרסָה.
> סטאק עתידי: Python + Flask (backend), HTML/CSS/JS וניל (frontend), Supabase/PostgreSQL, CrewAI, Railway, Stitch MCP.
> מבנה תיקיות קוד: **`/frontend` ו-`/backend` בלבד**.

---

## 0. החלטות נעולות (Baseline) — גוברות על סתירות בטקסט המקורי

| # | נושא | הכרעה |
|---|------|-------|
| 1 | שאלות ריאיון | **קבועות** ב-Job Blueprint. ה-Admin מנסח (בעזרת הצעות AI), והן נקפאות בגרסה. הסוכנים מראיינים ומעריכים — לא מייצרים שאלות. |
| 2 | החלטה סופית | **חזק = קבלה אוטומטית, נכשל = דחייה אוטומטית, גבולי = החלטה אנושית (HITL #3 מותנה)**. סטטוס חדש: `Final Human Review Pending`. |
| 3 | רגולציה | מוקפאת בשלב זה (מרוככת בפועל ע"י מגע אנושי בכל תוצאה סופית). |
| 4 | הודעות למועמד | קבלה ודחייה נשמרות כ**טיוטה**; ה-Admin מאשר ושולח. אין שליחה אוטומטית. |
| 5 | מודאליות ריאיון | **צ'אט טקסטואלי** (לא קולי). "תמלול" = יומן ה-Q&A. |
| 6 | זמן ריאיון | **3 דקות קבועות לשאלה**. ≤5 שאלות ⇒ ≤15 דק'. |
| 7 | זיהוי מועמד | **אין login**. פרטים נשאבים מקורות החיים. |
| 8 | שפת ממשק | עברית, RTL. |
| 9 | משרות | מועמד בוחר **משרה אחת בלבד** (מועמד ≈ application יחיד). |
| 10 | Confidence | **הסכמה בין הסוכנים** (`1 − הפרש מנורמל בין הציון הכולל`). מידע חלקי מסומן בנפרד. |
| 11 | ארכיטקטורת זרימה | **סשן רציף יחיד**: הגשה → סינון → ריאיון 1 → ריאיון 2 ברצף אחד. שערי HITL הופכים ל**ביקורת Admin בדיעבד** (לא חוסמת בזמן-אמת). |

**עיקרון-על אנטי-Bias (חובה בכל שלב):** הערכה אך ורק לפי התאמה מקצועית. אסור להשתמש בגיל, מין, דת, לאום, מוצא, מצב משפחתי, מוגבלות, נטייה מינית, הריון, מצב רפואי או כל מאפיין מוגן.

---

## 1. Product Requirements Document (PRD)

### 1.1 חזון
פלטפורמת גיוס מבוססת AI שמנהלת מועמד מקצה-לקצה: קליטה, סינון קו"ח, שני ריאיוני-AI מובְנים, נקודות החלטה אנושיות, החלטה סופית ודיוור — תוך שקיפות, עקביות ויכולת-ביקורת (Traceability) מלאה.

### 1.2 בעיה
גיוס ידני איטי, לא-עקבי, מוטה ולא-מתועד. אין השוואתיות בין מועמדים, אין תיעוד "למה נדחה", וההערכה תלויה במגייס.

### 1.3 פתרון
כל משרה מקבלת **Job Blueprint** קפוא (שאלות, קריטריונים, משקלים, רובריקות, תנאי סף, Reason Codes). כל מועמד נמדד מול אותו Blueprint ע"י סוכני CrewAI שווי-משקל, כל ציון מוסבר ומגובה בציטוטים, וכל פעולה מתועדת.

### 1.4 מטרות מדידות (MVP)
- 100% מההחלטות Traceable (לכל ציון יש Rubric + Reasoning + Confidence).
- כל מועמד לאותה גרסת Blueprint מקבל **אותן שאלות** ואותו מבנה הערכה.
- זמן מ"הגשה" ועד "Final Decision Report" מוכן ל-Admin: דקות, לא ימים.
- אפס שימוש במאפיינים מוגנים (נאכף בהנחיות הסוכנים + ביקורת).

### 1.5 Out of Scope ל-MVP
Analytics מתקדם, ריאיון קולי, חזרת מועמד למערכת בסשנים מרובים, רב-לשוניות, אינטגרציית ATS חיצוני, תזמון ריאיונות, חתימת מסמכים.

### 1.6 משתמשים
- **Candidate** — מגיש מועמדות ועובר את כל התהליך בסשן אחד.
- **Hiring Manager / Admin** — פותח משרות, מנסח Blueprint, סוקר דוחות, מכריע בגבולי, מאשר/שולח הודעות.
- **System / AI Agents** — סוכני CrewAI (סינון, ריאיון, הערכה, הפקת הודעות).

---

## 2. User Flows (תרשימי זרימה)

### 2.1 זרימת-על (מצב סשן רציף)
```
Candidate                         System / AI                    Admin (async)
   |  בוחר משרה + מעלה קו"ח  --->  Parse + Candidate Profile
   |                               Crew #1: Screening (2 agents)
   |  <--- "מתחילים, רגע..."       Screening Report
   |  ריאיון 1 (≤5 ש', 3 דק' ש')-> Crew #2: Eval (rubrics)
   |  ריאיון 2 (≤5 ש', 3 דק' ש')-> Crew #3: Eval (rubrics)
   |                               Aggregation -> Final Score
   |                               band: strong/fail -> Auto
   |                               band: borderline -> queue HITL#3
   |  <--- "התהליך הושלם"
   |                                                          Final Review:
   |                                                          - רואה כל הדוחות
   |                                                          - גבולי: מכריע
   |                                                          - מאשר/שולח טיוטה
   |  <--- Email (accept/reject)  <----------------------------  Send
```

### 2.2 כללי מצב מרכזיים
- אם **דרישת-חובה קריטית חסרה** בסינון → המערכת רשאית לדחות אוטומטית (`fail`) עוד לפני הריאיונות (חוסך זמן למועמד). דגל ניתן-להגדרה ב-Blueprint: `hard_gate_blocks_interview = true/false`. ברירת מחדל ל-MVP: **true** (חוסם).
- אם סוכן/Crew נכשל טכנית → סטטוס ריאיון `Failed`, המועמד מקבל הודעת "תקלה זמנית, נחזור אליך", המשימה נכנסת לתור retry, וה-Admin מקבל התראה.
- HITL #1/#2 = **מיילסטוני-דוח** הנסקרים בדיעבד ב-Final Review (לא חוסמים). הכרעה אנושית מפורשת נדרשת רק ב-`borderline` ובאישור/שליחת הודעה.

---

## 3. Candidate Journey

1. **Job Listing** — רשימת משרות פתוחות + תיאור קצר + Apply.
2. **Application Form** — בחירת משרה (אחת), העלאת קו"ח (PDF/DOCX), שם/אימייל/טלפון (גם נשאבים מקו"ח לאימות), זמינות, ציפיות שכר (אם המשרה דורשת), הערה חופשית, **אישור עיבוד מידע (חובה)**.
3. **Application Submitted / Loading** — "קיבלנו, מכינים לך ריאיון קצר". רץ Parse + Screening ברקע (שניות). אם נדחה ב-hard-gate → ישר למסך 5.
4. **Interview 1 (Chat)** — שאלה אחת בכל פעם, מונה "שאלה X מתוך 5", טיימר **3:00 לשאלה**, שדה תשובה, "שלח ועבור". מעבר אוטומטי בתום הזמן; אין חזרה אחורה; אין שאלות-המשך.
5. **Interview 2 (Chat)** — זהה, שאלות ריאיון מנהלים.
6. **Process Completed** — "התהליך הושלם, נחזור אליך במייל". **לא נחשפים ציונים/Reason Codes למועמד.**
7. **Email (מאוחר יותר)** — קבלה או דחייה, לאחר אישור Admin.

עקרונות חוויה: רגוע, אישי, ברור, לא-טכני; הסבר ציפיות זמן מראש; אינדיקציית התקדמות; הודעה ברורה מה קורה הלאה.

---

## 4. Admin Journey

1. **Login** (Admin בלבד).
2. **Dashboard** בסיסי — מונים: מועמדים חדשים, ממתינים לסקירה, גבוליים לטיפול, טיוטות לשליחה.
3. **Job Management** — יצירת/עריכת/סגירת משרה; צפייה ב-Blueprint וגרסאותיו.
4. **Job Blueprint Editor** — הגדרת דרישות, משקלים, רובריקות, **שאלות קבועות לכל שלב**, תנאי סף, Reason Codes, ספי ציון (עובר/גבולי/חזק). שמירה = יצירת גרסה.
5. **Candidate List** — שם, משרה, שלב, סטטוס, ציון נוכחי, תאריך הגשה, החלטה אחרונה. סינון/חיפוש.
6. **Candidate Detail** — פרטים, קובץ קו"ח, כל דוחות ה-AI, תמלולים, ציונים לפי שאלה/שלב/סוכן, Reason Codes, החלטות, Final Decision, טיוטת הודעה.
7. **Final Review Page** — מציג את כל הדוחות; ל-`borderline`: כפתורי Continue→Accept / Reject; לכולם: עריכה/אישור/שליחת טיוטת ההודעה. אין חובת נימוק; ההחלטה נשמרת ל-Audit.

---

## 5. System Architecture

### 5.1 רכיבים
- **Frontend** (וניל HTML/CSS/JS): שני אזורים — Candidate (ציבורי) ו-Admin (מאחורי auth). RTL.
- **Backend** (Flask): REST API, אורקסטרציית CrewAI, פרסור קו"ח, מנוע אגרגציה/החלטה, מחולל הודעות, שכבת Logging/Audit.
- **DB** (Supabase/PostgreSQL): נתונים יחסיים + RLS.
- **Storage** (Supabase Storage): קבצי קו"ח (bucket פרטי).
- **AI Layer** (CrewAI + LLM): 3 Crews, 6 סוכנים.
- **Auth** (Supabase Auth): Admin בלבד. מועמד ללא חשבון.

### 5.2 זרימת בקשה אופיינית
`Frontend → Flask API → (Service layer) → CrewAI/LLM + Postgres + Storage → Audit log → תשובה`. כל קריאת-LLM נכתבת ל-`audit_logs` עם prompt/model/params/input/output/duration.

### 5.3 עקרונות
- שכבות: `routes → services → repositories → db`. קבצים קטנים (200–400 שורות).
- Immutability בלוגיקה; אובייקטים חדשים, לא mutation.
- ולידציה בכל קלט (סכמות).
- אסינכרון: עיבוד ריאיון/הערכה דרך תור משימות (RQ/Celery או טבלת jobs פנימית ל-MVP).
- כל ה-Secrets ב-Environment Variables.

---

## 6. Agent Architecture

| Crew | סוכן | תפקיד | תחומי הערכה |
|------|------|-------|-------------|
| #1 Screening | HR Screening Agent | התאמה כללית, איכות קו"ח, רצף תעסוקתי, אינדיקציות תקשורת/מוטיבציה, פערים, התאמה ראשונית לחובה | HR |
| #1 Screening | Senior Professional Screening Agent | ניתוח ניסיון מקצועי, התאמה טכנולוגית, פרויקטים, עומק ידע, עמידה בחובה, פוטנציאל הצלחה | Professional |
| #2 First Interview | HR Interviewer Agent | מוטיבציה, תקשורת, צוות, התאמה ארגונית, אחריות, ציפיות, סגנון, תרבות | HR |
| #2 First Interview | Senior Professional Interviewer Agent | ידע, ניסיון מעשי, פתרון בעיות, החלטות מקצועיות, ניתוח סיטואציות | Professional |
| #3 Executive | Hiring Manager Agent | אחריות, עצמאות, ביצוע, צוות, החלטות, ניהול משימות, לחץ, תוצאות | Managerial |
| #3 Executive | Executive / Director Agent | אסטרטגיה, ארוך-טווח, השפעה, הובלה, הבנה עסקית, קידום, שיקול דעת | Strategic |

**עקרונות:** כל הסוכנים **שווי-משקל**. כולם מקבלים **Shared Context** מלא ומצטבר. כל סוכן עובד לפי ה-Blueprint, מחזיר פלט מובנה (JSON) עם Score/Reasoning/Indicators/Confidence/Quotes/Reason Codes. אין שאלות-המשך.

---

## 7. CrewAI Crew Design

### 7.1 Shared Context (נמסר לכל סוכן)
קו"ח (טקסט מחולץ), פרטי מועמד, המשרה, **Job Blueprint + version**, דרישות חובה/יתרון, רובריקות+משקלים, וכל תוצרי השלבים הקודמים (דוחות, ציונים, Reason Codes, תמלולים).

### 7.2 Crew #1 — Resume Screening
- Input: Shared Context (קו"ח + Blueprint).
- שני סוכנים מריצים הערכה **במקביל ועצמאית** (בלי לראות זה את זה) → מונע "עיגון".
- Output: `Screening Report` (להלן ס' 6 בטקסט המקורי): ציון HR, ציון Senior, ציון כולל, חוזקות/חולשות/פערים, חובה-חסרה, סיכונים, Reason Codes, המלצה Continue/Reject, הסבר, Confidence, ציטוטים.

### 7.3 Crew #2 — First Interview
- שאלות: **5 קבועות מה-Blueprint** (2 HR ייחודיות, 2 Senior ייחודיות, 1 משותפת).
- מסירה: ה-Frontend מנהל את הצ'אט והטיימר; השאלות נמשכות מה-Blueprint לפי סדר קבוע.
- הערכה: לאחר תום הריאיון, כל סוכן מעריך את התשובות לפי הרובריקה. השאלה המשותפת מנותחת ע"י **שני** הסוכנים מזוויות שונות.
- שאלות שלא נענו → `No Answer`; הדוח מסמן "הערכה על מידע חלקי".

### 7.4 Crew #3 — Executive Interview
- מבנה זהה ל-#2 (5 קבועות: 2 Hiring Manager, 2 Executive, 1 משותפת).
- מקבל את כל ההיסטוריה (סינון + ריאיון 1).

### 7.5 "שאלה משותפת" (עם שאלות קבועות)
מאחר שהשאלות קפואות ב-Blueprint, ה"שאלה המשותפת" היא **שאלה ייעודית אחת** המסומנת ב-Blueprint כ-`shared`, ומנוקדת פעמיים: ע"י סוכן ה-HR/Manager (זווית אנושית) וע"י הסוכן המקצועי/Executive (זווית מקצועית/אסטרטגית).

### 7.6 מנוע אגרגציה והחלטה (Decision Engine — לא סוכן, קוד דטרמיניסטי)
1. ציון-שאלה = ממוצע משוקלל של קריטריוני הרובריקה (1–5).
2. ציון-סוכן-לשלב = ממוצע משוקלל של שאלותיו.
3. ציון-שלב = ממוצע שני הסוכנים (**שווי-משקל**).
4. ציון סופי = ממוצע משוקלל של שלושת השלבים (משקלי-שלב מוגדרים ב-Blueprint; ברירת מחדל: סינון 20% / ריאיון 1 40% / מנהלים 40%).
5. **Hard gate:** חובה-חסרה קריטית → `fail` מיידי (ללא תלות בציון).
6. **Confidence:** `1 − |HR_score − Senior_score| / max_scale` (ממוצע על-פני שלבים). דגל `partial_info` נפרד אם היו `No Answer`.
7. מיפוי לפס: `score ≥ strong_threshold → Accepted` | `score < pass_threshold → Rejected` | `pass ≤ score < strong → borderline → HITL #3`.

---

## 8. Job Blueprint Design

**מקור-אמת קפוא-לגרסה.** נוצר ביצירת משרה, ומגוּרסָה. שינוי באמצע תהליך פעיל ⇒ גרסה חדשה; מועמדים קיימים נשארים על גרסתם.

שדות (מקובצים):
- **זהות:** title, professional_domain, seniority_level, difficulty_level, role_purpose, description, responsibilities[].
- **דרישות:** must_have[], nice_to_have[], years_experience, technologies[], tools[], hard_skills[], soft_skills[].
- **הערכה:** criteria[] (כל אחד: name, description, weight), stage_weights {screening, first, executive}.
- **שאלות (קבועות):** questions[] לכל שלב — כל שאלה: id, stage, owner_agent (`hr`/`senior`/`manager`/`executive`/`shared`), text, rubric_id.
- **רובריקות:** rubrics[] (ראה ס' 9).
- **סף:** pass_threshold, borderline_band, strong_threshold, hard_gate_blocks_interview.
- **Reason Codes:** reason_codes[] (קוד, תיאור, קטגוריה).

**ולידציה ביצירה:** חייב לפחות 1 קריטריון, סכום משקלים = 100%, לכל שאלה rubric, ספים עקביים (`pass < strong`), לפחות שאלה אחת `shared` לכל ריאיון.

---

## 9. Rubric Design

לכל שאלה Rubric מובנה:
- name, description, weight, question_type, evaluation_type.
- positive_indicators[], negative_indicators[].
- levels[1..5] — לכל רמה: description, weak_example, strong_example.
- min_passing_score, recommended_score.

**סולם:** 1=Very Weak, 2=Weak, 3=Acceptable, 4=Strong, 5=Excellent.

**פלט סוכן לכל תשובה (JSON):** `{ score, reasoning, positive_indicators[], negative_indicators[], confidence, quotes[], suggested_reason_codes[] }`.

עיקרון: הרובריקה היא ה"חוקה" של ההערכה — כל ציון מוסבר ומגובה בציטוט מתשובת המועמד.

---

## 10. Data Model (ישויות וקשרים)

```
admins (Supabase Auth) 1───* jobs 1───* job_blueprint_versions
jobs 1───1 (current) job_blueprints(pointer)
candidates 1───1 applications *───1 jobs        # מועמד=application יחיד (MVP)
applications 1───1 resumes
applications 1───* screening_reports
applications 1───* interviews 1───* interview_questions 1───* interview_answers
interviews 1───1 interview_transcripts
interviews/answers 1───* agent_evaluations 1───* rubric_scores
agent_evaluations *───* reason_codes
applications 1───* human_decisions
applications 1───1 final_decisions
applications 1───* candidate_messages
* ───── audit_logs / system_events (כל הישויות)
```

---

## 11. Database Schema Proposal (Postgres)

> כל טבלה: `id uuid pk`, `created_at`, `updated_at`. סטטוסים כ-enum. FK עם indexים. RLS פעיל.

| טבלה | מטרה | שדות מרכזיים | קשרים |
|------|------|--------------|-------|
| `admins` | מנהלים | auth_user_id, name, role(`super`/`hiring_manager`) | →jobs |
| `jobs` | משרות | title, status(`open`/`closed`), current_blueprint_version_id, created_by | →admins, →blueprints |
| `job_blueprints` | מצביע לגרסה נוכחית | job_id, current_version_id | →versions |
| `job_blueprint_versions` | תוכן ה-Blueprint (קפוא) | job_id, version_no, payload(jsonb: כל ס'8), is_active | →jobs |
| `candidates` | מועמדים | full_name, email, phone, source(`form`/`cv`) | →applications |
| `applications` | מועמדות למשרה | candidate_id, job_id, blueprint_version_id, status(Candidate Lifecycle), current_score, consent_at | רבים↔jobs |
| `resumes` | קו"ח | application_id, storage_path, file_type, extracted_text, parse_status | →applications |
| `screening_reports` | דוח סינון | application_id, hr_score, senior_score, total_score, strengths/weaknesses/gaps(jsonb), missing_must(jsonb), risks, reason_codes(jsonb), recommendation, confidence, quotes(jsonb) | →applications |
| `interviews` | ריאיון | application_id, stage(`first`/`executive`), status(Interview Status), started_at, ended_at, partial(bool) | →applications |
| `interview_questions` | שאלות שהוצגו | interview_id, blueprint_question_id, order, owner_agent, text, rubric_id | →interviews |
| `interview_answers` | תשובות | question_id, answer_text, answered(bool), time_spent_sec | →questions |
| `interview_transcripts` | יומן Q&A מלא | interview_id, transcript(jsonb) | →interviews |
| `agent_evaluations` | הערכת סוכן | interview_id/answer_id, agent_name, crew_name, stage, overall_score, reasoning, confidence, partial(bool) | →interviews |
| `rubric_scores` | ציון לפי קריטריון | agent_evaluation_id, criterion_name, weight, score(1–5), positive/negative(jsonb), quotes(jsonb) | →evaluations |
| `reason_codes` | קודי סיבה | scope(`global`/blueprint), code, description, category | ↔evaluations/decisions |
| `human_decisions` | החלטות HITL | application_id, stage(`hitl1`/`hitl2`/`final`), admin_id, decision(`continue`/`reject`/`accept`), at | →applications |
| `final_decisions` | החלטה סופית | application_id, status(`accepted`/`rejected`), final_score, summary(jsonb), reason_codes(jsonb), confidence, partial(bool), by(`auto`/`human`) | →applications |
| `candidate_messages` | הודעות | application_id, type(`accept`/`reject`), body, status(`draft`/`sent`), sent_by, sent_at | →applications |
| `audit_logs` | תיעוד מלא | candidate_id, job_id, blueprint_version, stage, agent, crew, prompt, model, model_params(jsonb), input, output, scores(jsonb), rubric_id, reason_codes(jsonb), duration_ms, error, ts | הכל |
| `system_events` | אירועי מערכת | type, level, payload(jsonb), ts | הכל |
| `users` | (עתידי) משתמשי-קצה כלליים | — | — |

---

## 12. API Specification (Endpoints בלבד — ללא קוד)

### Public / Candidate
- `GET  /api/jobs` — משרות פתוחות.
- `GET  /api/jobs/{id}` — פרטי משרה.
- `POST /api/applications` — יצירת מועמדות (multipart: קו"ח + שדות + consent).
- `GET  /api/applications/{id}/state` — שלב נוכחי (לניווט הסשן).
- `GET  /api/interviews/{id}/next-question` — שאלה הבאה + טיימר.
- `POST /api/interviews/{id}/answers` — שליחת תשובה + מעבר.
- `POST /api/interviews/{id}/timeout` — סגירת שאלה/ריאיון בתום זמן.
- `GET  /api/applications/{id}/completed` — מסך סיום.

### Admin (מאחורי Auth)
- `POST /api/auth/login`
- `GET/POST/PATCH /api/admin/jobs`, `POST /api/admin/jobs/{id}/close`
- `GET/POST /api/admin/jobs/{id}/blueprints` (POST = גרסה חדשה), `GET .../versions`
- `GET  /api/admin/candidates` (פילטרים), `GET /api/admin/candidates/{id}`
- `GET  /api/admin/applications/{id}/reports` — כל דוחות ה-AI.
- `POST /api/admin/applications/{id}/decision` — `final` (accept/reject) לגבוליים.
- `GET  /api/admin/applications/{id}/message` — טיוטה.
- `PATCH/POST /api/admin/applications/{id}/message/send` — אישור ושליחה.
- `GET  /api/admin/audit?...` — שאילתת לוגים.

### Internal (אורקסטרציה / תור)
- `POST /internal/pipeline/screen` — Crew #1.
- `POST /internal/pipeline/evaluate-interview` — Crew #2/#3.
- `POST /internal/pipeline/finalize` — אגרגציה + פס החלטה + יצירת טיוטה.

---

## 13. Screen List

**Candidate:** Job Listing · Application Form · Submitted/Loading · Interview 1 · Interview 2 · Process Completed · (Error/Temporary-failure).
**Admin:** Login · Dashboard · Job Management (List/Create/Edit) · Job Blueprint Editor + Versions · Candidate List · Candidate Detail · Final Review.
**Shared states:** Empty · Loading · Error · Success.

---

## 14. UX/UI Guidelines

- **Admin:** תחושת מערכת ניהול עסקית — טבלאות, Cards, Status badges, Step indicators, מודלים, סינון.
- **Candidate:** פשוט, רגוע, אישי; מסך-שאלה ממוקד עם טיימר ברור ומונה התקדמות.
- מודרני, נקי, מקצועי, נגיש (WCAG AA), רספונסיבי, **RTL**, היררכיית מידע ברורה, דגש אמינות/שקיפות.
- **Design System:** צבעים (פלטה ראשית + סמנטיים: success/warning/error/info), טיפוגרפיה (עברית), כפתורים (primary/secondary/ghost/danger), טפסים, טבלאות, Cards, Status badges (לכל סטטוס מועמד/ריאיון), Step indicators, Modals, Empty/Loading/Error/Success states.

---

## 15. Stitch MCP Design Instructions

- ליצור **Design System בסיסי** ב-Stitch (צבעים/טיפוגרפיה/קומפוננטות לעיל), עם תמיכת RTL ועברית.
- לייצר מסכי Candidate (רגוע/אישי) ומסכי Admin (עסקי/צפוף-מידע) כשני "אזורים" עם שפה ויזואלית עקבית אך טון שונה.
- להפיק `DESIGN.md` סמנטי (badges לכל סטטוס, מצבי טעינה/שגיאה/ריק/הצלחה), ולשמור עקביות בין כל המסכים.
- להימנע מעומס/טכניות מיותרת בצד המועמד.

---

## 16. State Management Proposal

- **Backend = מקור-אמת** ל-state (`applications.status`). ה-Frontend נטול-state מתמשך; בכל טעינה מושך `GET /state` ומנווט בהתאם.
- מכונת-מצבים מפורשת ל-`Candidate Lifecycle` (ס' 20) ול-`Interview Status` (ס' 21); מעברים מותרים בלבד.
- Frontend וניל: state מקומי לריאיון (טיימר, שאלה נוכחית) ב-`sessionStorage`; הסמכות לאמת = השרת (טיימר נאכף server-side; מעבר/timeout מאומתים בשרת).
- אין חזרה אחורה בריאיון; רענון דף ⇒ מצב נמשך מהשרת (אם פג זמן השאלה — מסומנת No Answer).

---

## 17. Logging and Audit Plan

לכל פעולה משמעותית (`audit_logs`): Candidate ID, Job ID, Blueprint Version, Stage, Agent, Crew, Prompt, Model, Model Params, Input, Output, Scores, Rubric, Reason Codes, Timestamp, Duration, Errors, Human Decision, Final Decision.
**מטרות:** Audit, Debugging, "למה התקבלה החלטה", השוואת סוכנים, בדיקת עקביות, זיהוי Bias.
**עקרונות:** append-only ללוגים; קישור כל החלטה לראיות; שמירת prompt+model+params לכל קריאת-LLM; `system_events` לאירועי תשתית/שגיאות.

---

## 18. Security and Privacy

- **Secrets** ב-ENV בלבד (אין hardcode). הפרדת secrets מהקוד.
- **Auth:** Supabase Auth ל-Admin; RBAC (`super` מול `hiring_manager` המוגבל למשרותיו). מועמד ללא חשבון — גישה רק לסשן המועמדות שלו (טוקן/מזהה application אקראי, ולידציה בשרת).
- **RLS** בכל הטבלאות; Storage bucket פרטי לקו"ח (URLים חתומים זמניים).
- ולידציית קלט בכל endpoint; הגבלת סוג/גודל קובץ; rate limiting.
- **PII:** שמירת מינימום נדרש; הסכמה מתועדת (`consent_at`); הודעות למועמד בלי לוגיקה פנימית רגישה.
- **אנטי-Bias כאבטחת-הוגנות:** הנחיות-מערכת לסוכנים אוסרות מאפיינים מוגנים; ביקורת תקופתית של פלטים/Reason Codes.
- הודעות שגיאה לא דולפות מידע רגיש.
- **רגולציה (Art.22 / EU AI Act):** מוקפא — לתעד כסיכון פתוח (ס' 23).

---

## 19. Railway Deployment Plan

- **שתי סביבות (Environments):** `production` ו-`staging`.
- **בכל סביבה שני services:** `frontend` ו-`backend` (Flask) — סה"כ 4 services.
  - **production** → שני ה-services מחוברים לענף **`main`** (deploy אוטומטי מ-`main`).
  - **staging** → שני ה-services מחוברים לענף **`dev`** (deploy אוטומטי מ-`dev`).
- **ניהול ופריסה דרך Railway CLI:** כל הקמת הפרויקט, הסביבות, ה-services, הגדרת ENV/secrets, חיבור הענפים וה-deploy יבוצעו באמצעות **Railway CLI** (במקום הגדרה ידנית בדשבורד, ככל הניתן) — לשם שחזוריות ואוטומציה.
- **ENV:** `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`, `SUPABASE_ANON_KEY`, `LLM_API_KEY`, `LLM_MODEL`, `STORAGE_BUCKET`, `SECRET_KEY`, `ALLOWED_ORIGINS`.
- חיבור Supabase (DB + Storage + Auth) כשירות חיצוני מנוהל.
- Logging מרוכז + Error Monitoring (Sentry).
- Production config (workers, timeouts לקריאות-LLM, ret­ries לתור).
- **Secrets/ENV מוגדרים בנפרד לכל סביבה** (`production` מול `staging`).

---

## 20. Development Phases

- **P0 — תשתית:** ריפו (`/frontend`,`/backend`), Supabase, Auth ל-Admin, סכמה בסיסית, Stitch Design System, Railway skeleton.
- **P1 — Admin core:** Job Management + Blueprint Editor + גרסאות (זה מקור-האמת — חייב להיות קודם).
- **P2 — Candidate intake:** Job Listing, Application Form, פרסור קו"ח, Storage, Candidate Profile.
- **P3 — Crew #1 + Decision-engine שלד + Screening Report + Candidate List/Detail.**
- **P4 — Interview engine (צ'אט, טיימר 3 דק', מכונת-מצב) + Crew #2.**
- **P5 — Crew #3 + אגרגציה מלאה + פס החלטה + HITL #3 (Final Review).**
- **P6 — מחולל הודעות (טיוטות) + שליחה ע"י Admin + Audit/Logging מלא.**
- **P7 — הקשחה:** RLS, rate limiting, error monitoring, Staging.

---

## 21. MVP Scope

**כלול:** Admin auth · Job + Blueprint (גרסאות, שאלות קבועות) · Application + פרסור · סשן רציף (סינון → ריאיון 1 → ריאיון 2) · רובריקות + אגרגציה + פס החלטה · HITL #3 לגבולי · Final Decision Report · טיוטות הודעה + שליחה · Audit מלא · עברית RTL.
**לא כלול ב-MVP:** Analytics מתקדם · ריאיון קולי · חזרת מועמד בסשנים מרובים · רב-לשוניות · תזמון · ATS.

---

## 22. Future Enhancements

חזרת מועמד דרך קישור-קסם (שערי HITL חוסמים אמיתיים) · ריאיון קולי + STT · Analytics ו-Bias dashboard · רב-לשוניות · אינטגרציית ATS/דוא"ל · A/B על Blueprints · self-consistency ל-Confidence · תמיכה בריבוי משרות למועמד · OCR לקו"ח סרוקים · התראות/תזמון.

---

## 23. Risks and Open Questions

**סיכונים:** (1) החלטה אוטומטית מול רגולציה (מוקפא — לחזור). (2) סשן רציף = מועמד עובר ריאיונות גם אם היה נדחה בסינון (אלא אם hard-gate חוסם). (3) Confidence מבוסס-הסכמה לא תופס "שני הסוכנים טועים יחד". (4) הוגנות במידע חלקי (מקלידים איטיים) — הוקפא. (5) עלות/latency של ~6 קריאות-LLM למועמד. (6) פרסור DOCX/PDF לא-אחיד; PDF סרוק ללא OCR. (7) אכיפת טיימר client מול server. (8) דליפת מידע רגיש בהודעות/לוגים.

**שאלות פתוחות (להכרעה לפני/תוך P1–P2):**
1. משקלי-שלב (20/40/40) — לאשר או להגדיר ב-Blueprint?
2. ספים מספריים מדויקים ל-pass/borderline/strong — להגדיר ברירת-מחדל גלובלית או חובה לכל Blueprint?
3. `hard_gate_blocks_interview` — ברירת מחדל true? (חוסך זמן מועמד, אך מוותר על "ריאיון לכולם").
4. HITL #1/#2 — לשמור כשני דוחות-סקירה נפרדים בדיעבד, או לאחד ל-Final Review יחיד? (כרגע: מאוחד, ניתן-להפרדה).
5. Reason Codes — טקסונומיה גלובלית משותפת בנוסף ל-per-Blueprint?
6. קו"ח באנגלית — לתמוך ב-MVP או עברית בלבד?
7. RBAC — להפעיל הבחנת super/hiring_manager כבר ב-MVP או admin יחיד?
8. retention/מחיקת PII — מדיניות (גם אם רגולציה מוקפאת)?
9. מודל LLM וטמפרטורה לכל סוכן (דטרמיניזם להשוואתיות).

---

## נספח א' — Candidate Lifecycle (ס' 20 מקורי)
`Applied → Resume Screening In Progress → (Awaiting Human Review 1) → Rejected After Screening | First Interview Pending → First Interview In Progress → (Awaiting Human Review 2) → Rejected After First Interview | Executive Interview Pending → Executive Interview In Progress → Final Decision Pending → (Final Human Review Pending לגבולי) → Accepted | Rejected → Process Completed`.
> בסשן רציף: "Awaiting Human Review 1/2" = תורי-סקירה בצד Admin (לא חוסמים את המועמד).

## נספח ב' — Interview Status (ס' 21 מקורי)
`Not Started → In Progress → (Completed | Timed Out | Partially Completed) → Evaluation In Progress → Evaluated | Failed`.

---

## נספח ג' — Acceptance Criteria לכל שלב

- **הגשה:** קו"ח נשמר ב-Storage; טקסט מחולץ; Candidate+Application נוצרים; consent מתועד; קישור ל-Blueprint version; סטטוס `Applied`. דחייה אם אין consent/קובץ לא-תקין.
- **סינון:** שני סוכנים החזירו פלט מובנה; `Screening Report` עם ציוני HR+Senior+כולל, Reason Codes, Confidence, ציטוטים; hard-gate נאכף.
- **ריאיון (כל שלב):** ≤5 שאלות קבועות מה-Blueprint; 3 דק' לשאלה נאכפות server-side; מעבר אוטומטי; אין חזרה; שאלות לא-נענו=No Answer; `transcript` מלא נשמר.
- **הערכה:** לכל תשובה rubric_scores + reasoning + quotes + confidence; דגל partial אם רלוונטי.
- **החלטה סופית:** ציון סופי מחושב דטרמיניסטית; פס נכון (accept/reject/borderline); גבולי → HITL #3; `Final Decision Report` מלא נוצר.
- **הודעה:** טיוטה (accept/reject) נוצרת, מקצועית ולא-מפלה, ללא חשיפת לוגיקה רגישה; נשלחת רק לאחר אישור Admin; סטטוס `sent` מתועד.
- **Audit:** לכל קריאת-LLM נשמר prompt/model/params/input/output/scores/duration; כל החלטה אנושית נשמרה.

## נספח ד' — סדר עבודה מומלץ בין הדיסציפלינות

1. **Supabase קודם** (סכמה + Auth + Storage + RLS) — הבסיס לכל השאר.
2. **Stitch Design System** במקביל (לא חוסם backend).
3. **Backend: Admin + Blueprint** (P1) — מקור-האמת חייב להתייצב לפני pipeline.
4. **Frontend Admin** על בסיס ה-Design System + API.
5. **Backend: Candidate intake + פרסור** (P2).
6. **CrewAI: Crew #1 → #2 → #3** הדרגתית (P3–P5), כל Crew עם בדיקות פלט-מובנה לפני המשך.
7. **Decision-engine + HITL #3 + הודעות** (P5–P6).
8. **Railway deploy** מוקדם (P0 skeleton) ושוטף בכל פאזה; הקשחה ו-Staging בסוף (P7).

> פיתוח הקוד בפועל ינוהל לפי `andrej-karpathy-skills:karpathy-guidelines` (שינויים מינימליים, בלי סיבוך-יתר, הצפת הנחות, קריטריוני הצלחה מדידים), ויקדם לו **plan** ייעודי.
