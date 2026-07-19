from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_role
from app.db.deps import get_db
from app.schemas.common import success_response
from app.schemas.department import DepartmentCreate, DepartmentUpdate
from app.services import department_service

router = APIRouter(prefix="/api/departments", tags=["departments"])


@router.get("")
async def list_departments(
    is_active: bool = True,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    rows = await department_service.list_departments(db, is_active=is_active)
    return success_response([await department_service.to_department_out(db, r) for r in rows])


@router.post("")
async def create_department(
    payload: DepartmentCreate,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    dept = await department_service.create_department(db, payload.name)
    return success_response(await department_service.to_department_out(db, dept))


@router.patch("/{department_id}")
async def update_department(
    department_id: str,
    payload: DepartmentUpdate,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    dept = await department_service.update_department(
        db, department_id, name=payload.name, manager_id=payload.manager_id, is_active=payload.is_active
    )
    return success_response(await department_service.to_department_out(db, dept))
