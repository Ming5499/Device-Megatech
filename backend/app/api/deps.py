from fastapi import Cookie, Depends, Header
from jose.exceptions import ExpiredSignatureError, JWTError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import AppError
from app.core.redis_client import get_redis
from app.core.security import decode_access_token, decode_integration_token
from app.db.deps import get_db
from app.models.integration_client import IntegrationClient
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

    role = payload.get("role")
    if role is None:
        # A token signed with our SECRET_KEY but without a "role" claim -- e.g. an
        # integration client-credentials token (see app.core.security.create_integration_token)
        # replayed against an employee route. Reject cleanly instead of crashing on
        # payload["role"] below.
        raise AppError(401, "TOKEN_EXPIRED", "Token không hợp lệ")

    return {"id": payload["sub"], "role": role, "raw_token": token}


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


async def get_current_integration_client(
    authorization: str | None = Header(default=None), db: AsyncSession = Depends(get_db)
) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise AppError(401, "TOKEN_EXPIRED", "Thiếu hoặc sai định dạng Authorization header")

    token = authorization.removeprefix("Bearer ").strip()

    try:
        payload = decode_integration_token(token)
    except ExpiredSignatureError:
        raise AppError(401, "TOKEN_EXPIRED", "Integration token đã hết hạn")
    except JWTError:
        raise AppError(401, "INVALID_TOKEN", "Integration token không hợp lệ")

    # A valid JWT signature/exp alone isn't enough: a client revoked (is_active=false)
    # AFTER this token was issued must lose access immediately, not just once the token's
    # own TTL (up to integration_token_expire_seconds) runs out. issue_token() only checks
    # is_active when MINTING a new token, so this per-request DB check is the only place
    # that closes the gap. One indexed lookup per /events call is acceptable -- the Hub
    # polls on a Prefect schedule (minutes apart), not per end-user request.
    result = await db.execute(select(IntegrationClient).where(IntegrationClient.client_id == payload["sub"]))
    integration_client = result.scalar_one_or_none()
    if integration_client is None or not integration_client.is_active:
        raise AppError(401, "TOKEN_EXPIRED", "Client đã bị thu hồi")

    scope = payload.get("scope", "")
    if "hr:read" not in scope.split():
        raise AppError(403, "FORBIDDEN", "Token không có scope hr:read")

    return {"client_id": payload["sub"], "scope": scope}
