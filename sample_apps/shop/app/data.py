"""In-memory demo data. Nothing here is real."""

TOKENS = {
    "alice-token": {"name": "alice", "role": "user"},
    "bob-token": {"name": "bob", "role": "user"},
    "admin-token": {"name": "admin", "role": "admin"},
}

ORDERS = [
    {"id": 1, "owner": "alice", "item": "Keyboard", "total": 1500},
    {"id": 2, "owner": "alice", "item": "Mouse", "total": 500},
    {"id": 3, "owner": "bob", "item": "Monitor", "total": 2500},
]

AUDIT_LOG = [
    {"actor": "alice", "action": "created order 1"},
    {"actor": "bob", "action": "created order 3"},
    {"actor": "admin", "action": "exported report"},
]

ADDRESSES = [
    {"id": 1, "owner": "alice", "city": "Pokhara"},
    {"id": 2, "owner": "bob", "city": "Lalitpur"},
]

# One page of each kind for every user.
PROFILES = {
    "alice": {
        "city": "Pokhara", "phone": "555-0101",
        "role": "customer", "credit": 200,
    },
    "bob": {
        "city": "Pokhara", "phone": "555-0101",
        "role": "customer", "credit": 200,
    },
}

SUBSCRIPTIONS = {
    "alice": {
        "box_size": "small", "note": "",
        "price": 900, "free_months": 0,
    },
    "bob": {
        "box_size": "small", "note": "",
        "price": 900, "free_months": 0,
    },
}

SELLER_PAGES = {
    "alice": {
        "headline": "Old keyboards", "about": "",
        "verified": False, "commission": 12,
    },
    "bob": {
        "headline": "Old keyboards", "about": "",
        "verified": False, "commission": 12,
    },
}


def find_record(records: list[dict], record_id: int) -> dict | None:
    for record in records:
        if record["id"] == record_id:
            return record
    return None
