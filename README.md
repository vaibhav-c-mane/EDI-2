# AI-Based Predictive Healthcare Resource Allocation and Demand Forecasting System

EDI Project (End-Semester, AY 2026-27) — "HRA". React + FastAPI + PostgreSQL. Runs locally on
Windows 11 and online (Neon + Render + Vercel).

A web system for a network of hospitals that:

- ranks patients with an explainable 0-100 **priority score** (a reason for every point; waiting time counts up live);
- allocates **beds and medical resources** without double-booking or negative stock;
- detects **shortages** and raises alerts automatically;
- recommends **other hospitals** (capacity, distance, load, transport, and a 2-day forecast look-ahead for
  "boomerang" risk) and, after staff confirm, **carries out the transfer**: frees the old bed, allocates a
  bed at the target and dispatches a free ambulance;
- **forecasts demand** 1-7 days ahead with a censoring-aware model trained on real hospital data, with a
  calibrated probability of shortage;
- has login with roles (admin / staff / viewer), an admin **Users** page, change password, a lock after
  5 wrong passwords, and a **who-did-what activity log**.

The five research gaps and their results are in [docs/09_research_gaps_results.md](docs/09_research_gaps_results.md).
Demo hospitals, patients and staff are **fictional**; the forecasting model is trained on real public
data (Italian Civil Protection, CC-BY-4.0).

---

## Project structure

```
healthcare-resource-allocation/
├── backend/
│   ├── app/
│   │   ├── main.py              FastAPI app, CORS, error handlers
│   │   ├── config.py            reads the project-root .env
│   │   ├── database.py          SQLAlchemy engine/session
│   │   ├── constants.py         allowed values, resource catalogue, shortage thresholds
│   │   ├── models/              ORM tables (PK/FK/CHECK/UNIQUE)
│   │   ├── schemas/             Pydantic request/response validation
│   │   ├── services/            business logic (priority, allocation, shortages, alerts,
│   │   │                        coordination, dashboard, reports, prediction demo)
│   │   ├── routers/             REST endpoints, one file per module
│   │   ├── seed_data.py         fictional demo data
│   │   ├── seed.py              seeds THROUGH the real services
│   │   └── init_db.py           create / reset / seed command
│   ├── scripts/verify_backend.py automated API verification
│   └── requirements.txt
├── database/
│   ├── create_database.sql      creates user + database
│   ├── schema.sql               reference DDL (same schema the ORM creates)
│   └── verification_queries.sql SQL checks for the viva
├── frontend/
│   ├── src/
│   │   ├── api/                 Axios client + one function per endpoint
│   │   ├── context/             toasts, shared options/hospitals/alert counts
│   │   ├── hooks/               useApi (loading/error), useAction (writes + toasts)
│   │   ├── components/          layout, top bar, tables, modals, badges, patient form
│   │   ├── pages/               one file per module (16 pages)
│   │   ├── styles/global.css    design tokens and all styles
│   │   └── utils/               formatting and chart colours
│   ├── index.html
│   ├── vite.config.js           reads the project-root .env (envDir: '..')
│   └── package.json
├── docs/                        project report chapters, research mapping, diagrams (PNG)
├── .env.example
├── .gitignore
└── README.md
```

---

## Prerequisites (Windows 11)

| Tool | Version | Check |
|---|---|---|
| Python | 3.11 or 3.12 (3.10+ required) | `python --version` |
| PostgreSQL | 14, 15, 16 or 17 | `psql --version` |
| Node.js | 18 or newer (LTS) | `node --version` |
| VS Code | any | — |

If `psql` is "not recognized", add PostgreSQL's `bin` folder to PATH for the current
PowerShell window (change `16` to your version):

```powershell
$env:Path += ";C:\Program Files\PostgreSQL\16\bin"
```

---

## 1. PostgreSQL database setup

Make sure the PostgreSQL service is running (Windows key → *Services* →
`postgresql-x64-16` → Running). Then, in PowerShell **at the project root**:

