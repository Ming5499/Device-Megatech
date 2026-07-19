import hashlib
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import AppError
from app.core.config import settings
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    verify_password,
)
from app.models.employee import Employee
from app.models.refresh_token import RefreshToken

_DUMMY_PASSWORD_HASH = hash_password("timing-attack-mitigation-dummy-password")


async def login(db: AsyncSession, email: str, password: str) -> tuple[str, str, Employee]:
    result = await db.execute(
        select(Employee).where(Employee.email == email, Employee.is_active == True)  # noqa: E712
    )
    employee = result.scalar_one_or_none()

    password_hash_to_check = employee.password_hash if employee is not None else _DUMMY_PASSWORD_HASH
    password_is_valid = verify_password(password, password_hash_to_check)

    if employee is None or not password_is_valid:
        raise AppError(401, "INVALID_CREDENTIALS", "Email hoặc mật khẩu không đúng")

    access_token = create_access_token(str(employee.id), employee.role)
    raw_refresh, hashed_refresh = generate_refresh_token()

    db.add(
        RefreshToken(
            id=uuid.uuid4(),
            employee_id=employee.id,
            token_hash=hashed_refresh,
            expires_at=datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_expire_days),
            is_revoked=False,
            created_at=datetime.now(timezone.utc),
        )
    )
    await db.execute(
        update(Employee).where(Employee.id == employee.id).values(last_login_at=datetime.now(timezone.utc))
    )
    await db.commit()

    return access_token, raw_refresh, employee


async def refresh_access_token(db: AsyncSession, raw_refresh_token: str | None) -> str:
    if not raw_refresh_token:
        raise AppError(401, "TOKEN_EXPIRED", "Refresh token không hợp lệ hoặc đã hết hạn")

    hashed = hashlib.sha256(raw_refresh_token.encode()).hexdigest()
    result = await db.execute(select(RefreshToken).where(RefreshToken.token_hash == hashed))
    token_row = result.scalar_one_or_none()

    if (
        token_row is None
        or token_row.is_revoked
        or token_row.expires_at < datetime.now(timezone.utc)
    ):
        raise AppError(401, "TOKEN_EXPIRED", "Refresh token không hợp lệ hoặc đã hết hạn")

    emp_result = await db.execute(
        select(Employee).where(Employee.id == token_row.employee_id, Employee.is_active == True)  # noqa: E712
    )
    employee = emp_result.scalar_one_or_none()
    if employee is None:
        raise AppError(401, "TOKEN_EXPIRED", "Refresh token không hợp lệ hoặc đã hết hạn")
    return create_access_token(str(employee.id), employee.role)


async def revoke_all_refresh_tokens(db: AsyncSession, employee_id) -> None:
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.employee_id == employee_id, RefreshToken.is_revoked == False)  # noqa: E712
        .values(is_revoked=True, revoked_at=datetime.now(timezone.utc))
    )


def hash_temp_password(plain: str) -> str:
    return hash_password(plain)


from jose import jwt as jose_jwt


async def is_token_blacklisted(redis_client, access_token: str) -> bool:
    return bool(await redis_client.exists(f"blacklist:{access_token}"))


async def logout(redis_client, access_token: str) -> None:
    payload = jose_jwt.get_unverified_claims(access_token)
    exp = payload.get("exp", 0)
    ttl = max(int(exp - datetime.now(timezone.utc).timestamp()), 1)
    await redis_client.set(f"blacklist:{access_token}", "1", ex=ttl)


async def change_password(db: AsyncSession, employee_id: str, current_password: str, new_password: str) -> None:
    result = await db.execute(select(Employee).where(Employee.id == employee_id))
    employee = result.scalar_one()

    if not verify_password(current_password, employee.password_hash):
        raise AppError(401, "INVALID_CREDENTIALS", "Mật khẩu hiện tại không đúng")

    await db.execute(
        update(Employee).where(Employee.id == employee_id).values(password_hash=hash_password(new_password))
    )
    await revoke_all_refresh_tokens(db, employee_id)
    await db.commit()
