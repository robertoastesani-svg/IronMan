"""
Migrazione idempotente: aggiunge la colonna `muscle_groups` (JSON) alla tabella
`planned_workouts`. Sicura da rilanciare (controlla se la colonna esiste già).

Uso:  python -m scripts.add_muscle_groups_column
      (dalla root del progetto IronMan)
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import inspect, text  # noqa: E402

from app.database import engine  # noqa: E402


async def main() -> None:
    async with engine.begin() as conn:
        cols = await conn.run_sync(
            lambda c: [col["name"] for col in inspect(c).get_columns("planned_workouts")]
        )
        if "muscle_groups" in cols:
            print("OK: colonna 'muscle_groups' già presente, niente da fare.")
            return
        await conn.execute(
            text("ALTER TABLE planned_workouts ADD COLUMN muscle_groups JSON")
        )
        print("OK: colonna 'muscle_groups' aggiunta a planned_workouts.")


if __name__ == "__main__":
    asyncio.run(main())
