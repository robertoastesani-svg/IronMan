"""
Router Libreria Esercizi.

GET  /exercises/            Lista esercizi (per fase)
GET  /exercises/new         Form nuovo esercizio
POST /exercises/new         Crea esercizio
GET  /exercises/{id}/edit   Form modifica
POST /exercises/{id}/edit   Salva modifica
POST /exercises/{id}/delete Elimina
POST /exercises/{id}/toggle Attiva/disattiva
"""

import logging

from fastapi import APIRouter, Depends, Form, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.exercise import Exercise
from app.models.user import User
from app.routers.deps import get_current_user
from app.services import ai_coach

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/exercises", tags=["Esercizi"])
templates = Jinja2Templates(directory="app/templates")

_CATEGORIES = ["strength", "core", "mobility", "cardio", "other"]
_PHASES = ["1", "2", "3", "all"]


# ── GET /exercises/ ──────────────────────────────────────────────────────────

@router.get("/", name="exercises_list")
async def exercises_list(
    current_user: User = Depends(get_current_user),
) -> RedirectResponse:
    # Libreria unica: la libreria esercizi è il catalogo (ex "Esercizi PT").
    # I vecchi link a /exercises/ reindirizzano lì.
    return RedirectResponse("/pt/esercizi/", status_code=status.HTTP_301_MOVED_PERMANENTLY)


# ── GET /exercises/new ──────────────────────────────────────────────────────

@router.get("/new", response_class=HTMLResponse, name="exercise_new_form")
async def exercise_new_form(
    request: Request,
    current_user: User = Depends(get_current_user),
) -> HTMLResponse:
    return templates.TemplateResponse(
        "exercises/form.html",
        {
            "request": request,
            "user": current_user,
            "exercise": None,
            "categories": _CATEGORIES,
            "phases": _PHASES,
        },
    )


# ── POST /exercises/new ─────────────────────────────────────────────────────

@router.post("/new", name="exercise_create")
async def exercise_create(
    name: str = Form(...),
    phase: str = Form("all"),
    category: str = Form("strength"),
    sets: int | None = Form(None),
    reps_or_duration: str = Form(""),
    muscles: str = Form(""),
    description: str = Form(""),
    focus: str = Form(""),
    modifications: str = Form(""),
    video_url: str = Form(""),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RedirectResponse:
    ex = Exercise(
        name=name.strip(),
        phase=phase,
        category=category,
        sets=sets,
        reps_or_duration=reps_or_duration.strip() or None,
        muscles=muscles.strip() or None,
        description=description.strip() or None,
        focus=focus.strip() or None,
        modifications=modifications.strip() or None,
        video_url=video_url.strip() or None,
        is_active=True,
    )
    db.add(ex)
    await db.commit()
    return RedirectResponse("/exercises/", status_code=status.HTTP_303_SEE_OTHER)


# ── GET /exercises/{ex_id}/edit ─────────────────────────────────────────────

@router.get("/{ex_id}/edit", response_class=HTMLResponse, name="exercise_edit_form")
async def exercise_edit_form(
    ex_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HTMLResponse:
    res = await db.execute(select(Exercise).where(Exercise.id == ex_id))
    exercise = res.scalar_one_or_none()
    if not exercise:
        return RedirectResponse("/exercises/", status_code=status.HTTP_303_SEE_OTHER)

    return templates.TemplateResponse(
        "exercises/form.html",
        {
            "request": request,
            "user": current_user,
            "exercise": exercise,
            "categories": _CATEGORIES,
            "phases": _PHASES,
        },
    )


# ── POST /exercises/{ex_id}/edit ────────────────────────────────────────────

@router.post("/{ex_id}/edit", name="exercise_update")
async def exercise_update(
    ex_id: int,
    name: str = Form(...),
    phase: str = Form("all"),
    category: str = Form("strength"),
    sets: int | None = Form(None),
    reps_or_duration: str = Form(""),
    muscles: str = Form(""),
    description: str = Form(""),
    focus: str = Form(""),
    modifications: str = Form(""),
    video_url: str = Form(""),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RedirectResponse:
    res = await db.execute(select(Exercise).where(Exercise.id == ex_id))
    ex = res.scalar_one_or_none()
    if ex:
        ex.name = name.strip()
        ex.phase = phase
        ex.category = category
        ex.sets = sets
        ex.reps_or_duration = reps_or_duration.strip() or None
        ex.muscles = muscles.strip() or None
        ex.description = description.strip() or None
        ex.focus = focus.strip() or None
        ex.modifications = modifications.strip() or None
        ex.video_url = video_url.strip() or None
        await db.commit()
    return RedirectResponse("/exercises/", status_code=status.HTTP_303_SEE_OTHER)


# ── POST /exercises/{ex_id}/delete ──────────────────────────────────────────

@router.post("/{ex_id}/delete", name="exercise_delete")
async def exercise_delete(
    ex_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RedirectResponse:
    res = await db.execute(select(Exercise).where(Exercise.id == ex_id))
    ex = res.scalar_one_or_none()
    if ex:
        await db.delete(ex)
        await db.commit()
    return RedirectResponse("/exercises/", status_code=status.HTTP_303_SEE_OTHER)


# ── POST /exercises/{ex_id}/toggle ──────────────────────────────────────────

@router.post("/{ex_id}/toggle", name="exercise_toggle")
async def exercise_toggle(
    ex_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RedirectResponse:
    res = await db.execute(select(Exercise).where(Exercise.id == ex_id))
    ex = res.scalar_one_or_none()
    if ex:
        ex.is_active = not ex.is_active
        await db.commit()
    return RedirectResponse("/exercises/", status_code=status.HTTP_303_SEE_OTHER)


# ── POST /exercises/ai-suggest ───────────────────────────────────────────────

@router.post("/ai-suggest", name="exercise_ai_suggest")
async def exercise_ai_suggest(
    obiettivo: str = Form(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RedirectResponse:
    """Chiede a Claude nuovi esercizi in base all'obiettivo e li aggiunge in coda."""
    res = await db.execute(select(Exercise.name))
    nomi_esistenti = [r[0] for r in res.all()]

    try:
        suggeriti = await ai_coach.suggest_exercises(obiettivo, nomi_esistenti, current_user)
    except Exception as e:
        logger.error("AI suggest_exercises error: %s", e)
        return RedirectResponse(
            f"/exercises/?error=Errore+AI:+{str(e)[:120]}",
            status_code=status.HTTP_303_SEE_OTHER,
        )

    aggiunti = 0
    for s in suggeriti:
        nome = (s.get("nome") or "").strip()
        if not nome or nome in nomi_esistenti:
            continue
        ex = Exercise(
            name=nome,
            phase=s.get("fase", "all"),
            category=s.get("categoria", "other"),
            sets=s.get("serie") if isinstance(s.get("serie"), int) else None,
            reps_or_duration=str(s.get("ripetizioni", "")).strip() or None,
            muscles=(s.get("muscoli") or "").strip() or None,
            description=(s.get("descrizione") or "").strip() or None,
            focus=(s.get("focus") or "").strip() or None,
            modifications=(s.get("modifiche") or "").strip() or None,
            is_active=True,
        )
        db.add(ex)
        nomi_esistenti.append(nome)
        aggiunti += 1

    await db.commit()
    return RedirectResponse(
        f"/exercises/?success=AI+ha+aggiunto+{aggiunti}+esercizi+in+base+all'obiettivo",
        status_code=status.HTTP_303_SEE_OTHER,
    )
