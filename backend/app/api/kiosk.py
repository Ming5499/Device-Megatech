from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.deps import get_db
from app.schemas.common import success_response
from app.services import kiosk_service

router = APIRouter(prefix="/api/kiosk", tags=["kiosk"])


@router.get("/session")
async def kiosk_session(
    response: Response,
    t: str = Query(...),
    db: AsyncSession = Depends(get_db),
):
    kiosk = await kiosk_service.validate_and_touch_kiosk_token(db, t)
    response.set_cookie(
        key="fuwa_kiosk_token",
        value=kiosk.token,
        httponly=True,
        samesite="strict",
        secure=not settings.debug,
    )
    return success_response({"message": "Kiosk session established"})
