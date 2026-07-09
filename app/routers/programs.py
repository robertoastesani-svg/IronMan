"""
Router Gestione Programmi di Allenamento.

GET  /programs/                        Lista tutti i piani
GET  /programs/{id}                    Dettaglio piano (accordion settimane)
GET  /programs/{id}/calendar           Calendario mensile con date reali
POST /programs/{id}/activate           Attiva piano
POST /programs/{id}/delete             Elimina piano
GET  /programs/{id}/session/new        Form nuova sessione
POST /programs/{id}/session/new        Crea nuova sessione
GET  /programs/{id}/session/{sid}      Form modifica sessione
POST /programs/{id}/session/{sid}      Salva modifica sessione
POST /programs/{id}/session/{sid}/delete   Elimina sessione
POST /programs/{id}/session/{sid}/complete Toggle sessione completata
POST /programs/import-703              Importa piano Road to 70.3
"""

import calendar as cal_module
from datetime import date, timedelta

from fastapi import APIRouter, Depends, Form, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models.activity import Activity
from app.models.exercise import Exercise
from app.models.training_plan import PlannedWorkout, TrainingPlan
from app.models.user import User
from app.routers.deps import get_current_user
from app.services.muscles import resolve_muscles
from app.services.plan_importer import seed_road_to_703

router = APIRouter(prefix="/programs", tags=["Programmi"])
templates = Jinja2Templates(directory="app/templates")

_SPORTS = ["RUN", "BIKE", "SWIM", "STRENGTH", "BRICK", "REST", "OTHER"]
_ZONES  = ["Z1", "Z2", "Z3", "Z4", "Z5", None]
_DAYS   = ["", "Lunedì", "Martedì", "Mercoledì", "Giovedì", "Venerdì", "Sabato", "Domenica"]


# ── GET /programs/ ───────────────────────────────────────────────────────────

@router.get("/", response_class=HTMLResponse, name="programs_list")
async def programs_list(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    msg: str | None = None,
) -> HTMLResponse:
    stmt = (
        select(TrainingPlan)
        .where(TrainingPlan.user_id == current_user.id)
        .order_by(TrainingPlan.is_active.desc(), TrainingPlan.created_at.desc())
    )
    res = await db.execute(stmt)
    plans = list(res.scalars().all())

    return templates.TemplateResponse(
        "programs/list.html",
        {"request": request, "user": current_user, "plans": plans, "msg": msg},
    )


# ── GET /programs/{plan_id} ──────────────────────────────────────────────────

