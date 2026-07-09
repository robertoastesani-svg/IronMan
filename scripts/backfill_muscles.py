"""
Backfill: salva i muscoli coinvolti sulle sessioni che ancora non li hanno,
ricavandoli dal testo (detail + title) con il fallback mapping.
Non tocca le sessioni che hanno già muscoli (IA o manuali).

Uso:  python -m scripts.backfill_muscles
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select  # noqa: E402

from app.database import AsyncSessionLocal  # noqa: E402
from app.models.training_plan import PlannedWorkout  # noqa: E402
from app.services.muscles import is_empty, muscles_from_text  # noqa: E402


async def main() -> None:
    async with AsyncSessionLocal() as db:
        rows = list((await db.execute(select(PlannedWorkout))).scalars().all())
        updated = 0
        skipped_full = 0
        no_match = 0
        for w in rows:
            if not is_empty(w.muscle_groups):
                skipped_full += 1
                continue
            mg = muscles_from_text(w.detail, w.title)
            if is_empty(mg):
                no_match += 1
                continue
            w.muscle_groups = mg
            updated += 1
        await db.commit()
        print(f"Sessioni totali:        {len(rows)}")
        print(f"Aggiornate (dal testo): {updated}")
        print(f"Gia' con muscoli:       {skipped_full}")
        print(f"Nessun muscolo nel testo:{no_match}")


if __name__ == "__main__":
    asyncio.run(main())
