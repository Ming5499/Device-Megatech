from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_role
from app.db.deps import get_db
from app.schemas.common import success_response
from app.schemas.settings import SettingsUpdate
from app.services import settings_service

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("")
async def get_settings_route(
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    result = await settings_service.get_settings(db)
    return success_response(result)


@router.patch("")
async def update_settings_route(
    payload: SettingsUpdate,
    current: dict = Depends(require_role("DIRECTOR")),
    db: AsyncSession = Depends(get_db),
):
    await settings_service.update_settings(db, payload)
    return success_response({"message": "Cài đặt đã được cập nhật"})


@router.post("/logo")
async def upload_logo(
    logo: UploadFile = File(...),
    current: dict = Depends(require_role("DIRECTOR")),
    db: AsyncSession = Depends(get_db),
):
    logo_url = await settings_service.update_company_logo(db, logo)
    return success_response({"logo_url": logo_url})
