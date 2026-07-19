import pytest


async def _login_as(client, db_session, email, role="HR"):
    from tests.test_employees import _insert_employee

    await _insert_employee(db_session, email, role=role)
    await db_session.commit()
    resp = await client.post("/api/auth/login", json={"email": email, "password": "Secret@123"})
    return resp.json()["data"]["access_token"]


@pytest.mark.asyncio
async def test_create_and_list_departments(client, db_session):
    token = await _login_as(client, db_session, "hr@company.com")

    create_resp = await client.post(
        "/api/departments", json={"name": "Kinh doanh"}, headers={"Authorization": f"Bearer {token}"}
    )
    assert create_resp.status_code == 200
    assert create_resp.json()["data"]["name"] == "Kinh doanh"
    assert create_resp.json()["data"]["employee_count"] == 0

    list_resp = await client.get("/api/departments", headers={"Authorization": f"Bearer {token}"})
    names = [d["name"] for d in list_resp.json()["data"]]
    assert "Kinh doanh" in names


@pytest.mark.asyncio
async def test_update_department_soft_delete(client, db_session):
    token = await _login_as(client, db_session, "hr@company.com")
    create_resp = await client.post(
        "/api/departments", json={"name": "Tạm thời"}, headers={"Authorization": f"Bearer {token}"}
    )
    dept_id = create_resp.json()["data"]["id"]

    patch_resp = await client.patch(
        f"/api/departments/{dept_id}", json={"is_active": False}, headers={"Authorization": f"Bearer {token}"}
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["data"]["is_active"] is False

    list_resp = await client.get("/api/departments", headers={"Authorization": f"Bearer {token}"})
    names = [d["name"] for d in list_resp.json()["data"]]
    assert "Tạm thời" not in names
