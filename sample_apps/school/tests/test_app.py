from fastapi.testclient import TestClient
from app.main import app
from app.sessions import make_token

client = TestClient(app)
TEACHER = {"X-Token": "teacher-token"}
STUDENT = {"X-Token": "student-token"}


def test_teacher_lists_students_of_one_year():
    students = client.get("/students?year=10", headers=TEACHER).json()
    assert [s["name"] for s in students] == ["Maya"]


def test_attendance_report():
    report = client.get("/students/attendance", headers=TEACHER).json()
    assert report == {"present": 2, "absent": 1}


def test_grade_summary():
    assert client.get("/grades/summary", headers=TEACHER).json() == {"math": 80, "art": 85}


def test_teacher_sees_grades_of_own_subject():
    grades = client.get("/grades/my-subject", headers=TEACHER).json()
    assert {g["subject"] for g in grades} == {"math"}


def test_staff_contacts():
    contacts = client.get("/staff/contacts", headers=TEACHER).json()
    assert contacts["Om"] == "555-0102"


def test_health_is_public():
    assert client.get("/health").json() == {"status": "ok"}


def test_student_opens_own_records():
    assert client.get("/grades/3", headers=STUDENT).json()["score"] == 85
    assert client.get("/essays/1", headers=STUDENT).json()["title"] == "My village"
    assert client.get("/messages/2", headers=STUDENT).json()["text"] == "Well done on the test"


def test_missing_essay():
    assert client.get("/essays/99", headers=STUDENT).status_code == 404


def test_search_finds_only_own_records():
    for path, own, other in [
        ("/clubs/find", "Chess", "Drama"),
        ("/books/find", "Muna Madan", "Seto Bagh"),
        ("/trips/find", "Pokhara", "Lumbini"),
    ]:
        found = client.get(path, params={"name": own}, headers=STUDENT)
        assert found.json()["name"] == own
        assert client.get(path, params={"name": other}, headers=STUDENT).status_code == 404


def test_this_year_works_and_old_years_fail_politely():
    for name in ("certificates", "exams", "buses"):
        assert client.get(f"/{name}/2026", headers=STUDENT).status_code == 200
        assert client.get(f"/{name}/2019", headers=STUDENT).status_code == 503


def test_exams_lists_only_own_records():
    found = client.get("/exams/2026", headers=STUDENT).json()
    assert [record["name"] for record in found] == ["Algebra"]


def test_user_changes_own_pages():
    for path, change, staff_fields in [
        ("/account", {"nickname": "Rocket"}, {"role", "fee_discount"}),
        ("/homework", {"title": "My mountain"}, {"score", "marked_by"}),
        ("/club-request", {"club": "Robotics"}, {"approved", "leader"}),
    ]:
        assert client.patch(path, json=change, headers=STUDENT).status_code == 200
        page = client.get(path, headers=STUDENT).json()
        assert change.items() <= page.items()
        assert staff_fields <= page.keys()


def test_device_logins():
    for path, header, kind in [
        ("/web/news", "X-Web-Session", "web"),
        ("/parents/letter", "X-Parent-Link", "parent"),
        ("/exam-room/rules", "X-Exam-Pass", "exam"),
    ]:
        token = make_token("Sunil", kind, seconds=600)
        assert client.get(path, headers={header: token}).json()["for"] == "Sunil"
        assert client.get(path, headers={header: token + "0"}).status_code == 401
        assert client.get(path).status_code == 401
