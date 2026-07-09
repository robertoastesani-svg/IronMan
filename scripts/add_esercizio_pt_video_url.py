"""
Migrazione idempotente: aggiunge la colonna `video_url` (link YouTube) alla
tabella `esercizi_pt`. Sicura da rilanciare.

Uso:  python -m scripts.add_esercizio_pt_video_url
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
            lambda c: [col["name"] for col in inspect(c).get_columns("esercizi_pt")]
        )
        if "video_url" in cols:
            print("OK: colonna 'video_url' già presente, niente da fare.")
            return
        await conn.execute(text("ALTER TABLE esercizi_pt ADD COLUMN video_url VARCHAR(500)"))
        print("OK: colonna 'video_url' aggiunta a esercizi_pt.")


if __name__ == "__main__":
    asyncio.run(main())
