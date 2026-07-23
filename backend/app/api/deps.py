from fastapi import Cookie, Depends, Header
from jose.exceptions import ExpiredSignatureError, JWTError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import AppError
from app.core.redis_client import get_redis
from app.core.security import decode_access_token
from app.db.deps import get_db
from app.models.kiosk_token import KioskToken
from app.services.auth_service import is_token_blacklisted
from app.services.kiosk_service import validate_and_touch_kiosk_token


async def get_current_employee(authorization: str | None = Header(default=None)) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise AppError(401, "TOKEN_EXPIRED", "Thiếu hoặc sai định dạng Authorization header")

    token = authorization.removeprefix("Bearer ").strip()

    if await is_token_blacklisted(get_redis(), token):
        raise AppError(401, "TOKEN_REVOKED", "Token đã bị revoke (logout)")

    try:
        payload = decode_access_token(token)
    except ExpiredSignatureError:
        raise AppError(401, "TOKEN_EXPIRED", "JWT token đã hết hạn")
    except JWTError:
        raise AppError(401, "TOKEN_EXPIRED", "Token không hợp lệ")

    return {"id": payload["sub"], "role": payload["role"], "raw_token": token}


def require_role(*roles: str):
    async def _dependency(current: dict = Depends(get_current_employee)) -> dict:
        if current["role"] not in roles:
            raise AppError(403, "FORBIDDEN", "Token hợp lệ nhưng role không đủ quyền")
        return current

    return _dependency


async def get_kiosk_context(
    fuwa_kiosk_token: str | None = Cookie(default=None), db: AsyncSession = Depends(get_db)
) -> KioskToken:
    return await validate_and_touch_kiosk_token(db, fuwa_kiosk_token)
