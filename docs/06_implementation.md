# 6. Implementation

All logic described here lives in `backend/app/services/`. Every figure in the worked examples
comes from the seeded demo data, so it can be reproduced live during the demonstration.

## 6.1 Patient priority scoring (`services/priority.py`)

A transparent additive score from 0 to 100. Each component that awards points also stores a
written reason, which the UI shows.

| Component | Rule | Max points |
|---|---|---|
| Severity | Critical 40, Severe 30, Moderate 18, Mild 8 | 40 |
| Emergency arrival | +15 if the patient arrived as an emergency | 15 |
| Age risk | ≥75: 10, 65–74: 7, under 5: 8, 5–12: 4 | 10 |
| Waiting time | +1 per 20 minutes waited, capped | 15 |
| Oxygen saturation | SpO₂ < 90%: 15; 90–93%: 8 | 15 |
| Heart rate | > 130 or < 40: 5; 111–130 or 40–50: 3 | 5 |

**Levels:** ≥ 70 Critical · 50–69 High · 30–49 Medium · < 30 Low.

**Red-flag overrides** (applied after the total, so one dangerous sign is never averaged away):
SpO₂ below 85% raises the level to Critical; Critical severity guarantees at least High.

The score is recalculated on every create/update, and `POST /api/patients/priority-preview`
computes it without saving, which powers the live preview in the patient form.

### Worked examples (from the seed data / reproducible in the form)

| Patient | Inputs | Points | Result |
|---|---|---|---|
| Farida Begum (PT-0006) | 63 y, Critical, emergency, waited 95 min, SpO₂ 84%, HR 124 | 40 + 15 + 4 + 15 + 3 | **77, Critical** |
| Kiran Jadhav (PT-0007) | 34 y, Critical, emergency, waited 70 min, SpO₂ 90%, HR 138 | 40 + 15 + 3 + 8 + 5 | **71, Critical** |
| Snehal Kale (PT-0010) | 22 y, Moderate, not emergency, waited 30 min, SpO₂ 98%, HR 84 | 18 + 1 | **19, Low** |
| New patient (try it) | 80 y, Critical, not emergency, SpO₂ 82% | 40 + 10 + 15 = 65 → High | **65, Critical** via SpO₂ override |

## 6.2 Bed allocation (`services/bed_service.py`)

`allocate_bed` locks the bed and patient rows (`SELECT … FOR UPDATE`) and refuses the allocation,
with a specific message, if:

1. the bed is occupied or under maintenance,
2. the patient does not exist or is discharged,
3. the patient belongs to a different hospital (the message points to Coordination),
4. the patient already holds a bed,
5. the patient needs no bed, or needs a different bed type.

On success it marks the bed Occupied, admits the patient, writes a `bed_allocation_logs` row,
re-runs shortage detection and commits, all in one transaction.

`release_bed` either returns the patient to *Waiting* or discharges them. Discharge also returns
reusable equipment to stock. The Beds page only lists **eligible** patients for a free bed,
ordered by priority score and then waiting time.

## 6.3 Resource requirements and allocation (`services/resource_service.py`)

- A patient can have several requirements (one row per resource type).
- **Allocate** takes the quantity from the stock of the *patient's own hospital*. It is refused if
  the hospital doesn't stock the item, if the request exceeds the outstanding requirement, or if
  it exceeds available stock (message: *"Insufficient Ventilator: requested 1, only 0 units
  available…"*).
- **Release** is allowed only for reusable items (ventilators, monitors, pumps, wheelchairs,
  defibrillators); consumables (blood, oxygen cylinders) cannot be returned.
- **Edit stock** refuses totals that would hide equipment currently allocated to patients.
- Every allocate/release is written to `resource_allocations` (history is never edited).
- Requirement status is derived: Pending (0 allocated) → Partially Allocated → Fulfilled.

## 6.4 Shortage detection (`services/shortage_service.py`)

Rules run over live aggregates computed with `GROUP BY` queries (`services/capacity.py`).
Thresholds are in `app/constants.py`.

| Shortage | Critical when | Warning when |
|---|---|---|
| ICU beds | 0 ICU beds free, or waiting ICU patients > free ICU beds | ≤ 15% of in-service ICU beds free |
| General beds | 0 free, or waiting general patients > free general beds | ≤ 10% free |
| Doctors | 0 available, or available < half of required | available < required, where required = max(2, ⌈active patients ÷ 8⌉) |
| Nurses | 0 available, or available < half of required | available < required, where required = max(3, ⌈active patients ÷ 4⌉) |
| Ambulances | none available at a hospital that has ambulances | — |
| Each resource | 0 available, or pending patient demand > available | available ≤ threshold |

**Seeded result (8 shortages):** CityCare: ICU (Critical) and Ventilator out of stock
(Critical); Green Valley: general beds (Critical) and oxygen low (Warning); Lakeside: doctors
(Warning), nurses (Critical), no ambulance (Critical) and O-negative blood demand exceeding stock
(Critical).

## 6.5 Alert lifecycle (`services/alert_service.py`)

Each shortage has a stable key such as `ICU_SHORTAGE:1`. `sync_alerts` runs inside every
state-changing transaction.

```mermaid
stateDiagram-v2
    [*] --> Active: shortage detected (new key)
    Active --> Acknowledged: admin acknowledges
    Acknowledged --> Active: shortage escalates (Warning → Critical)
    Active --> Resolved: shortage no longer detected (automatic)
    Acknowledged --> Resolved: shortage no longer detected (automatic)
    Active --> Resolved: admin resolves (only if condition has cleared, or manual alert)
    Resolved --> [*]
```

- A partial unique index guarantees at most one open alert per key, so there are no duplicates.
- Manually resolving an automatic alert whose shortage **still exists** is rejected with an
  explanation, because the data would immediately contradict it. The shortage has to be fixed
  (restock, release, change a status); the alert then resolves itself.
- Administrators can also raise manual alerts, which they can resolve freely.

## 6.6 Multi-hospital coordination (`services/coordination_service.py`)

For each unmet need where the patient's hospital has a **local shortage**, every other hospital is
evaluated:

- **spare** = available − reserved for that hospital's own waiting patients (hospitals with
  spare < needed quantity are excluded)
