"""Schemi Pydantic per l'entità User (request / response)."""

from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.enums import EventType, Gender


class UserBase(BaseModel):
    email: EmailStr
    username: str = Field(..., min_length=3, max_length=100)
    full_name: Optional[str] = Field(None, max_length=200)
    date_of_birth: Optional[date] = None
    gender: Optional[Gender] = None

    # ── Parametri fisiologici ─────────────────────────────────────────────────
    max_heart_rate: Optional[int] = Field(
        None, ge=100, le=250,
        description="FC massima in bpm. Stima: 220 − età.",
    )
    resting_heart_rate: Optional[int] = Field(None, ge=20, le=100)
    lactate_threshold_hr: Optional[int] = Field(
        None, ge=60, le=220,
        description="LTHR in bpm. Riferimento per TSS HR-based.",
    )
    functional_threshold_power: Optional[int] = Field(
        None, ge=50, le=700,
        description="FTP in watt. Riferimento per TSS ciclismo.",
    )
    threshold_pace_per_km: Optional[int] = Field(
        None, ge=120, le=900,
        description="Passo soglia in secondi/km per TSS corsa.",
    )

    # ── Obiettivo gara ────────────────────────────────────────────────────────
    goal_event_type: Optional[EventType] = None
    goal_event_date: Optional[date] = None
    goal_event_name: Optional[str] = Field(None, max_length=200)


class UserCreate(UserBase):
    password: str = Field(..., min_length=8)


class UserUpdate(BaseModel):
    """Aggiornamento parziale – tutti i campi opzionali."""
    full_name: Optional[str] = Field(None, max_length=200)
    date_of_birth: Optional[date] = None
    gender: Optional[Gender] = None
    max_heart_rate: Optional[int] = Field(None, ge=100, le=250)
    resting_heart_rate: Optional[int] = Field(None, ge=20, le=100)
    lactate_threshold_hr: Optional[int] = Field(None, ge=60, le=220)
    functional_threshold_power: Optional[int] = Field(None, ge=50, le=700)
    threshold_pace_per_km: Optional[int] = Field(None, ge=120, le=900)
    goal_event_type: Optional[EventType] = None
    goal_event_date: Optional[date] = None
    goal_event_name: Optional[str] = Field(None, max_length=200)


class UserResponse(UserBase):
    id: int
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
