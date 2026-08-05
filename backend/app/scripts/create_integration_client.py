import argparse
import asyncio
import secrets
import uuid
from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import AppError
from app.core.security import hash_password
from app.db.base import async_session_factory
from app.models.integration_client import IntegrationClient


async def create_integration_client(
    db: AsyncSession, name: str, client_id: str, scopes: list[str]
) -> tuple[IntegrationClient, str]:
    raw_secret = secrets.token_urlsafe(32)
    integration_client = IntegrationClient(
        id=uuid.uuid4(),
        client_id=client_id,
        client_secret_hash=hash_password(raw_secret),
        name=name,
        scopes=scopes,
        is_active=True,
        created_at=datetime.now(timezone.utc),
    )
    db.add(integration_client)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        if "uq_integration_clients_client_id" in str(exc.orig):
            raise AppError(409, "CLIENT_ID_EXISTS", "client_id đã tồn tại")
        raise
    await db.refresh(integration_client)
    return integration_client, raw_secret


async def _main() -> None:
    parser = argparse.ArgumentParser(description="Tạo integration client mới (vd: cho Fuwa Integration Hub)")
    parser.add_argument("--name", required=True)
    parser.add_argument("--client-id", required=True)
    parser.add_argument("--scopes", default="hr:read", help="Cách nhau bằng dấu phẩy, vd: hr:read")
    args = parser.parse_args()

    scopes = [s.strip() for s in args.scopes.split(",") if s.strip()]

    async with async_session_factory() as session:
        integration_client, raw_secret = await create_integration_client(
            session, args.name, args.client_id, scopes
        )
        print(f"Integration client created: {integration_client.client_id}")
        print(f"client_secret (chỉ hiển thị 1 lần, lưu lại ngay): {raw_secret}")


if __name__ == "__main__":
    asyncio.run(_main())
