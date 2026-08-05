import pytest
from sqlalchemy import select

from app.core.security import verify_password
from app.models.integration_client import IntegrationClient
from app.scripts.create_integration_client import create_integration_client


@pytest.mark.asyncio
async def test_create_integration_client_hashes_secret_and_persists(db_session):
    integration_client, raw_secret = await create_integration_client(
        db_session, name="Fuwa Integration Hub", client_id="fuwa-integration-hub", scopes=["hr:read"]
    )

    assert integration_client.client_id == "fuwa-integration-hub"
    assert integration_client.scopes == ["hr:read"]
    assert integration_client.is_active is True
    assert verify_password(raw_secret, integration_client.client_secret_hash) is True

    result = await db_session.execute(
        select(IntegrationClient).where(IntegrationClient.client_id == "fuwa-integration-hub")
    )
    assert result.scalar_one().name == "Fuwa Integration Hub"


@pytest.mark.asyncio
async def test_create_integration_client_duplicate_client_id_raises_app_error(db_session):
    from app.api.errors import AppError

    await create_integration_client(db_session, name="A", client_id="dup-client", scopes=["hr:read"])

    with pytest.raises(AppError) as exc_info:
        await create_integration_client(db_session, name="B", client_id="dup-client", scopes=["hr:read"])
    assert exc_info.value.code == "CLIENT_ID_EXISTS"
