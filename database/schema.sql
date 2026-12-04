-- ==========================================================================
-- Reference DDL for the Healthcare Resource Allocation System (PostgreSQL).
--
-- The backend creates exactly these tables from its SQLAlchemy models when
-- you run:  python -m app.init_db --reset --seed   (recommended path)
--
-- This file documents the schema (tables, PK/FK, CHECK/UNIQUE constraints)
-- for the report / ER diagram, and can also be applied manually:
--   psql -U healthcare_user -d healthcare_db -f database/schema.sql
--   (then from backend/:  python -m app.init_db --seed)
-- ==========================================================================

DROP TABLE IF EXISTS transfer_recommendations, alerts, resource_allocations,
    patient_resource_requirements, resources, bed_allocation_logs, beds,
    ambulances, nurses, doctors, patients, hospitals CASCADE;

-- -------------------------------------------------------------- hospitals
CREATE TABLE hospitals (
    id                SERIAL PRIMARY KEY,
    name              VARCHAR(150) NOT NULL UNIQUE,
    hospital_type     VARCHAR(20)  NOT NULL,
    address           VARCHAR(255) NOT NULL,
    city              VARCHAR(100) NOT NULL,
    phone             VARCHAR(20)  NOT NULL,
    latitude          DOUBLE PRECISION NOT NULL,
    longitude         DOUBLE PRECISION NOT NULL,
    emergency_capable BOOLEAN NOT NULL,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_hospitals_type      CHECK (hospital_type IN ('Government', 'Private', 'Trust')),
    CONSTRAINT ck_hospitals_latitude  CHECK (latitude BETWEEN -90 AND 90),
    CONSTRAINT ck_hospitals_longitude CHECK (longitude BETWEEN -180 AND 180)
);

-- -------------------------------------------------------------- patients
CREATE TABLE patients (
    id                   SERIAL PRIMARY KEY,
    patient_code         VARCHAR(20) UNIQUE,
    full_name            VARCHAR(120) NOT NULL,
    age                  INTEGER NOT NULL,
    gender               VARCHAR(10) NOT NULL,
    condition            VARCHAR(150) NOT NULL,
    severity             VARCHAR(10) NOT NULL,
    is_emergency         BOOLEAN NOT NULL,
    waiting_time_minutes INTEGER NOT NULL,
    spo2                 INTEGER,
    heart_rate           INTEGER,
    hospital_id          INTEGER NOT NULL REFERENCES hospitals(id) ON DELETE RESTRICT,
    required_bed_type    VARCHAR(10) NOT NULL,
    status               VARCHAR(12) NOT NULL,
    priority_score       INTEGER NOT NULL,
    priority_level       VARCHAR(10) NOT NULL,
    priority_reasons     JSON NOT NULL,
    notes                TEXT,
    admitted_at          TIMESTAMPTZ,
    discharged_at        TIMESTAMPTZ,
    created_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_patients_age            CHECK (age BETWEEN 0 AND 120),
    CONSTRAINT ck_patients_gender         CHECK (gender IN ('Male', 'Female', 'Other')),
    CONSTRAINT ck_patients_severity       CHECK (severity IN ('Mild', 'Moderate', 'Severe', 'Critical')),
    CONSTRAINT ck_patients_status         CHECK (status IN ('Waiting', 'Admitted', 'Discharged')),
    CONSTRAINT ck_patients_required_bed   CHECK (required_bed_type IN ('None', 'General', 'ICU')),
    CONSTRAINT ck_patients_priority_level CHECK (priority_level IN ('Critical', 'High', 'Medium', 'Low')),
    CONSTRAINT ck_patients_waiting_time   CHECK (waiting_time_minutes >= 0),
    CONSTRAINT ck_patients_spo2           CHECK (spo2 IS NULL OR spo2 BETWEEN 50 AND 100),
    CONSTRAINT ck_patients_heart_rate     CHECK (heart_rate IS NULL OR heart_rate BETWEEN 20 AND 250),
    CONSTRAINT ck_patients_priority_score CHECK (priority_score BETWEEN 0 AND 100)
);
CREATE INDEX ix_patients_hospital_id     ON patients (hospital_id);
CREATE INDEX ix_patients_hospital_status ON patients (hospital_id, status);

