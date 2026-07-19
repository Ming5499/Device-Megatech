import pytest


async def _login_as(client, db_session, email, role="DIRECTOR"):
    from tests.test_employees import _insert_employee

    await _insert_employee(db_session, email, role=role)
    await db_session.commit()
    resp = await client.post("/api/auth/login", json={"email": email, "password": "Secret@123"})
    return resp.json()["data"]["access_token"]


@pytest.mark.asyncio
async def test_create_shift(client, db_session):
    token = await _login_as(client, db_session, "director@company.com")

    response = await client.post(
        "/api/shifts",
        json={"name": "Ca hành chính", "start_time": "08:30", "end_time": "17:30", "tolerance_minutes": 10, "is_default": True},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["name"] == "Ca hành chính"
    assert data["is_default"] is True


@pytest.mark.asyncio
async def test_creating_second_default_shift_unsets_the_first(client, db_session):
    token = await _login_as(client, db_session, "director@company.com")
    first = await client.post(
        "/api/shifts",
        json={"name": "Ca sáng", "start_time": "08:00", "end_time": "12:00", "is_default": True},
        headers={"Authorization": f"Bearer {token}"},
    )
    first_id = first.json()["data"]["id"]

    second = await client.post(
        "/api/shifts",
        json={"name": "Ca chiều", "start_time": "13:00", "end_time": "17:00", "is_default": True},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert second.status_code == 200
    assert second.json()["data"]["is_default"] is True

    check_first = await client.get("/api/shifts", headers={"Authorization": f"Bearer {token}"})
    shifts_by_id = {s["id"]: s for s in check_first.json()["data"]}
    assert shifts_by_id[first_id]["is_default"] is False


@pytest.mark.asyncio
async def test_overnight_shift_allows_end_time_before_start_time(client, db_session):
    token = await _login_as(client, db_session, "director@company.com")

    response = await client.post(
        "/api/shifts",
        json={"name": "Ca tối", "start_time": "20:00", "end_time": "08:00", "is_overnight": True, "tolerance_minutes": 15},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["data"]["is_overnight"] is True
