"""Fictional demo data. NO real patients, hospitals or people.

The data is designed to demonstrate every shortage scenario:
  H1 CityCare General       -> ICU FULL (5 occupied + 1 maintenance) with 2 ICU patients waiting,
                               ventilators exhausted
  H2 Sunrise Multispeciality -> plenty of free ICU beds and ventilators (recommendation target)
  H3 Green Valley Community  -> NO free general beds (8 occupied + 2 maintenance), LOW oxygen
  H4 Lakeside District       -> LIMITED doctors/nurses, NO ambulance free, O-negative blood short
  H5 Hillview Trauma Centre  -> good capacity, free ambulances
"""

HOSPITALS = [
    # name, type, address, phone, lat, lon
    ("CityCare General Hospital", "Government", "12 Central Avenue, Riverside", "020-5550-1001", 20.0000, 78.0000),
    ("Sunrise Multispeciality Hospital", "Private", "88 Sunrise Road, Northgate", "020-5550-1002", 20.0450, 78.0300),
    ("Green Valley Community Hospital", "Trust", "5 Valley Lane, Greenfield", "020-5550-1003", 19.9500, 78.0900),
    ("Lakeside District Hospital", "Government", "201 Lake View Road, Lakeside", "020-5550-1004", 20.1200, 77.9300),
    ("Hillview Trauma & Emergency Centre", "Private", "3 Hilltop Circle, Hillview", "020-5550-1005", 20.0200, 78.0600),
]
CITY = "Metro City (fictional)"

# per hospital: (general_total, general_maintenance, icu_total, icu_maintenance)
BEDS = [(15, 0, 6, 1), (20, 0, 10, 0), (10, 2, 4, 0), (14, 0, 4, 0), (16, 0, 8, 0)]

# per hospital: list of (specialization, status, shift, years)
DOCTORS = [
    [("Emergency Medicine", "Available", "Morning", 9), ("Critical Care", "Busy", "Morning", 14),
     ("General Medicine", "Available", "Evening", 6), ("Cardiology", "Available", "Night", 11),
     ("Pulmonology", "Off-Duty", "Night", 8)],
    [("Critical Care", "Available", "Morning", 16), ("Cardiology", "Available", "Evening", 12),
     ("Neurology", "Busy", "Morning", 10), ("General Surgery", "Available", "Night", 7),
     ("Anaesthesiology", "Off-Duty", "Evening", 5)],
    [("General Medicine", "Available", "Morning", 4), ("Orthopaedics", "Busy", "Evening", 9),
     ("Paediatrics", "Available", "Night", 6), ("General Surgery", "Off-Duty", "Morning", 13)],
    [("Emergency Medicine", "Available", "Morning", 3), ("General Medicine", "Busy", "Evening", 7),
     ("Critical Care", "Off-Duty", "Night", 15)],
    [("Trauma Surgery", "Available", "Morning", 18), ("Emergency Medicine", "Available", "Evening", 8),
     ("Orthopaedics", "Busy", "Morning", 11), ("Critical Care", "Available", "Night", 9),
     ("Neurosurgery", "Busy", "Evening", 20)],
]
DOCTOR_NAMES = [
    "Dr. Ananya Rao", "Dr. Vikram Desai", "Dr. Meera Kulkarni", "Dr. Arjun Nair", "Dr. Kavita Joshi",
    "Dr. Rohan Mehta", "Dr. Sneha Iyer", "Dr. Aditya Kapoor", "Dr. Pooja Menon", "Dr. Sanjay Patil",
    "Dr. Neha Bhatt", "Dr. Karan Malhotra", "Dr. Ritu Saxena", "Dr. Farhan Shaikh", "Dr. Lakshmi Pillai",
    "Dr. Deepak Verma", "Dr. Ishita Ghosh", "Dr. Manoj Reddy", "Dr. Tanvi Chauhan", "Dr. Suresh Bhat",
    "Dr. Nikhil Sinha", "Dr. Aisha Khan",
]

