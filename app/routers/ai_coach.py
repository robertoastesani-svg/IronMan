"""
Router AI Coach – endpoint per chat, generazione piano e analisi attività.

GET  /ai/               Chat page + status atleta
POST /ai/chat/stream    Streaming SSE chat con Claude
GET  /ai/plan           Visualizza piano attivo / form generazione
POST /ai/plan/generate  Genera nuovo piano con Claude
GET  /ai/today          Raccomandazione sessione di oggi
GET  /ai/analyze/{id}   Analisi singola attività
"""

import json
import logging
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, Form, HTTPException, Request, status

logger = logging.getLogger(__name__)
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, StreamingResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.models.activity import Activity
from app.models.exercise import Exercise
from app.models.training_plan import PlannedWorkout, TrainingPlan
from app.models.user import User
from app.routers.deps import get_current_user
from app.services.ai_coach import (
    adapt_plan,
    analyze_activity,
    build_athlete_context,
    chat_stream,
    daily_recommendation,
    generate_training_plan,
    plan_command,
)
from app.services.muscles import clean_muscle_groups, is_empty, resolve_muscles
from app.services.sports_science import calculate_pmc

router = APIRouter(prefix="/ai", tags=["AI Coach"])
templates = Jinja2Templates(directory="app/templates")


# ── Helper: recupera dati PMC freschi ────────────────────────────────────────

async def _get_pmc_context(user: User, db: AsyncSession) -> tuple[dict | None, float]:
    """
    Restituisce (pmc_today, week_tss) per alimentare il contesto AI.
    """
    end = date.today()
    start = end - timedelta(days=60)

    stmt = (
        select(Activity)
        .where(Activity.user_id == user.id, Activity.date >= start)
        .order_by(Activity.date)
    )
    res = await db.execute(stmt)
    activities = res.scalars().all()

    if not activities:
        return None, 0.0

    daily_tss = {a.date: (a.tss or 0.0) for a in activities}
    pmc_series = calculate_pmc(daily_tss, start, end)

    pmc_today = None
    if pmc_series:
        last = pmc_series[-1]
        pmc_today = {"ctl": last.ctl, "atl": last.atl, "tsb": last.tsb, "tss": last.tss}

    week_start = end - timedelta(days=end.weekday())
    week_tss = sum((a.tss or 0.0) for a in activities if a.date >= week_start)

    return pmc_today, week_tss


async def _get_recent_activities(user: User, db: AsyncSession, days: int = 30) -> list[Activity]:
    stmt = (
        select(Activity)
        .where(Activity.user_id == user.id,
               Activity.date >= date.today() - timedelta(days=days))
        .order_by(Activity.date.desc())
        .limit(20)
    )
    res = await db.execute(stmt)
    return list(res.scalars().all())


# ── GET /ai/ – Chat page ──────────────────────────────────────────────────────

