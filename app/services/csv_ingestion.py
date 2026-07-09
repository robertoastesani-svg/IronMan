"""
Servizio di importazione attività da export CSV Garmin Connect.

Supporta due formati:
1. Export multi-attività (Activities list): colonne in inglese, una riga per attività.
2. Export singola attività (lap detail): colonne in italiano, righe per lap + "Riepilogo".

Formato 1 – colonne chiave:
  "Activity Type", "Date", "Title", "Distance", "Calories", "Time",
  "Avg HR", "Max HR", "Aerobic TE", "Avg Run Cadence", "Avg Bike Cadence",
  "Avg Pace", "Best Pace", "Elev Gain", "Elev Loss",
  "Avg Power", "Normalized Power (NP)", "Training Stress Score®"

Formato 2 – colonne chiave (italiano):
  "Lap", "Tempo", "Distanza", "FC Media", "FC max",
  "Ascesa totale", "Discesa totale", "Cadenza pedalata media", "Calorie"
  La riga "Riepilogo" contiene i totali dell'attività.
  Numeri in formato italiano: punto = sep. migliaia, virgola = dec. (es. "1.016", "30,02").
  La data non è presente nel file: viene usata la data odierna (modificabile dopo l'import).
"""

import logging
from dataclasses import dataclass, field
from datetime import date, date as date_cls
from io import StringIO
from typing import Optional

import numpy as np
import pandas as pd

from app.models.enums import ActivitySource, ActivityType
from app.schemas.activity import ActivityCreate

logger = logging.getLogger(__name__)

# ── Mapping tipo Garmin → ActivityType ────────────────────────────────────────
_GARMIN_TYPE_MAP: dict[str, ActivityType] = {
    "running": ActivityType.RUN,
    "trail running": ActivityType.RUN,
    "track running": ActivityType.RUN,
    "indoor running": ActivityType.RUN,
    "treadmill running": ActivityType.RUN,
    "virtual run": ActivityType.RUN,
    "cycling": ActivityType.BIKE,
    "road cycling": ActivityType.BIKE,
    "mountain biking": ActivityType.BIKE,
    "indoor cycling": ActivityType.BIKE,
    "virtual ride": ActivityType.BIKE,
    "open water swimming": ActivityType.SWIM,
    "pool swimming": ActivityType.SWIM,
    "lap swimming": ActivityType.SWIM,
    "strength training": ActivityType.STRENGTH,
    "triathlon": ActivityType.BRICK,
    "multisport": ActivityType.BRICK,
}

# ── Mapping colonne Garmin → nomi interni ─────────────────────────────────────
_COL_MAP: dict[str, str] = {
    "Activity Type": "garmin_type",
    "Date": "date_raw",
    "Title": "title",
    "Distance": "distance_km",
    "Calories": "calories",
    "Time": "duration_raw",
    "Avg HR": "avg_heart_rate",
    "Max HR": "max_heart_rate",
    "Aerobic TE": "aerobic_te",
    "Avg Run Cadence": "cadence_run",
    "Avg Bike Cadence": "cadence_bike",
    "Avg Pace": "pace_raw",
    "Best Pace": "best_pace_raw",
    "Elev Gain": "elevation_gain",
    "Elev Loss": "elevation_loss",
    "Avg Power": "avg_power",
    "Normalized Power (NP)": "normalized_power",
    "Training Stress Score®": "tss_garmin",
}


# ── Mapping colonne formato italiano lap-detail ───────────────────────────────
_COL_MAP_LAP_IT: dict[str, str] = {
    "Tempo": "duration_raw",
    "Distanza": "distance_km",
    "FC Media": "avg_heart_rate",
    "FC max": "max_heart_rate",
    "Ascesa totale": "elevation_gain",
    "Discesa totale": "elevation_loss",
    "Cadenza pedalata media": "cadence_bike",
    "Cadenza corsa media": "cadence_run",
    "Calorie": "calories",
}


# ── Helper parse ───────────────────────────────────────────────────────────────
def _parse_duration(val: str) -> Optional[int]:
    """'HH:MM:SS' → secondi totali. Restituisce None se non valido."""
    if not val or str(val).strip() in ("--", "nan", ""):
        return None
    parts = str(val).strip().split(":")
    try:
        if len(parts) == 3:
            return int(parts[0]) * 3600 + int(parts[1]) * 60 + int(float(parts[2]))
        if len(parts) == 2:
            return int(parts[0]) * 60 + int(float(parts[1]))
    except (ValueError, IndexError):
        pass
    return None