- **capacity** = min(1, spare ÷ (3 × quantity needed))
- **proximity** = max(0, 1 − distance_km ÷ 50), with haversine distance from coordinates
- **load** = 1 − utilisation of that bed/resource type at the target
- **transport** = 1 if the source has a free ambulance, 0.5 if only the target does, else 0

**score = 100 × (0.40·capacity + 0.30·proximity + 0.20·load + 0.10·transport)**

Each candidate carries its score breakdown and written reasons (spare capacity, distance,
utilisation, ambulance availability, staff on duty, and a caution if supplying would push the
target below its own threshold). Saved recommendations re-rank on the server, so stored scores
always reflect live data. Accepting records the decision; **no patient or resource is moved**.

### Worked example: ICU bed for Farida Begum (CityCare, 0 ICU beds free)

CityCare has 2 free ambulances, so transport = 1.0 for every candidate.

| Rank | Hospital | Distance | Free / reserved / spare | ICU utilisation | Capacity + proximity + load + transport | Score |
|---|---|---|---|---|---|---|
| 1 | Hillview Trauma & Emergency Centre | 6.7 km | 6 / 0 / 6 | 25% | 40 + 26.0 + 15 + 10 | **91.0** |
| 2 | Sunrise Multispeciality | 5.9 km | 7 / 0 / 7 | 30% | 40 + 26.5 + 14 + 10 | **90.5** |
| 3 | Green Valley Community | 10.9 km | 3 / 0 / 3 | 25% | 40 + 23.5 + 15 + 10 | **88.5** |
| 4 | Lakeside District | 15.2 km | 2 / 1 / 1 | 50% | 13.3 + 20.9 + 10 + 10 | **54.2** |

Sunrise is closer and has more free beds, but Hillview ranks first because its ICU is less
loaded. Lakeside ranks last because one of its two free beds is already needed by its own waiting
patient.

## 6.7 Data consistency: three layers of protection

| Layer | Example |
|---|---|
| 1. Request validation (Pydantic) | `quantity` must be > 0; `age` 0–120; `status` must be an allowed value; available ≤ total on create |
| 2. Service rules under row locks | Bed and stock rows are locked with `SELECT … FOR UPDATE` before checking and changing them, so two simultaneous requests cannot both take the last ICU bed |
| 3. Database constraints | CHECK, UNIQUE, FK and the partial unique index (see [04_database_design.md](04_database_design.md)); a violation is rolled back and reported as HTTP 409 |

Each operation, including its history row and alert update, is a **single transaction**: it
either fully succeeds or leaves the database unchanged.

## 6.8 Seed data design (`backend/app/seed_data.py`, `seed.py`)

5 hospitals, 47 patients, 22 doctors, 34 nurses, 12 ambulances, 107 beds, 40 stock rows and 32
requirements. All fictional. Bed allocations, resource allocations and two discharges are
performed **through the real service functions**, so the history, stock levels and alerts come
from the business logic itself.

| Hospital | Designed scenario |
|---|---|
| CityCare General | ICU full (5 occupied, 1 under maintenance) with 2 ICU patients waiting; ventilators exhausted |
| Sunrise Multispeciality | 7 free ICU beds and spare ventilators |
| Green Valley Community | No free general beds (8 occupied, 2 maintenance, 2 waiting); oxygen below threshold |
| Lakeside District | Limited doctors and nurses; no ambulance free; O-negative blood demand exceeds stock |
| Hillview Trauma & Emergency | Good capacity; free ambulances |

## 6.9 API

About 60 REST endpoints grouped by module. The interactive documentation at
http://localhost:8000/docs lists every endpoint with its request/response schema and lets you
try it. A summary table is in the root `README.md`.

## 6.10 Frontend

Thirteen pages share a layout (sidebar with a live open-alert counter and backend status),
reusable components (data table, modal, confirmation dialog, badges) and two hooks: `useApi`
(loading and error states, ignoring stale responses when filters change quickly) and `useAction`
(busy state, success and error toasts, and a refresh of the alert counter after each write).
Visual rule: red, orange, amber and green are used only for triage priority and status. Each
patient row carries a coloured left edge by priority level, like a triage tag.

## 6.11 Testing and verification

| What | How | Where |
|---|---|---|
| Backend smoke and integrity tests | 27 automated checks against the running API, including rejected operations (occupied bed, invalid patient/hospital, negative stock, over-allocation) | `backend/scripts/verify_backend.py` |
| Database consistency | SQL checks that must return zero rows | `database/verification_queries.sql` |
| Seed data consistency | Checked that every planned bed exists, no stock goes negative, and each scenario produces its intended shortage | during development |
| Frontend | Production-style bundle build; every page and 12 key interactions rendered in a headless browser against mock responses shaped like the API, with zero runtime errors | during development |
| End-to-end | 12-step manual click-through with expected results | root `README.md`, section 6 |
