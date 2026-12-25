from fastapi import FastAPI

from app.routers import addresses, admin, devices, documents, orders, pages, reports, search

app = FastAPI(title="PatchLab sample shop")
app.include_router(orders.router)
app.include_router(addresses.router)
app.include_router(reports.router)
app.include_router(admin.router)
app.include_router(search.router)
app.include_router(documents.router)
app.include_router(pages.router)
app.include_router(devices.router)


@app.get("/health")
def health():
    status = "ok"
    return {"status": status}
