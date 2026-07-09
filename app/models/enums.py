"""
Enumerazioni condivise tra modelli e schemi Pydantic.
Centralizzate qui per evitare duplicazioni e garantire coerenza.
"""

import enum


class Gender(str, enum.Enum):
    MALE = "male"
    FEMALE = "female"
    OTHER = "other"


class EventType(str, enum.Enum):
    # ── Triathlon & Endurance ─────────────────────────────────────────────────
    IRONMAN_703 = "ironman_70.3"
    IRONMAN_FULL = "ironman_full"
    OLYMPIC_TRIATHLON = "olympic_triathlon"
    SPRINT_TRIATHLON = "sprint_triathlon"
    MARATHON = "marathon"
    HALF_MARATHON = "half_marathon"
    GRANFONDO = "granfondo"
    # ── Corpo & Composizione ──────────────────────────────────────────────────
    DIMAGRIMENTO = "dimagrimento"
    MASSA_MUSCOLARE = "massa_muscolare"
    TONIFICAZIONE = "tonificazione"
    RICOMPOSIZIONE = "ricomposizione"
    # ── Salute & Benessere ────────────────────────────────────────────────────
    BENESSERE_GENERALE = "benessere_generale"
    SALUTE_CARDIOVASCOLARE = "salute_cardiovascolare"
    RIDUZIONE_STRESS = "riduzione_stress"
    MIGLIOR_SONNO = "miglior_sonno"
    ENERGIA_VITALE = "energia_vitale"
    # ── Forza & Performance ───────────────────────────────────────────────────
    FORZA_GENERALE = "forza_generale"
    POSTURA = "postura"
    FLESSIBILITA = "flessibilita"
    ATLETISMO = "atletismo"
    SPORT_SPECIFICO = "sport_specifico"
    # ── Riabilitazione ────────────────────────────────────────────────────────
    RIABILITAZIONE = "riabilitazione"
    PREVENZIONE_INFORTUNI = "prevenzione_infortuni"
    # ── Sport singoli ─────────────────────────────────────────────────────────
    CORSA = "corsa"
    CICLISMO = "ciclismo"
    NUOTO = "nuoto"
    CALISTHENICS = "calisthenics"
    YOGA = "yoga"
    OTHER = "other"


class ActivityType(str, enum.Enum):
    RUN = "run"
    BIKE = "bike"
    SWIM = "swim"
    BRICK = "brick"
    STRENGTH = "strength"
    YOGA = "yoga"
    WALK = "walk"
    STRETCHING = "stretching"
    HIIT = "hiit"
    OTHER = "other"


class ActivitySource(str, enum.Enum):
    MANUAL = "manual"
    GARMIN_CSV = "garmin_csv"
    STRAVA = "strava"     # pronto per integrazione futura


class TrainingBlockType(str, enum.Enum):
    BASE = "base"
    BUILD = "build"
    PEAK = "peak"
    TAPER = "taper"
    RECOVERY = "recovery"