-- -------------------------------------------------------------- beds
CREATE TABLE beds (
    id          SERIAL PRIMARY KEY,
    hospital_id INTEGER NOT NULL REFERENCES hospitals(id) ON DELETE RESTRICT,
    bed_number  VARCHAR(20) NOT NULL,
    bed_type    VARCHAR(10) NOT NULL,
    ward        VARCHAR(60) NOT NULL,
    status      VARCHAR(12) NOT NULL,
    patient_id  INTEGER REFERENCES patients(id) ON DELETE RESTRICT,
    assigned_at TIMESTAMPTZ,
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_beds_hospital_bed_number UNIQUE (hospital_id, bed_number),
    CONSTRAINT uq_beds_patient             UNIQUE (patient_id),      -- one bed per patient
    CONSTRAINT ck_beds_type                CHECK (bed_type IN ('General', 'ICU')),
    CONSTRAINT ck_beds_status              CHECK (status IN ('Available', 'Occupied', 'Maintenance')),
    CONSTRAINT ck_beds_occupancy_consistency CHECK (
        (status = 'Occupied' AND patient_id IS NOT NULL) OR
        (status <> 'Occupied' AND patient_id IS NULL))
);
CREATE INDEX ix_beds_hospital_id ON beds (hospital_id);

CREATE TABLE bed_allocation_logs (
    id           SERIAL PRIMARY KEY,
    bed_id       INTEGER NOT NULL REFERENCES beds(id) ON DELETE RESTRICT,
    patient_id   INTEGER NOT NULL REFERENCES patients(id) ON DELETE RESTRICT,
    hospital_id  INTEGER NOT NULL REFERENCES hospitals(id) ON DELETE RESTRICT,
    action       VARCHAR(10) NOT NULL,
    notes        TEXT,
    performed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_bed_logs_action CHECK (action IN ('ALLOCATE', 'RELEASE'))
);
CREATE INDEX ix_bed_allocation_logs_bed_id     ON bed_allocation_logs (bed_id);
CREATE INDEX ix_bed_allocation_logs_patient_id ON bed_allocation_logs (patient_id);

-- -------------------------------------------------------------- staff
CREATE TABLE doctors (
    id               SERIAL PRIMARY KEY,
    full_name        VARCHAR(120) NOT NULL,
    hospital_id      INTEGER NOT NULL REFERENCES hospitals(id) ON DELETE RESTRICT,
    specialization   VARCHAR(80) NOT NULL,
    status           VARCHAR(10) NOT NULL,
    shift            VARCHAR(10) NOT NULL,
    phone            VARCHAR(20),
    years_experience INTEGER NOT NULL,
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_doctors_status     CHECK (status IN ('Available', 'Busy', 'Off-Duty')),
    CONSTRAINT ck_doctors_shift      CHECK (shift IN ('Morning', 'Evening', 'Night')),
    CONSTRAINT ck_doctors_experience CHECK (years_experience BETWEEN 0 AND 60)
);
CREATE INDEX ix_doctors_hospital_id ON doctors (hospital_id);

CREATE TABLE nurses (
    id          SERIAL PRIMARY KEY,
    full_name   VARCHAR(120) NOT NULL,
    hospital_id INTEGER NOT NULL REFERENCES hospitals(id) ON DELETE RESTRICT,
    department  VARCHAR(80) NOT NULL,
    status      VARCHAR(10) NOT NULL,
    shift       VARCHAR(10) NOT NULL,
    phone       VARCHAR(20),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_nurses_status CHECK (status IN ('Available', 'Busy', 'Off-Duty')),
    CONSTRAINT ck_nurses_shift  CHECK (shift IN ('Morning', 'Evening', 'Night'))
);
CREATE INDEX ix_nurses_hospital_id ON nurses (hospital_id);

