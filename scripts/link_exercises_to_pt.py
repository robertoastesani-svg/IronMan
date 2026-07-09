"""
Collega gli esercizi della libreria (exercises) alle schede della libreria PT
(esercizi_pt) impostando exercises.pt_esercizio_id. Match per nome: esatto
normalizzato, poi fuzzy per sovrapposizione di token. Stampa un report.

Non sovrascrive collegamenti già presenti (rilanciabile). Usa --force per rifare.

Uso:  python -m scripts.link_exercises_to_pt [--force]
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select  # noqa: E402

from app.database import AsyncSessionLocal  # noqa: E402
from app.models.esercizio_pt import EsercizioPT  # noqa: E402
from app.models.exercise import Exercise  # noqa: E402
from app.routers.dashboard import _norm_name  # noqa: E402

FORCE = "--force" in sys.argv
THRESHOLD = 0.45


def _best_match(ex_name: str, pts: list[EsercizioPT]):
    n = _norm_name(ex_name)
    ntoks = set(n.split())
    for p in pts:  # esatto
        if _norm_name(p.nome) == n:
            return p, 1.0, "esatto"
    best, best_s = None, 0.0
    for p in pts:  # fuzzy
        ptoks = set(_norm_name(p.nome).split())
        if not ptoks or not ntoks:
            continue
        score = len(ntoks & ptoks) / len(ntoks | ptoks)
        if ntoks <= ptoks or ptoks <= ntoks:
            score = max(score, 0.6)
        if score > best_s:
            best_s, best = score, p
    if best_s >= THRESHOLD:
        return best, best_s, "fuzzy"
    return None, best_s, None


async def main() -> None:
    async with AsyncSessionLocal() as db:
        exs = list((await db.execute(select(Exercise))).scalars().all())
        pts = list((await db.execute(select(EsercizioPT))).scalars().all())
        print(f"Esercizi libreria: {len(exs)} | Schede PT: {len(pts)}\n")

        linked, skipped, nomatch = 0, 0, 0
        for e in exs:
            if e.pt_esercizio_id and not FORCE:
                skipped += 1
                continue
            pt, score, how = _best_match(e.name, pts)
            if pt:
                e.pt_esercizio_id = pt.id
                linked += 1
                print(f"  [OK {how} {score:.2f}] {e.name!r:42} -> {pt.nome!r}")
            else:
                nomatch += 1
                print(f"  [--- {score:.2f}   ] {e.name!r:42} -> (nessun match)")
        await db.commit()
        print(f"\nCollegati: {linked} | Gia' collegati (saltati): {skipped} | "
              f"Senza match: {nomatch}")


if __name__ == "__main__":
    asyncio.run(main())
