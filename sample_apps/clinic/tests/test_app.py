from fastapi.testclient import TestClient
from app.main import app
from app.sessions import make_token

client = TestClient(app)
NURSE = {"Authorization": "Bearer nurse-token"}
DOCTOR = {"Authorization": "Bearer doctor-token"}


def test_staff_search_patients():
    names = [p["name"] for p in client.get("/patients?search=ash", headers=NURSE).json()]
    assert names == ["Asha"]


def test_staff_see_prescriptions_of_one_patient():
    found = client.get("/patients/2/prescriptions", headers=NURSE).json()
    assert [p["medicine"] for p in found] == ["cetirizine"]


def test_todays_appointments_are_in_order():
    today = client.get("/appointments/today", headers=NURSE).json()
    assert [a["time"] for a in today] == ["09:30", "14:00"]


def test_doctor_sees_own_appointments():
    own = client.get("/appointments/mine", headers=DOCTOR).json()
    assert {a["doctor"] for a in own} == {"Dev"}


def test_billing_report():
    report = client.get("/billing/report", headers=NURSE).json()
    assert report == {"billed": 2000, "unpaid": 800}


def test_health_is_public():
    assert client.get("/health").json() == {"status": "ok"}


def test_doctor_opens_own_records():
    assert client.get("/appointments/1", headers=DOCTOR).json()["time"] == "14:00"
    assert client.get("/notes/1", headers=DOCTOR).json()["doctor"] == "Dev"
    assert client.get("/referrals/2", headers=DOCTOR).json()["to"] == "Heart clinic"


def test_missing_note():
    assert client.get("/notes/99", headers=DOCTOR).status_code == 404


def test_search_finds_only_own_records():
    for path, own, other in [
        ("/supplies/find", "Gloves", "Masks"),
        ("/devices/find", "Scanner", "Scale"),
        ("/contacts/find", "Lalit", "Sita"),
    ]:
        found = client.get(path, params={"name": own}, headers=DOCTOR)
        assert found.json()["name"] == own
        assert client.get(path, params={"name": other}, headers=DOCTOR).status_code == 404


def test_this_year_works_and_old_years_fail_politely():
    for name in ("lab-reports", "visits", "insurance"):
        assert client.get(f"/{name}/2026", headers=DOCTOR).status_code == 200
        assert client.get(f"/{name}/2019", headers=DOCTOR).status_code == 503


def test_visits_lists_only_own_records():
    found = client.get("/visits/2026", headers=DOCTOR).json()
    assert [record["name"] for record in found] == ["Check-up"]


def test_user_changes_own_pages():
    for path, change, staff_fields in [
        ("/staff-profile", {"phone": "555-9876"}, {"role", "licence_checked"}),
        ("/shift-request", {"day": "Saturday"}, {"approved", "extra_pay"}),
        ("/room-booking", {"room": "Room 14"}, {"confirmed", "priority"}),
    ]:
        assert client.patch(path, json=change, headers=DOCTOR).status_code == 200
        page = client.get(path, headers=DOCTOR).json()
        assert change.items() <= page.items()
        assert staff_fields <= page.keys()


def test_device_logins():
    for path, header, kind in [
        ("/desk/today", "X-Desk-Session", "desk"),
        ("/tablet/rounds", "X-Tablet-Token", "tablet"),
        ("/visiting/notice", "X-Visitor-Pass", "visitor"),
    ]:
        token = make_token("Dev", kind, seconds=600)
        assert client.get(path, headers={header: token}).json()["for"] == "Dev"
        assert client.get(path, headers={header: token + "0"}).status_code == 401
        assert client.get(path).status_code == 401
