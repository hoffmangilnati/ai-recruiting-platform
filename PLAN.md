# AI Recruiting Platform — Implementation Plan

> תוכנית יישום נגזרת מ-`SPEC.md`. **אין קוד כאן** — רק תוכנית. פיתוח הקוד בפועל יבוצע לפי `andrej-karpathy-skills:karpathy-guidelines` + כללי ה-TDD של המשתמש (tests-first, 80%+ כיסוי, code-reviewer/security-reviewer לפני commit).
> אם `SPEC.md` ישתנה לאחר סקירה — התוכנית תתעדכן בהתאם.

---

## A. עקרונות עבודה (Karpathy)

1. **לחשוב לפני קוד** — להציף הנחות, לא לבחור בשקט בין פרשנויות, לעצור ולשאול כשמשהו לא ברור.
2. **פשטות קודם** — מינימום קוד שפותר את הבעיה; בלי הפשטות/קונפיגורציה ספקולטיביות; בלי טיפול-שגיאות לתרחישים בלתי-אפשריים.
3. **שינויים כירורגיים** — לגעת רק במה שצריך; להתאים לסגנון הקיים; לא "לשפר" קוד צמוד.
4. **ביצוע מונחה-מטרה** — כל משימה הופכת ליעד ניתן-לאימות; כותבים בדיקה שמשחזרת/מגדירה הצלחה, ואז גורמים לה לעבור.

**פורמט פאזה:** מטרה → לבנות (מינימלי) → לאמת (קריטריון מדיד) → שער (review).

---

## B. הנחות והכרעות פתוחות שחוסמות פאזות

> לפי Karpathy #1 — מציף אותן במפורש במקום לבחור בשקט. ברירות-המחדל הן הצעה; טעונות אישור לפני הפאזה הרלוונטית.

| # | החלטה פתוחה | חוסם פאזה | ברירת-מחדל מוצעת |
|---|-------------|-----------|------------------|
| 1 | משקלי-שלב (סינון/ריאיון1/מנהלים) | P5 | 20/40/40, ניתן-לדריסה ב-Blueprint |
| 2 | ספים מספריים pass/borderline/strong | P5 | חובה לכל Blueprint; ברירת-מחדל גלובלית 3.0 / 3.0–3.7 / 3.7 (סולם 1–5) |
| 3 | `hard_gate_blocks_interview` | P3/P4 | `true` (דחייה בסינון חוסמת ריאיון) |
| 4 | HITL #1/#2 — מאוחד או נפרד | P5 | מאוחד ב-Final Review (סשן רציף) |
| 5 | Reason Codes גלובלי + per-Blueprint | P1 | גם וגם (טבלה אחת, `scope`) |
| 6 | קו"ח באנגלית ב-MVP | P2 | עברית בלבד ב-MVP |
| 7 | RBAC super/hiring_manager | P1 | admin יחיד ב-MVP, עמודת role מוכנה |
| 8 | retention/מחיקת PII | P7 | ללא מחיקה אוטומטית ב-MVP, מתועד |
| 9 | מודל LLM + temperature לכל סוכן | P3 | מודל יחיד, temperature נמוכה לדטרמיניזם |

**הנחות תשתית:** Supabase project זמין; חשבון Railway; `gh` מותקן ומאומת; מפתח LLM זמין כ-ENV. נאמת בתחילת P0.

---

## C. פאזה 0 — Repo + תשתית

**מטרה:** שלד פרויקט פורס-מ-קצה-לקצה (Hello World) עם DB, Auth ו-deploy.

**צעדים (כל אחד עם אימות):**
1. **(שלב קוד — הוראת המשתמש)** `git init` מקומי + יצירת **GitHub repo ציבורי** מקושר עם `gh repo create`.
   → לאמת: `git remote -v` מצביע ל-repo הציבורי; `gh repo view` מציג Public.
   → *לפני היצירה: לאשר שם repo + ש-`gh auth status` תקין (פעולה חיצונית/בלתי-הפיכה).*
2. מבנה תיקיות: `/frontend`, `/backend` בלבד (קוד). `SPEC.md`/`PLAN.md`/`README.md` בשורש.
   → לאמת: עץ התיקיות תואם את כלל "שתי תיקיות בלבד".
3. Backend Flask "health" endpoint (`GET /api/health` → 200).
   → לאמת: בדיקה אוטומטית עוברת; קריאה מקומית מחזירה 200.
4. Supabase: יצירת project, חיבור, migration ריק ראשון, RLS מופעל.
   → לאמת: חיבור DB מצליח מ-backend.
