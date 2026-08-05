import os

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.api.attendance import router as attendance_router
from app.api.auth import me_router, router as auth_router
from app.api.checkin_locations import router as checkin_locations_router
from app.api.dashboard import router as dashboard_router
from app.api.departments import router as departments_router
from app.api.devices import router as devices_router
from app.api.employees import router as employees_router
from app.api.errors import AppError
from app.api.holidays import router as holidays_router
from app.api.integration import router as integration_router
from app.api.kiosk import router as kiosk_router
from app.api.leave_allocations import router as leave_allocations_router
from app.api.leave_requests import router as leave_requests_router
from app.api.leave_types import router as leave_types_router
from app.api.offices import router as offices_router
from app.api.reports import router as reports_router
from app.api.settings import router as settings_router
from app.api.shifts import router as shifts_router
from app.api.webhook import router as webhook_router
from app.core.config import settings
from app.db.base import engine
from app.schemas.common import error_response
from app.services import upload_service

app = FastAPI(title="Fuwa AMS API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(me_router)
app.include_router(employees_router)
app.include_router(departments_router)
app.include_router(offices_router)
app.include_router(checkin_locations_router)
app.include_router(leave_types_router)
app.include_router(leave_allocations_router)
app.include_router(leave_requests_router)
app.include_router(holidays_router)
app.include_router(shifts_router)
app.include_router(devices_router)
app.include_router(webhook_router)
app.include_router(dashboard_router)
app.include_router(attendance_router)
app.include_router(reports_router)
app.include_router(kiosk_router)
app.include_router(settings_router)
app.include_router(integration_router)

os.makedirs(os.path.join(upload_service.UPLOADS_ROOT, "photos"), exist_ok=True)
app.mount("/uploads", StaticFiles(directory=upload_service.UPLOADS_ROOT), name="uploads")


@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError):
    return JSONResponse(
        status_code=exc.status_code,
        content=error_response(exc.code, exc.message, exc.details),
    )


@app.get("/health")
async def health_check():
    db_status = "ok"
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
    except Exception:
        db_status = "error"
    return {"status": "healthy" if db_status == "ok" else "degraded", "database": db_status}
