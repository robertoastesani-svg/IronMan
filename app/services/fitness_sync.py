"""
Bridge verso FitManager (fitness.db).

Legge direttamente il SQLite di Fitness via aiosqlite (WAL mode = safe
con il server Node.js in esecuzione contemporaneamente).

Fornisce:
  - misurazioni corporee (peso, % grasso, misure) → grafico trend
  - workout completati → attività STRENGTH in IronMan con TSS stimato

TSS stima per strength training:
  TSS_strength = (durata_s / 3600) × 50
  (50 TSS/ora è il valore standard per allenamento di forza moderato)
"""

import logging
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Optional

import aiosqlite

from app.config import settings

logger = logging.getLogger(__name__)

_TSS_PER_HOUR_STRENGTH = 50.0  # stima conservativa TSS/ora per allenamento forza


# ── Strutture dati ────────────────────────────────────────────────────────────

@dataclass
class FitnessWorkout:
    id: str
    nome: str
    data_workout: Optional[date]
    stato: str
    durata_stimata_secondi: int
    tss_stimato: float
    num_esercizi: int
    persona_nome: str


@dataclass
class FitnessMisurazione:
    id: int
    data: date
    peso_kg: Optional[float]
    perc_grasso: Optional[float]
    massa_magra_kg: Optional[float]
    bmi: Optional[float]
    pressione_sistolica: Optional[int]
    pressione_diastolica: Optional[int]
    frequenza_cardiaca: Optional[int]
    note: Optional[str]


# ── Helper connessione ────────────────────────────────────────────────────────

def _db_path() -> str:
    return settings.fitness_db_path


def _fitness_db_available() -> bool:
    return Path(_db_path()).exists()


# ── Lettura misurazioni ───────────────────────────────────────────────────────

async def get_misurazioni(persona_id: str, limit: int = 90) -> list[FitnessMisurazione]:
    """
    Restituisce le ultime `limit` misurazioni corporee per la persona.
    Ritorna lista vuota se il DB non è raggiungibile.
    """
    if not _fitness_db_available():
        logger.warning("fitness.db non trovato in: %s", _db_path())
        return []

    results: list[FitnessMisurazione] = []
    try:
        async with aiosqlite.connect(_db_path()) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                """
                SELECT id, data, peso_kg, perc_grasso, massa_magra_kg, bmi,
                       pressione_sistolica, pressione_diastolica, frequenza_cardiaca, note
                FROM misurazioni
                WHERE persona_id = ?
                ORDER BY data DESC
                LIMIT ?
                """,
                (persona_id, limit),
            ) as cur:
                async for row in cur:
                    data_val = row["data"]
                    if isinstance(data_val, str):
                        try:
                            data_val = datetime.fromisoformat(data_val).date()
                        except ValueError:
                            data_val = date.fromisoformat(data_val[:10])
                    results.append(FitnessMisurazione(
                        id=row["id"],
                        data=data_val,
                        peso_kg=row["peso_kg"],
                        perc_grasso=row["perc_grasso"],
                        massa_magra_kg=row["massa_magra_kg"],
                        bmi=row["bmi"],
                        pressione_sistolica=row["pressione_sistolica"],
                        pressione_diastolica=row["pressione_diastolica"],
                        frequenza_cardiaca=row["frequenza_cardiaca"],
                        note=row["note"],
                    ))
    except Exception as exc:
        logger.error("Errore lettura misurazioni Fitness: %s", exc)

    return results


# ── Lettura workout ───────────────────────────────────────────────────────────