5. Supabase Auth ל-Admin (משתמש זרע אחד).
   → לאמת: login מחזיר session תקין.
6. Railway: שני שירותים (`backend`,`frontend`) + ENV vars.
   → לאמת: שני השירותים up; health endpoint נגיש ב-production.
7. Stitch: Design System בסיסי + `DESIGN.md` (צבעים/טיפוגרפיה/קומפוננטות, RTL).
   → לאמת: `DESIGN.md` קיים ומכסה את רכיבי ס'14.

**שער:** code-reviewer + security-reviewer (סריקת secrets) לפני commit ראשון; push דרך hook הסקירה.

---

## D. פאזה 1 — Admin core: Jobs + Job Blueprint (מקור-האמת)

**מטרה:** Admin יוצר משרה ו-Blueprint מגוּרסָה. **חייב להיות לפני ה-pipeline.**

**לבנות (מינימלי):** טבלאות `jobs`, `job_blueprints`, `job_blueprint_versions`, `reason_codes`; endpoints CRUD למשרות; יצירת/גרסת Blueprint; מסך Job Management + Blueprint Editor + Versions.

**ולידציות חובה (tests-first):** סכום משקלים=100%, ≥1 קריטריון, לכל שאלה rubric, `pass < strong`, ≥1 שאלת `shared` לכל ריאיון, שאלות קבועות לכל שלב, אי-שינוי גרסה קפואה.

**לאמת:**
- בדיקות: Blueprint לא-תקין נדחה (כל ולידציה = בדיקה אדומה→ירוקה).
- שמירת Blueprint יוצרת `version_no` חדש; הגרסה הקודמת נשמרת ולא-משתנה.
- E2E: Admin יוצר משרה→Blueprint→רואה אותו ב-UI.

**שער:** code-reviewer; כיסוי 80%+ על שכבת ה-Blueprint.

---

## E. פאזה 2 — Candidate intake + פרסור קו"ח

**מטרה:** מועמד בוחר משרה, מעלה קו"ח, נוצרים Candidate+Application.

**לבנות:** `candidates`, `applications`, `resumes`; Storage bucket פרטי; פרסור PDF/DOCX→טקסט; endpoints ציבוריים (`GET /jobs`, `POST /applications`, `GET /applications/{id}/state`); מסכי Job Listing + Application Form + Submitted.

**לאמת:**
- בדיקות: קובץ לא-תקין/חסר-consent נדחה; PDF ו-DOCX מחולצים נכון (fixtures).
- Application נקשר ל-`blueprint_version_id` הנוכחי; consent מתועד; סטטוס `Applied`.
- E2E: הגשה מלאה → מסך Submitted; הקובץ ב-Storage; טקסט ב-DB.

**שער:** security-reviewer (העלאת קבצים: סוג/גודל, URL חתום); code-reviewer.

---

## F. פאזה 3 — Crew #1 (סינון) + שלד Decision-engine + Candidate List/Detail

**מטרה:** שני סוכני סינון שווי-משקל מפיקים `Screening Report` מובנה.

**לבנות:** אינטגרציית CrewAI; שני סוכנים עם Shared Context; סכמת פלט-JSON אכופה; `screening_reports`, `agent_evaluations`, `rubric_scores`; hard-gate; Candidate List + Detail (קריאה).

**לאמת:**
- בדיקות: פלט סוכן תואם-סכמה (Score/Reasoning/Confidence/Quotes/Reason Codes); פלט לא-תואם נדחה/נשלח ל-retry.
- שני הסוכנים רצים עצמאית (אין דליפת פלט ביניהם).
- hard-gate: חובה-חסרה → דחייה אוטומטית כשהדגל פעיל.
- Audit: לכל קריאת-LLM נשמר prompt/model/params/input/output/duration.

**שער:** code-reviewer; בדיקת אנטי-Bias (הנחיות-מערכת אוסרות מאפיינים מוגנים — בדיקה שהפרומפט מכיל את האיסור).

---

## G. פאזה 4 — Interview engine + Crew #2 (ריאיון ראשון)

**מטרה:** ריאיון צ'אט עם 5 שאלות קבועות, 3 דק'/שאלה, והערכה ברובריקה.

**לבנות:** `interviews`, `interview_questions`, `interview_answers`, `interview_transcripts`; מכונת-מצב ריאיון; **טיימר נאכף server-side**; endpoints (`next-question`,`answers`,`timeout`); מסך Interview (מונה X/5, טיימר, מעבר אוטומטי, אין-חזרה); Crew #2 (2 HR, 2 Senior, 1 shared).

