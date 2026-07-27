import uuid

from sqlalchemy import Numeric, String, Text
from sqlalchemy.dialects.postgresql import UUID, TIMESTAMP
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class CheckinLocation(Base):
    __tablename__ = "checkin_locations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    latitude = mapped_column(Numeric(10, 8), nullable=False)
    longitude = mapped_column(Numeric(11, 8), nullable=False)
    approval_status: Mapped[str] = mapped_column(String(20))
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at = mapped_column(TIMESTAMP(timezone=True), nullable=False)
