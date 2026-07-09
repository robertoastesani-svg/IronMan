"""
Catalogo nutrizionale personale.

- Food:   alimento con valori nutrizionali per 100 g.
- Recipe: ricetta composta da alimenti con quantità; macros calcolati
          automaticamente dalle proprietà, divisi per porzione.
"""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text, func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    pass

FOOD_CATEGORIES = [
    ("cereali",   "🌾 Cereali e derivati"),
    ("carne",     "🥩 Carne"),
    ("pesce",     "🐟 Pesce"),
    ("uova",      "🥚 Uova"),
    ("latticini", "🧀 Latticini"),
    ("legumi",    "🫘 Legumi"),
    ("verdura",   "🥦 Verdura"),
    ("frutta",    "🍎 Frutta"),
    ("grassi",    "🫒 Grassi e condimenti"),
    ("dolci",     "🍰 Dolci e snack"),
    ("bevande",   "🥤 Bevande"),
    ("integratori","💊 Integratori"),
    ("altro",     "🍽️ Altro"),
]


class Food(Base):
    """Alimento del catalogo: valori nutrizionali per 100 g (o 100 ml)."""

    __tablename__ = "foods"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    brand: Mapped[str | None] = mapped_column(String(100))
    category: Mapped[str] = mapped_column(String(30), default="altro", nullable=False)

    # Valori per 100 g
    kcal_100: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    protein_100: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    carbs_100: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    sugars_100: Mapped[float | None] = mapped_column(Float)     # di cui zuccheri
    fat_100: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    sat_fat_100: Mapped[float | None] = mapped_column(Float)    # di cui saturi
    fiber_100: Mapped[float | None] = mapped_column(Float)
    salt_100: Mapped[float | None] = mapped_column(Float)       # sale in g

    ai_estimated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (Index("ix_foods_user_name", "user_id", "name"),)

    def macros_for(self, grams: float) -> dict:
        """Macros per una quantità in grammi."""
        f = grams / 100.0
        return {
            "kcal":      round(self.kcal_100 * f, 1),
            "protein_g": round(self.protein_100 * f, 1),
            "carbs_g":   round(self.carbs_100 * f, 1),
            "sugars_g":  round(self.sugars_100 * f, 1) if self.sugars_100 is not None else None,
            "fat_g":     round(self.fat_100 * f, 1),
            "sat_fat_g": round(self.sat_fat_100 * f, 1) if self.sat_fat_100 is not None else None,
            "fiber_g":   round(self.fiber_100 * f, 1) if self.fiber_100 is not None else None,
            "salt_g":    round(self.salt_100 * f, 2) if self.salt_100 is not None else None,
        }

    def __repr__(self) -> str:
        return f"<Food id={self.id} {self.name!r}>"


class Recipe(Base):
    """Ricetta: insieme di alimenti con quantità, divisa in porzioni."""

    __tablename__ = "recipes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    servings: Mapped[float] = mapped_column(Float, nullable=False, default=1)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    items: Mapped[list["RecipeItem"]] = relationship(
        "RecipeItem", back_populates="recipe",
        cascade="all, delete-orphan", order_by="RecipeItem.id",
    )

    def totals(self) -> dict:
        """Macros totali della ricetta (tutte le porzioni)."""
        keys = ["kcal", "protein_g", "carbs_g", "sugars_g", "fat_g", "sat_fat_g", "fiber_g", "salt_g"]
        tot = {k: 0.0 for k in keys}
        for it in self.items:
            m = it.food.macros_for(it.quantity_g)
            for k in keys:
                if m.get(k) is not None:
                    tot[k] += m[k]
        return {k: round(v, 1) for k, v in tot.items()}

    def per_serving(self) -> dict:
        """Macros per singola porzione."""
        s = max(self.servings or 1, 0.1)
        return {k: round(v / s, 1) for k, v in self.totals().items()}

    def __repr__(self) -> str:
        return f"<Recipe id={self.id} {self.name!r} x{self.servings}>"


class RecipeItem(Base):
    """Ingrediente di una ricetta: alimento + quantità in grammi."""

    __tablename__ = "recipe_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    recipe_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("recipes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    food_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("foods.id", ondelete="CASCADE"), nullable=False
    )
    quantity_g: Mapped[float] = mapped_column(Float, nullable=False)

    recipe: Mapped["Recipe"] = relationship("Recipe", back_populates="items")
    food: Mapped["Food"] = relationship("Food")

    def __repr__(self) -> str:
        return f"<RecipeItem recipe={self.recipe_id} food={self.food_id} {self.quantity_g}g>"
