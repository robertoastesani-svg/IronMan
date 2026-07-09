"""Schemi Pydantic per l'entità Activity (request / response / CSV import)."""

from datetime import date, datetime, time
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import ActivitySource, ActivityType


# ── Utility ────────────────────────────────────────────────────────────────────
def _hhmmss_to_seconds(value: str | int | float) -> int:
    """Converte 'HH:MM:SS' o 'MM:SS' in secondi, oppure cast diretto."""
    if isinstance(value, (int, float)):
        return int(value)
    parts = str(value).strip().split(":")
    try:
        if len(parts) == 3:
            return int(parts[0]) * 3600 + int(parts[1]) * 60 + int(float(parts[2]))
        if len(parts) == 2:
            return int(parts[0]) * 60 + int(float(parts[1]))
    except (ValueError, IndexError):
        pass
    return int(value)


# ── Schema base ────────────────────────────────────────────────────────────────
class ActivityCreate(BaseModel):
    """
    Schema per la creazione di una nuova attività.
    Accetta `duration_seconds` sia come intero che come stringa HH:MM:SS,
    e `distance_meters` oppure usa il campo `distance_km` (vedi validator).
    """

    activity_type: ActivityType
    title: Optional[str] = Field(None, max_length=200)
    date: date
    start_time: Optional[time] = None

    duration_seconds: int = Field(..., ge=1, description="Durata in secondi (o stringa HH:MM:SS)")

    distance_meters: Optional[float] = Field(None, ge=0)

    # ── Frequenza cardiaca ────────────────────────────────────────────────────
    avg_heart_rate: Optional[int] = Field(None, ge=30, le=250)
    max_heart_rate: Optional[int] = Field(None, ge=30, le=250)

    # ── Corsa / nuoto ─────────────────────────────────────────────────────────
    avg_pace_seconds_per_km: Optional[float] = Field(None, ge=0)
    best_pace_seconds_per_km: Optional[float] = Field(None, ge=0)
    avg_cadence_rpm: Optional[int] = Field(None, ge=0, le=400)
    avg_stride_length_m: Optional[float] = None

    # ── Ciclismo ──────────────────────────────────────────────────────────────
    avg_power_watts: Optional[float] = Field(None, ge=0)
    max_power_watts: Optional[float] = Field(None, ge=0)
    normalized_power_watts: Optional[float] = Field(None, ge=0)

    # ── Dislivello ────────────────────────────────────────────────────────────
    elevation_gain_meters: Optional[float] = Field(None, ge=0)
    elevation_loss_meters: Optional[float] = Field(None, ge=0)

    # ── Metriche calcolate ────────────────────────────────────────────────────
    calories: Optional[int] = Field(None, ge=0)
    tss: Optional[float] = Field(None, ge=0, description="TSS pre-calcolato (es. da Garmin)")
    aerobic_training_effect: Optional[float] = Field(None, ge=0, le=5)

    notes: Optional[str] = None
    source: ActivitySource = ActivitySource.MANUAL

    @field_validator("duration_seconds", mode="before")
    @classmethod
    def parse_duration(cls, v: str | int | float) -> int:
        return _hhmmss_to_seconds(v)

    @field_validator("distance_meters", mode="before")
    @classmethod
    def parse_distance(cls, v) -> Optional[float]:
        if v is None or v == "":
            return None
        return float(str(v).replace(",", "."))


class ActivityUpdate(BaseModel):
    """Aggiornamento parziale – tutti i campi opzionali."""
    activity_type: Optional[ActivityType] = None
    title: Optional[str] = Field(None, max_length=200)
    date: Optional[date] = None
    duration_seconds: Optional[int] = Field(None, ge=1)
    distance_meters: Optional[float] = Field(None, ge=0)
    avg_heart_rate: Optional[int] = Field(None, ge=30, le=250)
    avg_power_watts: Optional[float] = Field(None, ge=0)
    normalized_power_watts: Optional[float] = Field(None, ge=0)
    tss: Optional[float] = Field(None, ge=0)
    notes: Optional[str] = None


class ActivityResponse(BaseModel):
    id: int
    user_id: int
    activity_type: ActivityType
    source: ActivitySource
    title: Optional[str]
    date: date
    start_time: Optional[time]
    duration_seconds: int
    distance_meters: Optional[float]
    avg_heart_rate: Optional[int]
    max_heart_rate: Optional[int]
    avg_pace_seconds_per_km: Optional[float]
    avg_power_watts: Optional[float]
    normalized_power_watts: Optional[float]
    elevation_gain_meters: Optional[float]
    calories: Optional[int]
    tss: Optional[float]
    intensity_factor: Optional[float]
    aerobic_training_effect: Optional[float]
    notes: Optional[str]
    created_at: datetime

    # ── Campi calcolati per la UI ─────────────────────────────────────────────
    @property
    def duration_formatted(self) -> str:
        h, rem = divmod(self.duration_seconds, 3600)
        m, s = divmod(rem, 60)
        return f"{h:02d}:{m:02d}:{s:02d}"

    @property
    def distance_km(self) -> Optional[float]:
        return round(self.distance_meters / 1000.0, 2) if self.distance_meters else None

    @property
    def avg_pace_formatted(self) -> Optional[str]:
        if not self.avg_pace_seconds_per_km:
            return None
        m, s = divmod(int(self.avg_pace_seconds_per_km), 60)
        return f"{m}:{s:02d} /km"

    model_config = ConfigDict(from_attributes=True)


class CSVUploadResult(BaseModel):
    total_rows: int
    imported: int
    skipped: int
    errors: list[str] = []
