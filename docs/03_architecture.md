# 3. System Architecture

## 3.1 Overview

The system is a three-tier web application that runs entirely on one machine.

```mermaid
flowchart LR
    U[Administrator<br/>web browser] -->|HTTP :5173| FE

    subgraph FE[Presentation tier: React + Vite]
        P[Pages<br/>13 modules] --> H[Hooks<br/>useApi / useAction]
        H --> A[API layer<br/>Axios]
    end

    A -->|REST / JSON :8000| R

    subgraph BE[Application tier: FastAPI]
        R[Routers<br/>one per module] --> V[Pydantic schemas<br/>request validation]
        R --> S[Service layer<br/>business rules]
        S --> PR[Priority scoring]
        S --> AL[Bed and resource<br/>allocation]
        S --> SH[Shortage detection<br/>and alert sync]
        S --> CO[Coordination<br/>ranking]
        S --> RP[Reports / CSV]
        S --> O[SQLAlchemy ORM]
    end

    O -->|psycopg2 :5432| DB[(PostgreSQL<br/>12 tables with<br/>PK/FK/CHECK/UNIQUE)]
```

| Tier | Technology | Responsibility |
|---|---|---|
| Presentation | React 18, React Router, Axios, Recharts, Vite | Pages, forms, tables, charts; loading/error/success states; confirmation dialogs |
| Application | FastAPI, Pydantic v2, SQLAlchemy 2 | REST API, validation, business rules, transactions, error mapping |
| Data | PostgreSQL | Persistent storage; integrity constraints as the final safety net |

## 3.2 Backend layering

Each backend layer has one job, which keeps the code testable and easy to explain.

| Layer | Folder | Role |
|---|---|---|
| Routers | `app/routers/` | HTTP endpoints; convert requests/responses; no business logic |
| Schemas | `app/schemas/` | Pydantic models: allowed values, ranges, required fields |
| Services | `app/services/` | All business rules: priority, allocation, shortages, alerts, coordination, reports |
| Models | `app/models/` | SQLAlchemy tables, relationships and constraints |
| Constants | `app/constants.py` | Single source of truth for allowed values and thresholds, used by DB constraints, validation and frontend dropdowns |

Errors raised by services (`ServiceError`) become JSON responses with the correct status code
(400 invalid input, 404 not found, 409 conflict). Database constraint violations become 409, and
an unreachable database becomes 503 with a clear message.

## 3.3 Request flow: allocating a bed

```mermaid
sequenceDiagram
    actor Admin
    participant UI as React (Beds page)
    participant API as FastAPI router
    participant SVC as bed_service
    participant AL as alert_service
    participant DB as PostgreSQL

    Admin->>UI: Click free bed, choose patient, "Allocate bed"
    UI->>API: POST /api/beds/{id}/allocate {patient_id}
    API->>SVC: allocate_bed()
    SVC->>DB: SELECT bed ... FOR UPDATE (row lock)
    SVC->>DB: SELECT patient ... FOR UPDATE
    SVC->>SVC: Checks: bed free, patient valid, same hospital,<br/>no existing bed, bed type matches
    SVC->>DB: UPDATE bed (Occupied), UPDATE patient (Admitted),<br/>INSERT bed_allocation_logs
    SVC->>AL: sync_alerts() on the new state
    AL->>DB: detect shortages, INSERT/UPDATE alerts
    SVC->>DB: COMMIT (one transaction)
    API-->>UI: 200 + updated bed
    UI-->>Admin: Success message, tile turns Occupied
```

If any check fails, nothing is written and the user sees the exact reason, for example
*"Bed ICU-02 is already occupied by patient PT-0003."*

## 3.4 Frontend structure

| Folder | Contents |
|---|---|
| `src/api/` | Axios client, error-message extraction, one function per endpoint |
| `src/context/` | Toast notifications; shared dropdown options, hospital list, open-alert count, backend status |
| `src/hooks/` | `useApi` (loading/error/stale-response handling), `useAction` (writes with toasts), `useDebounced` |
| `src/components/` | Layout, sidebar, data table, modal, confirmation dialog, badges, patient form |
| `src/pages/` | One file per module (13 pages) |
| `src/styles/global.css` | Design tokens and all styles |

## 3.5 Technology choices

| Choice | Reason |
|---|---|
| PostgreSQL | Real relational integrity (FK, CHECK, partial unique index), row-level locking, free and local |
| FastAPI | Automatic interactive API docs at `/docs`, Pydantic validation, simple Python for the later ML phase |
| SQLAlchemy 2 | Maps Python classes to tables, handles transactions, and keeps the schema in code |
| React + Vite | Component-based UI, fast local development server |
| Recharts | Declarative charts that fit React |
| Python backend | The Phase-2 forecasting model (pandas, scikit-learn, statsmodels) can live in the same backend |

## 3.6 Deployment (local)

| Component | Address |
|---|---|
| React dev server | http://localhost:5173 |
| FastAPI | http://localhost:8000 (docs at `/docs`) |
| PostgreSQL | localhost:5432, database `healthcare_db` |

Configuration comes from one `.env` file at the project root, read by both backend and frontend.
