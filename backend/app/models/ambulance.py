from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.constants import AmbulanceStatus, AmbulanceType, sql_in
from app.database import Base
from app.utils import utcnow

if TYPE_CHECKING:
    from app.models.hospital import Hospital


class Ambulance(Base):
    __tablename__ = "ambulances"
    __table_args__ = (
        CheckConstraint(sql_in("ambulance_type", AmbulanceType), name="ck_ambulances_type"),
        CheckConstraint(sql_in("status", AmbulanceStatus), name="ck_ambulances_status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    vehicle_number: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    hospital_id: Mapped[int] = mapped_column(
        ForeignKey("hospitals.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    ambulance_type: Mapped[str] = mapped_column(String(20), nullable=False)
    current_location: Mapped[str] = mapped_column(String(150), nullable=False)
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="Available")
    driver_name: Mapped[Optional[str]] = mapped_column(String(120))
    driver_phone: Mapped[Optional[str]] = mapped_column(String(20))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow,
        server_default=func.now(),
    )

    hospital: Mapped["Hospital"] = relationship(lazy="selectin")

    @property
    def hospital_name(self) -> Optional[str]:
        return self.hospital.name if self.hospital else None
