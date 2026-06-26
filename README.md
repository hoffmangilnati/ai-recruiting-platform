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
