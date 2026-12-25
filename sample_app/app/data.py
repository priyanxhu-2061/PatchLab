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
