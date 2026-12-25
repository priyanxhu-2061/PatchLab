from fastapi import FastAPI

from app.routers import addresses, admin, orders, reports

app = FastAPI(title="PatchLab sample shop")
app.include_router(orders.router)
app.include_router(addresses.router)
app.include_router(reports.router)
app.include_router(admin.router)


@app.get("/health")
def health():
    status = "ok"
    return {"status": status}
