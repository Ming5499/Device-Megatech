from fastapi import APIRouter, Cookie, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_role
from app.core.config import settings
from app.db.deps import get_db
from app.schemas.auth import LoginRequest
from app.schemas.common import success_response
from app.schemas.kiosk import KioskTokenCreate
from app.services import auth_service
from app.services import kiosk_service

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login")
async def login(payload: LoginRequest, response: Response, db: AsyncSession = Depends(get_db)):
    access_token, raw_refresh, employee = await auth_service.login(db, payload.email, payload.password)

    response.set_cookie(
        key="fuwa_refresh",
        value=raw_refresh,
        httponly=True,
        samesite="strict",
        secure=not settings.debug,
        max_age=settings.refresh_token_expire_days * 24 * 3600,
    )

    return success_response(
        {
            "access_token": access_token,
            "token_type": "bearer",
            "expires_in": settings.access_token_expire_minutes * 60,
            "user": {
                "id": str(employee.id),
                "full_name": employee.full_name,
                "email": employee.email,
                "role": employee.role,
            },
        }
    )


@router.post("/refresh")
async def refresh(fuwa_refresh: str | None = Cookie(default=None), db: AsyncSession = Depends(get_db)):
    access_token = await auth_service.refresh_access_token(db, fuwa_refresh)
    return success_response({"access_token": access_token, "expires_in": settings.access_token_expire_minutes * 60})


from app.api.deps import get_current_employee
from app.core.redis_client import get_redis


@router.post("/logout")
async def logout(current=Depends(get_current_employee)):
    await auth_service.logout(get_redis(), current["raw_token"])
    return success_response({"message": "Đăng xuất thành công"})


import uuid as uuid_module

from app.schemas.auth import ChangePasswordRequest

me_router = APIRouter(prefix="/api/me", tags=["me"])


@me_router.patch("/password")
async def change_my_password(
    payload: ChangePasswordRequest,
    current: dict = Depends(get_current_employee),
    db: AsyncSession = Depends(get_db),
):
    await auth_service.change_password(db, current["id"], payload.current_password, payload.new_password)
    return success_response({"message": "Đổi mật khẩu thành công"})


@router.post("/kiosk-token")
async def create_kiosk_token_route(
    payload: KioskTokenCreate,
    current: dict = Depends(require_role("DIRECTOR")),
    db: AsyncSession = Depends(get_db),
):
    result = await kiosk_service.create_kiosk_token(db, payload.device_id, payload.office_id, current["id"])
    return success_response(result)
