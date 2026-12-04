# 2. System Analysis

## 2.1 Existing system

In many hospitals, especially smaller and public facilities, capacity is still managed through a
mix of paper registers, standalone spreadsheets, a hospital information system (HIS) that covers
only one hospital, and telephone calls between hospitals.

| Aspect | Typical existing practice | Problem |
|---|---|---|
| Patient ordering | Arrival order plus clinician judgement; triage level noted on paper | Reasons are not recorded; inconsistent between shifts |
| Bed status | Ward register or single-hospital HIS | No network-wide view; double allocation possible in manual records |
| Supplies (oxygen, blood, ventilators) | Store registers, periodic stock counts | Shortage found when an item is needed |
| Staff availability | Duty rosters | Not linked to current patient load |
| Ambulances | Radio/phone coordination | Availability not visible to wards |
| Inter-hospital transfer | Phone calls to other hospitals | Slow; no comparison of options or record of reasoning |
| Planning | Historical registers, manual estimates | No structured data for forecasting |

**Limitations of the existing system:** fragmented data, no real-time cross-hospital visibility,
no automatic shortage warnings, weak data-integrity guarantees and no basis for prediction.

## 2.2 Proposed system

A single web application for a network of hospitals, backed by one PostgreSQL database:

- **One live view** of every hospital's beds, staff, ambulances and supplies.
- **Explainable prioritisation**: every patient gets a score and level with itemised reasons,
  recalculated whenever their data changes.
- **Safe allocation**: bed and resource allocation run inside database transactions with row
  locks, service-level checks and database CHECK/UNIQUE constraints, so invalid states cannot be
  stored.
- **Automatic shortage detection and alerts** after every change, with a full alert lifecycle
  (Active → Acknowledged → Resolved) and automatic resolution when a shortage clears.
- **Decision support for inter-hospital coordination**: other hospitals are ranked by spare
  capacity, distance, load and transport availability, with reasons, while the final decision
  stays with staff.
- **Reports and exports** for administrators.
- **A data foundation for forecasting**, with a prototype prediction page for Phase 2.

### Advantages over the existing system

| Existing | Proposed |
|---|---|
| Priority reasons unrecorded | Score and itemised reasons stored for every patient |
| Per-hospital, manual records | Network-wide, real-time, single database |
| Shortages discovered late | Threshold-based detection and alerts after every change |
| Double booking / negative stock possible | Prevented at three layers (validation, locked service logic, DB constraints) |
| Phone-based transfer search | Ranked, explained recommendations in seconds |
| No usable history | Allocation and bed history stored for reports and future ML |

## 2.3 Features

| # | Module | Features | Where to see it |
|---|---|---|---|
| 1 | Dashboard | 9 KPIs; open alerts; charts for priority, bed utilisation, resource utilisation, hospital comparison | `/` |
| 2 | Hospitals | Add/edit/view; live capacity per hospital; hospital detail with patients, beds, staff, ambulances, resources | `/hospitals` |
| 3 | Patients | Add/edit/view/discharge; search; 7 filters; sorting; priority score, level and reasons; live priority preview while typing | `/patients` |
| 4 | Beds | General and ICU beds; Available/Occupied/Maintenance; allocate (eligible patients only), release (optionally discharge), maintenance; add bed; history | `/beds` |
| 5 | Staff | Doctors and nurses; hospital, specialisation/department, shift; Available/Busy/Off-Duty; add/edit/remove | `/staff` |
| 6 | Ambulances | Hospital, type, location, driver; Available/On-Trip/Maintenance; add/edit/remove | `/ambulances` |
| 7 | Medical resources | 8 resource types; total/available/used/threshold/unit/status per hospital; restock; edit; track new | `/resources` |
| 8 | Requirements and allocation | Multiple requirements per patient; live local availability; allocate/release with limits; reusable vs consumable; full history | `/allocation` |
| 9 | Shortage detection | ICU, general bed, doctor, nurse, ambulance and per-resource rules | `/alerts` |
| 10 | Alerts | Auto-created from shortages; acknowledge; resolve; auto-resolve; escalation; manual alerts | `/alerts` |
| 11 | Multi-hospital coordination | Patients with unmet needs; ranked hospitals with score breakdown and reasons; capacity search; save/accept/reject recommendations (no automatic transfer) | `/coordination` |
| 12 | Reports | Patient statistics, priority distribution, bed/ICU and resource utilisation, hospital comparison, staff and ambulance availability, shortages, allocation history; 8 CSV exports; print to PDF | `/reports` |
| 13 | Prediction (Phase-2 prototype) | Demonstration charts for general-bed demand, ICU demand, admissions and resource trends, clearly labelled as demonstration data | `/prediction` |
