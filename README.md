# AI Recruiting Platform

מערכת גיוס מבוססת AI שמנהלת מועמד מקצה-לקצה: קליטה, סינון קו"ח, שני ריאיוני-AI מובְנים, נקודות החלטה אנושיות, החלטה סופית ודיוור. ראו `SPEC.md` (אפיון מלא) ו-`PLAN.md` (תוכנית יישום).

## מבנה
```
/backend    — Python + Flask (API, CrewAI orchestration, decision engine)
/frontend   — HTML + CSS + JavaScript (וניל, RTL, אזורי Candidate ו-Admin)
SPEC.md     — אפיון מלא
PLAN.md     — תוכנית יישום (Karpathy + TDD)
```
> כלל קשיח: קוד Frontend ו-Backend בתיקיות נפרדות בלבד.

## סטאק
Python + Flask · HTML/CSS/JS · Supabase/PostgreSQL · CrewAI · Railway · Stitch MCP.

## הרצה מקומית (Backend)
```bash
cd backend
python -m venv .venv
.venv/Scripts/activate        # Windows
pip install -r requirements.txt
cp .env.example .env          # מלאו ערכים
python run.py                 # http://localhost:5000/api/health
pytest                        # בדיקות
```

## הרצה מקומית (Frontend)
שרת סטטי כלשהו על `/frontend` (למשל `python -m http.server` מתוך התיקייה).

## ענפים וסביבות (Railway)
| ענף | סביבה | Services |
|-----|-------|----------|
| `main` | production | frontend + backend |
| `dev`  | staging | frontend + backend |

פיתוח על `dev` → staging; מיזוג ל-`main` → production. Secrets/ENV נפרדים לכל סביבה (לעולם לא ב-repo).

### Railway CLI runbook (לא בוצע — לעיון/הרצה ידנית בלבד)

הפרויקט מוכן ל-deploy (`backend/railway.json`, `frontend/railway.json`, `backend/wsgi.py` + `gunicorn`,
`frontend/start.sh` + `env.js`), אך אף פקודת `railway` לא הורצה. כשתרצו לבצע בפועל:

```bash
railway login
railway init                                  # פרויקט חדש
railway environment new staging               # בנוסף ל-production הקיים כברירת מחדל

# לכל אחד מ-4 ה-services (backend/frontend × production/staging):
railway service create backend                # root: /backend, branch: main (prod) / dev (staging)
railway service create frontend                # root: /frontend, branch: main (prod) / dev (staging)

# ENV לכל service (ראו backend/.env.example לרשימה המלאה):
railway variables set --service backend --environment production \
  APP_ENV=production SECRET_KEY=<secret> ALLOWED_ORIGINS=<frontend-prod-url> \
  DATABASE_URL=<...> SUPABASE_URL=<...> SUPABASE_SERVICE_KEY=<...> SUPABASE_ANON_KEY=<...> \
  LLM_API_KEY=<...> LLM_MODEL=claude-sonnet-4-6 STORAGE_BUCKET=resumes \
  ADMIN_API_TOKEN=<...> RATELIMIT_ENABLED=1 SENTRY_DSN=<...>
railway variables set --service frontend --environment production \
  BACKEND_PUBLIC_URL=<backend-prod-url>
# חזרו על שני אלה עבור --environment staging עם ערכים/URLs מתאימים.

railway up                                     # deploy בפועל — לא הורץ כאן
```
