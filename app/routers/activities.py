"""
Router Attività – CRUD, upload CSV Garmin, inserimento manuale.
"""

from datetime import date, timedelta
from typing import Optional

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Request,
    UploadFile,
    status,
)
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.activity import Activity
from app.models.enums import ActivityType
from app.models.training_plan import PlannedWorkout, TrainingPlan
from app.models.user import User
from app.routers.deps import get_current_user
from app.schemas.activity import ActivityCreate, ActivityResponse, CSVUploadResult
from app.services.csv_ingestion import parse_garmin_csv
from app.services.sports_science import compute_activity_metrics


async def _check_unplanned(user_id: int, act_date: date, db: AsyncSession) -> int | None:
    """
    Ritorna il plan_id del piano attivo se l'attività è non pianificata per quel giorno.
    Non pianificata = nessuna sessione non-REST per la data nell'piano attivo.
    """
    plan_stmt = select(TrainingPlan).where(
        TrainingPlan.user_id == user_id,
        TrainingPlan.is_active == True,
    ).limit(1)
    plan_res = await db.execute(plan_stmt)
    plan = plan_res.scalar_one_or_none()
    if not plan:
        return None

    plan_start = plan.created_at.date() if hasattr(plan.created_at, "date") else date.today()
    days_diff = (act_date - plan_start).days
    if days_diff < 0:
        return None
    week_n = days_diff // 7 + 1
    day_n  = days_diff % 7 + 1

    pw_stmt = select(PlannedWorkout).where(
        PlannedWorkout.plan_id == plan.id,
        PlannedWorkout.week_number == week_n,
        PlannedWorkout.day_number == day_n,
        PlannedWorkout.sport != "REST",
    )
    pw_res = await db.execute(pw_stmt)
    planned = pw_res.scalars().all()
    return plan.id if not planned else None

router = APIRouter(prefix="/activities", tags=["Attività"])
templates = Jinja2Templates(directory="app/templates")

_MAX_CSV_SIZE = 5 * 1024 * 1024  # 5 MB


# ── Lista attività ─────────────────────────────────────────────────────────────
@router.get("/", response_class=HTMLResponse, name="activities_list")
async def list_activities(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    activity_type: Optional[str] = None,
    limit: int = 200,
    unplanned: Optional[int] = None,
    plan_id: Optional[int] = None,
) -> HTMLResponse:
    stmt = (
        select(Activity)
        .where(Activity.user_id == current_user.id)
        .order_by(Activity.date.desc())
        .limit(limit)
    )
    if activity_type:
        try:
            atype = ActivityType(activity_type)
            stmt = stmt.where(Activity.activity_type == atype)
        except ValueError:
            pass

    result = await db.execute(stmt)
    activities = result.scalars().all()

    return templates.TemplateResponse(
        "activities/list.html",
        {
            "request": request,
            "user": current_user,
            "activities": activities,
            "activity_types": [e.value for e in ActivityType],
            "selected_type": activity_type,
            "unplanned_plan_id": plan_id if unplanned else None,
        },
    )


# ── Pagina upload CSV ──────────────────────────────────────────────────────────
@router.get("/upload", response_class=HTMLResponse, name="activities_upload")
async def upload_page(
    request: Request,
    current_user: User = Depends(get_current_user),
) -> HTMLResponse:
    return templates.TemplateResponse(
        "activities/upload.html",
        {"request": request, "user": current_user, "result": None},
    )


