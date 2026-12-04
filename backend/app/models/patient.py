from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import (
    JSON, Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.constants import Gender, PatientStatus, PriorityLevel, RequiredBedType, Severity, sql_in
from app.database import Base
from app.utils import utcnow

if TYPE_CHECKING:
    from app.models.bed import Bed
    from app.models.hospital import Hospital
    from app.models.resource import PatientResourceRequirement


class Patient(Base):
    """Fictional demo patient. Priority fields are computed by services/priority.py."""

    __tablename__ = "patients"
    __table_args__ = (
        CheckConstraint("age BETWEEN 0 AND 120", name="ck_patients_age"),
        CheckConstraint(sql_in("gender", Gender), name="ck_patients_gender"),
        CheckConstraint(sql_in("severity", Severity), name="ck_patients_severity"),
        CheckConstraint(sql_in("status", PatientStatus), name="ck_patients_status"),
        CheckConstraint(sql_in("required_bed_type", RequiredBedType), name="ck_patients_required_bed"),
        CheckConstraint(sql_in("priority_level", PriorityLevel), name="ck_patients_priority_level"),
        CheckConstraint("waiting_time_minutes >= 0", name="ck_patients_waiting_time"),
        CheckConstraint("spo2 IS NULL OR spo2 BETWEEN 50 AND 100", name="ck_patients_spo2"),
        CheckConstraint("heart_rate IS NULL OR heart_rate BETWEEN 20 AND 250", name="ck_patients_heart_rate"),
        CheckConstraint("priority_score BETWEEN 0 AND 100", name="ck_patients_priority_score"),
        Index("ix_patients_hospital_status", "hospital_id", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_code: Mapped[Optional[str]] = mapped_column(String(20), unique=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    age: Mapped[int] = mapped_column(Integer, nullable=False)
    gender: Mapped[str] = mapped_column(String(10), nullable=False)
    condition: Mapped[str] = mapped_column(String(150), nullable=False)
    severity: Mapped[str] = mapped_column(String(10), nullable=False)
    is_emergency: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    waiting_time_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    spo2: Mapped[Optional[int]] = mapped_column(Integer)
    heart_rate: Mapped[Optional[int]] = mapped_column(Integer)
    hospital_id: Mapped[int] = mapped_column(
        ForeignKey("hospitals.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    required_bed_type: Mapped[str] = mapped_column(String(10), nullable=False, default="None")
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="Waiting")
    priority_score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    priority_level: Mapped[str] = mapped_column(String(10), nullable=False, default="Low")
    priority_reasons: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    notes: Mapped[Optional[str]] = mapped_column(Text)
    admitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    discharged_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow,
        server_default=func.now(),
    )

    hospital: Mapped["Hospital"] = relationship(lazy="selectin")
    bed: Mapped[Optional["Bed"]] = relationship(back_populates="patient", uselist=False, lazy="selectin")
    requirements: Mapped[list["PatientResourceRequirement"]] = relationship(
        back_populates="patient", lazy="selectin", cascade="all, delete-orphan",
        order_by="PatientResourceRequirement.id",
    )

    @property
    def hospital_name(self) -> Optional[str]:
        return self.hospital.name if self.hospital else None

    @property
    def bed_id(self) -> Optional[int]:
        return self.bed.id if self.bed else None

    @property
    def bed_number(self) -> Optional[str]:
        return self.bed.bed_number if self.bed else None
