from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.utils import utcnow


class DailyCensus(Base):
    """One row per hospital per day: bed demand (occupied + waiting), in-service capacity and
    new arrivals. Rows with source='live' are snapshots of the app's own beds/patients tables
    (today's row is refreshed on every forecast request); 'seeded' rows are back-filled history
    so the forecasting model has the 3 months of lags it needs on a fresh install."""
    __tablename__ = "daily_census"
    __table_args__ = (
        UniqueConstraint("hospital_id", "census_date", name="uq_daily_census_hospital_date"),
        CheckConstraint("source IN ('live', 'seeded')", name="ck_daily_census_source"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    hospital_id: Mapped[int] = mapped_column(ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False, index=True)
    census_date: Mapped[date] = mapped_column(Date, nullable=False)
    general_capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    icu_capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    general_occupied: Mapped[int] = mapped_column(Integer, nullable=False)
    icu_occupied: Mapped[int] = mapped_column(Integer, nullable=False)
    general_waiting: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    icu_waiting: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    new_arrivals: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    source: Mapped[str] = mapped_column(String(10), nullable=False, default="live")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow, server_default=func.now()
    )
