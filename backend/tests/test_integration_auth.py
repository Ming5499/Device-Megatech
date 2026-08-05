import uuid

import pytest
from sqlalchemy import text

from app.core.security import decode_integration_token, hash_password


async def _insert_integration_client(
    db_session, client_id="fuwa-integration-hub", secret="Secret@123", is_active=True, scopes=None
):
    scopes = scopes if scopes is not None else ["hr:read"]
    client_uuid = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO integration_clients (id, client_id, client_secret_hash, name, scopes, is_active) "
            "VALUES (:id, :client_id, :hash, 'Fuwa Integration Hub', :scopes, :is_active)"
        ),
        {"id": client_uuid, "client_id": client_id, "hash": hash_password(secret), "scopes": scopes, "is_active": is_active},
    )
    await db_session.commit()
    return client_uuid


@pytest.mark.asyncio
async def test_issue_token_with_valid_credentials(client, db_session):
    await _insert_integration_client(db_session)

    response = await client.post(
        "/api/integration/oauth/token",
        json={"client_id": "fuwa-integration-hub", "client_secret": "Secret@123", "grant_type": "client_credentials"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"]["token_type"] == "bearer"
    assert body["data"]["expires_in"] == 3600
    assert body["data"]["scope"] == "hr:read"
    payload = decode_integration_token(body["data"]["access_token"])
    assert payload["sub"] == "fuwa-integration-hub"
    assert payload["typ"] == "integration"


@pytest.mark.asyncio
async def test_issue_token_wrong_secret_returns_401(client, db_session):
    await _insert_integration_client(db_session)

    response = await client.post(
        "/api/integration/oauth/token",
        json={"client_id": "fuwa-integration-hub", "client_secret": "WrongSecret", "grant_type": "client_credentials"},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_CLIENT"


@pytest.mark.asyncio
async def test_issue_token_unknown_client_id_returns_401(client, db_session):
    response = await client.post(
        "/api/integration/oauth/token",
        json={"client_id": "nobody", "client_secret": "x", "grant_type": "client_credentials"},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_CLIENT"


@pytest.mark.asyncio
async def test_issue_token_inactive_client_returns_401(client, db_session):
    await _insert_integration_client(db_session, is_active=False)

    response = await client.post(
        "/api/integration/oauth/token",
        json={"client_id": "fuwa-integration-hub", "client_secret": "Secret@123", "grant_type": "client_credentials"},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_CLIENT"


@pytest.mark.asyncio
async def test_issue_token_unsupported_grant_type_returns_400(client, db_session):
    await _insert_integration_client(db_session)

    response = await client.post(
        "/api/integration/oauth/token",
        json={"client_id": "fuwa-integration-hub", "client_secret": "Secret@123", "grant_type": "password"},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "UNSUPPORTED_GRANT_TYPE"
