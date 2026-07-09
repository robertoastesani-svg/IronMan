"""
Popola i muscoli coinvolti su un paio di sessioni del piano attivo, per
verificare a video la mappa muscolare. Solo dati di prova (Fase 1) —
verranno poi generati dall'IA.

Uso:  python -m scripts.seed_test_muscles
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select  # noqa: E402

from app.database import AsyncSessionLocal  # noqa: E402
from app.models.training_plan import PlannedWorkout, TrainingPlan  # noqa: E402
from app.services.muscles import clean_muscle_groups  # noqa: E402

GAMBE = {"primari": ["glutei", "quadricipiti", "femorali"],
         "secondari": ["polpacci", "lombari"]}
SPINTA = {"primari": ["pettorali", "deltoidi", "tricipiti"],
          "secondari": ["addominali"]}


async def main() -> None:
    async with AsyncSessionLocal() as db:
        plan = (await db.execute(
            select(TrainingPlan).where(TrainingPlan.is_active == True)  # noqa: E712
            .order_by(TrainingPlan.created_at.desc()).limit(1)
        )).scalar_one_or_none()
        if not plan:
            print("Nessun piano attivo: crea/attiva un piano e riprova.")
            return

        rows = list((await db.execute(
            select(PlannedWorkout)
            .where(PlannedWorkout.plan_id == plan.id)
            .order_by(PlannedWorkout.week_number, PlannedWorkout.day_number)
        )).scalars().all())

        strength = [w for w in rows if w.sport == "STRENGTH"]
        targets = strength[:2] if strength else rows[:2]
        if not targets:
            print(f"Il piano '{plan.name}' non ha sessioni.")
            return

        profiles = [GAMBE, SPINTA]
        for i, w in enumerate(targets):
            w.muscle_groups = clean_muscle_groups(profiles[i % len(profiles)])
            print(f"  - S{w.week_number}G{w.day_number} [{w.sport}] '{w.title}' "
                  f"= {w.muscle_groups}")
        await db.commit()
        print(f"OK: muscoli di prova impostati su {len(targets)} sessioni "
              f"del piano '{plan.name}'.")


if __name__ == "__main__":
    asyncio.run(main())
