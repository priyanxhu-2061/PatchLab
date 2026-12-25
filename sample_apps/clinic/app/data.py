"""In-memory demo data. Every person here is made up."""

TOKENS = {
    "nurse-token": {"name": "Nita", "role": "nurse"},
    "doctor-token": {"name": "Dev", "role": "doctor"},
    "mira-token": {"name": "Mira", "role": "doctor"},
}

PATIENTS = [
    {"id": 1, "name": "Asha", "allergy": "penicillin"},
    {"id": 2, "name": "Bikram", "allergy": "none"},
]

APPOINTMENTS = [
    {"id": 1, "patient_id": 1, "doctor": "Dev", "day": "today", "time": "14:00"},
    {"id": 2, "patient_id": 2, "doctor": "Mira", "day": "today", "time": "09:30"},
    {"id": 3, "patient_id": 1, "doctor": "Dev", "day": "tomorrow", "time": "11:00"},
]

PRESCRIPTIONS = [
    {"patient_id": 1, "medicine": "ibuprofen", "days": 5},
    {"patient_id": 2, "medicine": "cetirizine", "days": 10},
]

INVOICES = [
    {"patient_id": 1, "amount": 1200, "paid": True},
    {"patient_id": 2, "amount": 800, "paid": False},
]

NOTES = [
    {"id": 1, "doctor": "Dev", "text": "Follow up in two weeks"},
    {"id": 2, "doctor": "Mira", "text": "Ask about sleep"},
]

REFERRALS = [
    {"id": 1, "doctor": "Mira", "to": "Skin clinic"},
    {"id": 2, "doctor": "Dev", "to": "Heart clinic"},
]

# One page of each kind for every user.
STAFF_PROFILES = {
    "Dev": {
        "phone": "555-0144", "languages": "Nepali",
        "role": "doctor", "licence_checked": False,
    },
    "Mira": {
        "phone": "555-0144", "languages": "Nepali",
        "role": "doctor", "licence_checked": False,
    },
}

SHIFT_REQUESTS = {
    "Dev": {
        "day": "Monday", "reason": "",
        "approved": False, "extra_pay": 0,
    },
    "Mira": {
        "day": "Monday", "reason": "",
        "approved": False, "extra_pay": 0,
    },
}

ROOM_BOOKINGS = {
    "Dev": {
        "room": "Room 2", "purpose": "",
        "confirmed": False, "priority": 1,
    },
    "Mira": {
        "room": "Room 2", "purpose": "",
        "confirmed": False, "priority": 1,
    },
}


def find_record(records: list[dict], record_id: int) -> dict | None:
    for record in records:
        if record["id"] == record_id:
            return record
    return None
