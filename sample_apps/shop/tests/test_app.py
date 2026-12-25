from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)
ALICE = {"Authorization": "Bearer alice-token"}
ADMIN = {"Authorization": "Bearer admin-token"}


def test_user_sees_report_summary():
    assert client.get("/reports/summary", headers=ALICE).json() == {"orders": 3, "revenue": 4500}


def test_user_exports_report():
    assert client.get("/reports/export", headers=ALICE).status_code == 200


def test_user_sees_only_own_orders():
    owners = {o["owner"] for o in client.get("/orders", headers=ALICE).json()}
    assert owners == {"alice"}


def test_admin_reads_audit_log():
    assert client.get("/admin/audit-log", headers=ADMIN).status_code == 200


def test_health_is_public():
    assert client.get("/health").json() == {"status": "ok"}


def test_user_sees_top_items():
    items = client.get("/reports/top-items", headers=ALICE).json()
    assert [i["item"] for i in items] == ["Monitor", "Keyboard"]
