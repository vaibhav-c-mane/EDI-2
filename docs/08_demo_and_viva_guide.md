# 8. Demo Script and Viva Guide

## 8.1 Before the demo

```powershell
cd backend
.\venv\Scripts\Activate.ps1
python -m app.init_db --reset --seed      # fresh, known demo state
uvicorn app.main:app --reload --port 8000
# second window
cd frontend
npm run dev
```

## 8.2 Ten-minute demo

| Min | Show | Say |
|---|---|---|
| 0–1 | Dashboard | "Live numbers for 5 fictional hospitals, straight from PostgreSQL. Eight shortages were detected automatically from the data." |
| 1–3 | Patients → Register: age 80, Critical, SpO₂ 82 | "The backend scores priority as I type. 40 severity + 10 age + 15 oxygen = 65, which is High, but SpO₂ below 85% is a red flag, so it's Critical. Every point has a reason." |
| 3–4 | Beds → Lakeside → free ICU bed | "Only eligible patients are listed: same hospital, needs ICU, no bed yet. Allocation locks the rows and logs the history." Then try to allocate an occupied bed via /docs to show the 409. |
| 4–5 | Resource allocation → CityCare ventilator row | "Zero ventilators locally, so Allocate is hidden and the API refuses it. Find elsewhere takes us to coordination." |
| 5–7 | Coordination → Farida Begum | "Hillview ranks first at 91.0, above Sunrise at 90.5, even though Sunrise is closer, because Hillview's ICU is less loaded. Lakeside ranks last because it must keep a bed for its own waiting patient. Saving this never moves the patient." |
| 7–8 | Resources → restock oxygen at Green Valley by 20, then Alerts | "The oxygen alert resolved itself because the shortage is gone. Resolving the CityCare ICU alert manually is refused, because the shortage still exists." |
| 8–9 | Reports | "All report sections, CSV exports and print-to-PDF." |
| 9–10 | Prediction | "This is the Phase-2 prototype with clearly labelled demonstration values. The model will be trained in the End-Semester phase on the history this system records." |

## 8.3 Likely viva questions

**Why is the priority score rule-based and not ML?**
The mid-semester scope excludes model training. A rule-based score is also fully explainable,
which reviews of ML triage identify as a weakness of many models. It will serve as the baseline
to compare an ML model against.

**Is the score clinically valid?**
No. The inputs are chosen from the literature (severity, emergency, age, SpO₂, heart rate), but
the weights are my own and untested on real patients. It is for fictional demo data only.

**How do you stop two users taking the last ICU bed?**
Three layers. Pydantic validates the request. The service locks the bed row with
`SELECT … FOR UPDATE`, so the second request waits and then sees the bed is occupied. The
database has `UNIQUE(patient_id)` and a CHECK that an occupied bed has a patient.

**How can stock never go negative?**
The allocation checks availability under a row lock, and the column has
`CHECK (available_quantity >= 0)` and `CHECK (available_quantity <= total_quantity)`.

**How are duplicate alerts prevented?**
Each shortage has a stable key, and a partial unique index allows only one non-resolved alert per
key.

**Why did Hillview beat Sunrise in the ranking?**
The score weighs capacity 40%, proximity 30%, load 20% and transport 10%. Both have full capacity
score; Sunrise gains 0.5 on proximity but Hillview gains 1.0 on load (25% vs 30% ICU utilisation).

**Why not transfer patients automatically?**
Transfers depend on clinical stability, consent and the receiving team, which the system doesn't
know. The research treats transfers as decision support, so the system only recommends and
records the decision.

**What is the difference from the optimisation papers?**
They solve mathematical programmes over many patients using forecasts, at regional scale. This
project ranks options for one need at a time with a transparent formula. Optimisation is listed
as future scope.

**What will the ML model predict and how will you evaluate it?**
Daily general-bed demand, ICU demand, admissions and resource use, trained on stored history.
Candidates are a seasonal baseline, ARIMA, gradient boosting and possibly LSTM, evaluated with
MAE, RMSE and MAPE on held-out time periods.

**Why PostgreSQL and not MySQL or MongoDB?**
Strong constraint support (CHECK, partial unique indexes), row-level locking and relational
integrity, which the allocation guarantees depend on.

**What happens when a patient is discharged?**
In one transaction the bed is freed and logged, reusable equipment is returned to stock and
logged, the patient is marked Discharged, and alerts are re-evaluated.
