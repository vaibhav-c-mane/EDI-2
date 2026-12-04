-- ==========================================================================
-- Handy queries to verify the data directly in PostgreSQL (psql / pgAdmin).
--   psql -U healthcare_user -d healthcare_db -f database/verification_queries.sql
-- ==========================================================================

-- 1. Row counts per table
SELECT 'hospitals' AS table_name, COUNT(*) FROM hospitals
UNION ALL SELECT 'patients', COUNT(*) FROM patients
UNION ALL SELECT 'beds', COUNT(*) FROM beds
UNION ALL SELECT 'doctors', COUNT(*) FROM doctors
UNION ALL SELECT 'nurses', COUNT(*) FROM nurses
UNION ALL SELECT 'ambulances', COUNT(*) FROM ambulances
UNION ALL SELECT 'resources', COUNT(*) FROM resources
UNION ALL SELECT 'patient_resource_requirements', COUNT(*) FROM patient_resource_requirements
UNION ALL SELECT 'resource_allocations', COUNT(*) FROM resource_allocations
UNION ALL SELECT 'bed_allocation_logs', COUNT(*) FROM bed_allocation_logs
UNION ALL SELECT 'alerts', COUNT(*) FROM alerts
UNION ALL SELECT 'transfer_recommendations', COUNT(*) FROM transfer_recommendations;

-- 2. Bed status per hospital and type
SELECT h.name, b.bed_type, b.status, COUNT(*) AS beds
FROM beds b JOIN hospitals h ON h.id = b.hospital_id
GROUP BY h.name, b.bed_type, b.status
ORDER BY h.name, b.bed_type, b.status;

-- 3. Patients by priority level (active only)
SELECT priority_level, COUNT(*) FROM patients
WHERE status <> 'Discharged' GROUP BY priority_level ORDER BY COUNT(*) DESC;

-- 4. Low / out-of-stock resources
SELECT h.name, r.name AS resource, r.available_quantity, r.threshold, r.total_quantity
FROM resources r JOIN hospitals h ON h.id = r.hospital_id
WHERE r.available_quantity <= r.threshold
ORDER BY r.available_quantity;

-- 5. Open alerts
SELECT h.name, a.severity, a.alert_type, a.status, a.message
FROM alerts a JOIN hospitals h ON h.id = a.hospital_id
WHERE a.status <> 'Resolved'
ORDER BY a.severity, h.name;

-- 6. Consistency checks - every query below must return ZERO rows
SELECT * FROM beds WHERE status = 'Occupied' AND patient_id IS NULL;           -- occupied without patient
SELECT patient_id, COUNT(*) FROM beds WHERE patient_id IS NOT NULL
GROUP BY patient_id HAVING COUNT(*) > 1;                                      -- patient in 2 beds
SELECT * FROM resources WHERE available_quantity < 0 OR available_quantity > total_quantity;
SELECT * FROM patient_resource_requirements WHERE quantity_allocated > quantity_required;

-- 7. Try an INVALID update - PostgreSQL must REJECT it (CHECK constraint)
-- UPDATE resources SET available_quantity = -5 WHERE id = 1;   -- uncomment to test
