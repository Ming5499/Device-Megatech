import uuid
from datetime import date as date_type

from sqlalchemy import Numeric, Text
from sqlalchemy.dialects.postgresql import UUID, TIMESTAMP
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class LeaveAllocation(Base):
    __tablename__ = "leave_allocations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    employee_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    leave_type_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    days_granted = mapped_column(Numeric(5, 1), nullable=False)
    valid_from: Mapped[date_type] = mapped_column(nullable=False)
    valid_to: Mapped[date_type] = mapped_column(nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at = mapped_column(TIMESTAMP(timezone=True), nullable=False)
