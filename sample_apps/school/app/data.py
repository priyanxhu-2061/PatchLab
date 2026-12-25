"""In-memory demo data. Every person here is made up."""

TOKENS = {
    "teacher-token": {"name": "Tara", "role": "teacher", "subject": "math", "student_id": 0},
    "student-token": {"name": "Sunil", "role": "student", "subject": "", "student_id": 1},
    "maya-token": {"name": "Maya", "role": "student", "subject": "", "student_id": 2},
}

STUDENTS = [
    {"id": 1, "name": "Sunil", "year": 9},
    {"id": 2, "name": "Maya", "year": 10},
]

GRADES = [
    {"id": 1, "student_id": 1, "subject": "math", "score": 70},
    {"id": 2, "student_id": 2, "subject": "math", "score": 90},
    {"id": 3, "student_id": 1, "subject": "art", "score": 85},
]

ATTENDANCE = [
    {"student_id": 1, "present": True},
    {"student_id": 1, "present": False},
    {"student_id": 2, "present": True},
]

STAFF = [
    {"name": "Tara", "phone": "555-0101"},
    {"name": "Om", "phone": "555-0102"},
]

ESSAYS = [
    {"id": 1, "student_id": 1, "title": "My village"},
    {"id": 2, "student_id": 2, "title": "The river"},
]

MESSAGES = [
    {"id": 1, "student_id": 2, "text": "Please see me after class"},
    {"id": 2, "student_id": 1, "text": "Well done on the test"},
]

# One page of each kind for every user.
ACCOUNTS = {
    "Sunil": {
        "nickname": "Sun", "hobby": "",
        "role": "student", "fee_discount": 0,
    },
    "Maya": {
        "nickname": "Sun", "hobby": "",
        "role": "student", "fee_discount": 0,
    },
}

HOMEWORKS = {
    "Sunil": {
        "title": "My river", "answer": "",
        "score": 0, "marked_by": "nobody",
    },
    "Maya": {
        "title": "My river", "answer": "",
        "score": 0, "marked_by": "nobody",
    },
}

CLUB_REQUESTS = {
    "Sunil": {
        "club": "Chess", "reason": "",
        "approved": False, "leader": False,
    },
    "Maya": {
        "club": "Chess", "reason": "",
        "approved": False, "leader": False,
    },
}


def find_record(records: list[dict], record_id: int) -> dict | None:
    for record in records:
        if record["id"] == record_id:
            return record
    return None
