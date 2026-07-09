"""
Modello per il piano di allenamento periodizzato generato dall'AI Coach.
"""

from datetime import date, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    PrimaryKeyConstraint,
    SmallInteger,
    String,
    Table,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.exercise import Exercise
    from app.models.user import User


# Tabella di associazione PlannedWorkout ↔ Exercise (many-to-many)
planned_workout_exercises = Table(
    "planned_workout_exercises",
    Base.metadata,
    Column("workout_id", Integer, ForeignKey("planned_workouts.id", ondelete="CASCADE")),
    Column("exercise_id", Integer, ForeignKey("exercises.id", ondelete="CASCADE")),
    PrimaryKeyConstraint("workout_id", "exercise_id"),
)


class TrainingPlan(Base):
    """Piano di allenamento periodizzato – tipicamente generato dall'AI Coach."""

    __tablename__ = "training_plans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    goal_event_type: Mapped[str | None] = mapped_column(String(50))
    goal_event_date: Mapped[date | None] = mapped_column(Date)
    total_weeks: Mapped[int] = mapped_column(Integer, default=16)
    start_date: Mapped[date | None] = mapped_column(Date)  # primo lunedì del piano
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # JSON completo restituito da Claude (fasi + settimane + sessioni)
    plan_data: Mapped[dict[str, Any] | None] = mapped_column(JSON)

    ai_model: Mapped[str | None] = mapped_column(String(50))
    description: Mapped[str | None] = mapped_column(Text)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # Relazioni
    user: Mapped["User"] = relationship("User", back_populates="training_plans")
    workouts: Mapped[list["PlannedWorkout"]] = relationship(
        "PlannedWorkout",
        back_populates="plan",
        cascade="all, delete-orphan",
        order_by="PlannedWorkout.week_number, PlannedWorkout.day_number",
    )

    def __repr__(self) -> str:
        return f"<TrainingPlan id={self.id} name={self.name!r}>"


class PlannedWorkout(Base):
    """
    Singola sessione pianificata all'interno di un TrainingPlan.
    Giorno 1=Lunedì … 7=Domenica (ISO).
    """

    __tablename__ = "planned_workouts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    plan_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("training_plans.id", ondelete="CASCADE"), nullable=False, index=True
    )

    week_number: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    day_number: Mapped[int] = mapped_column(SmallInteger, nullable=False)  # 1=Mon … 7=Sun

    sport: Mapped[str] = mapped_column(String(20), nullable=False)   # SWIM/BIKE/RUN/STRENGTH/REST
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    detail: Mapped[str | None] = mapped_column(Text)                 # descrizione sessione dettagliata
    zone: Mapped[str | None] = mapped_column(String(10))             # Z1…Z5 / Threshold / VO2max
    target_duration_min: Mapped[int | None] = mapped_column(Integer)
    target_tss: Mapped[float | None] = mapped_column(Float)
    target_distance_km: Mapped[float | None] = mapped_column(Float)

    # Muscoli coinvolti nella sessione, per la mappa anatomica-guida.
    # Formato: {"primari": ["quadricipiti", ...], "secondari": ["polpacci", ...]}
    # Chiavi dal vocabolario fisso in app/services/muscles.py.
    muscle_groups: Mapped[dict[str, Any] | None] = mapped_column(JSON)

    # True quando l'atleta ha completato questa sessione
    completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    plan: Mapped["TrainingPlan"] = relationship("TrainingPlan", back_populates="workouts")
    exercises: Mapped[list["Exercise"]] = relationship(
        "Exercise",
        secondary=planned_workout_exercises,
    )

    def __repr__(self) -> str:
        return f"<PlannedWorkout plan={self.plan_id} w{self.week_number}d{self.day_number} {self.sport}>"