**לאמת:**
- בדיקות: תום 3 דק' → שאלה מסומנת `No Answer` (server-side, לא ניתן לעקיפה מהדפדפן); אין חזרה לשאלה קודמת; ≤5 שאלות.
- רענון דף משחזר מצב מהשרת.
- שאלה משותפת מנוקדת ע"י שני הסוכנים מזוויות שונות.
- מידע חלקי מסומן בדוח.

**שער:** code-reviewer; e2e-runner על זרימת הריאיון (כולל תרחיש timeout).

---

## H. פאזה 5 — Crew #3 + אגרגציה מלאה + פס החלטה + HITL #3

**מטרה:** ריאיון מנהלים, חישוב ציון סופי דטרמיניסטי, ופס החלטה (accept/reject/borderline).

**לבנות:** Crew #3 (2 Manager, 2 Executive, 1 shared); Decision-engine מלא (ס'7.6 ב-SPEC); `final_decisions`, `human_decisions`; Confidence=הסכמת-סוכנים; מסך Final Review (גבולי→הכרעה).

**לאמת:**
- בדיקות-יחידה ל-Decision-engine: קלטי-ציון ידועים → פס נכון; hard-gate גובר; Confidence מחושב נכון; `partial_info` מסומן.
- גבולי → סטטוס `Final Human Review Pending`; הכרעת Admin נשמרת ב-`human_decisions`.
- `Final Decision Report` כולל את כל ס'12 (ציונים לפי שלב/סוכן, Reason Codes, הסבר, Confidence, partial).

**שער:** code-reviewer; בדיקת קצה: ציון גבולי בדיוק על הסף.

---

## I. פאזה 6 — מחולל הודעות (טיוטות) + שליחה ע"י Admin + Audit מלא

**מטרה:** טיוטת הודעת קבלה/דחייה מקצועית; Admin מאשר ושולח.

**לבנות:** `candidate_messages`; מחולל הודעות (מבוסס Reason Codes ומידע מקצועי בלבד, ללא מאפיינים מוגנים/לוגיקה רגישה); endpoints טיוטה/שליחה; השלמת `audit_logs`/`system_events`.

**לאמת:**
- בדיקות: טיוטה נוצרת כ-`draft`; שליחה רק לאחר אישור Admin → `sent` מתועד.
- הודעת דחייה לא מכילה שפה מפלה/PII רגיש (בדיקת תוכן בסיסית).
- E2E מלא: הגשה → סשן רציף → החלטה → טיוטה → שליחה.

**שער:** security-reviewer (תוכן הודעות + audit); code-reviewer.

---

## J. פאזה 7 — הקשחה

**מטרה:** מוכנות production.

**לבנות/לאמת:** RLS על כל הטבלאות (בדיקות גישה); rate limiting; Error Monitoring (Sentry); Staging נפרד; הפרדת secrets לכל סביבה; סקירת ביצועים/timeouts ל-LLM.

**שער:** security-reviewer מלא; בדיקות-עומס בסיסיות; כיסוי כולל 80%+.

---

## K. סדר עבודה ותלויות

```
P0 (תשתית+repo) ──┬─> P1 (Blueprint = מקור-אמת) ──> P2 (intake) ──> P3 (Crew#1)
                  └─> Stitch DESIGN.md (במקביל)              └─> P4 (Crew#2) ──> P5 (Crew#3+החלטה) ──> P6 (הודעות) ──> P7 (הקשחה)
```
- **Supabase + Blueprint קודמים** — הכל תלוי בהם.
- Stitch Design System במקביל ל-P0/P1 (לא חוסם backend).
- כל Crew נבנה ומאומת (פלט-מובנה) לפני המעבר ל-Crew הבא.
- Railway deploy מוקדם (P0) ושוטף.

## L. Definition of Done (לכל פאזה)
בדיקות-יחידה+אינטגרציה ירוקות · כיסוי 80%+ · code-reviewer עבר · security-reviewer לפני commit · ללa console.log/secrets · Audit מלא לפעולות LLM · התואַם ל-Karpathy (מינימלי, כירורגי, מאומת).

---

## הצעד הבא
לאשר/לעדכן את `SPEC.md` ואת ההכרעות הפתוחות בסעיף B, ואז להתחיל **P0** (שם מתבצעים `git init` + יצירת ה-GitHub repo הציבורי, לאחר אישור שם ה-repo).
