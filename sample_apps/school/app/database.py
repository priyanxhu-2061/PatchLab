import sqlite3

# In memory only. Every start of the app creates the same records again.
db = sqlite3.connect(":memory:", check_same_thread=False)
db.row_factory = sqlite3.Row

db.execute("CREATE TABLE clubs (id INTEGER, student_id INTEGER, name TEXT)")
db.executemany("INSERT INTO clubs VALUES (?, ?, ?)", [
    (1, 1, "Chess"),
    (2, 2, "Drama"),
    (3, 1, "Children's choir"),
])

db.execute("CREATE TABLE books (id INTEGER, student_id INTEGER, name TEXT)")
db.executemany("INSERT INTO books VALUES (?, ?, ?)", [
    (1, 1, "Muna Madan"),
    (2, 2, "Seto Bagh"),
    (3, 1, "Charlotte's Web"),
])

db.execute("CREATE TABLE trips (id INTEGER, student_id INTEGER, name TEXT)")
db.executemany("INSERT INTO trips VALUES (?, ?, ?)", [
    (1, 1, "Pokhara"),
    (2, 2, "Lumbini"),
    (3, 1, "Queen's Forest"),
])

db.execute("CREATE TABLE exams (id INTEGER, student_id INTEGER, name TEXT)")
db.executemany("INSERT INTO exams VALUES (?, ?, ?)", [
    (1, 1, "Algebra"),
    (2, 2, "Drawing"),
])
