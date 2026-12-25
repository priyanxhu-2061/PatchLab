from fastapi import FastAPI

from app.routers import appointments, billing, patients

app = FastAPI(title="PatchLab sample clinic")
app.include_router(patients.router)
app.include_router(appointments.router)
app.include_router(billing.router)


@app.get("/health")
def health():
    status = "ok"
    return {"status": status}
