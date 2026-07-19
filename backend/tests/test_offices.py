import pytest


async def _login_as(client, db_session, email, role="DIRECTOR"):
    from tests.test_employees import _insert_employee

    await _insert_employee(db_session, email, role=role)
    await db_session.commit()
    resp = await client.post("/api/auth/login", json={"email": email, "password": "Secret@123"})
    return resp.json()["data"]["access_token"]


@pytest.mark.asyncio
async def test_create_office_with_gps(client, db_session):
    token = await _login_as(client, db_session, "director@company.com")

    response = await client.post(
        "/api/offices",
        json={"name": "Trụ sở chính", "latitude": 16.0678, "longitude": 108.2208, "gps_radius_meters": 100},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["name"] == "Trụ sở chính"
    assert data["latitude"] == pytest.approx(16.0678)
    assert data["gps_radius_meters"] == 100


@pytest.mark.asyncio
async def test_list_offices_excludes_inactive_by_default(client, db_session):
    token = await _login_as(client, db_session, "director@company.com")
    create_resp = await client.post(
        "/api/offices", json={"name": "VP Cũ"}, headers={"Authorization": f"Bearer {token}"}
    )
    office_id = create_resp.json()["data"]["id"]
    await client.patch(f"/api/offices/{office_id}", json={"is_active": False}, headers={"Authorization": f"Bearer {token}"})

    response = await client.get("/api/offices", headers={"Authorization": f"Bearer {token}"})

    names = [o["name"] for o in response.json()["data"]]
    assert "VP Cũ" not in names
