import uuid

from sqlalchemy import Boolean, Integer, String
from sqlalchemy.dialects.postgresql import INET, UUID, TIMESTAMP
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Device(Base):
    __tablename__ = "devices"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    office_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    serial_number: Mapped[str] = mapped_column(String(50), nullable=False)
    device_token: Mapped[str] = mapped_column(String(64), nullable=False)
    ip_address = mapped_column(INET, nullable=True)
    port: Mapped[int] = mapped_column(Integer, nullable=False)
    comm_key: Mapped[int] = mapped_column(Integer, nullable=False)
    firmware_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    last_attlog_stamp: Mapped[int] = mapped_column(Integer, nullable=False)
    last_online_at = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False)
    created_at = mapped_column(TIMESTAMP(timezone=True), nullable=False)
    updated_at = mapped_column(TIMESTAMP(timezone=True), nullable=False)
