"""
Migrazione idempotente: aggiunge la colonna `pt_esercizio_id` (FK verso
esercizi_pt) alla tabella `exercises`. Sicura da rilanciare.

Uso:  python -m scripts.add_pt_link_column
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
            lambda c: [col["name"] for col in inspect(c).get_columns("exercises")]
        )
        if "pt_esercizio_id" in cols:
            print("OK: colonna 'pt_esercizio_id' già presente, niente da fare.")
            return
        await conn.execute(
            text("ALTER TABLE exercises ADD COLUMN pt_esercizio_id INTEGER")
        )
        print("OK: colonna 'pt_esercizio_id' aggiunta a exercises.")


if __name__ == "__main__":
    asyncio.run(main())
