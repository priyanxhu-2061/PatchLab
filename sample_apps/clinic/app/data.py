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


def find_record(records: list[dict], record_id: int) -> dict | None:
    for record in records:
        if record["id"] == record_id:
            return record
    return None