# per hospital: list of (department, status, shift)
NURSES = [
    [("ICU", "Available", "Morning"), ("ICU", "Busy", "Evening"), ("Emergency", "Available", "Morning"),
     ("General Ward", "Available", "Night"), ("General Ward", "Busy", "Morning"),
     ("Emergency", "Available", "Evening"), ("General Ward", "Off-Duty", "Night")],
    [("ICU", "Available", "Morning"), ("ICU", "Available", "Evening"), ("ICU", "Busy", "Night"),
     ("Emergency", "Available", "Morning"), ("General Ward", "Available", "Evening"),
     ("General Ward", "Busy", "Morning"), ("Paediatrics", "Available", "Night"),
     ("General Ward", "Off-Duty", "Evening")],
    [("General Ward", "Available", "Morning"), ("General Ward", "Busy", "Evening"),
     ("ICU", "Available", "Night"), ("Emergency", "Busy", "Morning"), ("General Ward", "Available", "Evening"),
     ("Paediatrics", "Off-Duty", "Night")],
    [("Emergency", "Available", "Morning"), ("ICU", "Busy", "Evening"), ("General Ward", "Busy", "Night"),
     ("General Ward", "Off-Duty", "Morning")],
    [("Trauma", "Available", "Morning"), ("Trauma", "Available", "Evening"), ("ICU", "Available", "Night"),
     ("ICU", "Busy", "Morning"), ("Emergency", "Available", "Evening"), ("Emergency", "Available", "Night"),
     ("General Ward", "Available", "Morning"), ("General Ward", "Busy", "Evening"),
     ("Operation Theatre", "Off-Duty", "Night")],
]
NURSE_NAMES = [
    "Priya Sharma", "Rekha Pawar", "Sunita Das", "Maria D'Souza", "Kavya Hegde", "Anjali Tiwari",
    "Bindu Thomas", "Shalini Gupta", "Nisha Rathod", "Geeta Yadav", "Farah Qureshi", "Divya Shetty",
    "Pallavi Jadhav", "Rashmi Kamat", "Leena Fernandes", "Swati Mishra", "Heena Ansari", "Jyoti More",
    "Asha Varghese", "Komal Deshpande", "Radhika Naidu", "Sapna Chavan", "Usha Kurian", "Meenal Gokhale",
    "Tina Mathew", "Vandana Sathe", "Shreya Banerjee", "Ruchi Agarwal", "Mansi Parab", "Neelam Bedi",
    "Sarika Lokhande", "Ayesha Siddiqui", "Pranali Wagh", "Irene Joseph",
]

# per hospital: list of (vehicle, type, location, status, driver)
AMBULANCES = [
    [("MC-01-AMB-1001", "ALS", "CityCare General - Bay 1", "Available", "Ramesh Kale"),
     ("MC-01-AMB-1002", "BLS", "CityCare General - Bay 2", "Available", "Iqbal Sayyed"),
     ("MC-01-AMB-1003", "Patient Transport", "En route to Northgate", "On-Trip", "Prakash Shinde")],
    [("MC-02-AMB-2001", "ALS", "Sunrise - Emergency Bay", "Available", "Joseph Pinto"),
     ("MC-02-AMB-2002", "BLS", "Sunrise - Emergency Bay", "Available", "Anil Rane"),
     ("MC-02-AMB-2003", "ALS", "En route to Greenfield", "On-Trip", "Sameer Kadam")],
    [("MC-03-AMB-3001", "BLS", "Green Valley - Main Gate", "Available", "Ganesh Pawar"),
     ("MC-03-AMB-3002", "Patient Transport", "Service Workshop", "Maintenance", "Vijay Salunkhe")],
    [("MC-04-AMB-4001", "ALS", "En route to Riverside", "On-Trip", "Mahesh Gaikwad"),
     ("MC-04-AMB-4002", "BLS", "Service Workshop", "Maintenance", "Dinesh Bhosale")],
    [("MC-05-AMB-5001", "ALS", "Hillview - Trauma Bay", "Available", "Arif Patel"),
     ("MC-05-AMB-5002", "ALS", "Hillview - Trauma Bay", "Available", "Sunil Mane")],
]

