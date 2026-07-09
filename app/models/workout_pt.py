from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class WorkoutPT(Base):
    __tablename__ = "workout_pt"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    cliente_id: Mapped[int] = mapped_column(Integer, ForeignKey("clienti.id"), nullable=False)
    nome: Mapped[str] = mapped_column(String(200), nullable=False)
    data_workout: Mapped[str | None] = mapped_column(String(10))
    note: Mapped[str | None] = mapped_column(Text)
    numero_round: Mapped[int] = mapped_column(Integer, default=1)
    pausa_tra_round_secondi: Mapped[int] = mapped_column(Integer, default=60)
    testo_fine: Mapped[str | None] = mapped_column(String(200))

    # Rendering
    stato: Mapped[str] = mapped_column(String(20), default="bozza")
    video_filename: Mapped[str | None] = mapped_column(String(200))
    video_path: Mapped[str | None] = mapped_column(String(500))

    created_at: Mapped[str | None] = mapped_column(String(26), server_default="(datetime('now'))")

    esercizi: Mapped[list["WorkoutPTEsercizio"]] = relationship(
        "WorkoutPTEsercizio",
        back_populates="workout",
        cascade="all, delete-orphan",
        order_by="WorkoutPTEsercizio.ordine",
    )


class WorkoutPTEsercizio(Base):
    __tablename__ = "workout_pt_esercizi"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    workout_id: Mapped[int] = mapped_column(Integer, ForeignKey("workout_pt.id", ondelete="CASCADE"), nullable=False)
    esercizio_id: Mapped[int] = mapped_column(Integer, ForeignKey("esercizi_pt.id"), nullable=False)
    ordine: Mapped[int] = mapped_column(Integer, nullable=False)

    ripetizioni: Mapped[int | None] = mapped_column(Integer)
    serie: Mapped[int | None] = mapped_column(Integer)
    durata_secondi: Mapped[int | None] = mapped_column(Integer)
    pausa_dopo_secondi: Mapped[int] = mapped_column(Integer, default=10)
    testo_istruzione: Mapped[str | None] = mapped_column(String(300))

    workout: Mapped["WorkoutPT"] = relationship("WorkoutPT", back_populates="esercizi")
