# 1. Introduction

## 1.1 Problem statement

Hospitals in a city or district share one pool of patients but manage their capacity separately.
An emergency department may have no free ICU bed while a hospital a few kilometres away has
several; one hospital may run low on oxygen cylinders while another holds a surplus. In most
settings this information sits in separate registers, spreadsheets and phone calls, so:

1. **Prioritisation is inconsistent.** Waiting patients are ordered by arrival time or by
   individual judgement, and the reason one patient is ahead of another is rarely recorded.
2. **Capacity is invisible across hospitals.** Staff cannot see, in one place, how many general
   beds, ICU beds, doctors, nurses, ambulances and critical supplies are free *right now*.
3. **Shortages are noticed late.** A bed or supply shortage is usually discovered when a patient
   needs the item, not when stock first crosses a safe threshold.
4. **Allocation errors are possible.** Manual records allow a bed to be assigned twice, stock to
   be recorded as negative, or equipment to be allocated that does not exist.
5. **Inter-hospital help is ad hoc.** Finding another hospital with capacity depends on phone
   calls, with no consistent way to compare options or record why one was chosen.
6. **Planning is reactive.** Without historical data in a structured form, future demand for beds
   and resources cannot be forecast.

The project addresses these problems with a single, database-backed web system for a network of
hospitals, designed so that a demand-forecasting model can be added on top of the data it
collects.

## 1.2 Objectives

**Mid-semester objectives (implemented):**

1. Build a full-stack web application (React, FastAPI, PostgreSQL) that runs entirely on a local
   Windows machine with no cloud dependency.
2. Maintain a normalised relational database of hospitals, patients, beds, doctors, nurses,
   ambulances, medical resources, patient requirements, allocations, alerts and transfer
   recommendations, with primary/foreign keys and integrity constraints.
3. Compute a **transparent, rule-based patient priority score** (0–100) and level
   (Critical/High/Medium/Low) with a human-readable reason for every point awarded.
4. Allocate and release **beds and medical resources** in real time while guaranteeing that no bed
   is double-booked, no stock becomes negative and nothing is allocated beyond availability.
5. **Detect shortages automatically** (ICU beds, general beds, doctors, nurses, ambulances, each
   resource) and keep an alert log that is created, escalated and resolved from live data.
6. **Recommend other hospitals** with spare capacity when a patient's hospital cannot meet a need,
   ranking them with an explainable score. Recommendations never move patients automatically.
7. Provide **reports** (patients, priority, utilisation, staff, ambulances, shortages, allocation
   history) with CSV export.
8. Present a clearly labelled **Prediction Module prototype** showing the planned forecasting
   screen with demonstration values.

**End-semester objective (planned):**

9. Train and evaluate a forecasting model for bed, ICU and resource demand on the data collected
   by the system, and replace the demonstration values with real predictions.