-- -------------------------------------------------------------- ambulances
CREATE TABLE ambulances (
    id               SERIAL PRIMARY KEY,
    vehicle_number   VARCHAR(20) NOT NULL UNIQUE,
    hospital_id      INTEGER NOT NULL REFERENCES hospitals(id) ON DELETE RESTRICT,
    ambulance_type   VARCHAR(20) NOT NULL,
    current_location VARCHAR(150) NOT NULL,
    status           VARCHAR(12) NOT NULL,
    driver_name      VARCHAR(120),
    driver_phone     VARCHAR(20),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_ambulances_type   CHECK (ambulance_type IN ('BLS', 'ALS', 'Patient Transport')),
    CONSTRAINT ck_ambulances_status CHECK (status IN ('Available', 'On-Trip', 'Maintenance'))
);
CREATE INDEX ix_ambulances_hospital_id ON ambulances (hospital_id);

-- -------------------------------------------------------------- resources
CREATE TABLE resources (
    id                 SERIAL PRIMARY KEY,
    hospital_id        INTEGER NOT NULL REFERENCES hospitals(id) ON DELETE RESTRICT,
    name               VARCHAR(80) NOT NULL,
    category           VARCHAR(40) NOT NULL,
    unit               VARCHAR(30) NOT NULL,
    total_quantity     INTEGER NOT NULL,
    available_quantity INTEGER NOT NULL,
    threshold          INTEGER NOT NULL,
    is_reusable        BOOLEAN NOT NULL,
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_resources_hospital_name          UNIQUE (hospital_id, name),
    CONSTRAINT ck_resources_total_non_negative     CHECK (total_quantity >= 0),
    CONSTRAINT ck_resources_available_non_negative CHECK (available_quantity >= 0),  -- no negative stock
    CONSTRAINT ck_resources_available_le_total     CHECK (available_quantity <= total_quantity),
    CONSTRAINT ck_resources_threshold_non_negative CHECK (threshold >= 0)
);
CREATE INDEX ix_resources_hospital_id ON resources (hospital_id);

CREATE TABLE patient_resource_requirements (
    id                 SERIAL PRIMARY KEY,
    patient_id         INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    resource_name      VARCHAR(80) NOT NULL,
    quantity_required  INTEGER NOT NULL,
    quantity_allocated INTEGER NOT NULL,
    status             VARCHAR(20) NOT NULL,
    notes              TEXT,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_requirements_patient_resource     UNIQUE (patient_id, resource_name),
    CONSTRAINT ck_requirements_required_positive    CHECK (quantity_required > 0),
    CONSTRAINT ck_requirements_allocated_non_negative CHECK (quantity_allocated >= 0),
    CONSTRAINT ck_requirements_allocated_le_required CHECK (quantity_allocated <= quantity_required),
    CONSTRAINT ck_requirements_status CHECK (status IN ('Pending', 'Partially Allocated', 'Fulfilled'))
);
CREATE INDEX ix_patient_resource_requirements_patient_id ON patient_resource_requirements (patient_id);

CREATE TABLE resource_allocations (
    id             SERIAL PRIMARY KEY,
    requirement_id INTEGER REFERENCES patient_resource_requirements(id) ON DELETE SET NULL,
    patient_id     INTEGER NOT NULL REFERENCES patients(id) ON DELETE RESTRICT,
    resource_id    INTEGER NOT NULL REFERENCES resources(id) ON DELETE RESTRICT,
    hospital_id    INTEGER NOT NULL REFERENCES hospitals(id) ON DELETE RESTRICT,
    quantity       INTEGER NOT NULL,
    action         VARCHAR(10) NOT NULL,
    notes          TEXT,
    performed_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_allocations_quantity_positive CHECK (quantity > 0),
    CONSTRAINT ck_allocations_action            CHECK (action IN ('ALLOCATE', 'RELEASE'))
);
CREATE INDEX ix_resource_allocations_requirement_id ON resource_allocations (requirement_id);
CREATE INDEX ix_resource_allocations_patient_id     ON resource_allocations (patient_id);
CREATE INDEX ix_resource_allocations_resource_id    ON resource_allocations (resource_id);

