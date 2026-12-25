import sqlite3

# In memory only. Every start of the app creates the same records again.
db = sqlite3.connect(":memory:", check_same_thread=False)
db.row_factory = sqlite3.Row

db.execute("CREATE TABLE supplies (id INTEGER, doctor TEXT, name TEXT)")
db.executemany("INSERT INTO supplies VALUES (?, ?, ?)", [
    (1, "Dev", "Gloves"),
    (2, "Mira", "Masks"),
    (3, "Dev", "Nurse's watch"),
])

db.execute("CREATE TABLE devices (id INTEGER, doctor TEXT, name TEXT)")
db.executemany("INSERT INTO devices VALUES (?, ?, ?)", [
    (1, "Dev", "Scanner"),
    (2, "Mira", "Scale"),
    (3, "Dev", "Doctor's bag"),
])

db.execute("CREATE TABLE contacts (id INTEGER, doctor TEXT, name TEXT)")
db.executemany("INSERT INTO contacts VALUES (?, ?, ?)", [
    (1, "Dev", "Lalit"),
    (2, "Mira", "Sita"),
    (3, "Dev", "O'Brien"),
])

db.execute("CREATE TABLE visits (id INTEGER, doctor TEXT, name TEXT)")
db.executemany("INSERT INTO visits VALUES (?, ?, ?)", [
    (1, "Dev", "Check-up"),
    (2, "Mira", "Vaccine"),
])