def _parse_pace(val: str) -> Optional[float]:
    """'M:SS' o 'H:MM:SS' → secondi/km. Restituisce None se non valido."""
    if not val or str(val).strip() in ("--", "nan", ""):
        return None
    parts = str(val).strip().split(":")
    try:
        if len(parts) == 3:
            return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
        if len(parts) == 2:
            return int(parts[0]) * 60 + float(parts[1])
    except (ValueError, IndexError):
        pass
    return None


def _f(val) -> Optional[float]:
    """Converte in float robusto, gestisce '--', NaN, virgole decimali."""
    if val is None:
        return None
    if isinstance(val, float) and np.isnan(val):
        return None
    s = str(val).strip().replace(",", ".").replace("--", "").replace("nan", "")
    if not s:
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _i(val) -> Optional[int]:
    """Converte in int, gestisce valori '0' come None per FC."""
    f = _f(val)
    if f is None:
        return None
    result = int(f)
    return None if result == 0 else result  # FC=0 → sensore assente


def _map_type(raw: str) -> ActivityType:
    return _GARMIN_TYPE_MAP.get(str(raw).lower().strip(), ActivityType.OTHER)


def _f_it(val) -> Optional[float]:
    """Float parser per formato numerico italiano (punto=migliaia, virgola=decimale)."""
    if val is None:
        return None
    if isinstance(val, float) and np.isnan(val):
        return None
    s = str(val).strip()
    if not s or s in ("--", "nan"):
        return None
    s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def _i_it(val) -> Optional[int]:
    f = _f_it(val)
    if f is None:
        return None
    result = int(round(f))
    return None if result == 0 else result


def _detect_lap_format_it(df) -> bool:
    """Restituisce True se il CSV è nel formato lap-detail italiano di Garmin."""
    return "Lap" in df.columns and "FC Media" in df.columns


def _infer_type_from_lap_columns(columns) -> ActivityType:
    cols = set(columns)
    if "Cadenza pedalata media" in cols:
        return ActivityType.BIKE
    if "Cadenza corsa media" in cols:
        return ActivityType.RUN
    return ActivityType.OTHER


def _parse_lap_it_csv(df, skip_dates: set) -> "CSVIngestionResult":
    """Parsa il formato lap-detail italiano (singola attività, riga Riepilogo)."""
    result = CSVIngestionResult()
    result.total_rows = 1

    summary = df[df["Lap"] == "Riepilogo"]
    if summary.empty:
        summary = df.tail(1)
    if summary.empty:
        result.errors.append("Nessuna riga di riepilogo trovata nel file.")
        return result

    row = summary.iloc[0].rename({k: v for k, v in _COL_MAP_LAP_IT.items() if k in summary.columns})

    activity_type = _infer_type_from_lap_columns(df.columns)
    activity_date = date_cls.today()

    if activity_date in skip_dates:
        result.skipped += 1
        result.errors.append(
            "Esiste già un'attività per oggi. Modifica la data dopo l'import."
        )
        return result

    duration_s = _parse_duration(row.get("duration_raw"))
    if not duration_s or duration_s < 60:
        result.errors.append("Durata non valida nel riepilogo dell'attività.")
        return result

    distance_km = _f_it(row.get("distance_km"))
    cadence = _i_it(row.get("cadence_bike")) or _i_it(row.get("cadence_run"))

    try:
        act = ActivityCreate(
            activity_type=activity_type,
            title=None,
            date=activity_date,
            duration_seconds=duration_s,
            distance_meters=distance_km * 1000 if distance_km else None,
            avg_heart_rate=_i_it(row.get("avg_heart_rate")),
            max_heart_rate=_i_it(row.get("max_heart_rate")),
            avg_cadence_rpm=cadence,
            elevation_gain_meters=_f_it(row.get("elevation_gain")),
            elevation_loss_meters=_f_it(row.get("elevation_loss")),
            calories=_i_it(row.get("calories")),
            source=ActivitySource.GARMIN_CSV,
        )
        result.activities.append(act)
    except Exception as exc:
        result.skipped += 1
        result.errors.append(f"Errore parsing riepilogo: {exc}")

    return result