@router.post("/upload", response_class=HTMLResponse, name="activities_upload_post")
async def upload_csv(
    request: Request,
    file: UploadFile = File(..., description="Export CSV Garmin Connect"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HTMLResponse:
    """
    Parsa il CSV Garmin, calcola TSS per ogni attività e salva nel DB.
    Salta attività duplicate (stessa data già presente per l'utente).
    """
    # ── Validazione file ──────────────────────────────────────────────────────
    if not file.filename or not file.filename.lower().endswith(".csv"):
        return templates.TemplateResponse(
            "activities/upload.html",
            {
                "request": request,
                "user": current_user,
                "result": None,
                "error": "Il file deve essere un CSV (.csv).",
            },
        )

    content = await file.read()
    if len(content) > _MAX_CSV_SIZE:
        return templates.TemplateResponse(
            "activities/upload.html",
            {
                "request": request,
                "user": current_user,
                "result": None,
                "error": "File troppo grande (max 5 MB).",
            },
        )

    # ── Date già presenti (anti-duplicato) ────────────────────────────────────
    existing_stmt = select(Activity.date).where(Activity.user_id == current_user.id)
    existing_res = await db.execute(existing_stmt)
    existing_dates: set[date] = {row[0] for row in existing_res.all()}

    # ── Parsing CSV ───────────────────────────────────────────────────────────
    ingestion = parse_garmin_csv(content, skip_existing_dates=existing_dates)

    # ── Calcolo TSS e persistenza ─────────────────────────────────────────────
    saved = 0
    for schema in ingestion.activities:
        tss = schema.tss  # TSS Garmin pre-calcolato, se presente
        if_val: Optional[float] = None

        if tss is None:
            tss, if_val = compute_activity_metrics(
                duration_seconds=schema.duration_seconds,
                activity_type=schema.activity_type,
                avg_hr=schema.avg_heart_rate,
                avg_pace_sec_per_km=schema.avg_pace_seconds_per_km,
                avg_power_watts=schema.avg_power_watts,
                normalized_power_watts=schema.normalized_power_watts,
                lthr=current_user.lactate_threshold_hr,
                rest_hr=current_user.resting_heart_rate or 40,
                ftp=current_user.functional_threshold_power,
                threshold_pace_sec_per_km=current_user.threshold_pace_per_km,
                gender=current_user.gender or "male",
            )

        activity = Activity(
            user_id=current_user.id,
            source=schema.source,
            activity_type=schema.activity_type,
            title=schema.title,
            date=schema.date,
            start_time=schema.start_time,
            duration_seconds=schema.duration_seconds,
            distance_meters=schema.distance_meters,
            avg_heart_rate=schema.avg_heart_rate,
            max_heart_rate=schema.max_heart_rate,
            avg_pace_seconds_per_km=schema.avg_pace_seconds_per_km,
            best_pace_seconds_per_km=schema.best_pace_seconds_per_km,
            avg_cadence_rpm=schema.avg_cadence_rpm,
            avg_power_watts=schema.avg_power_watts,
            normalized_power_watts=schema.normalized_power_watts,
            elevation_gain_meters=schema.elevation_gain_meters,
            elevation_loss_meters=schema.elevation_loss_meters,
            calories=schema.calories,
            tss=tss,
            intensity_factor=if_val,
            aerobic_training_effect=schema.aerobic_training_effect,
        )
        db.add(activity)
        saved += 1

    await db.commit()

    upload_result = CSVUploadResult(
        total_rows=ingestion.total_rows,
        imported=saved,
        skipped=ingestion.skipped,
        errors=ingestion.errors[:20],  # mostra max 20 errori
    )

    # Controlla se l'ultima attività importata è non pianificata
    unplanned_plan_id = None
    if saved > 0:
        last_date = ingestion.activities[-1].date if ingestion.activities else None
        if last_date:
            unplanned_plan_id = await _check_unplanned(current_user.id, last_date, db)

    return templates.TemplateResponse(
        "activities/upload.html",
        {
            "request": request,
            "user": current_user,
            "result": upload_result,
            "unplanned_plan_id": unplanned_plan_id,
        },
    )


async def _get_plan_workouts_picker(user_id: int, db: AsyncSession) -> list[dict]:
    """
    Ritorna le sessioni non-REST del piano attivo entro ±21 giorni da oggi,
    arricchite con la data calendario e un delta in giorni rispetto a oggi.
    Usate nel picker "Collega a sessione piano" del form nuova attività.
    """
    plan_stmt = select(TrainingPlan).where(
        TrainingPlan.user_id == user_id,
        TrainingPlan.is_active == True,
    ).limit(1)
    plan_res = await db.execute(plan_stmt)
    plan = plan_res.scalar_one_or_none()
    if not plan:
        return []

    plan_start: date = (
        plan.start_date
        or (plan.created_at.date() if hasattr(plan.created_at, "date") else date.today())
    )

    pw_stmt = select(PlannedWorkout).where(
        PlannedWorkout.plan_id == plan.id,
        PlannedWorkout.sport != "REST",
    )
    pw_res = await db.execute(pw_stmt)
    workouts = pw_res.scalars().all()

    today = date.today()
    result = []
    for pw in workouts:
        pw_date = plan_start + timedelta(weeks=pw.week_number - 1, days=pw.day_number - 1)
        delta = (pw_date - today).days
        if -21 <= delta <= 30:
            result.append({
                "id": pw.id,
                "date": pw_date,
                "delta": delta,
                "sport": pw.sport,
                "title": pw.title,
                "week_number": pw.week_number,
                "day_number": pw.day_number,
                "completed": pw.completed,
                "target_duration_min": pw.target_duration_min,
                "target_tss": pw.target_tss,
            })

    # Ordina: prima i non completati più vicini a oggi, poi quelli già completati
    result.sort(key=lambda x: (x["completed"], abs(x["delta"])))
    return result


# ── Inserimento manuale ────────────────────────────────────────────────────────
@router.get("/new", response_class=HTMLResponse, name="activities_new")
async def new_activity_page(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HTMLResponse:
    plan_workouts = await _get_plan_workouts_picker(current_user.id, db)
    return templates.TemplateResponse(
        "activities/form.html",
        {
            "request": request,
            "user": current_user,
            "activity": None,
            "activity_types": [e.value for e in ActivityType],
            "plan_workouts": plan_workouts,
            "today": date.today().isoformat(),
        },
    )


@router.post("/new", response_class=HTMLResponse, name="activities_create")
async def create_activity(
    request: Request,
    # Form fields
    activity_type: str = Form(...),
    title: Optional[str] = Form(None),
    act_date: date = Form(..., alias="date"),
    duration_hms: str = Form(..., alias="duration"),
    distance_km: Optional[float] = Form(None),
    avg_heart_rate: Optional[int] = Form(None),
    max_heart_rate: Optional[int] = Form(None),
    avg_pace_mm_ss: Optional[str] = Form(None, alias="avg_pace"),
    avg_power_watts: Optional[float] = Form(None),
    normalized_power_watts: Optional[float] = Form(None),
    elevation_gain_meters: Optional[float] = Form(None),
    elevation_loss_meters: Optional[float] = Form(None),
    calories: Optional[int] = Form(None),
    notes: Optional[str] = Form(None),
    planned_workout_id: Optional[int] = Form(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HTMLResponse:
    """Crea una nuova attività da form manuale e calcola TSS automaticamente."""

    # Converti passo "M:SS" in secondi/km
    avg_pace_s: Optional[float] = None
    if avg_pace_mm_ss:
        parts = avg_pace_mm_ss.strip().split(":")
        try:
            avg_pace_s = int(parts[0]) * 60 + float(parts[1]) if len(parts) == 2 else None
        except (ValueError, IndexError):
            avg_pace_s = None

    try:
        schema = ActivityCreate(
            activity_type=ActivityType(activity_type),
            title=title,
            date=act_date,
            duration_seconds=duration_hms,  # validator converte HH:MM:SS
            distance_meters=distance_km * 1000 if distance_km else None,
            avg_heart_rate=avg_heart_rate,
            max_heart_rate=max_heart_rate,
            avg_pace_seconds_per_km=avg_pace_s,
            avg_power_watts=avg_power_watts,
            normalized_power_watts=normalized_power_watts,
            elevation_gain_meters=elevation_gain_meters,
            elevation_loss_meters=elevation_loss_meters,
            calories=calories,
            notes=notes,
        )
    except Exception as exc:
        return templates.TemplateResponse(
            "activities/form.html",
            {
                "request": request,
                "user": current_user,
                "activity": None,
                "activity_types": [e.value for e in ActivityType],
                "error": str(exc),
            },
        )

    # Calcola TSS
    tss, if_val = compute_activity_metrics(
        duration_seconds=schema.duration_seconds,
        activity_type=schema.activity_type,
        avg_hr=schema.avg_heart_rate,
        avg_pace_sec_per_km=schema.avg_pace_seconds_per_km,
        avg_power_watts=schema.avg_power_watts,
        normalized_power_watts=schema.normalized_power_watts,
        lthr=current_user.lactate_threshold_hr,
        rest_hr=current_user.resting_heart_rate or 40,
        ftp=current_user.functional_threshold_power,
        threshold_pace_sec_per_km=current_user.threshold_pace_per_km,
        gender=current_user.gender or "male",
    )

    activity = Activity(
        user_id=current_user.id,
        **schema.model_dump(exclude={"source", "tss"}),
        tss=tss,
        intensity_factor=if_val,
        source=schema.source,
    )
    db.add(activity)
    await db.flush()  # ottieni activity.id prima del commit

    # Collega a sessione pianificata (se selezionata dall'utente)
    if planned_workout_id:
        pw_stmt = select(PlannedWorkout).where(
            PlannedWorkout.id == planned_workout_id,
            PlannedWorkout.plan_id.in_(
                select(TrainingPlan.id).where(TrainingPlan.user_id == current_user.id)
            ),
        )
        pw_res = await db.execute(pw_stmt)
        pw = pw_res.scalar_one_or_none()
        if pw:
            pw.completed = True

    await db.commit()

    # Se non c'è un collegamento esplicito, controlla se l'attività era non pianificata
    unplanned_plan_id = None
    if not planned_workout_id:
        unplanned_plan_id = await _check_unplanned(current_user.id, act_date, db)

    redirect_url = "/activities"
    if unplanned_plan_id:
        redirect_url += f"?unplanned=1&plan_id={unplanned_plan_id}"
    return RedirectResponse(url=redirect_url, status_code=status.HTTP_303_SEE_OTHER)


# ── Eliminazione (API JSON) ────────────────────────────────────────────────────
@router.delete("/{activity_id}", response_class=JSONResponse, name="activities_delete")
async def delete_activity(
    activity_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> JSONResponse:
    stmt = select(Activity).where(
        Activity.id == activity_id,
        Activity.user_id == current_user.id,
    )
    result = await db.execute(stmt)
    activity = result.scalar_one_or_none()

    if not activity:
        raise HTTPException(status_code=404, detail="Attività non trovata.")

    await db.delete(activity)
    await db.commit()
    return JSONResponse({"ok": True, "deleted_id": activity_id})
