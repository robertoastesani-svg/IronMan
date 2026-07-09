"""
Modello SQLAlchemy per l'atleta.

Contiene sia i dati anagrafici sia i parametri fisiologici necessari
al motore di calcolo TSS/CTL/ATL (LTHR, FTP, passo soglia).
"""

from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Date, DateTime, Enum, Float, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.enums import EventType, Gender

if TYPE_CHECKING:
    from app.models.activity import Activity
    from app.models.training_plan import TrainingPlan


class User(Base):
    """
    Rappresenta un atleta registrato nel sistema.

    Parametri fisiologici chiave:
      - lactate_threshold_hr: soglia del lattato in bpm (LTHR).
        Usata come riferimento per il calcolo TSS basato sulla FC.
      - functional_threshold_power: FTP in watt per il ciclismo.
        Usato per TSS con potenza (metodo Coggan).
      - threshold_pace_per_km: passo soglia in secondi/km per la corsa.
        Usato per TSS basato sul ritmo quando FC non è disponibile.
    """

    __tablename__ = "users"

    # ── Chiave primaria ───────────────────────────────────────────────────────
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    # ── Credenziali ───────────────────────────────────────────────────────────
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    username: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)

    # ── Anagrafica ────────────────────────────────────────────────────────────
    full_name: Mapped[str | None] = mapped_column(String(200))
    date_of_birth: Mapped[date | None] = mapped_column(Date)
    gender: Mapped[Gender | None] = mapped_column(Enum(Gender, name="gender_enum"))

    # ── Parametri fisiologici ─────────────────────────────────────────────────
    max_heart_rate: Mapped[int | None] = mapped_column(
        Integer,
        comment="Frequenza cardiaca massima in bpm (FCmax). "
                "Stima default: 220 - età.",
    )
    resting_heart_rate: Mapped[int | None] = mapped_column(
        Integer,
        comment="Frequenza cardiaca a riposo in bpm (FCrip).",
    )
    lactate_threshold_hr: Mapped[int | None] = mapped_column(
        Integer,
        comment="Soglia del lattato in bpm (LTHR). "
                "Parametro principale per il calcolo TSS/TRIMP HR-based.",
    )
    functional_threshold_power: Mapped[int | None] = mapped_column(
        Integer,
        comment="Functional Threshold Power in watt (FTP). "
                "Potenza media sostenibile per 60 minuti. "
                "Riferimento per TSS ciclismo (metodo Coggan).",
    )
    threshold_pace_per_km: Mapped[int | None] = mapped_column(
        Integer,
        comment="Passo soglia in secondi/km. "
                "Usato per TSS corsa quando la FC non è disponibile.",
    )

    # ── Obiettivo gara ────────────────────────────────────────────────────────
    goal_event_type: Mapped[EventType | None] = mapped_column(
        Enum(EventType, name="event_type_enum")
    )
    goal_event_date: Mapped[date | None] = mapped_column(
        Date,
        comment="Data della gara obiettivo. "
                "Usata per calcolare la struttura dei blocchi di allenamento.",
    )
    goal_event_name: Mapped[str | None] = mapped_column(
        String(200),
        comment="Nome della gara (es. 'Ironman 70.3 Pescara 2025').",
    )

    # ── Obiettivo ampliato ────────────────────────────────────────────────────
    goal_target_value: Mapped[float | None] = mapped_column(
        Float, comment="Valore target numerico (es. peso in kg, distanza in km)"
    )
    goal_custom_description: Mapped[str | None] = mapped_column(
        String(500), comment="Descrizione libera dell'obiettivo"
    )
    lifestyle: Mapped[str | None] = mapped_column(
        String(30), comment="Livello attività: sedentario/leggero/moderato/attivo/molto_attivo"
    )
    health_notes: Mapped[str | None] = mapped_column(
        String(1000), comment="Note salute: patologie, infortuni, limitazioni, farmaci"
    )

    # ── Nutrizione ────────────────────────────────────────────────────────────
    height_cm: Mapped[int | None] = mapped_column(
        Integer, comment="Altezza in cm. Necessaria per BMR (Mifflin-St Jeor)."
    )
    target_kcal: Mapped[int | None] = mapped_column(
        Integer, comment="Override manuale kcal giornaliere. NULL = calcolo automatico."
    )
    target_protein_g: Mapped[int | None] = mapped_column(
        Integer, comment="Override manuale proteine g/giorno. NULL = automatico."
    )
    target_carbs_g: Mapped[int | None] = mapped_column(
        Integer, comment="Override manuale carboidrati g/giorno. NULL = automatico."
    )
    target_fat_g: Mapped[int | None] = mapped_column(
        Integer, comment="Override manuale grassi g/giorno. NULL = automatico."
    )

    # ── Integrazione FitManager ───────────────────────────────────────────────
    fitness_persona_id: Mapped[str | None] = mapped_column(
        String(36),
        comment="UUID della persona corrispondente in fitness.db (tabella persone). "
                "Usato da fitness_sync per importare workout e misurazioni.",
    )

    # ── Stato account ─────────────────────────────────────────────────────────
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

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
    activities: Mapped[list["Activity"]] = relationship(
        "Activity",
        back_populates="user",
        cascade="all, delete-orphan",
        order_by="Activity.date.desc()",
    )
    training_plans: Mapped[list["TrainingPlan"]] = relationship(
        "TrainingPlan",
        back_populates="user",
        cascade="all, delete-orphan",
        order_by="TrainingPlan.created_at.desc()",
    )

    def __repr__(self) -> str:
        return f"<User id={self.id} username={self.username!r}>"
