"""
Modello SQLAlchemy per un'attività di allenamento.

Ogni riga rappresenta una sessione singola (corsa, bici, nuoto, ecc.)
con tutti i dati grezzi dell'export Garmin CSV più le metriche calcolate
(TSS, IF, NP) che alimentano il Performance Management Chart (PMC).

Schema colonne allineato al formato export Garmin:
  Date, Time, Distance, Calories, Time, Avg HR, Max HR,
  Aerobic TE, Avg Run Cadence, Avg Pace, Best Pace,
  Elev Gain, Elev Loss, Avg Power, ...
"""

from datetime import date, datetime, time
from typing import TYPE_CHECKING

from sqlalchemy import (
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Time,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.enums import ActivitySource, ActivityType

if TYPE_CHECKING:
    from app.models.user import User


class Activity(Base):
    """
    Sessione di allenamento registrata.

    Metriche principali per il PMC:
      - tss: Training Stress Score. Indice cumulativo del carico di una sessione.
             Calcolato dal servizio SportsScience a partire da HR, potenza o ritmo.
      - intensity_factor: IF = NP / FTP  (ciclismo)  |  avg_hr / LTHR  (corsa/nuoto).
                          Valori tipici: 0.6 recupero → 1.05+ gara.
      - normalized_power_watts: NP (ciclismo). Potenza "equivalente costante"
                                 che produce lo stesso stress fisiologico della
                                 sessione variabile.

    Formula TSS (Coggan, potenza):
        TSS = (durata_s × NP × IF) / (FTP × 3600) × 100

    Formula TSS (HR-based / TRIMP semplificato):
        TSS_hr = (durata_min × avg_hr_ratio × k)
        dove avg_hr_ratio = (avg_hr - FC_rip) / (LTHR - FC_rip)
              k = 64 per uomini, 86 per donne (fattore esponenziale Banister)
    """

    __tablename__ = "activities"

    # ── Chiave primaria ───────────────────────────────────────────────────────
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    # ── Foreign Key utente ────────────────────────────────────────────────────
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # ── Identificazione attività ──────────────────────────────────────────────
    external_id: Mapped[str | None] = mapped_column(
        String(100),
        comment="ID esterno (es. Garmin Activity ID). Usato per evitare duplicati.",
    )
    source: Mapped[ActivitySource] = mapped_column(
        Enum(ActivitySource, name="activity_source_enum"),
        default=ActivitySource.MANUAL,
        nullable=False,
    )
    activity_type: Mapped[ActivityType] = mapped_column(
        Enum(ActivityType, name="activity_type_enum"),
        nullable=False,
        index=True,
    )
    title: Mapped[str | None] = mapped_column(String(200))

    # ── Data e ora ────────────────────────────────────────────────────────────
    date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    start_time: Mapped[time | None] = mapped_column(Time)

    # ── Dati grezzi Garmin / generici ─────────────────────────────────────────
    duration_seconds: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Durata totale in secondi (moving time).",
    )
    distance_meters: Mapped[float | None] = mapped_column(
        Float,
        comment="Distanza in metri.",
    )
    calories: Mapped[int | None] = mapped_column(Integer)

    # ── Frequenza cardiaca ────────────────────────────────────────────────────
    avg_heart_rate: Mapped[int | None] = mapped_column(
        Integer,
        comment="FC media in bpm.",
    )
    max_heart_rate: Mapped[int | None] = mapped_column(
        Integer,
        comment="FC massima raggiunta in bpm.",
    )

    # ── Metriche corsa ────────────────────────────────────────────────────────
    avg_pace_seconds_per_km: Mapped[float | None] = mapped_column(
        Float,
        comment="Passo medio in secondi/km (corsa e nuoto).",
    )
    best_pace_seconds_per_km: Mapped[float | None] = mapped_column(Float)
    avg_cadence_rpm: Mapped[int | None] = mapped_column(
        Integer,
        comment="Cadenza media (passi/min per corsa, giri/min per bici).",
    )
    avg_stride_length_m: Mapped[float | None] = mapped_column(Float)

    # ── Metriche ciclismo ─────────────────────────────────────────────────────
    avg_power_watts: Mapped[float | None] = mapped_column(
        Float,
        comment="Potenza media in watt (ciclismo).",
    )
    max_power_watts: Mapped[float | None] = mapped_column(Float)
    normalized_power_watts: Mapped[float | None] = mapped_column(
        Float,
        comment="Normalized Power (NP) in watt. Calcolato dal servizio.",
    )

    # ── Dislivello ────────────────────────────────────────────────────────────
    elevation_gain_meters: Mapped[float | None] = mapped_column(Float)
    elevation_loss_meters: Mapped[float | None] = mapped_column(Float)

    # ── Metriche calcolate (Sports Science Engine) ────────────────────────────
    intensity_factor: Mapped[float | None] = mapped_column(
        Float,
        comment="Intensity Factor (IF). Rapporto tra sforzo medio e soglia. "
                "< 0.75 recupero, 0.75-0.85 endurance, > 1.0 sforzo massimale.",
    )
    tss: Mapped[float | None] = mapped_column(
        Float,
        index=True,
        comment="Training Stress Score. Carico cumulativo della sessione. "
                "< 150 basso, 150-300 medio, > 300 alto.",
    )
    aerobic_training_effect: Mapped[float | None] = mapped_column(
        Float,
        comment="Training Effect aerobico Garmin (0-5).",
    )

    # ── Note libere ───────────────────────────────────────────────────────────
    notes: Mapped[str | None] = mapped_column(Text)

    # ── Timestamp ─────────────────────────────────────────────────────────────
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    # ── Relazioni ─────────────────────────────────────────────────────────────
    user: Mapped["User"] = relationship("User", back_populates="activities")

    # ── Indici composti ───────────────────────────────────────────────────────
    __table_args__ = (
        Index("ix_activities_user_date", "user_id", "date"),
        Index("ix_activities_user_type_date", "user_id", "activity_type", "date"),
    )

    # ── Proprietà calcolate ───────────────────────────────────────────────────
    @property
    def duration_minutes(self) -> float:
        return self.duration_seconds / 60.0

    @property
    def distance_km(self) -> float | None:
        return self.distance_meters / 1000.0 if self.distance_meters else None

    def __repr__(self) -> str:
        return (
            f"<Activity id={self.id} type={self.activity_type.value!r} "
            f"date={self.date} tss={self.tss}>"
        )
