import argparse
import asyncio
import uuid
from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import AppError
from app.core.security import hash_password
from app.db.base import async_session_factory
from app.models.employee import Employee


async def create_admin(db: AsyncSession, name: str, email: str, password: str) -> Employee:
    employee = Employee(
        id=uuid.uuid4(),
        full_name=name,
        email=email,
        password_hash=hash_password(password),
        role="DIRECTOR",
        allow_remote=False,
        is_active=True,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    db.add(employee)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        if "uq_employees_email" in str(exc.orig):
            raise AppError(409, "EMAIL_EXISTS", "Email đã tồn tại")
        raise
    await db.refresh(employee)
    return employee


async def _main() -> None:
    parser = argparse.ArgumentParser(description="Tạo tài khoản DIRECTOR đầu tiên")
    parser.add_argument("--name", required=True)
    parser.add_argument("--email", required=True)
    parser.add_argument("--password", required=True)
    args = parser.parse_args()

    async with async_session_factory() as session:
        admin = await create_admin(session, args.name, args.email, args.password)
        print(f"Admin account created: {admin.email}")


if __name__ == "__main__":
    asyncio.run(_main())