# (name, total, available_before_seed_allocations, threshold) per hospital, same catalogue order
RESOURCES = [
    {"Oxygen Cylinder": (60, 40, 15), "Ventilator": (6, 5, 1), "Blood Unit (O+)": (30, 22, 8),
     "Blood Unit (O-)": (12, 8, 4), "Patient Monitor": (15, 12, 3), "Wheelchair": (10, 8, 2),
     "Infusion Pump": (12, 9, 3), "Defibrillator": (4, 4, 1)},
    {"Oxygen Cylinder": (80, 65, 15), "Ventilator": (12, 9, 2), "Blood Unit (O+)": (40, 30, 8),
     "Blood Unit (O-)": (15, 11, 4), "Patient Monitor": (20, 16, 4), "Wheelchair": (12, 10, 3),
     "Infusion Pump": (15, 12, 3), "Defibrillator": (5, 5, 1)},
    {"Oxygen Cylinder": (40, 7, 10), "Ventilator": (4, 3, 1), "Blood Unit (O+)": (20, 14, 6),
     "Blood Unit (O-)": (8, 5, 3), "Patient Monitor": (8, 6, 2), "Wheelchair": (8, 6, 2),
     "Infusion Pump": (8, 6, 2), "Defibrillator": (2, 2, 1)},
    {"Oxygen Cylinder": (35, 22, 10), "Ventilator": (4, 3, 1), "Blood Unit (O+)": (18, 12, 6),
     "Blood Unit (O-)": (6, 4, 3), "Patient Monitor": (8, 6, 2), "Wheelchair": (6, 5, 2),
     "Infusion Pump": (6, 5, 2), "Defibrillator": (2, 2, 1)},
    {"Oxygen Cylinder": (70, 55, 15), "Ventilator": (10, 8, 2), "Blood Unit (O+)": (45, 34, 10),
     "Blood Unit (O-)": (18, 14, 5), "Patient Monitor": (16, 13, 3), "Wheelchair": (12, 10, 3),
     "Infusion Pump": (14, 12, 3), "Defibrillator": (6, 6, 1)},
]

