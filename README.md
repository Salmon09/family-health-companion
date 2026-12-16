# Family Health Companion (MVP)

A web app that helps a family understand medical reports and follow up on care:

1. **Report reader**: upload a discharge summary, lab report or prescription (PDF or photo). You get a plain-language summary with conditions, surgeries, medicines, follow-ups, questions to ask the doctor and warning signs.
2. **Diet plan**: a printable daily plan, chosen from reviewed templates by health condition (heart, BP, sugar, fracture recovery and so on), in English or semi-English (Marathi).
3. **Reminders and checklist**: follow-ups and medicines from each report become reminders automatically. You can also add your own, and overdue items are flagged.
4. **Nearby hospitals**: hospitals around your location from OpenStreetMap, with call and map links.

Safety: the app never diagnoses. Diet plans come from fixed templates, not AI. Every screen shows red-flag symptoms and the 108 emergency number.

## Screenshots

Shown with a synthetic demo patient (Synthea), not a real person.

| Report summary | Diet plan | Reminders |
|---|---|---|
| ![Report](docs/screenshots/1-report.png) | ![Diet plan](docs/screenshots/2-diet-plan.png) | ![Reminders](docs/screenshots/3-reminders.png) |

## Tech stack

- **Backend:** Python, FastAPI, SQLite, Pydantic
- **AI:** Claude (Anthropic API) vision + forced tool-calling for structured report extraction, with a keyword fallback when no key is set
- **Frontend:** React (Vite), printable CSS
- **Data:** Synthea synthetic patients (C-CDA), OpenStreetMap Overpass API for hospitals
- **Tests:** pytest (API flow, diet rules, AI path with a mocked client, demo seeding)

## Quick start on Windows

After the one-time setup below, double-click **`start.bat`**. It loads the demo patients, starts the server and opens the app at http://localhost:8000.

## Run it

Needs Python 3.11+ and Node 18+.

```bash
# 1. Backend
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env          # add ANTHROPIC_API_KEY to read photos and scanned PDFs
uvicorn app.main:app --reload --port 8000

# 2. Frontend (new terminal)
cd frontend
npm install
npm run dev                   # open http://localhost:5173
```

**Single-URL mode:** run `npm run build` in `frontend`, then start only the backend and open http://localhost:8000.

### AI mode vs offline mode
- **AI mode** (`ANTHROPIC_API_KEY` set): Claude reads PDFs and photos, including scanned discharge summaries, and returns a structured summary through tool calling.
- **Offline mode** (no key): only PDFs that contain text work. Keyword rules pick out conditions and follow-up lines. This is good for demos and testing.

## Demo data (synthetic patients)

The app ships with 30 demo patients built from the [Synthea](https://synthetichealth.github.io/synthea/) sample dataset (Nov 2021, C-CDA). These are computer-generated people, not real patients. They cover heart disease, high BP, diabetes, kidney disease and fractures.

```bash
cd backend
python -m app.seed_demo          # add the demo patients
python -m app.seed_demo --clear  # remove them
```

To rebuild the demo file from the full Synthea download: `python scripts/build_demo_data.py <folder of .xml files> 30`.

## Project layout

```
backend/
  app/main.py         FastAPI routes
  app/extract.py      report -> structured summary (Claude vision, or offline rules)
  app/conditions.py   diagnosis keywords -> diet tags
  app/diet.py         diet plan templates (English and semi-English)
  app/safety.py       red flags, disclaimer, 108
  app/hospitals.py    OpenStreetMap Overpass search
  app/db.py           SQLite
  tests/              pytest (run: cd backend && pytest)
frontend/
  src/App.jsx         UI: family, report, diet plan, reminders, hospitals
  src/api.js          API client
```

## API

| Method | Path | Purpose |
|---|---|---|
| GET | /api/health | Status, and whether AI mode is on |
| GET/POST | /api/members | List or add family members |
| PUT/DELETE | /api/members/{id} | Update conditions or diet type, or remove a member |
| POST | /api/members/{id}/reports | Upload a report (multipart `file`) |
| GET | /api/members/{id}/reports | Past report summaries |
| GET | /api/members/{id}/diet?language=semi_english | Diet plan |
| GET/POST | /api/reminders | List (`?member_id=`) or add reminders |
| PATCH/DELETE | /api/reminders/{id} | Mark done (`?done=true`) or delete |
| GET | /api/hospitals?lat=&lon=&radius_km=&specialty= | Nearby hospitals |

## Next steps
- Login and per-family accounts (this MVP has one shared family and no auth, so run it locally only)
- WhatsApp or SMS reminders, and push notifications
- Marathi (Devanagari) and Hindi diet plans, plus voice for elderly users
- Food-photo logging against the diet plan
- Encrypt stored reports, add explicit consent and data deletion (DPDP Act 2023) before any public launch
- A doctor or dietitian review of the diet templates
