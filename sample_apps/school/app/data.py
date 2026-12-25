"""In-memory demo data. Every person here is made up."""

TOKENS = {
    "teacher-token": {"name": "Tara", "role": "teacher", "subject": "math"},
    "student-token": {"name": "Sunil", "role": "student", "subject": ""},
}

STUDENTS = [
    {"id": 1, "name": "Sunil", "year": 9},
    {"id": 2, "name": "Maya", "year": 10},
]

GRADES = [
    {"student_id": 1, "subject": "math", "score": 70},
    {"student_id": 2, "subject": "math", "score": 90},
    {"student_id": 1, "subject": "art", "score": 85},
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

NOTICES = [{"title": "Sports day", "day": "Friday"}]
