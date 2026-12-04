from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import (
    Boolean, CheckConstraint, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.constants import AllocationAction, RequirementStatus, sql_in
from app.database import Base
from app.utils import utcnow

if TYPE_CHECKING:
    from app.models.hospital import Hospital
    from app.models.patient import Patient


class Resource(Base):
    """Stock of one medical resource type at one hospital."""

    __tablename__ = "resources"
    __table_args__ = (
        UniqueConstraint("hospital_id", "name", name="uq_resources_hospital_name"),
        CheckConstraint("total_quantity >= 0", name="ck_resources_total_non_negative"),
        CheckConstraint("available_quantity >= 0", name="ck_resources_available_non_negative"),
        CheckConstraint("available_quantity <= total_quantity", name="ck_resources_available_le_total"),
        CheckConstraint("threshold >= 0", name="ck_resources_threshold_non_negative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    hospital_id: Mapped[int] = mapped_column(
        ForeignKey("hospitals.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    unit: Mapped[str] = mapped_column(String(30), nullable=False)
    total_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    available_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    threshold: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_reusable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow,
        server_default=func.now(),
    )

    hospital: Mapped["Hospital"] = relationship(lazy="selectin")

    @property
    def hospital_name(self) -> Optional[str]:
        return self.hospital.name if self.hospital else None

    @property
    def used_quantity(self) -> int:
        return self.total_quantity - self.available_quantity

    @property
    def stock_status(self) -> str:
        if self.available_quantity == 0:
            return "Out of Stock"
        if self.available_quantity <= self.threshold:
            return "Low"
        return "Adequate"


class PatientResourceRequirement(Base):
    """A resource a patient needs (a patient can have several)."""

    __tablename__ = "patient_resource_requirements"
    __table_args__ = (
        UniqueConstraint("patient_id", "resource_name", name="uq_requirements_patient_resource"),
        CheckConstraint("quantity_required > 0", name="ck_requirements_required_positive"),
        CheckConstraint("quantity_allocated >= 0", name="ck_requirements_allocated_non_negative"),
        CheckConstraint("quantity_allocated <= quantity_required", name="ck_requirements_allocated_le_required"),
        CheckConstraint(sql_in("status", RequirementStatus), name="ck_requirements_status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(
        ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    resource_name: Mapped[str] = mapped_column(String(80), nullable=False)
    quantity_required: Mapped[int] = mapped_column(Integer, nullable=False)
    quantity_allocated: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="Pending")
    notes: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now()
    )

    patient: Mapped["Patient"] = relationship(back_populates="requirements", lazy="selectin")

    @property
    def remaining_quantity(self) -> int:
        return self.quantity_required - self.quantity_allocated


class ResourceAllocation(Base):
    """Immutable history of every resource allocation / release."""

    __tablename__ = "resource_allocations"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_allocations_quantity_positive"),
        CheckConstraint(sql_in("action", AllocationAction), name="ck_allocations_action"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    requirement_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("patient_resource_requirements.id", ondelete="SET NULL"), index=True
    )
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False, index=True)
    resource_id: Mapped[int] = mapped_column(ForeignKey("resources.id", ondelete="RESTRICT"), nullable=False, index=True)
    hospital_id: Mapped[int] = mapped_column(ForeignKey("hospitals.id", ondelete="RESTRICT"), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    action: Mapped[str] = mapped_column(String(10), nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text)
    performed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now()
    )

    patient: Mapped["Patient"] = relationship(lazy="selectin")
    resource: Mapped["Resource"] = relationship(lazy="selectin")
    hospital: Mapped["Hospital"] = relationship(lazy="selectin")