@router.get("/{plan_id}", response_class=HTMLResponse, name="programs_detail")
async def programs_detail(
    plan_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HTMLResponse:
    res = await db.execute(
        select(TrainingPlan).where(
            TrainingPlan.id == plan_id,
            TrainingPlan.user_id == current_user.id,
        )
    )
    plan = res.scalar_one_or_none()
    if not plan:
        return RedirectResponse("/programs/", status_code=status.HTTP_303_SEE_OTHER)

    # Carica tutte le sessioni
    res2 = await db.execute(
        select(PlannedWorkout)
        .where(PlannedWorkout.plan_id == plan_id)
        .order_by(PlannedWorkout.week_number, PlannedWorkout.day_number, PlannedWorkout.id)
    )
    workouts = list(res2.scalars().all())

    # Raggruppa per settimana e giorno
    from collections import defaultdict
    grid: dict[int, dict[int, list]] = defaultdict(lambda: defaultdict(list))
    for w in workouts:
        grid[w.week_number][w.day_number].append(w)

    return templates.TemplateResponse(
        "programs/detail.html",
        {
            "request": request,
            "user": current_user,
            "plan": plan,
            "grid": grid,
            "total_weeks": plan.total_weeks,
            "day_names": _DAYS,
            "sports": _SPORTS,
            "zones": _ZONES,
        },
    )


# ── POST /programs/{plan_id}/activate ───────────────────────────────────────

@router.post("/{plan_id}/activate", name="programs_activate")
async def programs_activate(
    plan_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RedirectResponse:
    await db.execute(
        update(TrainingPlan)
        .where(TrainingPlan.user_id == current_user.id)
        .values(is_active=False)
    )
    res = await db.execute(
        select(TrainingPlan).where(
            TrainingPlan.id == plan_id,
            TrainingPlan.user_id == current_user.id,
        )
    )
    plan = res.scalar_one_or_none()
    if plan:
        plan.is_active = True
        await db.commit()
    return RedirectResponse(f"/programs/{plan_id}", status_code=status.HTTP_303_SEE_OTHER)


# ── POST /programs/{plan_id}/start ──────────────────────────────────────────

@router.post("/{plan_id}/start", name="programs_start")
async def programs_start(
    plan_id: int,
    start_date: date = Form(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RedirectResponse:
    """Imposta la data di inizio del piano (day_number 1 = quel giorno)."""
    res = await db.execute(
        select(TrainingPlan).where(
            TrainingPlan.id == plan_id,
            TrainingPlan.user_id == current_user.id,
        )
    )
    plan = res.scalar_one_or_none()
    if plan:
        plan.start_date = start_date
        await db.commit()
    return RedirectResponse("/", status_code=status.HTTP_303_SEE_OTHER)


# ── POST /programs/{plan_id}/delete ─────────────────────────────────────────

@router.post("/{plan_id}/delete", name="programs_delete")
async def programs_delete(
    plan_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RedirectResponse:
    res = await db.execute(
        select(TrainingPlan).where(
            TrainingPlan.id == plan_id,
            TrainingPlan.user_id == current_user.id,
        )
    )
    plan = res.scalar_one_or_none()
    if plan:
        await db.delete(plan)
        await db.commit()
    return RedirectResponse("/programs/", status_code=status.HTTP_303_SEE_OTHER)


# ── GET /programs/{plan_id}/session/new ─────────────────────────────────────

@router.get("/{plan_id}/session/new", response_class=HTMLResponse, name="session_new_form")
async def session_new_form(
    plan_id: int,
    request: Request,
    week: int = 1,
    day: int = 1,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HTMLResponse:
    res = await db.execute(
        select(TrainingPlan).where(
            TrainingPlan.id == plan_id,
            TrainingPlan.user_id == current_user.id,
        )
    )
    plan = res.scalar_one_or_none()
    if not plan:
        return RedirectResponse("/programs/", status_code=status.HTTP_303_SEE_OTHER)

    ex_res = await db.execute(
        select(Exercise).where(Exercise.is_active == True).order_by(Exercise.category, Exercise.name)
    )
    all_exercises = list(ex_res.scalars().all())

    return templates.TemplateResponse(
        "programs/session_form.html",
        {
            "request": request,
            "user": current_user,
            "plan": plan,
            "session": None,
            "default_week": week,
            "default_day": day,
            "sports": _SPORTS,
            "zones": _ZONES,
            "day_names": _DAYS,
            "exercises": all_exercises,
            "linked_exercise_ids": set(),
        },
    )


# ── POST /programs/{plan_id}/session/new ────────────────────────────────────

@router.post("/{plan_id}/session/new", name="session_create")
async def session_create(
    plan_id: int,
    week_number: int = Form(...),
    day_number: int = Form(...),
    sport: str = Form(...),
    title: str = Form(...),
    detail: str = Form(""),
    zone: str = Form(""),
    target_duration_min: int | None = Form(None),
    target_tss: float | None = Form(None),
    target_distance_km: float | None = Form(None),
    exercise_ids_csv: str = Form(default=""),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RedirectResponse:
    res = await db.execute(
        select(TrainingPlan).where(
            TrainingPlan.id == plan_id,
            TrainingPlan.user_id == current_user.id,
        )
    )
    if not res.scalar_one_or_none():
        return RedirectResponse("/programs/", status_code=status.HTTP_303_SEE_OTHER)

    pw = PlannedWorkout(
        plan_id=plan_id,
        week_number=week_number,
        day_number=day_number,
        sport=sport,
        title=title,
        detail=detail or None,
        zone=zone or None,
        target_duration_min=target_duration_min,
        target_tss=target_tss,
        target_distance_km=target_distance_km,
    )
    db.add(pw)
    await db.flush()  # ottieni pw.id prima di impostare la relazione

    ex_ids = [int(x) for x in exercise_ids_csv.split(",") if x.strip().isdigit()]
    if ex_ids:
        ex_res = await db.execute(
            select(Exercise).where(Exercise.id.in_(ex_ids), Exercise.is_active == True)
        )
        pw.exercises = list(ex_res.scalars().all())

    await db.commit()
    return RedirectResponse(f"/programs/{plan_id}", status_code=status.HTTP_303_SEE_OTHER)


# ── GET /programs/{plan_id}/session/{sid} ───────────────────────────────────

@router.get("/{plan_id}/session/{sid}", response_class=HTMLResponse, name="session_edit_form")
async def session_edit_form(
    plan_id: int,
    sid: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HTMLResponse:
    res_plan = await db.execute(
        select(TrainingPlan).where(
            TrainingPlan.id == plan_id,
            TrainingPlan.user_id == current_user.id,
        )
    )
    plan = res_plan.scalar_one_or_none()

    res_session = await db.execute(
        select(PlannedWorkout)
        .where(PlannedWorkout.id == sid, PlannedWorkout.plan_id == plan_id)
        .options(selectinload(PlannedWorkout.exercises))
    )
    session = res_session.scalar_one_or_none()

    if not plan or not session:
        return RedirectResponse(f"/programs/{plan_id}", status_code=status.HTTP_303_SEE_OTHER)

    ex_res = await db.execute(
        select(Exercise).where(Exercise.is_active == True).order_by(Exercise.category, Exercise.name)
    )
    all_exercises = list(ex_res.scalars().all())
    linked_ids = {e.id for e in session.exercises}

    return templates.TemplateResponse(
        "programs/session_form.html",
        {
            "request": request,
            "user": current_user,
            "plan": plan,
            "session": session,
            "default_week": session.week_number,
            "default_day": session.day_number,
            "sports": _SPORTS,
            "zones": _ZONES,
            "day_names": _DAYS,
            "exercises": all_exercises,
            "linked_exercise_ids": linked_ids,
        },
    )


# ── POST /programs/{plan_id}/session/{sid} ──────────────────────────────────

@router.post("/{plan_id}/session/{sid}", name="session_update")
async def session_update(
    plan_id: int,
    sid: int,
    week_number: int = Form(...),
    day_number: int = Form(...),
    sport: str = Form(...),
    title: str = Form(...),
    detail: str = Form(""),
    zone: str = Form(""),
    target_duration_min: int | None = Form(None),
    target_tss: float | None = Form(None),
    target_distance_km: float | None = Form(None),
    exercise_ids_csv: str = Form(default=""),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RedirectResponse:
    res_plan = await db.execute(
        select(TrainingPlan).where(
            TrainingPlan.id == plan_id,
            TrainingPlan.user_id == current_user.id,
        )
    )
    if not res_plan.scalar_one_or_none():
        return RedirectResponse("/programs/", status_code=status.HTTP_303_SEE_OTHER)

    res = await db.execute(
        select(PlannedWorkout)
        .where(PlannedWorkout.id == sid, PlannedWorkout.plan_id == plan_id)
        .options(selectinload(PlannedWorkout.exercises))
    )
    pw = res.scalar_one_or_none()
    if pw:
        pw.week_number = week_number
        pw.day_number = day_number
        pw.sport = sport
        pw.title = title
        pw.detail = detail or None
        pw.zone = zone or None
        pw.target_duration_min = target_duration_min
        pw.target_tss = target_tss
        pw.target_distance_km = target_distance_km

        ex_ids = [int(x) for x in exercise_ids_csv.split(",") if x.strip().isdigit()]
        if ex_ids:
            ex_res = await db.execute(
                select(Exercise).where(Exercise.id.in_(ex_ids), Exercise.is_active == True)
            )
            pw.exercises = list(ex_res.scalars().all())
        else:
            pw.exercises = []

        await db.commit()
    return RedirectResponse(f"/programs/{plan_id}", status_code=status.HTTP_303_SEE_OTHER)


# ── POST /programs/{plan_id}/session/{sid}/delete ───────────────────────────

@router.post("/{plan_id}/session/{sid}/delete", name="session_delete")
async def session_delete(
    plan_id: int,
    sid: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RedirectResponse:
    res_plan = await db.execute(
        select(TrainingPlan).where(
            TrainingPlan.id == plan_id,
            TrainingPlan.user_id == current_user.id,
        )
    )
    if not res_plan.scalar_one_or_none():
        return RedirectResponse("/programs/", status_code=status.HTTP_303_SEE_OTHER)

    res = await db.execute(
        select(PlannedWorkout).where(
            PlannedWorkout.id == sid,
            PlannedWorkout.plan_id == plan_id,
        )
    )
    pw = res.scalar_one_or_none()
    if pw:
        await db.delete(pw)
        await db.commit()
    return RedirectResponse(f"/programs/{plan_id}", status_code=status.HTTP_303_SEE_OTHER)


# ── GET /programs/{plan_id}/calendar ────────────────────────────────────────

_MONTH_IT = ['','Gennaio','Febbraio','Marzo','Aprile','Maggio','Giugno',
             'Luglio','Agosto','Settembre','Ottobre','Novembre','Dicembre']

@router.get("/{plan_id}/calendar", response_class=HTMLResponse, name="programs_calendar")
async def programs_calendar(
    plan_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HTMLResponse:
    res = await db.execute(
        select(TrainingPlan).where(
            TrainingPlan.id == plan_id,
            TrainingPlan.user_id == current_user.id,
        )
    )
    plan = res.scalar_one_or_none()
    if not plan:
        return RedirectResponse("/programs/", status_code=status.HTTP_303_SEE_OTHER)

    res2 = await db.execute(
        select(PlannedWorkout)
        .where(PlannedWorkout.plan_id == plan_id)
        .options(selectinload(PlannedWorkout.exercises))
        .order_by(PlannedWorkout.week_number, PlannedWorkout.day_number, PlannedWorkout.id)
    )
    workouts = list(res2.scalars().all())

    today = date.today()

    # Mappa data → lista sessioni
    sessions_by_date: dict[date, list[PlannedWorkout]] = {}
    if plan.start_date:
        for w in workouts:
            d = plan.start_date + timedelta(days=(w.week_number - 1) * 7 + (w.day_number - 1))
            sessions_by_date.setdefault(d, []).append(w)

    # Ricava range mesi del piano
    if plan.start_date:
        plan_start = plan.start_date
        plan_end   = plan.start_date + timedelta(weeks=plan.total_weeks) - timedelta(days=1)
    else:
        plan_start = today
        plan_end   = today + timedelta(weeks=plan.total_weeks)

    # Costruisci struttura dati mesi per il template
    months_data = []
    yr, mo = plan_start.year, plan_start.month
    while (yr, mo) <= (plan_end.year, plan_end.month):
        weeks = []
        for week in cal_module.monthcalendar(yr, mo):
            week_cells = []
            for day_num in week:
                if day_num == 0:
                    week_cells.append({'day': 0, 'sessions': [], 'is_today': False, 'is_past': False, 'in_plan': False})
                else:
                    cell_date = date(yr, mo, day_num)
                    cell_sessions = sessions_by_date.get(cell_date, [])
                    week_cells.append({
                        'day': day_num,
                        'date_iso': cell_date.isoformat(),
                        'sessions': cell_sessions,
                        'is_today': cell_date == today,
                        'is_past': cell_date < today,
                        'in_plan': plan_start <= cell_date <= plan_end,
                    })
            weeks.append(week_cells)
        months_data.append({'year': yr, 'month': mo, 'name': _MONTH_IT[mo], 'weeks': weeks})
        mo += 1
        if mo > 12:
            mo = 1
            yr += 1

    # Dettaglio tutte le sessioni per il modal (dict id→dict)
    sessions_json = {
        w.id: {
            'sport': w.sport,
            'title': w.title,
            'detail': w.detail or '',
            'zone': w.zone or '',
            'duration': w.target_duration_min,
            'tss': w.target_tss,
            'distance': w.target_distance_km,
            'week': w.week_number,
            'day': w.day_number,
            'completed': w.completed,
            'muscle_groups': resolve_muscles(w.muscle_groups, w.detail, w.title, sport=w.sport),
            'exercises': [
                {
                    'id': e.id,
                    'name': e.name,
                    'category': e.category or 'other',
                    'sets': e.sets,
                    'reps_or_duration': e.reps_or_duration or '',
                    'muscles': e.muscles or '',
                    'description': e.description or '',
                    'focus': e.focus or '',
                    'modifications': e.modifications or '',
                    'video_url': e.video_url or '',
                }
                for e in w.exercises
            ],
        }
        for w in workouts
    }

    plan_end_date = plan_start + timedelta(weeks=plan.total_weeks) - timedelta(days=1) if plan.start_date else None

    # Attività reali nel periodo del piano (per overlay)
    activities_by_date: dict[date, list] = {}
    if plan.start_date:
        act_res = await db.execute(
            select(Activity)
            .where(
                Activity.user_id == current_user.id,
                Activity.date >= plan_start,
                Activity.date <= (plan_end_date or today),
            )
            .order_by(Activity.date, Activity.id)
        )
        for a in act_res.scalars().all():
            activities_by_date.setdefault(a.date, []).append({
                "id": a.id,
                "sport": a.activity_type.value.upper(),
                "title": a.title or a.activity_type.value.upper(),
                "duration_min": round(a.duration_seconds / 60) if a.duration_seconds else None,
                "distance_km": round(a.distance_meters / 1000, 1) if a.distance_meters else None,
                "tss": round(a.tss) if a.tss else None,
            })

    # Aggiungi attività ai dati delle celle del calendario
    for m in months_data:
        for week in m["weeks"]:
            for cell in week:
                if cell["day"] > 0:
                    cell_date = date(m["year"], m["month"], cell["day"])
                    cell["activities"] = activities_by_date.get(cell_date, [])

    return templates.TemplateResponse(
        "programs/calendar.html",
        {
            "request": request,
            "user": current_user,
            "plan": plan,
            "plan_end_date": plan_end_date,
            "months_data": months_data,
            "sessions_json": sessions_json,
            "today": today,
            "today_iso": today.isoformat(),
        },
    )


# ── POST /programs/{plan_id}/session/{sid}/complete ──────────────────────────

@router.post("/{plan_id}/session/{sid}/complete", name="session_complete")
async def session_complete(
    plan_id: int,
    sid: int,
    next_url: str = Form("/programs/{plan_id}/calendar"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RedirectResponse:
    res_plan = await db.execute(
        select(TrainingPlan).where(
            TrainingPlan.id == plan_id,
            TrainingPlan.user_id == current_user.id,
        )
    )
    if not res_plan.scalar_one_or_none():
        return RedirectResponse("/programs/", status_code=status.HTTP_303_SEE_OTHER)

    res = await db.execute(
        select(PlannedWorkout).where(
            PlannedWorkout.id == sid,
            PlannedWorkout.plan_id == plan_id,
        )
    )
    pw = res.scalar_one_or_none()
    if pw:
        pw.completed = not pw.completed
        await db.commit()

    # Risolvi il placeholder se non è stato sostituito dal client
    redirect_to = next_url if next_url != "/programs/{plan_id}/calendar" else f"/programs/{plan_id}/calendar"
    return RedirectResponse(redirect_to, status_code=status.HTTP_303_SEE_OTHER)


# ── POST /programs/import-703 ────────────────────────────────────────────────

@router.post("/import-703", name="programs_import_703")
async def programs_import_703(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RedirectResponse:
    created, msg = await seed_road_to_703(current_user.id, db)
    # Recupera l'ID del piano appena creato (o esistente)
    res = await db.execute(
        select(TrainingPlan).where(
            TrainingPlan.user_id == current_user.id,
            TrainingPlan.name == "Road to 70.3 – Blocco Estivo",
        )
    )
    plan = res.scalar_one_or_none()
    if plan:
        return RedirectResponse(f"/programs/{plan.id}", status_code=status.HTTP_303_SEE_OTHER)
    return RedirectResponse("/programs/", status_code=status.HTTP_303_SEE_OTHER)
