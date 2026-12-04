# 4. Database Design

## 4.1 ER diagram

```mermaid
erDiagram
    HOSPITALS ||--o{ PATIENTS : registers
    HOSPITALS ||--o{ BEDS : has
    HOSPITALS ||--o{ DOCTORS : employs
    HOSPITALS ||--o{ NURSES : employs
    HOSPITALS ||--o{ AMBULANCES : operates
    HOSPITALS ||--o{ RESOURCES : stocks
    HOSPITALS ||--o{ ALERTS : "raised for"
    PATIENTS |o--o| BEDS : occupies
    PATIENTS ||--o{ PATIENT_RESOURCE_REQUIREMENTS : needs
    PATIENT_RESOURCE_REQUIREMENTS |o--o{ RESOURCE_ALLOCATIONS : "fulfilled by"
    RESOURCES ||--o{ RESOURCE_ALLOCATIONS : "drawn from"
    PATIENTS ||--o{ RESOURCE_ALLOCATIONS : receives
    BEDS ||--o{ BED_ALLOCATION_LOGS : "history of"
    PATIENTS ||--o{ BED_ALLOCATION_LOGS : "history of"
    PATIENTS ||--o{ TRANSFER_RECOMMENDATIONS : "subject of"
    HOSPITALS ||--o{ TRANSFER_RECOMMENDATIONS : "from / to"

    HOSPITALS {
        int id PK
        string name UK
        string hospital_type
        float latitude
        float longitude
        bool emergency_capable
    }
    PATIENTS {
        int id PK
        string patient_code UK
        int hospital_id FK
        int age
        string severity
        bool is_emergency
        int waiting_time_minutes
        int spo2
        int heart_rate
        string required_bed_type
        string status
        int priority_score
        string priority_level
        json priority_reasons
    }
    BEDS {
        int id PK
        int hospital_id FK
        string bed_number
        string bed_type
        string status
        int patient_id FK "UNIQUE, nullable"
    }
    RESOURCES {
        int id PK
        int hospital_id FK
        string name
        int total_quantity
        int available_quantity
        int threshold
        bool is_reusable
    }
    PATIENT_RESOURCE_REQUIREMENTS {
        int id PK
        int patient_id FK
        string resource_name
        int quantity_required
        int quantity_allocated
        string status
    }
    RESOURCE_ALLOCATIONS {
        int id PK
        int requirement_id FK
        int patient_id FK
        int resource_id FK
        int hospital_id FK
        int quantity
        string action
    }
    ALERTS {
        int id PK
        int hospital_id FK
        string alert_type
        string severity
        string alert_key
        string source
        string status
    }
    TRANSFER_RECOMMENDATIONS {
        int id PK
        int patient_id FK
        int from_hospital_id FK
        int to_hospital_id FK
        string need_type
        float score
        float distance_km
        json reasons
        string status
    }
```

`DOCTORS`, `NURSES`, `AMBULANCES` and `BED_ALLOCATION_LOGS` are shown without attributes to keep the
diagram readable; their full columns are in [`database/schema.sql`](../database/schema.sql).

## 4.2 Tables

| Table | Purpose | Key columns |
|---|---|---|
| `hospitals` | Hospitals in the network | name (unique), type, address, coordinates for distance |
| `patients` | Fictional patients | clinical inputs, status, computed priority score/level/reasons |
| `beds` | General and ICU beds | bed_number (unique per hospital), type, status, current patient |
| `bed_allocation_logs` | History of every bed allocation/release | bed, patient, action, time, note |
| `doctors`, `nurses` | Clinical staff | hospital, specialisation/department, shift, status |
| `ambulances` | Fleet | vehicle number (unique), type, location, status |
| `resources` | Stock of one resource type at one hospital | total, available, threshold, unit, reusable |
| `patient_resource_requirements` | What a patient needs (many per patient) | resource name, required, allocated, status |
| `resource_allocations` | Immutable history of allocations and releases | requirement, patient, resource, quantity, action |
| `alerts` | Shortage and manual alerts | type, severity, status, stable key, timestamps |
| `transfer_recommendations` | Saved inter-hospital recommendations | from/to hospital, need, score, distance, reasons, decision |

## 4.3 Relationships

- One hospital has many patients, beds, doctors, nurses, ambulances, resources and alerts (1:N).
- A patient occupies **at most one** bed and a bed holds **at most one** patient (1:1 optional),
  enforced by `UNIQUE (beds.patient_id)`.
- A patient has many resource requirements (1:N); each requirement has many allocation records.
- A transfer recommendation references a patient and **two** hospitals (from, to).

## 4.4 Integrity constraints

| Rule | How it is enforced in the database |
|---|---|
| No duplicate bed assignment | `UNIQUE (patient_id)` on `beds` |
| Occupied ⇔ has a patient | `CHECK ((status='Occupied' AND patient_id IS NOT NULL) OR (status<>'Occupied' AND patient_id IS NULL))` |
| No duplicate bed numbers in a hospital | `UNIQUE (hospital_id, bed_number)` |
| No negative stock | `CHECK (available_quantity >= 0)` |
| Stock never exceeds total | `CHECK (available_quantity <= total_quantity)` |
| No over-allocation to a patient | `CHECK (quantity_allocated <= quantity_required)` |
| One stock row per resource per hospital | `UNIQUE (hospital_id, name)` on `resources` |
| No duplicate open alerts | Partial unique index `ON alerts (alert_key) WHERE status <> 'Resolved'` |
| Transfer must change hospital | `CHECK (from_hospital_id <> to_hospital_id)` |
| Valid categories | `CHECK (... IN (...))` on every status/type/level column |
| Valid ranges | e.g. `age BETWEEN 0 AND 120`, `spo2 BETWEEN 50 AND 100`, `priority_score BETWEEN 0 AND 100` |
| Valid references | Foreign keys with `ON DELETE RESTRICT` (history cannot be orphaned) |

## 4.5 Normalisation

The schema is in third normal form: every non-key attribute depends only on its table's key.
Derived values (resource *used* quantity, stock status, bed utilisation) are **computed, not
stored**, so they can never disagree with the underlying data. The one deliberate
denormalisation is `patients.priority_score/level/reasons`, which is stored so patients can be
sorted and filtered by priority in SQL. It is recomputed by the service layer every time a
scoring input changes.
