from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.department import Department
from app.models.employee import Employee
from app.models.office import Office
from app.models.shift import Shift


async def list_employees(
    db: AsyncSession,
    q: str | None = None,
    dept_id: str | None = None,
    shift_id: str | None = None,
    role: str | None = None,
    is_active: bool = True,
    page: int = 1,
    per_page: int = 50,
) -> tuple[list[Employee], int]:
    stmt = select(Employee).where(Employee.is_active == is_active)
    if q:
        stmt = stmt.where(Employee.full_name.ilike(f"%{q}%"))
    if dept_id:
        stmt = stmt.where(Employee.department_id == dept_id)
    if shift_id:
        stmt = stmt.where(Employee.shift_id == shift_id)
    if role:
        stmt = stmt.where(Employee.role == role)

    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = (await db.execute(count_stmt)).scalar_one()

    stmt = stmt.order_by(Employee.full_name).offset((page - 1) * per_page).limit(per_page)
    rows = (await db.execute(stmt)).scalars().all()
    return list(rows), total


async def _ref_or_none(db: AsyncSession, model, id_) -> dict | None:
    if id_ is None:
        return None
    row = await db.get(model, id_)
    return {"id": str(row.id), "name": row.name} if row else None


async def to_employee_out(db: AsyncSession, employee: Employee) -> dict:
    return {
        "id": str(employee.id),
        "full_name": employee.full_name,
        "email": employee.email,
        "role": employee.role,
        "job_title": employee.job_title,
        "department": await _ref_or_none(db, Department, employee.department_id),
        "office": await _ref_or_none(db, Office, employee.office_id),
        "shift": await _ref_or_none(db, Shift, employee.shift_id),
        "device_user_id": employee.device_user_id,
        "allow_remote": employee.allow_remote,
        "is_active": employee.is_active,
    }
