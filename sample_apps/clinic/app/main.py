from fastapi import FastAPI

from app.routers import appointments, billing, history, pages, patients, records, search

app = FastAPI(title="PatchLab sample clinic")
app.include_router(patients.router)
app.include_router(appointments.router)
app.include_router(billing.router)
app.include_router(records.router)
app.include_router(search.router)
app.include_router(history.router)
app.include_router(pages.router)


@app.get("/health")
def health():
    status = "ok"
    return {"status": status}
