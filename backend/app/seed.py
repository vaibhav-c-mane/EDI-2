"""Populate the database with fictional demo data.

Beds, resource allocations and discharges are performed through the SAME
service functions the API uses, so the allocation history, stock levels and
alerts are produced by the real business logic (not hard-coded).
"""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import seed_data as d
from app.models import Ambulance, Bed, Doctor, Hospital, Nurse, Patient, PatientResourceRequirement
from app.services import bed_service, patient_service, resource_service
from app.services.alert_service import sync_alerts


def seed_database(db: Session) -> dict:
    if db.scalar(select(func.count(Hospital.id))):
        raise RuntimeError("Database already contains data. Re-run with --reset to start fresh.")

    # 1. Hospitals
    hospitals = []
    for name, htype, address, phone, lat, lon in d.HOSPITALS:
        h = Hospital(name=name, hospital_type=htype, address=address, city=d.CITY, phone=phone,
                     latitude=lat, longitude=lon, emergency_capable=True)
        db.add(h)
        hospitals.append(h)
    db.flush()

    # 2. Beds (maintenance beds are the last N of each type)
    for h, (g_total, g_maint, i_total, i_maint) in zip(hospitals, d.BEDS):
        for i in range(1, g_total + 1):
            db.add(Bed(hospital_id=h.id, bed_number=f"G-{100 + i}", bed_type="General",
                       ward="Ward A" if i <= (g_total + 1) // 2 else "Ward B",
                       status="Maintenance" if i > g_total - g_maint else "Available"))
        for i in range(1, i_total + 1):
            db.add(Bed(hospital_id=h.id, bed_number=f"ICU-{i:02d}", bed_type="ICU", ward="ICU",
                       status="Maintenance" if i > i_total - i_maint else "Available"))

    # 3. Staff
    doctor_names, nurse_names = iter(d.DOCTOR_NAMES), iter(d.NURSE_NAMES)
    for idx, (h, docs) in enumerate(zip(hospitals, d.DOCTORS)):
        for n, (spec, status, shift, years) in enumerate(docs):
            db.add(Doctor(full_name=next(doctor_names), hospital_id=h.id, specialization=spec, status=status,
                          shift=shift, years_experience=years, phone=f"90000{idx + 1}{n:04d}"))
    for idx, (h, nurses) in enumerate(zip(hospitals, d.NURSES)):
        for n, (dept, status, shift) in enumerate(nurses):
            db.add(Nurse(full_name=next(nurse_names), hospital_id=h.id, department=dept, status=status,
                         shift=shift, phone=f"91000{idx + 1}{n:04d}"))

    # 4. Ambulances
    for idx, (h, ambs) in enumerate(zip(hospitals, d.AMBULANCES)):
        for n, (vehicle, atype, location, status, driver) in enumerate(ambs):
            db.add(Ambulance(vehicle_number=vehicle, hospital_id=h.id, ambulance_type=atype,
                             current_location=location, status=status, driver_name=driver,
                             driver_phone=f"92000{idx + 1}{n:04d}"))
    db.commit()

    # 5. Resources
    for h, stock in zip(hospitals, d.RESOURCES):
        for name, (total, available, threshold) in stock.items():
            resource_service.create_resource(db, h.id, name, total, available, threshold, sync_alerts=False)

    # 6. Patients (+ priority computed by the real scoring service)
    created = []
    for row in d.PATIENTS:
        (name, age, gender, condition, severity, emergency, wait, spo2, hr, h_idx, bed_type, plan, reqs) = row
        patient = patient_service.create_patient(db, {
            "full_name": name, "age": age, "gender": gender, "condition": condition, "severity": severity,
            "is_emergency": emergency, "waiting_time_minutes": wait, "spo2": spo2, "heart_rate": hr,
            "hospital_id": hospitals[h_idx].id, "required_bed_type": bed_type, "notes": None,
        }, sync_alerts=False)
        created.append((patient, plan, reqs))

    # 7. Bed allocations via the bed service
    for patient, plan, _ in created:
        if plan in ("bed", "discharge"):
            free_bed = db.scalar(
                select(Bed).where(Bed.hospital_id == patient.hospital_id, Bed.bed_type == patient.required_bed_type,
                                  Bed.status == "Available").order_by(Bed.bed_number).limit(1)
            )
            if free_bed is None:
                raise RuntimeError(f"Seed data error: no free {patient.required_bed_type} bed for {patient.full_name}")
            bed_service.allocate_bed(db, free_bed.id, patient.id, "Seed: initial admission", sync_alerts=False)

    # 8. Resource requirements + allocations via the resource service
    for patient, _, reqs in created:
        for resource_name, qty_required, qty_allocate in reqs:
            req = resource_service.create_requirement(db, patient.id, resource_name, qty_required, sync_alerts=False)
            if qty_allocate:
                resource_service.allocate_requirement(db, req.id, qty_allocate, "Seed: initial allocation",
                                                      sync_alerts=False)

    # 9. Discharges (frees beds, returns reusable equipment, writes history)
    for patient, plan, _ in created:
        if plan == "discharge":
            patient_service.discharge_patient(db, patient.id, sync_alerts=False)

    # 10. Detect shortages and raise alerts ONCE on the final state
    alert_result = sync_alerts(db)
    db.commit()

    return {
        "hospitals": len(hospitals),
        "beds": db.scalar(select(func.count(Bed.id))),
        "doctors": db.scalar(select(func.count(Doctor.id))),
        "nurses": db.scalar(select(func.count(Nurse.id))),
        "ambulances": db.scalar(select(func.count(Ambulance.id))),
        "patients": db.scalar(select(func.count(Patient.id))),
        "requirements": db.scalar(select(func.count(PatientResourceRequirement.id))),
        "alerts_created": alert_result["alerts_created"],
    }
