import sqlite3

# In memory only. Every start of the app creates the same records again.
db = sqlite3.connect(":memory:", check_same_thread=False)
db.row_factory = sqlite3.Row

db.execute("CREATE TABLE wishes (id INTEGER, owner TEXT, name TEXT)")
db.executemany("INSERT INTO wishes VALUES (?, ?, ?)", [
    (1, "alice", "Mug"),
    (2, "bob", "Lamp"),
    (3, "alice", "Baker's hat"),
])

db.execute("CREATE TABLE gift_cards (id INTEGER, owner TEXT, name TEXT)")
db.executemany("INSERT INTO gift_cards VALUES (?, ?, ?)", [
    (1, "alice", "Dashain"),
    (2, "bob", "Birthday"),
    (3, "alice", "Mother's day"),
])

db.execute("CREATE TABLE reviews (id INTEGER, owner TEXT, name TEXT)")
db.executemany("INSERT INTO reviews VALUES (?, ?, ?)", [
    (1, "alice", "Keyboard"),
    (2, "bob", "Monitor"),
    (3, "alice", "Chef's knife"),
])

db.execute("CREATE TABLE returns (id INTEGER, owner TEXT, name TEXT)")
db.executemany("INSERT INTO returns VALUES (?, ?, ?)", [
    (1, "alice", "Charger"),
    (2, "bob", "Desk lamp"),
])
