from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.constants import AllocationAction, BedStatus, BedType, sql_in
from app.database import Base
from app.utils import utcnow

if TYPE_CHECKING:
    from app.models.hospital import Hospital
    from app.models.patient import Patient


class Bed(Base):
    __tablename__ = "beds"
    __table_args__ = (
        UniqueConstraint("hospital_id", "bed_number", name="uq_beds_hospital_bed_number"),
        # One patient can occupy at most one bed (NULLs are allowed for free beds).
        UniqueConstraint("patient_id", name="uq_beds_patient"),
        CheckConstraint(sql_in("bed_type", BedType), name="ck_beds_type"),
        CheckConstraint(sql_in("status", BedStatus), name="ck_beds_status"),
        # An occupied bed MUST have a patient; a free/maintenance bed MUST NOT.
        CheckConstraint(
            "(status = 'Occupied' AND patient_id IS NOT NULL) OR "
            "(status <> 'Occupied' AND patient_id IS NULL)",
            name="ck_beds_occupancy_consistency",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    hospital_id: Mapped[int] = mapped_column(
        ForeignKey("hospitals.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    bed_number: Mapped[str] = mapped_column(String(20), nullable=False)
    bed_type: Mapped[str] = mapped_column(String(10), nullable=False)
    ward: Mapped[str] = mapped_column(String(60), nullable=False)
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="Available")
    patient_id: Mapped[Optional[int]] = mapped_column(ForeignKey("patients.id", ondelete="RESTRICT"))
    assigned_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow,
        server_default=func.now(),
    )

    hospital: Mapped["Hospital"] = relationship(lazy="selectin")
    patient: Mapped[Optional["Patient"]] = relationship(back_populates="bed", lazy="selectin")

    @property
    def hospital_name(self) -> Optional[str]:
        return self.hospital.name if self.hospital else None

    @property
    def patient_name(self) -> Optional[str]:
        return self.patient.full_name if self.patient else None

    @property
    def patient_code(self) -> Optional[str]:
        return self.patient.patient_code if self.patient else None


class BedAllocationLog(Base):
    """History of every bed allocation / release."""

    __tablename__ = "bed_allocation_logs"
    __table_args__ = (
        CheckConstraint(sql_in("action", AllocationAction), name="ck_bed_logs_action"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    bed_id: Mapped[int] = mapped_column(ForeignKey("beds.id", ondelete="RESTRICT"), nullable=False, index=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False, index=True)
    hospital_id: Mapped[int] = mapped_column(ForeignKey("hospitals.id", ondelete="RESTRICT"), nullable=False)
    action: Mapped[str] = mapped_column(String(10), nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text)
    performed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now()
    )

    bed: Mapped["Bed"] = relationship(lazy="selectin")
    patient: Mapped["Patient"] = relationship(lazy="selectin")
    hospital: Mapped["Hospital"] = relationship(lazy="selectin")
