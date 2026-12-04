from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.constants import Shift, StaffStatus, sql_in
from app.database import Base
from app.utils import utcnow

if TYPE_CHECKING:
    from app.models.hospital import Hospital


class Doctor(Base):
    __tablename__ = "doctors"
    __table_args__ = (
        CheckConstraint(sql_in("status", StaffStatus), name="ck_doctors_status"),
        CheckConstraint(sql_in("shift", Shift), name="ck_doctors_shift"),
        CheckConstraint("years_experience BETWEEN 0 AND 60", name="ck_doctors_experience"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    hospital_id: Mapped[int] = mapped_column(
        ForeignKey("hospitals.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    specialization: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="Available")
    shift: Mapped[str] = mapped_column(String(10), nullable=False, default="Morning")
    phone: Mapped[Optional[str]] = mapped_column(String(20))
    years_experience: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow,
        server_default=func.now(),
    )

    hospital: Mapped["Hospital"] = relationship(lazy="selectin")

    @property
    def hospital_name(self) -> Optional[str]:
        return self.hospital.name if self.hospital else None


class Nurse(Base):
    __tablename__ = "nurses"
    __table_args__ = (
        CheckConstraint(sql_in("status", StaffStatus), name="ck_nurses_status"),
        CheckConstraint(sql_in("shift", Shift), name="ck_nurses_shift"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    hospital_id: Mapped[int] = mapped_column(
        ForeignKey("hospitals.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    department: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="Available")
    shift: Mapped[str] = mapped_column(String(10), nullable=False, default="Morning")
    phone: Mapped[Optional[str]] = mapped_column(String(20))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow,
        server_default=func.now(),
    )

    hospital: Mapped["Hospital"] = relationship(lazy="selectin")

    @property
    def hospital_name(self) -> Optional[str]:
        return self.hospital.name if self.hospital else None
