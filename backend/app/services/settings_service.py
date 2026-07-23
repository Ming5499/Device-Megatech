from datetime import datetime, time, timezone

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.company import Company
from app.schemas.settings import SettingsUpdate
from app.services import upload_service


def _parse_time(value: str) -> time:
    hh, mm = value.split(":")
    return time(int(hh), int(mm))


async def get_settings(db: AsyncSession) -> dict:
    company = (await db.execute(select(Company).limit(1))).scalar_one()
    return {
        "company_name": company.name,
        "address": company.address,
        "timezone": company.timezone,
        "gps_radius_meters": company.gps_radius_meters,
        "default_start_time": company.default_start_time.strftime("%H:%M"),
        "default_end_time": company.default_end_time.strftime("%H:%M"),
        "default_tolerance_minutes": company.default_tolerance_min,
        "default_work_days": company.default_work_days,
        "logo_url": company.logo_url,
    }


async def update_settings(db: AsyncSession, data: SettingsUpdate) -> None:
    company = (await db.execute(select(Company).limit(1))).scalar_one()
    updates = {k: v for k, v in data.model_dump(exclude_unset=True).items() if v is not None}

    if "company_name" in updates:
        company.name = updates.pop("company_name")
    if "default_start_time" in updates:
        company.default_start_time = _parse_time(updates.pop("default_start_time"))
    if "default_end_time" in updates:
        company.default_end_time = _parse_time(updates.pop("default_end_time"))
    if "default_tolerance_minutes" in updates:
        company.default_tolerance_min = updates.pop("default_tolerance_minutes")
    for field, value in updates.items():
        setattr(company, field, value)

    company.updated_at = datetime.now(timezone.utc)
    await db.commit()


async def update_company_logo(db: AsyncSession, file: UploadFile) -> str:
    company = (await db.execute(select(Company).limit(1))).scalar_one()
    logo_url = await upload_service.validate_and_save_image(file, "logo.png", "PNG")
    company.logo_url = logo_url
    company.updated_at = datetime.now(timezone.utc)
    await db.commit()
    return logo_url
