import pytest
from sqlalchemy import select

from app.core.security import verify_password
from app.models.employee import Employee
from app.scripts.seed_admin import create_admin


@pytest.mark.asyncio
async def test_create_admin_creates_director_with_hashed_password(db_session):
    admin = await create_admin(db_session, name="Hoàng Nguyên", email="admin@company.com", password="TempAdmin@2026")

    assert admin.role == "DIRECTOR"
    assert admin.is_active is True
    assert verify_password("TempAdmin@2026", admin.password_hash) is True

    result = await db_session.execute(select(Employee).where(Employee.email == "admin@company.com"))
    assert result.scalar_one().full_name == "Hoàng Nguyên"


@pytest.mark.asyncio
async def test_create_admin_duplicate_email_raises_app_error(db_session):
    from app.api.errors import AppError

    await create_admin(db_session, name="A", email="dup@company.com", password="x")

    with pytest.raises(AppError) as exc_info:
        await create_admin(db_session, name="B", email="dup@company.com", password="y")
    assert exc_info.value.code == "EMAIL_EXISTS"
