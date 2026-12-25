from fastapi.testclient import TestClient
from app.main import app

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


def test_opening_hours_are_public():
    assert client.get("/opening-hours").status_code == 200
