"""
Package dei modelli ORM.
Importare esplicitamente tutti i modelli qui garantisce che SQLAlchemy
li registri nel metadata di Base prima di `create_all` o delle migrazioni Alembic.
"""

from app.models.activity import Activity
from app.models.cliente import Cliente
from app.models.enums import (
    ActivitySource,
    ActivityType,
    EventType,
    Gender,
    TrainingBlockType,
)
from app.models.daily_log import DailyLog
from app.models.esercizio_pt import EsercizioPT
from app.models.exercise import Exercise
from app.models.food import Food, Recipe, RecipeItem
from app.models.meal import MealEntry
from app.models.misurazione import Misurazione
from app.models.training_plan import PlannedWorkout, TrainingPlan
from app.models.user import User
from app.models.workout_pt import WorkoutPT, WorkoutPTEsercizio

__all__ = [
    "User",
    "Activity",
    "TrainingPlan",
    "PlannedWorkout",
    "Exercise",
    "DailyLog",
    "MealEntry",
    "Food",
    "Recipe",
    "RecipeItem",
    "Gender",
    "EventType",
    "ActivityType",
    "ActivitySource",
    "TrainingBlockType",
    "Cliente",
    "EsercizioPT",
    "WorkoutPT",
    "WorkoutPTEsercizio",
    "Misurazione",
]