async def get_fitness_workouts(
    persona_id: str,
    stato: str = "completato",
    limit: int = 50,
) -> list[FitnessWorkout]:
    """
    Restituisce i workout di Fitness con durata stimata e TSS.
    La durata è calcolata sommando durata_secondi + pausa_dopo_secondi
    di ogni esercizio × numero_round, più le pause tra round.
    """
    if not _fitness_db_available():
        return []

    results: list[FitnessWorkout] = []
    try:
        async with aiosqlite.connect(_db_path()) as db:
            db.row_factory = aiosqlite.Row

            # Workout
            async with db.execute(
                """
                SELECT w.id, w.nome, w.data_workout, w.stato,
                       w.numero_round, w.pausa_tra_round_secondi,
                       p.nome || ' ' || p.cognome AS persona_nome
                FROM workout w
                LEFT JOIN persone p ON p.id = w.persona_id
                WHERE w.persona_id = ? AND w.stato = ?
                ORDER BY w.data_workout DESC, w.data_creazione DESC
                LIMIT ?
                """,
                (persona_id, stato, limit),
            ) as cur:
                workouts = [dict(r) for r in await cur.fetchall()]

            for w in workouts:
                # Esercizi del workout
                async with db.execute(
                    """
                    SELECT we.durata_secondi, we.pausa_dopo_secondi, we.serie, we.ripetizioni
                    FROM workout_esercizi we
                    WHERE we.workout_id = ?
                    ORDER BY we.ordine
                    """,
                    (w["id"],),
                ) as cur:
                    exercises = [dict(r) for r in await cur.fetchall()]

                num_rounds = max(1, w.get("numero_round") or 1)
                pausa_round = w.get("pausa_tra_round_secondi") or 60

                # Durata stimata per round
                durata_round = sum(
                    (ex.get("durata_secondi") or _estimate_ex_duration(ex))
                    + (ex.get("pausa_dopo_secondi") or 10)
                    for ex in exercises
                )
                durata_totale = (
                    durata_round * num_rounds
                    + pausa_round * max(0, num_rounds - 1)
                )
                # Floor a 10 minuti se non ci sono dati
                durata_totale = max(durata_totale, 600)

                tss = round((durata_totale / 3600) * _TSS_PER_HOUR_STRENGTH, 1)

                # Data
                data_val = w.get("data_workout")
                parsed_date: Optional[date] = None
                if data_val:
                    try:
                        parsed_date = datetime.fromisoformat(str(data_val)).date()
                    except ValueError:
                        parsed_date = date.fromisoformat(str(data_val)[:10])

                results.append(FitnessWorkout(
                    id=w["id"],
                    nome=w["nome"],
                    data_workout=parsed_date,
                    stato=w["stato"],
                    durata_stimata_secondi=durata_totale,
                    tss_stimato=tss,
                    num_esercizi=len(exercises),
                    persona_nome=w.get("persona_nome", ""),
                ))
    except Exception as exc:
        logger.error("Errore lettura workout Fitness: %s", exc)

    return results


def _estimate_ex_duration(ex: dict) -> int:
    """Stima durata esercizio in secondi da serie × ripetizioni (3 sec/rep)."""
    serie = ex.get("serie") or 1
    reps = ex.get("ripetizioni") or 10
    return serie * reps * 3 + (serie - 1) * 60  # 60s pausa tra serie


# ── Recupera persona Fitness dall'ID ─────────────────────────────────────────

async def get_persona(persona_id: str) -> Optional[dict]:
    """Restituisce i dati anagrafici di una persona da fitness.db."""
    if not _fitness_db_available():
        return None
    try:
        async with aiosqlite.connect(_db_path()) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM persone WHERE id = ?", (persona_id,)
            ) as cur:
                row = await cur.fetchone()
                return dict(row) if row else None
    except Exception as exc:
        logger.error("Errore lettura persona Fitness: %s", exc)
        return None


async def list_persone() -> list[dict]:
    """Elenca tutte le persone in fitness.db (per la pagina di collegamento profilo)."""
    if not _fitness_db_available():
        return []
    try:
        async with aiosqlite.connect(_db_path()) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT id, nome, cognome, email FROM persone ORDER BY cognome, nome"
            ) as cur:
                return [dict(r) for r in await cur.fetchall()]
    except Exception as exc:
        logger.error("Errore list persone Fitness: %s", exc)
        return []