```powershell
psql -U postgres -f database/create_database.sql
```

Enter the `postgres` password you chose while installing PostgreSQL. This creates:

- user `healthcare_user` / password `healthcare_pass`
- database `healthcare_db` owned by that user

(Messages like *role already exists* on a second run are harmless.)

## 2. Environment variables

At the project root:

```powershell
Copy-Item .env.example .env
```

Default contents (edit only if you changed the user/password/port):

```
DATABASE_URL=postgresql+psycopg2://healthcare_user:healthcare_pass@localhost:5432/healthcare_db
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
VITE_API_BASE_URL=http://localhost:8000/api
```

## 3. Backend installation and run

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m app.init_db --reset --seed
uvicorn app.main:app --reload --port 8000
```

If activation fails with *running scripts is disabled*, run this once and retry:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

Expected output of `init_db`:

```
Creating tables ...
Seeding fictional demo data ...
  hospitals        5
  beds             107
  doctors          22
  nurses           34
  ambulances       12
  patients         47
  requirements     32
  alerts_created   8
Done.
```

`--reset` drops and recreates all tables, so you can use it any time to restore the demo data.

## 4. Local URLs

| What | URL |
|---|---|
| Backend API | http://localhost:8000 |
| Interactive API docs (Swagger) | http://localhost:8000/docs |
| Health check | http://localhost:8000/api/health |
| Frontend | http://localhost:5173 |

## 5. Frontend installation and run

Open a **second** PowerShell window (keep uvicorn running in the first):

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. `npm install` downloads the packages once (React, React Router,
Axios, Recharts, Lucide icons, IBM Plex Sans font); after that everything runs offline.
The frontend reads `VITE_API_BASE_URL` from the project-root `.env`.

If PowerShell blocks `npm` with *running scripts is disabled*, use `npm.cmd install` and
`npm.cmd run dev`, or run the `Set-ExecutionPolicy` command shown above once.

## 6. Verification

Keep uvicorn running. Open a **second** PowerShell window:

```powershell
cd backend
.\venv\Scripts\Activate.ps1
python scripts/verify_backend.py      # asks for the admin password (or set HRA_PASSWORD)
```

Expected ending: `Result: 29 passed, 0 failed` (exact count may vary slightly).
The script only reads data or attempts operations that must be **rejected**
(occupied bed, invalid patient/hospital, negative stock, over-allocation), so your data is unchanged.

### Frontend click-through (about 5 minutes)

| Step | Expected result |
|---|---|
| Open the Dashboard | Greeting with live counts, hero card, KPI cards, admission trend, hospital performance, critical alerts, 7-day shortage outlook, network charts |
| Patients → Register patient, enter age 80, severity Critical, SpO₂ 82 | Priority preview updates live to Critical with reasons; saving shows a success message and the patient appears at the top |
| Patients → View on any patient | Score, level and a reason for every point |
| Beds → pick *Lakeside District* → click a free ICU bed | Only eligible patients are listed (Anil Sawant); allocate works and the tile turns *Occupied* |
| Beds → click an occupied bed → Release bed → tick discharge → Confirm | Tile turns *Available*; *Show history* lists the allocation and the release |
| Resource allocation → a Ventilator row for CityCare | *Available at hospital* is 0 in red; *Allocate* is hidden; *Find elsewhere* opens coordination |
| Hospital coordination → first patient (Farida Begum, CityCare) | Other hospitals ranked for an ICU bed and a ventilator, each with score breakdown and reasons; *Save recommendation* adds a row below |
| Medical resources → Restock *Oxygen Cylinder* at Green Valley by 20 | Stock becomes *Adequate*; on *Shortages & alerts* that alert is now *Resolved* automatically |
| Shortages & alerts → Resolve on an ICU alert | Rejected with an explanation (the shortage still exists); *Acknowledge* works |
| Doctors & nurses → Nurses → set a Lakeside nurse to *Available* | The Lakeside nurse-shortage alert changes from Critical to Warning |
| Reports → CSV buttons | Each downloads a `.csv` file; *Print report* gives a printable page |
| Beds → Live suggestions → *Transfer* on a patient with no free bed | Patient moves to the suggested hospital, gets a bed there and an ambulance is dispatched; filter Beds to the target hospital to see *Incoming* rows |
| Demand forecast | Live 7-day forecast of the app's own hospitals with shortage probability; switch to the real Italian regions |
| Account menu → Users (admin) | Add a user, reset a password; *Recent activity* lists who changed what |

To restore the original demo data at any time: `python -m app.init_db --reset --seed` (in `backend/`).

Direct database check (optional):

```powershell
psql -U healthcare_user -d healthcare_db -f database/verification_queries.sql
```

The consistency queries in section 6 of that file must return zero rows.

---

## Automated tests

24+ backend tests (priority score, login and roles, password change/reset and lock, double booking,
shortage scan, suggestions, transfers, activity log) run on a separate throw-away database, and GitHub
Actions runs them plus the frontend build on every push (`.github/workflows/tests.yml`).

```powershell
psql -U postgres -c "CREATE DATABASE healthcare_test OWNER healthcare_user"
cd backend
pip install -r requirements-dev.txt
python -m pytest
```

The tests refuse to run on a database whose name does not contain `test`, so they never touch real data.

## Documentation

The project report is in [`docs/`](docs/README.md):

| Chapter | File |
|---|---|
| Problem statement, objectives | [docs/01_introduction.md](docs/01_introduction.md) |
| Existing system, proposed system, features | [docs/02_system_analysis.md](docs/02_system_analysis.md) |
| Architecture | [docs/03_architecture.md](docs/03_architecture.md) |
| Database / ER description | [docs/04_database_design.md](docs/04_database_design.md) |
| Research background, research gap | [docs/05_research_background.md](docs/05_research_background.md) |
| Research mapping | [docs/research_mapping.md](docs/research_mapping.md) |
| Implementation (algorithms, worked examples, testing) | [docs/06_implementation.md](docs/06_implementation.md) |
| Mid-sem scope, limitations, future scope | [docs/07_scope_limitations_future.md](docs/07_scope_limitations_future.md) |
| Demo script and viva questions | [docs/08_demo_and_viva_guide.md](docs/08_demo_and_viva_guide.md) |
| References | [docs/references.md](docs/references.md) |

## Seeded demonstration scenarios

| Hospital | Scenario demonstrated |
|---|---|
| CityCare General | ICU full (5 occupied + 1 maintenance), 2 ICU patients waiting, ventilators exhausted |
| Sunrise Multispeciality | 7 free ICU beds and spare ventilators → recommended transfer target |
| Green Valley Community | No free general beds (2 waiting), oxygen cylinders below threshold |
| Lakeside District | Limited doctors and nurses, no ambulance available, O-negative blood short |
| Hillview Trauma Centre | Good capacity, available ambulances |

## API overview (full detail at /docs)

| Module | Main endpoints |
|---|---|
| Dashboard | `GET /api/dashboard/summary` |
| Hospitals | `GET/POST /api/hospitals`, `PUT /api/hospitals/{id}`, `GET /api/hospitals/{id}/overview`, `GET /api/hospitals/capacity` |
| Patients | `GET/POST /api/patients` (search/filter/sort), `PUT /api/patients/{id}`, `POST /api/patients/{id}/discharge`, `POST /api/patients/priority-preview` |
| Beds | `GET/POST /api/beds`, `POST /api/beds/{id}/allocate`, `POST /api/beds/{id}/release`, `PATCH /api/beds/{id}/status`, `GET /api/beds/{id}/eligible-patients`, `GET /api/beds/history` |
| Staff | `/api/doctors`, `/api/nurses` (CRUD + `PATCH …/{id}/status`) |
| Ambulances | `/api/ambulances` (CRUD + `PATCH …/{id}/status`) |
| Resources | `GET/POST /api/resources`, `PUT /api/resources/{id}`, `POST /api/resources/{id}/restock` |
| Requirements & allocation | `GET/POST /api/requirements`, `POST /api/requirements/{id}/allocate`, `POST /api/requirements/{id}/release`, `GET /api/allocations` |
| Shortages & alerts | `GET /api/shortages`, `GET/POST /api/alerts`, `POST /api/alerts/scan`, `POST /api/alerts/{id}/acknowledge`, `POST /api/alerts/{id}/resolve` |
| Coordination | `GET /api/coordination/patients-needing-support`, `GET /api/coordination/patients/{id}`, `GET /api/coordination/search`, `GET/POST /api/coordination/recommendations`, `PATCH /api/coordination/recommendations/{id}` |
| Reports | `GET /api/reports/summary`, `GET /api/reports/export/{dataset}` (CSV) |
| Prediction (End-Semester) | `GET /api/prediction` — 7-day demand forecast from the trained model; `GET /api/prediction/research` — research results |

## Troubleshooting

| Problem | Fix |
|---|---|
| `password authentication failed for user "healthcare_user"` | Re-run step 1, or fix the password in `.env` |
| `connection refused` / 503 from API | Start the PostgreSQL Windows service |
| `relation "hospitals" does not exist` | Run `python -m app.init_db --reset --seed` from `backend/` |
| `ModuleNotFoundError: app` | Run commands from inside the `backend/` folder |
| Port 8000 busy | `uvicorn app.main:app --reload --port 8001` and update `VITE_API_BASE_URL` |
| Frontend shows *Backend not reachable* | Start uvicorn; check `VITE_API_BASE_URL` in `.env`, then restart `npm run dev` |
| CORS error in browser console | Use http://localhost:5173 exactly (it is listed in `CORS_ORIGINS`) |
| `Port 5173 is already in use` | Close the other Vite window, or change `server.port` in `vite.config.js` and add the new origin to `CORS_ORIGINS` |
| `'npm' is not recognized` | Install Node.js LTS from nodejs.org and reopen PowerShell |


## End-Semester (Phase 2): research gaps and trained model

The Prediction Module now serves a trained **censoring-aware demand model**, and five research gaps
are implemented and evaluated in [`research/`](research). See
[docs/09_research_gaps_results.md](docs/09_research_gaps_results.md) for methods and results.

```bash
cd backend && pip install -r requirements.txt     # adds numpy, pandas, scikit-learn, lightgbm, pulp
cd .. && python research/run_all.py               # retrains the model and regenerates all results (~1 min)
```

New pages: **Demand forecast** (`/prediction`) and **Research results** (`/research`).
`/api/prediction` reads the history from the CSV dataset, so it works even before PostgreSQL is seeded.
All results are simulation findings on synthetic data.

## Login (End-Semester)

Every API route now requires a login. `python -m app.init_db --reset --seed` creates the first admin
from `ADMIN_USERNAME` / `ADMIN_PASSWORD` in `.env` (defaults `admin` / `admin123` for local demos;
change them, and set a long random `SECRET_KEY`, before deploying). Roles: **admin** (also manages
users on the **Users** page), **staff** (read and change data), **viewer** (read only). Every user can
change their own password from the account menu; 5 wrong passwords lock that username on that device
for 15 minutes.
Set `AUTH_ENABLED=false` only for local debugging.

## Real-data model

`data/real_italy_regional_hospital_daily.csv` holds official daily hospital occupancy of 21 Italian
regions (Protezione Civile, CC-BY-4.0). `python research/real_data_censored_forecast.py` trains and
evaluates the censoring-aware model on it (forward-chaining, ~4 minutes); the Demand forecast page
shows its forecasts by default. Results: `docs/09_research_gaps_results.md`, section 9.6.