-- -------------------------------------------------------------- alerts
CREATE TABLE alerts (
    id              SERIAL PRIMARY KEY,
    hospital_id     INTEGER NOT NULL REFERENCES hospitals(id) ON DELETE RESTRICT,
    alert_type      VARCHAR(30) NOT NULL,
    severity        VARCHAR(10) NOT NULL,
    title           VARCHAR(150) NOT NULL,
    message         TEXT NOT NULL,
    alert_key       VARCHAR(150),
    source          VARCHAR(10) NOT NULL,
    status          VARCHAR(15) NOT NULL,
    resolution_note TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    acknowledged_at TIMESTAMPTZ,
    resolved_at     TIMESTAMPTZ,
    CONSTRAINT ck_alerts_type CHECK (alert_type IN ('ICU_SHORTAGE', 'GENERAL_BED_SHORTAGE', 'DOCTOR_SHORTAGE',
        'NURSE_SHORTAGE', 'AMBULANCE_SHORTAGE', 'RESOURCE_SHORTAGE', 'MANUAL')),
    CONSTRAINT ck_alerts_severity CHECK (severity IN ('Critical', 'Warning', 'Info')),
    CONSTRAINT ck_alerts_status   CHECK (status IN ('Active', 'Acknowledged', 'Resolved')),
    CONSTRAINT ck_alerts_source   CHECK (source IN ('AUTO', 'MANUAL'))
);
CREATE INDEX ix_alerts_hospital_id ON alerts (hospital_id);
-- at most one OPEN alert per shortage condition (prevents duplicate alerts)
CREATE UNIQUE INDEX uq_alerts_open_key ON alerts (alert_key) WHERE status <> 'Resolved';

-- -------------------------------------------------------------- transfer recommendations
CREATE TABLE transfer_recommendations (
    id               SERIAL PRIMARY KEY,
    patient_id       INTEGER NOT NULL REFERENCES patients(id) ON DELETE RESTRICT,
    from_hospital_id INTEGER NOT NULL REFERENCES hospitals(id) ON DELETE RESTRICT,
    to_hospital_id   INTEGER NOT NULL REFERENCES hospitals(id) ON DELETE RESTRICT,
    need_type        VARCHAR(15) NOT NULL,
    need_detail      VARCHAR(80) NOT NULL,
    quantity         INTEGER NOT NULL,
    score            DOUBLE PRECISION NOT NULL,
    distance_km      DOUBLE PRECISION NOT NULL,
    reasons          JSON NOT NULL,
    status           VARCHAR(10) NOT NULL,
    decision_note    TEXT,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    decided_at       TIMESTAMPTZ,
    CONSTRAINT ck_transfers_different_hospitals CHECK (from_hospital_id <> to_hospital_id),
    CONSTRAINT ck_transfers_need_type CHECK (need_type IN ('ICU Bed', 'General Bed', 'Resource')),
    CONSTRAINT ck_transfers_status    CHECK (status IN ('Proposed', 'Accepted', 'Rejected')),
    CONSTRAINT ck_transfers_quantity_positive CHECK (quantity > 0),
    CONSTRAINT ck_transfers_score     CHECK (score BETWEEN 0 AND 100),
    CONSTRAINT ck_transfers_distance  CHECK (distance_km >= 0)
);
CREATE INDEX ix_transfer_recommendations_patient_id ON transfer_recommendations (patient_id);
