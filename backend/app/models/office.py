import uuid

from sqlalchemy import Boolean, Integer, Numeric, String, Text
from sqlalchemy.dialects.postgresql import UUID, TIMESTAMP
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Office(Base):
    __tablename__ = "offices"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    address: Mapped[str | None] = mapped_column(Text)
    latitude = mapped_column(Numeric(10, 8), nullable=True)
    longitude = mapped_column(Numeric(11, 8), nullable=True)
    gps_radius_meters: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean)
    created_at = mapped_column(TIMESTAMP(timezone=True), nullable=False)
    updated_at = mapped_column(TIMESTAMP(timezone=True), nullable=False)
