"""Libreria esercizi di cross-training e forza."""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Exercise(Base):
    __tablename__ = "exercises"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, unique=True, index=True)
    phase: Mapped[str] = mapped_column(String(10), nullable=False, default="all")
    # phase: "1" | "2" | "3" | "all"
    category: Mapped[str] = mapped_column(String(50), default="strength")
    # category: "strength" | "core" | "mobility"
    sets: Mapped[int | None] = mapped_column(Integer)
    reps_or_duration: Mapped[str | None] = mapped_column(String(50))  # "12", "30 sec", "10/gamba"
    muscles: Mapped[str | None] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)    # istruzioni passo-passo
    focus: Mapped[str | None] = mapped_column(Text)          # cue coaching
    modifications: Mapped[str | None] = mapped_column(Text)  # varianti / note infortuni
    video_url: Mapped[str | None] = mapped_column(String(500))
    # Collegamento alla scheda della libreria PT (esercizi_pt): fonte di video,
    # descrizione esecuzione e muscoli. Rende la catena piano→esercizio→PT uniforme.
    pt_esercizio_id: Mapped[int | None] = mapped_column(
        ForeignKey("esercizi_pt.id", ondelete="SET NULL"), index=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    def __repr__(self) -> str:
        return f"<Exercise id={self.id} name={self.name!r} phase={self.phase}>"
