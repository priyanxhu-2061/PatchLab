from fastapi.testclient import TestClient
from app.main import app
from app.sessions import make_token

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


def test_user_opens_own_order():
    assert client.get("/orders/1", headers=ALICE).json()["item"] == "Keyboard"


def test_user_opens_own_invoice():
    invoice = client.get("/orders/1/invoice", headers=ALICE).json()
    assert invoice == {"order": 1, "tax": 195, "total": 1695}


def test_user_sees_own_addresses():
    assert [a["id"] for a in client.get("/addresses", headers=ALICE).json()] == [1]
    assert client.get("/addresses/1", headers=ALICE).json()["city"] == "Pokhara"


def test_missing_order():
    assert client.get("/orders/99", headers=ALICE).status_code == 404


def test_search_finds_only_own_records():
    for path, own, other in [
        ("/wishlist/find", "Mug", "Lamp"),
        ("/gift-cards/find", "Dashain", "Birthday"),
        ("/reviews/find", "Keyboard", "Monitor"),
    ]:
        found = client.get(path, params={"name": own}, headers=ALICE)
        assert found.json()["name"] == own
        assert client.get(path, params={"name": other}, headers=ALICE).status_code == 404


def test_this_year_works_and_old_years_fail_politely():
    for name in ("receipts", "returns", "deliveries"):
        assert client.get(f"/{name}/2026", headers=ALICE).status_code == 200
        assert client.get(f"/{name}/2019", headers=ALICE).status_code == 503


def test_returns_lists_only_own_records():
    found = client.get("/returns/2026", headers=ALICE).json()
    assert [record["name"] for record in found] == ["Charger"]


def test_user_changes_own_pages():
    for path, change, staff_fields in [
        ("/profile", {"city": "Tansen"}, {"role", "credit"}),
        ("/subscription", {"box_size": "family-size"}, {"price", "free_months"}),
        ("/seller-page", {"headline": "Repaired radios"}, {"verified", "commission"}),
    ]:
        assert client.patch(path, json=change, headers=ALICE).status_code == 200
        page = client.get(path, headers=ALICE).json()
        assert change.items() <= page.items()
        assert staff_fields <= page.keys()


def test_device_logins():
    for path, header, kind in [
        ("/basket", "X-Session", "browser"),
        ("/phone/home", "X-Phone-Token", "phone"),
        ("/courier/stops", "X-Courier-Token", "courier"),
    ]:
        token = make_token("alice", kind, seconds=600)
        assert client.get(path, headers={header: token}).json()["for"] == "alice"
        assert client.get(path, headers={header: token + "0"}).status_code == 401
        assert client.get(path).status_code == 401
