from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.constants import AlertSeverity, AlertSource, AlertStatus, AlertType, sql_in
from app.database import Base
from app.utils import utcnow

if TYPE_CHECKING:
    from app.models.hospital import Hospital


class Alert(Base):
    __tablename__ = "alerts"
    __table_args__ = (
        CheckConstraint(sql_in("alert_type", AlertType), name="ck_alerts_type"),
        CheckConstraint(sql_in("severity", AlertSeverity), name="ck_alerts_severity"),
        CheckConstraint(sql_in("status", AlertStatus), name="ck_alerts_status"),
        CheckConstraint(sql_in("source", AlertSource), name="ck_alerts_source"),
        # At most ONE open (non-resolved) alert per shortage key -> no duplicates.
        Index(
            "uq_alerts_open_key", "alert_key", unique=True,
            postgresql_where=text("status <> 'Resolved'"),
            sqlite_where=text("status <> 'Resolved'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    hospital_id: Mapped[int] = mapped_column(
        ForeignKey("hospitals.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    alert_type: Mapped[str] = mapped_column(String(30), nullable=False)
    severity: Mapped[str] = mapped_column(String(10), nullable=False)
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    alert_key: Mapped[Optional[str]] = mapped_column(String(150))
    source: Mapped[str] = mapped_column(String(10), nullable=False, default="AUTO")
    status: Mapped[str] = mapped_column(String(15), nullable=False, default="Active")
    resolution_note: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow,
        server_default=func.now(),
    )
    acknowledged_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    hospital: Mapped["Hospital"] = relationship(lazy="selectin")

    @property
    def hospital_name(self) -> Optional[str]:
        return self.hospital.name if self.hospital else None
