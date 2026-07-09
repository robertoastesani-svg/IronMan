"""Registro pasti: ogni riga è un alimento/piatto consumato in un pasto."""

from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

# Tipi pasto ordinati per visualizzazione giornaliera
MEAL_TYPES = [
    ("colazione",           "🌅 Colazione"),
    ("spuntino_mattina",    "🍎 Spuntino mattina"),
    ("pranzo",              "🍝 Pranzo"),
    ("spuntino_pomeriggio", "🥜 Spuntino pomeriggio"),
    ("cena",                "🍽️ Cena"),
    ("altro",               "🌙 Altro"),
]


class MealEntry(Base):
    __tablename__ = "meal_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    meal_type: Mapped[str] = mapped_column(String(30), nullable=False, default="altro")

    description: Mapped[str] = mapped_column(String(500), nullable=False)
    quantity_g: Mapped[float | None] = mapped_column(Float)  # grammi (facoltativo)

    kcal: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    protein_g: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    carbs_g: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    sugars_g: Mapped[float | None] = mapped_column(Float)    # di cui zuccheri
    fat_g: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    sat_fat_g: Mapped[float | None] = mapped_column(Float)   # di cui saturi
    fiber_g: Mapped[float | None] = mapped_column(Float)
    salt_g: Mapped[float | None] = mapped_column(Float)      # sale in g

    # Provenienza: da catalogo alimenti o ricetta (denormalizzato: i macros
    # restano storici anche se l'alimento/ricetta viene modificato dopo)
    food_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("foods.id", ondelete="SET NULL")
    )
    recipe_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("recipes.id", ondelete="SET NULL")
    )

    # True se i macros sono stati stimati dall'AI (non inseriti manualmente)
    ai_estimated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (Index("ix_meal_entries_user_date", "user_id", "date"),)

    def __repr__(self) -> str:
        return f"<MealEntry user={self.user_id} date={self.date} {self.description[:20]!r}>"