# ── Risultato importazione ─────────────────────────────────────────────────────
@dataclass
class CSVIngestionResult:
    total_rows: int = 0
    activities: list[ActivityCreate] = field(default_factory=list)
    skipped: int = 0
    errors: list[str] = field(default_factory=list)

    @property
    def imported(self) -> int:
        return len(self.activities)


# ── Parser principale ──────────────────────────────────────────────────────────
def parse_garmin_csv(
    file_content: bytes,
    *,
    skip_existing_dates: Optional[set[date]] = None,
) -> CSVIngestionResult:
    """
    Parsa un export CSV di Garmin Connect.

    Args:
        file_content: Contenuto grezzo del file (bytes). Supporta UTF-8 e Latin-1.
        skip_existing_dates: Set di date già presenti in DB; le righe con
                             la stessa data vengono saltate (anti-duplicato).

    Returns:
        CSVIngestionResult con la lista di ActivityCreate da persistere.
    """
    result = CSVIngestionResult()
    skip_dates = skip_existing_dates or set()

    # ── Decodifica ────────────────────────────────────────────────────────────
    try:
        text = file_content.decode("utf-8-sig")   # gestisce BOM
    except UnicodeDecodeError:
        text = file_content.decode("latin-1")

    # ── Garmin inserisce a volte una riga di intestazione prima del CSV ───────
    lines = text.splitlines()
    header_idx = next(
        (i for i, ln in enumerate(lines) if "Activity Type" in ln), 0
    )
    csv_text = "\n".join(lines[header_idx:])

    try:
        df = pd.read_csv(
            StringIO(csv_text),
            dtype=str,
            na_values=["--", ""],
            keep_default_na=True,
        )
    except Exception as exc:
        result.errors.append(f"Impossibile leggere il CSV: {exc}")
        return result

    # Formato lap-detail italiano (export singola attività)
    if _detect_lap_format_it(df):
        return _parse_lap_it_csv(df, skip_dates)

    result.total_rows = len(df)

    # Rinomina solo le colonne presenti nel file
    rename_map = {k: v for k, v in _COL_MAP.items() if k in df.columns}
    df = df.rename(columns=rename_map)

    for idx, row in df.iterrows():
        line_num = idx + header_idx + 2  # numero riga originale (1-based + header)

        try:
            # ── Data ──────────────────────────────────────────────────────────
            raw_date = row.get("date_raw")
            if pd.isna(raw_date):
                result.skipped += 1
                result.errors.append(f"Riga {line_num}: data assente, saltata.")
                continue

            activity_date: date = pd.to_datetime(str(raw_date)).date()

            if activity_date in skip_dates:
                result.skipped += 1
                continue

            # ── Durata ────────────────────────────────────────────────────────
            duration_s = _parse_duration(row.get("duration_raw"))
            if not duration_s or duration_s < 60:
                result.skipped += 1
                result.errors.append(
                    f"Riga {line_num} ({activity_date}): durata non valida, saltata."
                )
                continue

            # ── Costruzione ActivityCreate ────────────────────────────────────
            distance_km = _f(row.get("distance_km"))
            cadence = _i(row.get("cadence_run")) or _i(row.get("cadence_bike"))

            act = ActivityCreate(
                activity_type=_map_type(row.get("garmin_type", "")),
                title=str(row.get("title", "")).strip() or None,
                date=activity_date,
                duration_seconds=duration_s,
                distance_meters=distance_km * 1000 if distance_km else None,
                avg_heart_rate=_i(row.get("avg_heart_rate")),
                max_heart_rate=_i(row.get("max_heart_rate")),
                avg_pace_seconds_per_km=_parse_pace(row.get("pace_raw")),
                best_pace_seconds_per_km=_parse_pace(row.get("best_pace_raw")),
                avg_cadence_rpm=cadence,
                avg_power_watts=_f(row.get("avg_power")),
                normalized_power_watts=_f(row.get("normalized_power")),
                elevation_gain_meters=_f(row.get("elevation_gain")),
                elevation_loss_meters=_f(row.get("elevation_loss")),
                calories=_i(row.get("calories")),
                tss=_f(row.get("tss_garmin")),
                aerobic_training_effect=_f(row.get("aerobic_te")),
                source=ActivitySource.GARMIN_CSV,
            )
            result.activities.append(act)

        except Exception as exc:
            result.skipped += 1
            result.errors.append(f"Riga {line_num}: errore – {exc}")
            logger.warning("CSV parse error riga %s: %s", line_num, exc, exc_info=True)

    return result
