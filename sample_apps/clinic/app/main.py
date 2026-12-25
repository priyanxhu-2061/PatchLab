from fastapi import FastAPI

from app.routers import appointments, billing, patients, records

app = FastAPI(title="PatchLab sample clinic")
app.include_router(patients.router)
app.include_router(appointments.router)
app.include_router(billing.router)
app.include_router(records.router)


@app.get("/health")
def health():
    status = "ok"
    return {"status": status}