@router.get("/", response_class=HTMLResponse, name="ai_chat")
async def ai_chat_page(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HTMLResponse:
    pmc_today, week_tss = await _get_pmc_context(current_user, db)
    active_plan = None
    stmt = select(TrainingPlan).where(
        TrainingPlan.user_id == current_user.id,
        TrainingPlan.is_active == True,
    ).order_by(TrainingPlan.created_at.desc()).limit(1)
    res = await db.execute(stmt)
    active_plan = res.scalar_one_or_none()

    return templates.TemplateResponse(
        "ai_coach/chat.html",
        {
            "request": request,
            "user": current_user,
            "pmc_today": pmc_today,
            "week_tss": week_tss,
            "has_plan": active_plan is not None,
            "plan_name": active_plan.name if active_plan else None,
            "api_configured": settings.ai_provider == "ollama" or bool(settings.anthropic_api_key),
        },
    )


# ── POST /ai/chat/stream – Streaming SSE ─────────────────────────────────────

@router.post("/chat/stream", name="ai_chat_stream")
async def ai_chat_stream_endpoint(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> StreamingResponse:
    """
    Riceve JSON {message, history} e restituisce stream SSE con la risposta di Claude.
    """
    if settings.ai_provider == "anthropic" and not settings.anthropic_api_key:
        async def err():
            yield f"data: {json.dumps({'type':'error','content':'ANTHROPIC_API_KEY non configurata'})}\n\n"
        return StreamingResponse(err(), media_type="text/event-stream")

    body = await request.json()
    user_message: str = body.get("message", "").strip()
    history: list[dict] = body.get("history", [])

    if not user_message:
        async def empty():
            yield f"data: {json.dumps({'type':'done'})}\n\n"
        return StreamingResponse(empty(), media_type="text/event-stream")

    pmc_today, week_tss = await _get_pmc_context(current_user, db)
    recent = await _get_recent_activities(current_user, db)

    # Check-in e nutrizione di oggi per il contesto
    from datetime import date as _date

    from sqlalchemy import func as _func

    from app.models.daily_log import DailyLog
    from app.models.meal import MealEntry
    from app.services import nutrition as _nutrition_svc

    _today = _date.today()
    _r_log = await db.execute(
        select(DailyLog).where(
            DailyLog.user_id == current_user.id, DailyLog.date == _today
        )
    )
    today_log = _r_log.scalar_one_or_none()

    _r_meals = await db.execute(
        select(
            _func.coalesce(_func.sum(MealEntry.kcal), 0),
            _func.coalesce(_func.sum(MealEntry.protein_g), 0),
            _func.coalesce(_func.sum(MealEntry.carbs_g), 0),
            _func.coalesce(_func.sum(MealEntry.fat_g), 0),
        ).where(MealEntry.user_id == current_user.id, MealEntry.date == _today)
    )
    _kcal, _prot, _carb, _fat = _r_meals.one()
    nutrition_today = None
    if _kcal:
        nutrition_today = {
            "kcal": _kcal, "protein_g": _prot, "carbs_g": _carb, "fat_g": _fat,
            "targets": await _nutrition_svc.get_daily_targets(db, current_user, _today),
        }

    system = build_athlete_context(
        current_user, recent, pmc_today, week_tss,
        today_log=today_log, nutrition_today=nutrition_today,
    )

    # Normalizza history nel formato Anthropic alternato user/assistant
    messages: list[dict] = []
    for msg in history[-10:]:  # ultimi 10 messaggi di contesto
        if msg.get("role") in ("user", "assistant"):
            messages.append({"role": msg["role"], "content": msg["content"]})
    messages.append({"role": "user", "content": user_message})

    return StreamingResponse(
        chat_stream(system, messages),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ── GET /ai/today – Raccomandazione del giorno ────────────────────────────────

@router.get("/today", response_class=HTMLResponse, name="ai_today")
async def ai_today(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HTMLResponse:
    pmc_today, week_tss = await _get_pmc_context(current_user, db)
    recent = await _get_recent_activities(current_user, db)
    recommendation = await daily_recommendation(current_user, recent, pmc_today, week_tss)

    return templates.TemplateResponse(
        "ai_coach/chat.html",
        {
            "request": request,
            "user": current_user,
            "pmc_today": pmc_today,
            "week_tss": week_tss,
            "prefill_message": "Cosa devo fare oggi?",
            "today_recommendation": recommendation,
            "api_configured": settings.ai_provider == "ollama" or bool(settings.anthropic_api_key),
        },
    )


# ── GET /ai/plan – Visualizza piano attivo ───────────────────────────────────

_EVENT_TYPES = [
    ("ironman_full", "Ironman Full"),
    ("ironman_70.3", "Ironman 70.3"),
    ("olympic_triathlon", "Triathlon Olimpico"),
    ("sprint_triathlon", "Triathlon Sprint"),
    ("marathon", "Maratona"),
    ("half_marathon", "Mezza Maratona"),
    ("granfondo", "Granfondo"),
]
_SPORTS = {"RUN", "BIKE", "SWIM", "STRENGTH", "BRICK", "REST", "OTHER"}


async def _load_active_plan_grid(
    db: AsyncSession, user: User
) -> tuple[TrainingPlan | None, list[dict], dict, int | None]:
    """
    Carica il piano attivo e costruisce la griglia settimane dalle righe
    PlannedWorkout (fonte unica di verità), unendo i metadati di fase da plan_data.

    Ritorna (plan, weeks, sessions_json, today_week).
    """
    res = await db.execute(
        select(TrainingPlan)
        .where(TrainingPlan.user_id == user.id, TrainingPlan.is_active == True)
        .order_by(TrainingPlan.created_at.desc())
        .limit(1)
    )
    plan = res.scalar_one_or_none()
    if not plan:
        return None, [], {}, None

    wk_res = await db.execute(
        select(PlannedWorkout)
        .where(PlannedWorkout.plan_id == plan.id)
        .order_by(PlannedWorkout.week_number, PlannedWorkout.day_number, PlannedWorkout.id)
    )
    workouts = list(wk_res.scalars().all())

    from collections import defaultdict
    by_week: dict[int, dict[int, list]] = defaultdict(lambda: defaultdict(list))
    for w in workouts:
        by_week[w.week_number][w.day_number].append(w)

    # Metadati settimana da plan_data (tipo, fase, note, tss target)
    week_meta = {
        wm.get("numero"): wm
        for wm in (plan.plan_data or {}).get("settimane", [])
    }

    # Numero massimo di settimane: max tra total_weeks e settimane con sessioni
    max_present = max((w.week_number for w in workouts), default=0)
    n_weeks = max(plan.total_weeks or 0, max_present)

    weeks = []
    for n in range(1, n_weeks + 1):
        meta = week_meta.get(n, {})
        days = {d: by_week.get(n, {}).get(d, []) for d in range(1, 8)}
        week_tss = sum(
            (w.target_tss or 0) for d in days.values() for w in d
        )
        weeks.append({
            "numero": n,
            "tipo": meta.get("tipo"),
            "fase": meta.get("fase"),
            "note": meta.get("note"),
            "tss_target": meta.get("tss_target") or (round(week_tss) if week_tss else None),
            "days": days,
        })

    sessions_json = {
        w.id: {
            "id": w.id,
            "sport": w.sport,
            "titolo": w.title,
            "dettaglio": w.detail or "",
            "zona": w.zone or "",
            "durata_min": w.target_duration_min,
            "tss": w.target_tss,
            "distanza_km": w.target_distance_km,
            "settimana": w.week_number,
            "giorno": w.day_number,
            "completed": w.completed,
            "muscle_groups": resolve_muscles(w.muscle_groups, w.detail, w.title, sport=w.sport),
        }
        for w in workouts
    }

    # Settimana corrente da start_date (fonte coerente con dashboard/calendario)
    today_week = None
    if plan.start_date:
        elapsed = (date.today() - plan.start_date).days
        if elapsed >= 0:
            today_week = elapsed // 7 + 1

    return plan, weeks, sessions_json, today_week


@router.get("/plan", response_class=HTMLResponse, name="ai_plan")
async def ai_plan_view(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    error: str | None = None,
) -> HTMLResponse:
    plan, weeks, sessions_json, today_week = await _load_active_plan_grid(db, current_user)

    pmc_today, _ = await _get_pmc_context(current_user, db)
    current_ctl = pmc_today["ctl"] if pmc_today else 0.0

    # Storico piani
    res2 = await db.execute(
        select(TrainingPlan)
        .where(TrainingPlan.user_id == current_user.id)
        .order_by(TrainingPlan.created_at.desc())
        .limit(8)
    )
    all_plans = list(res2.scalars().all())

    return templates.TemplateResponse(
        "ai_coach/plan.html",
        {
            "request": request,
            "user": current_user,
            "plan": plan,
            "weeks": weeks,
            "sessions_json": sessions_json,
            "today_week": today_week,
            "all_plans": all_plans,
            "current_ctl": current_ctl,
            "today": date.today(),
            "sports": sorted(_SPORTS),
            "api_configured": settings.ai_provider == "ollama" or bool(settings.anthropic_api_key),
            "error": error,
            "event_types": _EVENT_TYPES,
        },
    )


# ── POST /ai/plan/generate – Genera nuovo piano ──────────────────────────────

@router.post("/plan/generate", response_class=HTMLResponse, name="ai_plan_generate")
async def ai_plan_generate(
    request: Request,
    event_type: str = Form(...),
    race_date: str = Form(...),
    total_weeks: int = Form(16),
    max_weekly_hours: float = Form(10.0),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HTMLResponse:
    if settings.ai_provider == "anthropic" and not settings.anthropic_api_key:
        return RedirectResponse("/ai/plan?error=api_key", status_code=status.HTTP_303_SEE_OTHER)

    race_date_obj = date.fromisoformat(race_date)
    pmc_today, _ = await _get_pmc_context(current_user, db)
    current_ctl = pmc_today["ctl"] if pmc_today else 0.0

    # Salva ID del piano attivo corrente per recupero in caso di errore
    prev_active_id_stmt = select(TrainingPlan.id).where(
        TrainingPlan.user_id == current_user.id,
        TrainingPlan.is_active == True,
    ).limit(1)
    prev_res = await db.execute(prev_active_id_stmt)
    prev_active_id: int | None = prev_res.scalar_one_or_none()

    # Genera con Claude PRIMA di modificare il DB
    try:
        plan_data = await generate_training_plan(
            user=current_user,
            total_weeks=total_weeks,
            event_type=event_type,
            race_date=race_date_obj,
            current_ctl=current_ctl,
            max_weekly_hours=max_weekly_hours,
        )
    except (ValueError, Exception) as exc:
        logger.error("Errore generazione piano: %s", exc)
        from urllib.parse import quote
        return RedirectResponse(
            f"/ai/plan?error={quote(str(exc)[:200])}",
            status_code=status.HTTP_303_SEE_OTHER,
        )

    # Disattiva piani precedenti (solo dopo la generazione riuscita)
    await db.execute(
        TrainingPlan.__table__.update()
        .where(TrainingPlan.user_id == current_user.id)
        .values(is_active=False)
    )

    # Salva TrainingPlan
    plan = TrainingPlan(
        user_id=current_user.id,
        name=plan_data.get("nome", f"Piano {event_type} – {total_weeks}w"),
        goal_event_type=event_type,
        goal_event_date=race_date_obj,
        total_weeks=total_weeks,
        plan_data=plan_data,
        ai_model=settings.ai_plan_model,
        description=plan_data.get("descrizione"),
        is_active=True,
    )
    db.add(plan)
    await db.flush()  # ottieni l'id del piano

    # Salva sessioni come PlannedWorkout
    for week in plan_data.get("settimane", []):
        wn = week.get("numero", 1)
        for sess in week.get("sessioni", []):
            mg = resolve_muscles(
                sess.get("muscoli_attivati"), sess.get("dettaglio"), sess.get("titolo")
            )
            pw = PlannedWorkout(
                plan_id=plan.id,
                week_number=wn,
                day_number=sess.get("giorno", 1),
                sport=sess.get("sport", "OTHER"),
                title=sess.get("titolo", "Sessione"),
                detail=sess.get("dettaglio"),
                zone=sess.get("zona"),
                target_duration_min=sess.get("durata_min"),
                target_tss=sess.get("tss"),
                target_distance_km=sess.get("distanza_km"),
                muscle_groups=None if is_empty(mg) else mg,
            )
            db.add(pw)

    # Salva esercizi dalla libreria generata dall'AI (upsert per nome)
    _cat_map = {"strength": "strength", "core": "core", "mobility": "mobility",
                "cardio": "cardio", "other": "other"}
    for ex_data in plan_data.get("libreria_esercizi", []):
        nome = (ex_data.get("nome") or "").strip()
        if not nome:
            continue
        # Libreria esercizi globale: dedup per nome (nessuno scope utente)
        ex_stmt = select(Exercise).where(Exercise.name == nome)
        ex_res = await db.execute(ex_stmt)
        existing = ex_res.scalar_one_or_none()
        if not existing:
            cat_raw = ex_data.get("categoria", "other")
            db.add(Exercise(
                name=nome,
                phase=str(ex_data.get("fase", "all"))[:50],
                category=_cat_map.get(cat_raw, "other"),
                sets=int(ex_data["serie"]) if ex_data.get("serie") else None,
                reps_or_duration=str(ex_data.get("ripetizioni", ""))[:100] or None,
                muscles=str(ex_data.get("muscoli", ""))[:200] or None,
                description=str(ex_data.get("descrizione", ""))[:2000] or None,
                focus=str(ex_data.get("focus", ""))[:500] or None,
                modifications=str(ex_data.get("modifiche", ""))[:500] or None,
                is_active=True,
            ))

    await db.commit()
    return RedirectResponse("/ai/plan", status_code=status.HTTP_303_SEE_OTHER)


# ── POST /ai/plan/{plan_id}/activate – Attiva piano ──────────────────────────

@router.post("/plan/{plan_id}/activate", name="ai_plan_activate")
async def ai_plan_activate(
    plan_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RedirectResponse:
    await db.execute(
        TrainingPlan.__table__.update()
        .where(TrainingPlan.user_id == current_user.id)
        .values(is_active=False)
    )
    stmt = select(TrainingPlan).where(
        TrainingPlan.id == plan_id,
        TrainingPlan.user_id == current_user.id,
    )
    res = await db.execute(stmt)
    plan = res.scalar_one_or_none()
    if plan:
        plan.is_active = True
        await db.commit()
    return RedirectResponse("/ai/plan", status_code=status.HTTP_303_SEE_OTHER)


# ── DELETE /ai/plan/{plan_id} – Elimina piano ────────────────────────────────

@router.post("/plan/{plan_id}/delete", name="ai_plan_delete")
async def ai_plan_delete(
    plan_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RedirectResponse:
    stmt = select(TrainingPlan).where(
        TrainingPlan.id == plan_id,
        TrainingPlan.user_id == current_user.id,
    )
    res = await db.execute(stmt)
    plan = res.scalar_one_or_none()
    if plan:
        await db.delete(plan)
        await db.commit()
    return RedirectResponse("/ai/plan", status_code=status.HTTP_303_SEE_OTHER)


# ── GET /ai/plan/{plan_id}/adaptations – Proposta adattamenti ────────────────

@router.get("/plan/{plan_id}/adaptations", name="ai_plan_adaptations")
async def ai_plan_adaptations(
    plan_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> JSONResponse:
    stmt = select(TrainingPlan).where(
        TrainingPlan.id == plan_id,
        TrainingPlan.user_id == current_user.id,
    )
    res = await db.execute(stmt)
    plan = res.scalar_one_or_none()
    if not plan:
        return JSONResponse({"error": "Piano non trovato"}, status_code=404)

    # Sessioni del piano
    wk_stmt = select(PlannedWorkout).where(PlannedWorkout.plan_id == plan.id)
    wk_res  = await db.execute(wk_stmt)
    workouts = list(wk_res.scalars().all())

    # Attività recenti
    recent = await _get_recent_activities(current_user, db, days=30)
    pmc_today, _ = await _get_pmc_context(current_user, db)

    plan_start = plan.created_at.date() if hasattr(plan.created_at, "date") else date.today()

    try:
        result = await adapt_plan(
            user=current_user,
            plan_data=plan.plan_data or {},
            workouts=workouts,
            recent_activities=recent,
            plan_start_date=plan_start,
            pmc_today=pmc_today,
        )
        return JSONResponse(result)
    except Exception as e:
        logger.error("Errore adapt_plan: %s", e)
        return JSONResponse({"error": str(e)}, status_code=500)


# ── POST /ai/plan/{plan_id}/apply-adaptations – Applica modifiche ────────────

@router.post("/plan/{plan_id}/apply-adaptations", name="ai_plan_apply_adaptations")
async def ai_plan_apply_adaptations(
    plan_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> JSONResponse:
    body = await request.json()
    changes: list[dict] = body.get("adattamenti", [])

    _ALLOWED_FIELDS = {"target_tss", "target_duration_min", "detail", "zone"}

    for change in changes:
        wid   = change.get("workout_id")
        campo = change.get("campo")
        valore = change.get("valore_proposto")

        if not wid or campo not in _ALLOWED_FIELDS:
            continue

        stmt = select(PlannedWorkout).where(
            PlannedWorkout.id == wid,
            PlannedWorkout.plan_id == plan_id,
        )
        res = await db.execute(stmt)
        pw = res.scalar_one_or_none()
        if not pw:
            continue

        # Valida e applica il campo
        if campo in ("target_tss", "target_duration_min"):
            try:
                setattr(pw, campo, float(valore))
            except (TypeError, ValueError):
                pass
        else:
            setattr(pw, campo, str(valore) if valore is not None else None)

    await db.commit()
    return JSONResponse({"ok": True})


# ── Helpers conversione ──────────────────────────────────────────────────────

def _to_int(v) -> int | None:
    try:
        return int(float(v)) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _to_float(v) -> float | None:
    try:
        return float(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


async def _get_owned_plan(db: AsyncSession, plan_id: int, user: User) -> TrainingPlan | None:
    res = await db.execute(
        select(TrainingPlan).where(
            TrainingPlan.id == plan_id, TrainingPlan.user_id == user.id
        )
    )
    return res.scalar_one_or_none()


# ── POST /ai/plan/{id}/command – Anteprima operazioni da linguaggio naturale ──

@router.post("/plan/{plan_id}/command", name="ai_plan_command")
async def ai_plan_command_preview(
    plan_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> JSONResponse:
    """Traduce l'istruzione in operazioni proposte (senza applicarle)."""
    if settings.ai_provider == "anthropic" and not settings.anthropic_api_key:
        return JSONResponse({"error": "ANTHROPIC_API_KEY non configurata"}, status_code=400)

    body = await request.json()
    instruction = (body.get("instruction") or "").strip()
    if not instruction:
        return JSONResponse({"error": "Istruzione vuota"}, status_code=400)

    plan = await _get_owned_plan(db, plan_id, current_user)
    if not plan:
        return JSONResponse({"error": "Piano non trovato"}, status_code=404)

    wk_res = await db.execute(
        select(PlannedWorkout).where(PlannedWorkout.plan_id == plan.id)
    )
    workouts = list(wk_res.scalars().all())

    try:
        result = await plan_command(
            user=current_user,
            plan_data=plan.plan_data or {},
            workouts=workouts,
            instruction=instruction,
            plan_start_date=plan.start_date,
            total_weeks=plan.total_weeks,
        )
        return JSONResponse(result)
    except Exception as e:  # noqa: BLE001
        logger.error("Errore plan_command: %s", e)
        return JSONResponse({"error": str(e)}, status_code=500)


# ── POST /ai/plan/{id}/command/apply – Applica le operazioni confermate ───────

@router.post("/plan/{plan_id}/command/apply", name="ai_plan_command_apply")
async def ai_plan_command_apply(
    plan_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> JSONResponse:
    """Applica alle righe PlannedWorkout le operazioni selezionate dall'utente."""
    plan = await _get_owned_plan(db, plan_id, current_user)
    if not plan:
        return JSONResponse({"error": "Piano non trovato"}, status_code=404)

    body = await request.json()
    operazioni: list[dict] = body.get("operazioni", [])

    applied = 0
    max_week = plan.total_weeks or 1

    for op in operazioni:
        tipo = (op.get("tipo") or "").lower()
        wid = op.get("workout_id")

        if tipo == "aggiungi":
            week = _to_int(op.get("settimana")) or 1
            day = _to_int(op.get("giorno")) or 1
            day = min(max(day, 1), 7)
            sport = (op.get("sport") or "OTHER").upper()
            if sport not in _SPORTS:
                sport = "OTHER"
            mg = resolve_muscles(
                op.get("muscoli_attivati"), op.get("dettaglio"), op.get("titolo")
            )
            db.add(PlannedWorkout(
                plan_id=plan.id,
                week_number=max(week, 1),
                day_number=day,
                sport=sport,
                title=(op.get("titolo") or "Sessione")[:200],
                detail=op.get("dettaglio") or None,
                zone=op.get("zona") or None,
                target_duration_min=_to_int(op.get("durata_min")),
                target_tss=_to_float(op.get("tss")),
                target_distance_km=_to_float(op.get("distanza_km")),
                muscle_groups=None if is_empty(mg) else mg,
            ))
            max_week = max(max_week, week)
            applied += 1

        elif tipo in ("modifica", "sposta", "elimina"):
            if not wid:
                continue
            res = await db.execute(
                select(PlannedWorkout).where(
                    PlannedWorkout.id == _to_int(wid),
                    PlannedWorkout.plan_id == plan.id,
                )
            )
            pw = res.scalar_one_or_none()
            if not pw:
                continue

            if tipo == "elimina":
                await db.delete(pw)
                applied += 1
                continue

            # modifica / sposta: applica solo i campi valorizzati
            if op.get("settimana") is not None:
                pw.week_number = max(_to_int(op.get("settimana")) or pw.week_number, 1)
                max_week = max(max_week, pw.week_number)
            if op.get("giorno") is not None:
                pw.day_number = min(max(_to_int(op.get("giorno")) or pw.day_number, 1), 7)
            if op.get("sport"):
                s = op["sport"].upper()
                if s in _SPORTS:
                    pw.sport = s
            if op.get("titolo") is not None:
                pw.title = op["titolo"][:200]
            # Aggiorna il dettaglio (scheda esercizi) solo se l'AI fornisce testo
            # non vuoto: evita che una modifica azzeri per errore l'elenco esistente.
            if op.get("dettaglio") is not None and str(op["dettaglio"]).strip():
                pw.detail = op["dettaglio"]
            # Muscoli: usa quelli forniti dall'AI; in mancanza, ricavali dal nuovo
            # dettaglio. Non sovrascrivere se non c'è nulla di valido (es. modifica
            # di sola durata).
            mg = resolve_muscles(op.get("muscoli_attivati"), op.get("dettaglio"))
            if not is_empty(mg):
                pw.muscle_groups = mg
            if op.get("zona") is not None:
                pw.zone = op["zona"] or None
            if op.get("durata_min") is not None:
                pw.target_duration_min = _to_int(op.get("durata_min"))
            if op.get("tss") is not None:
                pw.target_tss = _to_float(op.get("tss"))
            if op.get("distanza_km") is not None:
                pw.target_distance_km = _to_float(op.get("distanza_km"))
            applied += 1

    # Estendi la durata del piano se sono state aggiunte settimane
    if max_week > (plan.total_weeks or 0):
        plan.total_weeks = max_week

    await db.commit()
    return JSONResponse({"ok": True, "applied": applied})


# ── POST /ai/plan/{id}/start – Imposta data inizio ───────────────────────────

@router.post("/plan/{plan_id}/start", name="ai_plan_start")
async def ai_plan_start(
    plan_id: int,
    start_date: str = Form(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RedirectResponse:
    plan = await _get_owned_plan(db, plan_id, current_user)
    if plan:
        try:
            plan.start_date = date.fromisoformat(start_date)
            await db.commit()
        except ValueError:
            pass
    return RedirectResponse("/ai/plan", status_code=status.HTTP_303_SEE_OTHER)


# ── Sessioni: aggiunta / modifica / eliminazione manuale inline ──────────────

@router.post("/plan/{plan_id}/session/save", name="ai_plan_session_save")
async def ai_plan_session_save(
    plan_id: int,
    session_id: int | None = Form(None),
    week_number: int = Form(...),
    day_number: int = Form(...),
    sport: str = Form(...),
    title: str = Form(...),
    detail: str = Form(""),
    zone: str = Form(""),
    target_duration_min: int | None = Form(None),
    target_tss: float | None = Form(None),
    target_distance_km: float | None = Form(None),
    muscle_groups: str = Form(""),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RedirectResponse:
    plan = await _get_owned_plan(db, plan_id, current_user)
    if not plan:
        return RedirectResponse("/ai/plan", status_code=status.HTTP_303_SEE_OTHER)

    sport_u = sport.upper()
    if sport_u not in _SPORTS:
        sport_u = "OTHER"
    day = min(max(day_number, 1), 7)
    week = max(week_number, 1)

    pw = None
    if session_id:
        res = await db.execute(
            select(PlannedWorkout).where(
                PlannedWorkout.id == session_id, PlannedWorkout.plan_id == plan.id
            )
        )
        pw = res.scalar_one_or_none()
    if pw is None:
        pw = PlannedWorkout(plan_id=plan.id, week_number=week, day_number=day, sport=sport_u, title=title[:200])
        db.add(pw)

    pw.week_number = week
    pw.day_number = day
    pw.sport = sport_u
    pw.title = title[:200] or "Sessione"
    pw.detail = detail or None
    pw.zone = zone or None
    pw.target_duration_min = target_duration_min
    pw.target_tss = target_tss
    pw.target_distance_km = target_distance_km
    # Muscoli: priorità alla selezione manuale (JSON dal componente SVG);
    # in mancanza, conserva quelli esistenti o li ricava dal dettaglio.
    manual = None
    if muscle_groups.strip():
        try:
            manual = clean_muscle_groups(json.loads(muscle_groups))
        except (ValueError, TypeError):
            manual = None
    if manual is not None:
        pw.muscle_groups = None if is_empty(manual) else manual
    else:
        mg = resolve_muscles(pw.muscle_groups, detail, title)
        pw.muscle_groups = None if is_empty(mg) else mg

    if week > (plan.total_weeks or 0):
        plan.total_weeks = week

    await db.commit()
    return RedirectResponse("/ai/plan", status_code=status.HTTP_303_SEE_OTHER)


@router.post("/plan/{plan_id}/session/{sid}/delete", name="ai_plan_session_delete")
async def ai_plan_session_delete(
    plan_id: int,
    sid: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RedirectResponse:
    plan = await _get_owned_plan(db, plan_id, current_user)
    if plan:
        res = await db.execute(
            select(PlannedWorkout).where(
                PlannedWorkout.id == sid, PlannedWorkout.plan_id == plan.id
            )
        )
        pw = res.scalar_one_or_none()
        if pw:
            await db.delete(pw)
            await db.commit()
    return RedirectResponse("/ai/plan", status_code=status.HTTP_303_SEE_OTHER)


# ── GET /ai/analyze/{activity_id} – Analisi attività ─────────────────────────

@router.get("/analyze/{activity_id}", response_class=HTMLResponse, name="ai_analyze")
async def ai_analyze_activity(
    activity_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HTMLResponse:
    stmt = select(Activity).where(
        Activity.id == activity_id,
        Activity.user_id == current_user.id,
    )
    res = await db.execute(stmt)
    activity = res.scalar_one_or_none()

    if not activity:
        raise HTTPException(status_code=404, detail="Attività non trovata")

    pmc_today, _ = await _get_pmc_context(current_user, db)
    analysis = await analyze_activity(current_user, activity, pmc_today)

    return templates.TemplateResponse(
        "ai_coach/analysis.html",
        {
            "request": request,
            "user": current_user,
            "activity": activity,
            "analysis": analysis,
        },
    )
