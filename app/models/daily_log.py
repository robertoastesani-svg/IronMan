"""Diario giornaliero: RPE, sonno, umore, energia, stress, idratazione, passi."""

from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class DailyLog(Base):
    __tablename__ = "daily_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    date: Mapped[date] = mapped_column(Date, nullable=False, index=True)

    # ── Performance ───────────────────────────────────────────────────────────
    rpe: Mapped[int | None] = mapped_column(Integer)            # Sforzo percepito 1-10
    legs_fatigue: Mapped[int | None] = mapped_column(Integer)   # Fatica gambe 1-5

    # ── Sonno ─────────────────────────────────────────────────────────────────
    sleep_hours: Mapped[float | None] = mapped_column(Float)    # Ore di sonno
    sleep_quality: Mapped[int | None] = mapped_column(Integer)  # Qualità 1-5

    # ── Benessere soggettivo ──────────────────────────────────────────────────
    mood: Mapped[int | None] = mapped_column(Integer)           # Umore 1-5
    energy_level: Mapped[int | None] = mapped_column(Integer)   # Energia 1-10
    stress_level: Mapped[int | None] = mapped_column(Integer)   # Stress 1-10

    # ── Corpo & Stile di vita ─────────────────────────────────────────────────
    body_weight: Mapped[float | None] = mapped_column(Float)    # Peso kg
    hydration_glasses: Mapped[int | None] = mapped_column(Integer)  # Bicchieri acqua
    steps_count: Mapped[int | None] = mapped_column(Integer)    # Passi giornalieri
    stretching_done: Mapped[bool | None] = mapped_column(Boolean)   # Stretching fatto?

    notes: Mapped[str | None] = mapped_column(Text)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    __table_args__ = (UniqueConstraint("user_id", "date", name="uq_daily_log_user_date"),)

    def __repr__(self) -> str:
        return f"<DailyLog user={self.user_id} date={self.date}>"
