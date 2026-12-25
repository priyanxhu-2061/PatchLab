from fastapi import FastAPI

from app.routers import appointments, billing, patients

app = FastAPI(title="PatchLab sample clinic")
app.include_router(patients.router)
app.include_router(appointments.router)
app.include_router(billing.router)


@app.get("/opening-hours")
def opening_hours():
    hours = {"weekdays": "08:00-17:00", "saturday": "09:00-12:00"}
    return hours
