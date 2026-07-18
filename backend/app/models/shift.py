import uuid

from sqlalchemy import ARRAY, Boolean, Integer, String, Time
from sqlalchemy.dialects.postgresql import UUID, TIMESTAMP
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Shift(Base):
    __tablename__ = "shifts"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    start_time = mapped_column(Time, nullable=False)
    end_time = mapped_column(Time, nullable=False)
    tolerance_minutes: Mapped[int] = mapped_column(Integer)
    working_days: Mapped[list[int]] = mapped_column(ARRAY(Integer))
    is_overnight: Mapped[bool] = mapped_column(Boolean)
    is_default: Mapped[bool] = mapped_column(Boolean)
    is_active: Mapped[bool] = mapped_column(Boolean)
    created_at = mapped_column(TIMESTAMP(timezone=True), nullable=False)
    updated_at = mapped_column(TIMESTAMP(timezone=True), nullable=False)
