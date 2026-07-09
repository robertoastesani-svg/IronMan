"""
Router Utenti – creazione profilo e aggiornamento parametri fisiologici / goal.
"""

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Form, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.enums import EventType, Gender
from app.models.user import User
from app.routers.deps import get_current_user
from app.services.sports_science import compute_activity_metrics  # riuso per stima FCmax

router = APIRouter(prefix="/users", tags=["Utenti"])
templates = Jinja2Templates(directory="app/templates")


# ── Creazione primo utente (setup iniziale) ────────────────────────────────────
@router.get("/setup", response_class=HTMLResponse, name="user_setup")
async def setup_page(request: Request, db: AsyncSession = Depends(get_db)) -> HTMLResponse:
    """Pagina di setup per il primo avvio (nessun utente nel DB)."""
    existing = await db.execute(select(User).limit(1))
    if existing.scalar_one_or_none():
        return RedirectResponse(url="/", status_code=status.HTTP_302_FOUND)

    return templates.TemplateResponse(
        "users/setup.html",
        {
            "request": request,
            "genders": [e.value for e in Gender],
            "event_types": [e.value for e in EventType],
        },
    )


@router.post("/setup", response_class=HTMLResponse, name="user_setup_post")
async def create_user(
    request: Request,
    username: str = Form(...),
    email: str = Form(...),
    full_name: Optional[str] = Form(None),
    date_of_birth: Optional[date] = Form(None),
    gender: Optional[str] = Form(None),
    max_heart_rate: Optional[int] = Form(None),
    resting_heart_rate: Optional[int] = Form(None),
    lactate_threshold_hr: Optional[int] = Form(None),
    functional_threshold_power: Optional[int] = Form(None),
    threshold_pace_per_km_mm_ss: Optional[str] = Form(None, alias="threshold_pace"),
    goal_event_type: Optional[str] = Form(None),
    goal_event_date: Optional[date] = Form(None),
    goal_event_name: Optional[str] = Form(None),
    db: AsyncSession = Depends(get_db),
) -> HTMLResponse:
    # Stima FCmax se non fornita
    if not max_heart_rate and date_of_birth:
        age = date.today().year - date_of_birth.year
        max_heart_rate = 220 - age

    # Converti passo "M:SS" → secondi/km
    threshold_pace_s: Optional[int] = None
    if threshold_pace_per_km_mm_ss:
        parts = threshold_pace_per_km_mm_ss.strip().split(":")
        try:
            threshold_pace_s = int(parts[0]) * 60 + int(parts[1])
        except (ValueError, IndexError):
            pass

    user = User(
        username=username.strip(),
        email=email.strip().lower(),
        hashed_password="$2b$12$placeholder_changeme",  # sostituire con hash reale in fase 3
        full_name=full_name,
        date_of_birth=date_of_birth,
        gender=Gender(gender) if gender else None,
        max_heart_rate=max_heart_rate,
        resting_heart_rate=resting_heart_rate,
        lactate_threshold_hr=lactate_threshold_hr,
        functional_threshold_power=functional_threshold_power,
        threshold_pace_per_km=threshold_pace_s,
        goal_event_type=EventType(goal_event_type) if goal_event_type else None,
        goal_event_date=goal_event_date,
        goal_event_name=goal_event_name,
    )
    db.add(user)
    await db.commit()

    return RedirectResponse(url="/", status_code=status.HTTP_303_SEE_OTHER)


# ── Profilo / impostazioni ────────────────────────────────────────────────────
@router.get("/profile", response_class=HTMLResponse, name="user_profile")
async def profile_page(
    request: Request,
    current_user: User = Depends(get_current_user),
) -> HTMLResponse:
    return templates.TemplateResponse(
        "users/profile.html",
        {
            "request": request,
            "user": current_user,
            "genders": [e.value for e in Gender],
            "event_types": [e.value for e in EventType],
        },
    )


@router.post("/profile", response_class=HTMLResponse, name="user_profile_post")
async def update_profile(
    request: Request,
    full_name: Optional[str] = Form(None),
    date_of_birth: Optional[date] = Form(None),
    gender: Optional[str] = Form(None),
    max_heart_rate: Optional[int] = Form(None),
    resting_heart_rate: Optional[int] = Form(None),
    lactate_threshold_hr: Optional[int] = Form(None),
    functional_threshold_power: Optional[int] = Form(None),
    threshold_pace: Optional[str] = Form(None),
    goal_event_type: Optional[str] = Form(None),
    goal_event_date: Optional[date] = Form(None),
    goal_event_name: Optional[str] = Form(None),
    goal_target_value: Optional[float] = Form(None),
    goal_custom_description: Optional[str] = Form(None),
    lifestyle: Optional[str] = Form(None),
    health_notes: Optional[str] = Form(None),
    height_cm: Optional[int] = Form(None),
    fitness_persona_id: Optional[str] = Form(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HTMLResponse:
    pace_s: Optional[int] = None
    if threshold_pace:
        parts = threshold_pace.strip().split(":")
        try:
            pace_s = int(parts[0]) * 60 + int(parts[1])
        except (ValueError, IndexError):
            pass

    current_user.full_name = full_name
    current_user.date_of_birth = date_of_birth
    current_user.gender = Gender(gender) if gender else None
    current_user.max_heart_rate = max_heart_rate
    current_user.resting_heart_rate = resting_heart_rate
    current_user.lactate_threshold_hr = lactate_threshold_hr
    current_user.functional_threshold_power = functional_threshold_power
    current_user.threshold_pace_per_km = pace_s
    current_user.goal_event_type = EventType(goal_event_type) if goal_event_type else None
    current_user.goal_event_date = goal_event_date
    current_user.goal_event_name = goal_event_name
    current_user.goal_target_value = goal_target_value
    current_user.goal_custom_description = goal_custom_description or None
    current_user.lifestyle = lifestyle or None
    current_user.health_notes = health_notes or None
    current_user.height_cm = height_cm
    current_user.fitness_persona_id = fitness_persona_id.strip() or None if fitness_persona_id else None

    await db.commit()

    return templates.TemplateResponse(
        "users/profile.html",
        {
            "request": request,
            "user": current_user,
            "genders": [e.value for e in Gender],
            "event_types": [e.value for e in EventType],
            "success": "Profilo aggiornato con successo.",
        },
    )
