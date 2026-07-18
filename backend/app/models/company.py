import uuid

from sqlalchemy import ARRAY, Integer, String, Text, Time
from sqlalchemy.dialects.postgresql import UUID, TIMESTAMP
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Company(Base):
    __tablename__ = "companies"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    address: Mapped[str | None] = mapped_column(Text)
    logo_url: Mapped[str | None] = mapped_column(Text)
    timezone: Mapped[str] = mapped_column(String(50))
    gps_radius_meters: Mapped[int] = mapped_column(Integer)
    default_work_days: Mapped[list[int]] = mapped_column(ARRAY(Integer))
    default_start_time = mapped_column(Time, nullable=False)
    default_end_time = mapped_column(Time, nullable=False)
    default_tolerance_min: Mapped[int] = mapped_column(Integer)
    created_at = mapped_column(TIMESTAMP(timezone=True), nullable=False)
    updated_at = mapped_column(TIMESTAMP(timezone=True), nullable=False)
