"""
Router Fitness Bridge – integrazione con FitManager.

Espone:
  GET  /fitness/              Panoramica: peso corporeo + workout palestra
  POST /fitness/sync          Importa workout Fitness → attività STRENGTH IronMan
  GET  /fitness/persone       Lista persone Fitness (per collegamento profilo)
  POST /fitness/link          Collega utente IronMan ↔ persona Fitness
"""

import json
from datetime import date

from fastapi import APIRouter, Depends, Form, HTTPException, Request, status
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.activity import Activity
from app.models.enums import ActivitySource, ActivityType
from app.models.user import User
from app.routers.deps import get_current_user
from app.services.fitness_sync import (
    get_fitness_workouts,
    get_misurazioni,
    get_persona,
    list_persone,
)

router = APIRouter(prefix="/fitness", tags=["Fitness Bridge"])
templates = Jinja2Templates(directory="app/templates")


# ── Panoramica ────────────────────────────────────────────────────────────────
@router.get("/", response_class=HTMLResponse, name="fitness_overview")
async def fitness_overview(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HTMLResponse:
    """
    Mostra:
    - Trend peso corporeo + composizione (da Fitness misurazioni)
    - Ultimi workout di forza (da Fitness workout)
    - Pulsante "Sincronizza" per importare in IronMan
    """
    misurazioni = []
    workouts = []
    persona = None
    fitness_linked = bool(current_user.fitness_persona_id)

    if fitness_linked:
        misurazioni = await get_misurazioni(current_user.fitness_persona_id)
        workouts = await get_fitness_workouts(current_user.fitness_persona_id)
        persona = await get_persona(current_user.fitness_persona_id)

    # Prepara dati grafico peso per Plotly (JSON)
    peso_chart = {
        "dates": [m.data.isoformat() for m in reversed(misurazioni) if m.peso_kg],
        "pesi": [m.peso_kg for m in reversed(misurazioni) if m.peso_kg],
        "grasso": [m.perc_grasso for m in reversed(misurazioni) if m.peso_kg],
    }

    return templates.TemplateResponse(
        "fitness/overview.html",
        {
            "request": request,
            "user": current_user,
            "fitness_linked": fitness_linked,
            "persona": persona,
            "misurazioni": misurazioni[:10],
            "workouts": workouts[:20],
            "peso_chart_json": json.dumps(peso_chart),
        },
    )


# ── Sincronizza workout → attività STRENGTH ────────────────────────────────────
@router.post("/sync", response_class=HTMLResponse, name="fitness_sync")
async def sync_fitness(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HTMLResponse:
    """
    Importa i workout Fitness completati come attività STRENGTH in IronMan.
    Salta i workout già importati (stessa data + source GARMIN_CSV o STRENGTH già presente).
    """
    if not current_user.fitness_persona_id:
        return RedirectResponse(url="/fitness", status_code=status.HTTP_303_SEE_OTHER)

    fitness_workouts = await get_fitness_workouts(current_user.fitness_persona_id)

    # Date già presenti in IronMan per STRENGTH
    stmt = select(Activity.date).where(
        Activity.user_id == current_user.id,
        Activity.activity_type == ActivityType.STRENGTH,
    )
    res = await db.execute(stmt)
    existing_dates: set[date] = {row[0] for row in res.all()}

    imported = 0
    skipped = 0

    for fw in fitness_workouts:
        if not fw.data_workout:
            skipped += 1
            continue
        if fw.data_workout in existing_dates:
            skipped += 1
            continue

        activity = Activity(
            user_id=current_user.id,
            source=ActivitySource.MANUAL,  # origine: sistema locale
            activity_type=ActivityType.STRENGTH,
            title=fw.nome,
            date=fw.data_workout,
            duration_seconds=fw.durata_stimata_secondi,
            tss=fw.tss_stimato,
            notes=f"[FitManager] {fw.num_esercizi} esercizi · TSS stimato {fw.tss_stimato}",
        )
        db.add(activity)
        existing_dates.add(fw.data_workout)
        imported += 1

    await db.commit()

    misurazioni = await get_misurazioni(current_user.fitness_persona_id)
    peso_chart = {
        "dates": [m.data.isoformat() for m in reversed(misurazioni) if m.peso_kg],
        "pesi":  [m.peso_kg for m in reversed(misurazioni) if m.peso_kg],
        "grasso":[m.perc_grasso for m in reversed(misurazioni) if m.peso_kg],
    }

    return templates.TemplateResponse(
        "fitness/overview.html",
        {
            "request": request,
            "user": current_user,
            "fitness_linked": True,
            "persona": await get_persona(current_user.fitness_persona_id),
            "misurazioni": misurazioni[:10],
            "workouts": fitness_workouts[:20],
            "peso_chart_json": json.dumps(peso_chart),
            "sync_result": {"imported": imported, "skipped": skipped},
        },
    )


# ── Lista persone Fitness (per collegamento) ──────────────────────────────────
@router.get("/persone", response_class=JSONResponse, name="fitness_persone")
async def fitness_persone(
    current_user: User = Depends(get_current_user),
) -> JSONResponse:
    """Restituisce la lista delle persone in FitManager per il collegamento profilo."""
    persone = await list_persone()
    return JSONResponse(content=persone)


# ── Collega utente IronMan ↔ persona Fitness ──────────────────────────────────
@router.post("/link", response_class=HTMLResponse, name="fitness_link")
async def link_persona(
    fitness_persona_id: str = Form(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HTMLResponse:
    """Salva il collegamento tra l'utente IronMan e la persona in FitManager."""
    current_user.fitness_persona_id = fitness_persona_id or None
    await db.commit()
    return RedirectResponse(url="/fitness", status_code=status.HTTP_303_SEE_OTHER)
