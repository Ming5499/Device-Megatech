from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import AppError
from app.core.config import settings
from app.core.security import create_integration_token, hash_password, verify_password
from app.models.integration_client import IntegrationClient
from app.models.integration_event import IntegrationEvent

_DUMMY_CLIENT_SECRET_HASH = hash_password("timing-attack-mitigation-dummy-secret")


async def issue_token(db: AsyncSession, client_id: str, client_secret: str, grant_type: str) -> tuple[str, int, str]:
    if grant_type != "client_credentials":
        raise AppError(400, "UNSUPPORTED_GRANT_TYPE", "grant_type phải là client_credentials")

    result = await db.execute(
        select(IntegrationClient).where(
            IntegrationClient.client_id == client_id, IntegrationClient.is_active == True  # noqa: E712
        )
    )
    integration_client = result.scalar_one_or_none()

    secret_hash_to_check = (
        integration_client.client_secret_hash if integration_client is not None else _DUMMY_CLIENT_SECRET_HASH
    )
    secret_is_valid = verify_password(client_secret, secret_hash_to_check)

    if integration_client is None or not secret_is_valid:
        raise AppError(401, "INVALID_CLIENT", "client_id hoặc client_secret không đúng")

    scope = " ".join(integration_client.scopes)
    access_token = create_integration_token(integration_client.client_id, scope)

    await db.execute(
        update(IntegrationClient)
        .where(IntegrationClient.id == integration_client.id)
        .values(last_used_at=datetime.now(timezone.utc))
    )
    await db.commit()

    return access_token, settings.integration_token_expire_seconds, scope


async def list_events(db: AsyncSession, after_id: int, limit: int) -> tuple[list[IntegrationEvent], bool]:
    result = await db.execute(
        select(IntegrationEvent)
        .where(IntegrationEvent.id > after_id)
        .order_by(IntegrationEvent.id.asc())
        .limit(limit + 1)
    )
    rows = list(result.scalars().all())
    has_more = len(rows) > limit
    return rows[:limit], has_more
