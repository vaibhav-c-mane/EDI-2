from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import (
    JSON, CheckConstraint, DateTime, Float, ForeignKey, Integer, String, Text, func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.constants import NeedType, RecommendationStatus, sql_in
from app.database import Base
from app.utils import utcnow

if TYPE_CHECKING:
    from app.models.hospital import Hospital
    from app.models.patient import Patient


class TransferRecommendation(Base):
    """A saved inter-hospital recommendation. Recommendation-only: saving or
    accepting it NEVER moves a patient automatically."""

    __tablename__ = "transfer_recommendations"
    __table_args__ = (
        CheckConstraint("from_hospital_id <> to_hospital_id", name="ck_transfers_different_hospitals"),
        CheckConstraint(sql_in("need_type", NeedType), name="ck_transfers_need_type"),
        CheckConstraint(sql_in("status", RecommendationStatus), name="ck_transfers_status"),
        CheckConstraint("quantity > 0", name="ck_transfers_quantity_positive"),
        CheckConstraint("score BETWEEN 0 AND 100", name="ck_transfers_score"),
        CheckConstraint("distance_km >= 0", name="ck_transfers_distance"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False, index=True)
    from_hospital_id: Mapped[int] = mapped_column(ForeignKey("hospitals.id", ondelete="RESTRICT"), nullable=False)
    to_hospital_id: Mapped[int] = mapped_column(ForeignKey("hospitals.id", ondelete="RESTRICT"), nullable=False)
    need_type: Mapped[str] = mapped_column(String(15), nullable=False)
    need_detail: Mapped[str] = mapped_column(String(80), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    distance_km: Mapped[float] = mapped_column(Float, nullable=False)
    reasons: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="Proposed")
    decision_note: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now()
    )
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    patient: Mapped["Patient"] = relationship(lazy="selectin")
    from_hospital: Mapped["Hospital"] = relationship(foreign_keys=[from_hospital_id], lazy="selectin")
    to_hospital: Mapped["Hospital"] = relationship(foreign_keys=[to_hospital_id], lazy="selectin")

    @property
    def patient_name(self) -> Optional[str]:
        return self.patient.full_name if self.patient else None

    @property
    def from_hospital_name(self) -> Optional[str]:
        return self.from_hospital.name if self.from_hospital else None

    @property
    def transferred(self) -> bool:
        """True once the patient was actually moved under this recommendation."""
        return (self.status == "Accepted" and self.patient is not None
                and self.patient.hospital_id == self.to_hospital_id
                and (self.decision_note or "").startswith("Transferred"))

    @property
    def to_hospital_name(self) -> Optional[str]:
        return self.to_hospital.name if self.to_hospital else None
