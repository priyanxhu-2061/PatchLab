from fastapi import FastAPI

from app.routers import devices, grades, pages, search, staff, students, work, years

app = FastAPI(title="PatchLab sample school")
app.include_router(students.router)
app.include_router(grades.router)
app.include_router(staff.router)
app.include_router(work.router)
app.include_router(search.router)
app.include_router(years.router)
app.include_router(pages.router)
app.include_router(devices.router)


@app.get("/health")
def health():
    status = "ok"
    return {"status": status}
