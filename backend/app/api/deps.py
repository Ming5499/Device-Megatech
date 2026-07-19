from fastapi import Header
from jose.exceptions import ExpiredSignatureError, JWTError

from app.api.errors import AppError
from app.core.redis_client import get_redis
from app.core.security import decode_access_token
from app.services.auth_service import is_token_blacklisted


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