# Patients: (name, age, gender, condition, severity, emergency, wait_min, spo2, hr,
#            hospital_index, required_bed, plan, [(resource, qty_required, qty_to_allocate)])
# plan: "bed" = allocate a bed of the required type, "wait" = remains waiting,
#       "discharge" = admitted then discharged (shows history)
PATIENTS = [
    # ---------------- H1 CityCare: ICU full ----------------
    ("Rahul Verma", 67, "Male", "Acute myocardial infarction", "Critical", True, 25, 91, 118, 0, "ICU", "bed",
     [("Ventilator", 1, 1), ("Patient Monitor", 1, 1)]),
    ("Sunita Patil", 72, "Female", "Septic shock", "Critical", True, 40, 88, 128, 0, "ICU", "bed",
     [("Ventilator", 1, 1), ("Patient Monitor", 1, 1)]),
    ("Imran Sheikh", 45, "Male", "Severe pneumonia with respiratory failure", "Critical", True, 30, 86, 112, 0,
     "ICU", "bed", [("Ventilator", 1, 1)]),
    ("Lata Deshmukh", 58, "Female", "Ischaemic stroke", "Severe", True, 55, 94, 96, 0, "ICU", "bed",
     [("Ventilator", 1, 1)]),
    ("Vijay Kumar", 81, "Male", "Post-cardiac arrest care", "Critical", True, 15, 89, 134, 0, "ICU", "bed",
     [("Ventilator", 1, 1)]),
    ("Farida Begum", 63, "Female", "Acute respiratory distress syndrome", "Critical", True, 95, 84, 124, 0,
     "ICU", "wait", [("Ventilator", 1, 0)]),
    ("Kiran Jadhav", 34, "Male", "Polytrauma (road accident)", "Critical", True, 70, 90, 138, 0, "ICU", "wait",
     [("Ventilator", 1, 0), ("Blood Unit (O+)", 2, 0)]),
    ("Asha Nair", 29, "Female", "Dengue fever", "Moderate", False, 45, 97, 102, 0, "General", "bed",
     [("Infusion Pump", 1, 1)]),
    ("Mohan Lal", 76, "Male", "Fractured femur", "Severe", False, 120, 95, 88, 0, "General", "bed",
     [("Wheelchair", 1, 1)]),
    ("Snehal Kale", 22, "Female", "Appendicitis (post-op)", "Moderate", False, 30, 98, 84, 0, "General", "bed", []),
    ("Ajay Thakur", 50, "Male", "Uncontrolled hypertension", "Moderate", False, 60, 97, 92, 0, "General", "bed", []),
    ("Pinky Rawat", 8, "Female", "Viral gastroenteritis with dehydration", "Moderate", True, 50, 98, 118, 0,
     "General", "wait", []),

    # ---------------- H2 Sunrise: ICU available ----------------
    ("Harish Menon", 69, "Male", "Acute myocardial infarction", "Critical", True, 20, 92, 112, 1, "ICU", "bed",
     [("Patient Monitor", 1, 1), ("Ventilator", 1, 1)]),
    ("Geeta Rao", 55, "Female", "Diabetic ketoacidosis", "Severe", True, 35, 95, 116, 1, "ICU", "bed",
     [("Patient Monitor", 1, 1)]),
    ("Arvind Joshi", 61, "Male", "Traumatic brain injury", "Critical", True, 10, 93, 58, 1, "ICU", "bed",
     [("Patient Monitor", 1, 1)]),
    ("Neelam Chawla", 38, "Female", "Community-acquired pneumonia", "Moderate", False, 80, 93, 98, 1, "General", "bed", []),
    ("Ravi Shankar", 44, "Male", "Kidney stone", "Mild", False, 90, 99, 86, 1, "General", "bed", []),
    ("Tara Singh", 70, "Female", "COPD exacerbation", "Severe", True, 45, 90, 108, 1, "General", "bed", []),
    ("Nikhil Bose", 27, "Male", "Typhoid fever", "Moderate", False, 60, 98, 96, 1, "General", "bed", []),
    ("Shobha Iyer", 66, "Female", "Hip replacement (post-op)", "Moderate", False, 30, 97, 80, 1, "General", "bed", []),
    ("Yusuf Khan", 19, "Male", "Asthma exacerbation", "Moderate", True, 25, 92, 112, 1, "General", "wait", []),
    ("Latika Sen", 48, "Female", "Cellulitis", "Mild", False, 40, 99, 82, 1, "General", "discharge",
     [("Wheelchair", 1, 1)]),

    # ---------------- H3 Green Valley: general beds full, low oxygen ----------------
    ("Bhavesh Patel", 62, "Male", "Community-acquired pneumonia", "Severe", True, 60, 91, 104, 2, "General", "bed",
     [("Oxygen Cylinder", 1, 1)]),
    ("Kamala Devi", 78, "Female", "COPD exacerbation", "Severe", False, 150, 89, 110, 2, "General", "bed",
     [("Oxygen Cylinder", 1, 1)]),
    ("Sahil Arora", 31, "Male", "Malaria", "Moderate", False, 70, 97, 100, 2, "General", "bed", []),
    ("Rupa Ghosh", 52, "Female", "Anaemia", "Mild", False, 100, 98, 94, 2, "General", "bed", []),
    ("Dev Malhotra", 12, "Male", "Asthma exacerbation", "Moderate", True, 35, 92, 122, 2, "General", "bed",
     [("Oxygen Cylinder", 1, 1)]),
    ("Pushpa Yadav", 68, "Female", "Urinary tract infection", "Mild", False, 180, 97, 90, 2, "General", "bed", []),
    ("Gopal Krishnan", 57, "Male", "Chest pain (evaluation)", "Moderate", True, 40, 96, 106, 2, "General", "bed", []),
    ("Zoya Mirza", 24, "Female", "Dengue fever", "Moderate", False, 85, 97, 104, 2, "General", "bed", []),
    ("Balu Naik", 83, "Male", "Community-acquired pneumonia", "Severe", True, 140, 88, 116, 2, "General", "wait",
     [("Oxygen Cylinder", 2, 0)]),
    ("Meena Kumari", 40, "Female", "Burns (15% TBSA)", "Severe", True, 65, 95, 120, 2, "General", "wait",
     [("Infusion Pump", 1, 0)]),
    ("Om Prakash", 60, "Male", "Stroke (ischemic)", "Severe", True, 30, 94, 90, 2, "ICU", "bed",
     [("Ventilator", 1, 1)]),

    # ---------------- H4 Lakeside: limited staff, no ambulance, O- blood short ----------------
    ("Ramesh Gawde", 54, "Male", "Upper GI bleed", "Critical", True, 20, 93, 126, 3, "ICU", "bed",
     [("Blood Unit (O-)", 2, 2)]),
    ("Savita Shinde", 73, "Female", "Septic shock", "Critical", True, 45, 87, 130, 3, "ICU", "bed",
     [("Ventilator", 1, 1)]),
    ("Anil Sawant", 47, "Male", "Road traffic injury with haemorrhage", "Critical", True, 50, 91, 136, 3, "ICU",
     "wait", [("Blood Unit (O-)", 3, 0)]),
    ("Kusum Bai", 65, "Female", "Uncontrolled diabetes", "Moderate", False, 110, 96, 92, 3, "General", "bed", []),
    ("Tejas Kulkarni", 16, "Male", "Fractured forearm", "Mild", False, 75, 99, 88, 3, "General", "bed", []),
    ("Rukhsana Shaikh", 36, "Female", "Typhoid fever", "Moderate", False, 95, 97, 102, 3, "General", "bed", []),
    ("Baburao Jagtap", 79, "Male", "Heart failure exacerbation", "Severe", True, 85, 91, 114, 3, "General", "bed",
     [("Oxygen Cylinder", 1, 1)]),

    # ---------------- H5 Hillview: good capacity ----------------
    ("Siddharth Rane", 26, "Male", "Polytrauma (road accident)", "Critical", True, 15, 92, 132, 4, "ICU", "bed",
     [("Blood Unit (O+)", 2, 2), ("Ventilator", 1, 1)]),
    ("Pallavi Shetty", 33, "Female", "Traumatic brain injury", "Critical", True, 10, 94, 54, 4, "ICU", "bed",
     [("Blood Unit (O+)", 2, 2)]),
    ("Harpreet Gill", 42, "Male", "Fractured pelvis", "Severe", True, 35, 96, 108, 4, "General", "bed",
     [("Wheelchair", 1, 1)]),
    ("Nandini Pillai", 30, "Female", "Head injury (minor)", "Moderate", True, 20, 99, 90, 4, "General", "bed", []),
    ("George Thomas", 58, "Male", "Burns (15% TBSA)", "Severe", True, 40, 96, 112, 4, "General", "bed", []),
    ("Aarav Deshpande", 4, "Male", "Minor laceration (observation)", "Mild", False, 30, 99, 110, 4, "None",
     "wait", []),
    ("Leela Dutta", 71, "Female", "Fractured wrist", "Mild", False, 60, 98, 84, 4, "General", "discharge",
     [("Infusion Pump", 1, 1)]),
]
