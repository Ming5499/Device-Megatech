import uuid

import pytest
from sqlalchemy import text

from app.core.security import create_access_token, hash_password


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


async def _get_integration_token(client, db_session):
    await _insert_integration_client(db_session)
    response = await client.post(
        "/api/integration/oauth/token",
        json={"client_id": "fuwa-integration-hub", "client_secret": "Secret@123", "grant_type": "client_credentials"},
    )
    return response.json()["data"]["access_token"]


@pytest.mark.asyncio
async def test_events_without_auth_header_returns_401(client, db_session):
    response = await client.get("/api/integration/events")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_events_with_employee_jwt_returns_401(client, db_session):
    employee_token = create_access_token(str(uuid.uuid4()), "HR")
    response = await client.get("/api/integration/events", headers={"Authorization": f"Bearer {employee_token}"})
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_integration_token_against_employee_route_returns_401_not_500(client, db_session):
    token = await _get_integration_token(client, db_session)
    response = await client.get("/api/employees", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_events_returns_new_department_insert_event(client, db_session):
    token = await _get_integration_token(client, db_session)
    # Baseline captured immediately before this test's own insert instead of a hardcoded
    # after_id=0: real-commit fixtures elsewhere in the suite (e.g. test_e2e_smoke.py) leave
    # permanent outbox residue in integration_events across runs, so after_id=0 + a fixed
    # limit could silently stop covering this test's own row once the table grows enough.
    baseline_result = await db_session.execute(text("SELECT COALESCE(max(id), 0) FROM integration_events"))
    baseline_id = baseline_result.scalar()
    dept_id = str(uuid.uuid4())
    await db_session.execute(
        text("INSERT INTO departments (id, name) VALUES (:id, 'Events Test Dept')"), {"id": dept_id}
    )
    await db_session.commit()

    response = await client.get(
        "/api/integration/events", params={"after_id": baseline_id, "limit": 2000},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    body = response.json()
    matching = [e for e in body["data"] if e["entity_type"] == "department" and e["entity_id"] == dept_id]
    assert len(matching) == 1
    assert matching[0]["action"] == "insert"
    assert matching[0]["payload"]["name"] == "Events Test Dept"


@pytest.mark.asyncio
async def test_events_pagination_has_more_and_next_after_id(client, db_session):
    token = await _get_integration_token(client, db_session)
    for i in range(3):
        await db_session.execute(
            text("INSERT INTO departments (id, name) VALUES (:id, :name)"),
            {"id": str(uuid.uuid4()), "name": f"Page Dept {i}"},
        )
    await db_session.commit()

    page1 = await client.get(
        "/api/integration/events", params={"after_id": 0, "limit": 2},
        headers={"Authorization": f"Bearer {token}"},
    )
    body1 = page1.json()
    assert len(body1["data"]) == 2
    assert body1["meta"]["has_more"] is True
    next_cursor = body1["meta"]["next_after_id"]

    page2 = await client.get(
        "/api/integration/events", params={"after_id": next_cursor, "limit": 2},
        headers={"Authorization": f"Bearer {token}"},
    )
    body2 = page2.json()
    page1_ids = {e["id"] for e in body1["data"]}
    page2_ids = {e["id"] for e in body2["data"]}
    assert page1_ids.isdisjoint(page2_ids)
    assert all(eid > next_cursor for eid in page2_ids)


@pytest.mark.asyncio
async def test_events_after_id_beyond_max_returns_empty(client, db_session):
    token = await _get_integration_token(client, db_session)
    response = await client.get(
        "/api/integration/events", params={"after_id": 9_999_999_999}, headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    assert response.json()["data"] == []
    assert response.json()["meta"]["has_more"] is False


@pytest.mark.asyncio
async def test_events_negative_after_id_returns_422(client, db_session):
    token = await _get_integration_token(client, db_session)
    response = await client.get(
        "/api/integration/events", params={"after_id": -1}, headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_events_with_revoked_client_returns_401(client, db_session):
    # issue_token() only checks is_active when MINTING a new token -- a token issued while
    # the client was active stays a valid JWT (signature/exp still fine) even after the
    # client row is revoked. get_current_integration_client must re-check is_active per
    # request so revocation takes effect immediately instead of waiting out the token's TTL.
    token = await _get_integration_token(client, db_session)

    await db_session.execute(
        text("UPDATE integration_clients SET is_active = false WHERE client_id = 'fuwa-integration-hub'")
    )
    await db_session.commit()

    response = await client.get("/api/integration/events", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_events_with_missing_scope_returns_403(client, db_session):
    await _insert_integration_client(db_session, client_id="scopeless-client", scopes=[])
    token_response = await client.post(
        "/api/integration/oauth/token",
        json={"client_id": "scopeless-client", "client_secret": "Secret@123", "grant_type": "client_credentials"},
    )
    token = token_response.json()["data"]["access_token"]

    response = await client.get("/api/integration/events", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 403
