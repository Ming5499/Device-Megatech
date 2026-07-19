import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import AppError
from app.models.department import Department
from app.models.employee import Employee


async def list_departments(db: AsyncSession, is_active: bool = True) -> list[Department]:
    result = await db.execute(select(Department).where(Department.is_active == is_active).order_by(Department.name))
    return list(result.scalars().all())


async def create_department(db: AsyncSession, name: str) -> Department:
    dept = Department(id=uuid.uuid4(), name=name, is_active=True, created_at=datetime.now(timezone.utc), updated_at=datetime.now(timezone.utc))
    db.add(dept)
    await db.commit()
    await db.refresh(dept)
    return dept


async def get_department_or_404(db: AsyncSession, department_id: str) -> Department:
    dept = await db.get(Department, department_id)
    if dept is None:
        raise AppError(404, "NOT_FOUND", "Không tìm thấy phòng ban")
    return dept


async def update_department(
    db: AsyncSession, department_id: str, name: str | None = None, manager_id: str | None = None, is_active: bool | None = None
) -> Department:
    dept = await get_department_or_404(db, department_id)
    if name is not None:
        dept.name = name
    if manager_id is not None:
        dept.manager_id = manager_id
    if is_active is not None:
        dept.is_active = is_active
    dept.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(dept)
    return dept


async def to_department_out(db: AsyncSession, dept: Department) -> dict:
    manager = None
    if dept.manager_id:
        mgr = await db.get(Employee, dept.manager_id)
        if mgr:
            manager = {"id": str(mgr.id), "name": mgr.full_name}
    count_result = await db.execute(
        select(func.count()).select_from(Employee).where(Employee.department_id == dept.id, Employee.is_active == True)  # noqa: E712
    )
    return {
        "id": str(dept.id),
        "name": dept.name,
        "manager": manager,
        "employee_count": count_result.scalar_one(),
        "is_active": dept.is_active,
    }
