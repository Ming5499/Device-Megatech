import uuid
from datetime import date as date_type

from sqlalchemy import Boolean, String
from sqlalchemy.dialects.postgresql import UUID, TIMESTAMP
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Holiday(Base):
    __tablename__ = "holidays"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    date_from: Mapped[date_type] = mapped_column(nullable=False)
    date_to: Mapped[date_type] = mapped_column(nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean)
    created_at = mapped_column(TIMESTAMP(timezone=True), nullable=False)
