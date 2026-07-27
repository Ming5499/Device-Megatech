import uuid
from datetime import date as date_type

from sqlalchemy import Numeric, String, Text
from sqlalchemy.dialects.postgresql import UUID, TIMESTAMP
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AttendanceRecord(Base):
    __tablename__ = "attendance_records"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    employee_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    shift_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    date: Mapped[date_type] = mapped_column(nullable=False)
    check_in_time = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    check_out_time = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    type: Mapped[str] = mapped_column(String(20), nullable=False)
    check_in_lat = mapped_column(Numeric(10, 8), nullable=True)
    check_in_lng = mapped_column(Numeric(11, 8), nullable=True)
    check_in_accuracy = mapped_column(Numeric(8, 2), nullable=True)
    check_out_lat = mapped_column(Numeric(10, 8), nullable=True)
    check_out_lng = mapped_column(Numeric(11, 8), nullable=True)
    check_out_accuracy = mapped_column(Numeric(8, 2), nullable=True)
    review_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    check_in_photo_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    check_out_photo_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_event_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at = mapped_column(TIMESTAMP(timezone=True), nullable=False)
    updated_at = mapped_column(TIMESTAMP(timezone=True), nullable=False)
