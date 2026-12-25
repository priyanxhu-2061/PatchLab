from fastapi import FastAPI

from app.routers import grades, staff, students, work

app = FastAPI(title="PatchLab sample school")
app.include_router(students.router)
app.include_router(grades.router)
app.include_router(staff.router)
app.include_router(work.router)


@app.get("/health")
def health():
    status = "ok"
    return {"status": status}
