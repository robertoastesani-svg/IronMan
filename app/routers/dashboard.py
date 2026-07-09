"""Router Dashboard – coach virtuale 360°: salute, fitness, benessere, obiettivi."""

import json
import math
import re
import unicodedata
from datetime import date, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from sqlalchemy import func as sqlfunc

from app.database import get_db
from app.models.activity import Activity
from app.models.daily_log import DailyLog
from app.models.esercizio_pt import EsercizioPT
from app.models.exercise import Exercise
from app.models.meal import MealEntry
from app.models.training_plan import PlannedWorkout, TrainingPlan
from app.models.user import User
from app.routers.deps import get_current_user
from app.services import nutrition as nutrition_svc
from app.services.muscles import resolve_muscles
from app.services.sports_science import aggregate_daily_tss, calculate_pmc

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")

# Descrizioni obiettivi per il banner dashboard
GOAL_LABELS = {
    "ironman_full":         ("🏊", "Ironman Full", "endurance"),
    "ironman_70.3":         ("🏊", "Ironman 70.3", "endurance"),
    "olympic_triathlon":    ("🚴", "Triathlon Olimpico", "endurance"),
    "sprint_triathlon":     ("🏃", "Triathlon Sprint", "endurance"),
    "marathon":             ("🏃", "Maratona", "endurance"),
    "half_marathon":        ("🏃", "Mezza Maratona", "endurance"),
    "granfondo":            ("🚴", "Granfondo", "endurance"),
    "dimagrimento":         ("⚖️", "Perdita Peso", "body"),
    "massa_muscolare":      ("💪", "Massa Muscolare", "body"),
    "tonificazione":        ("🏋️", "Tonificazione", "body"),
    "ricomposizione":       ("🔄", "Ricomposizione Corporea", "body"),
    "benessere_generale":   ("🌿", "Benessere Generale", "wellness"),
    "salute_cardiovascolare":("❤️", "Salute Cardiovascolare", "wellness"),
    "riduzione_stress":     ("🧘", "Riduzione Stress", "wellness"),
    "miglior_sonno":        ("😴", "Miglioramento Sonno", "wellness"),
    "energia_vitale":       ("⚡", "Energia Vitale", "wellness"),
    "forza_generale":       ("💪", "Forza Generale", "performance"),
    "postura":              ("🧍", "Miglioramento Postura", "performance"),
    "flessibilita":         ("🤸", "Flessibilità", "performance"),
    "atletismo":            ("🏅", "Preparazione Atletica", "performance"),
    "sport_specifico":      ("🎯", "Sport Specifico", "performance"),
    "riabilitazione":       ("🩺", "Riabilitazione", "rehab"),
    "prevenzione_infortuni":("🛡️", "Prevenzione Infortuni", "rehab"),
    "corsa":                ("🏃", "Corsa", "endurance"),
    "ciclismo":             ("🚴", "Ciclismo", "endurance"),
    "nuoto":                ("🏊", "Nuoto", "endurance"),
    "calisthenics":         ("🤸", "Calisthenics", "performance"),
    "yoga":                 ("🧘", "Yoga", "wellness"),
    "other":                ("🎯", "Obiettivo Personale", "wellness"),
}


def _compute_health_score(log: Optional[DailyLog], activities_7d: int) -> dict:
    """Calcola health score 0-100 e dettaglio per pannello."""
    scores = {}

    # Sonno (0-25)
    sleep_pts = 0
    if log and log.sleep_hours:
        h = log.sleep_hours
        if 7 <= h <= 9:
            sleep_pts = 25
        elif 6 <= h < 7 or 9 < h <= 10:
            sleep_pts = 17
        elif 5 <= h < 6:
            sleep_pts = 8
        else:
            sleep_pts = 3
        if log.sleep_quality:
            sleep_pts = int(sleep_pts * (log.sleep_quality / 5))
            sleep_pts = max(sleep_pts, 3)
    scores["sleep"] = sleep_pts

    # Umore + Energia (0-25)
    mood_pts = 0
    if log and log.mood:
        mood_pts += int((log.mood / 5) * 13)
    if log and log.energy_level:
        mood_pts += int((log.energy_level / 10) * 12)
    scores["mood"] = min(25, mood_pts)

    # Stress (0-20, basso stress = meglio) — 0 se non registrato
    stress_pts = 0
    if log and log.stress_level:
        stress_pts = int(((10 - log.stress_level) / 9) * 20)
    scores["stress"] = max(0, stress_pts)

    # Attività fisica (0-20)
    act_pts = min(20, activities_7d * 5)
    scores["activity"] = act_pts

    # Idratazione (0-10)
    hydra_pts = 0
    if log and log.hydration_glasses:
        g = log.hydration_glasses
        hydra_pts = 10 if g >= 8 else (7 if g >= 6 else (4 if g >= 4 else 2))
    scores["hydration"] = hydra_pts

    total = sum(scores.values())
    if total == 0 and not log:
        return {"total": None, "detail": scores}
    return {"total": min(100, total), "detail": scores}


def _score_color(score: Optional[int]) -> str:
    if score is None:
        return "#4b5563"
    if score >= 80:
        return "#10b981"
    if score >= 60:
        return "#3b82f6"
    if score >= 40:
        return "#f59e0b"
    return "#ef4444"


def _score_label(score: Optional[int]) -> str:
    if score is None:
        return "Completa il check-in"
    if score >= 85:
        return "Eccellente"
    if score >= 70:
        return "Buono"
    if score >= 55:
        return "Discreto"
    if score >= 40:
        return "Da migliorare"
    return "Attenzione"


@router.get("/", response_class=HTMLResponse, name="dashboard")
async def dashboard(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HTMLResponse:
    today = date.today()

    # ── Ultime 10 attività ────────────────────────────────────────────────────
    stmt = (
        select(Activity)
        .where(Activity.user_id == current_user.id)
        .order_by(Activity.date.desc())
        .limit(10)
    )
    result = await db.execute(stmt)
    recent_activities = result.scalars().all()

    # ── Log di oggi ───────────────────────────────────────────────────────────
    r_today = await db.execute(
        select(DailyLog).where(DailyLog.user_id == current_user.id, DailyLog.date == today)
    )
    today_log = r_today.scalar_one_or_none()

    # ── Log ultimi 14 gg (trend) ──────────────────────────────────────────────
    since14 = today - timedelta(days=13)
    r_logs = await db.execute(
        select(DailyLog)
        .where(DailyLog.user_id == current_user.id, DailyLog.date >= since14)
        .order_by(DailyLog.date.asc())
    )
    recent_logs = list(r_logs.scalars().all())

    # ── Attività ultimi 7 gg ──────────────────────────────────────────────────
    since7 = today - timedelta(days=6)
    r_act7 = await db.execute(
        select(Activity)
        .where(Activity.user_id == current_user.id, Activity.date >= since7)
    )
    acts_7d = list(r_act7.scalars().all())

    # ── Health score ──────────────────────────────────────────────────────────
    health = _compute_health_score(today_log, len(acts_7d))
    health_color = _score_color(health["total"])
    health_label = _score_label(health["total"])

    # ── KPI fitness (PMC) — solo se goal è endurance ─────────────────────────
    goal_type = current_user.goal_event_type.value if current_user.goal_event_type else "other"
    goal_info = GOAL_LABELS.get(goal_type, ("🎯", "Obiettivo", "wellness"))
    is_endurance = goal_info[2] == "endurance"

    kpis = await _compute_current_kpis(db, current_user) if is_endurance else None

    # ── Giorni all'evento ─────────────────────────────────────────────────────
    days_to_goal: Optional[int] = None
    if current_user.goal_event_date:
        days_to_goal = (current_user.goal_event_date - today).days

    # ── Sessioni di oggi dal piano ────────────────────────────────────────────
    today_sessions, today_plan, today_week, today_day_idx = await _get_today_plan_sessions(
        db, current_user
    )

    # ── Esercizi-guida per le sessioni di forza di oggi ──────────────────────
    today_exercises = await _get_today_exercises(db, today_plan, today_week, today_sessions)

    # ── Zone del corpo coinvolte oggi (unione muscoli delle sessioni) ────────
    today_muscles = _merge_session_muscles(today_sessions)

    # ── Nutrizione oggi ───────────────────────────────────────────────────────
    r_kcal = await db.execute(
        select(sqlfunc.coalesce(sqlfunc.sum(MealEntry.kcal), 0))
        .where(MealEntry.user_id == current_user.id, MealEntry.date == today)
    )
    kcal_today = round(r_kcal.scalar_one())
    # Target periodizzati sul carico di allenamento del giorno
    nutrition_targets = await nutrition_svc.get_daily_targets(db, current_user, today)

    # ── Mini trend chart JSON ─────────────────────────────────────────────────
    trend_dates = [l.date.isoformat() for l in recent_logs]
    trend_json = json.dumps({
        "dates": trend_dates,
        "sleep": [l.sleep_hours for l in recent_logs],
        "energy": [l.energy_level for l in recent_logs],
        "stress": [l.stress_level for l in recent_logs],
        "mood": [l.mood for l in recent_logs],
    })

    return templates.TemplateResponse(
        "dashboard.html",
        {
            "request": request,
            "user": current_user,
            "today": today,
            "recent_activities": recent_activities,
            "acts_7d_count": len(acts_7d),
            "today_log": today_log,
            "health": health,
            "health_color": health_color,
            "health_label": health_label,
            "kpis": kpis,
            "is_endurance": is_endurance,
            "goal_info": goal_info,
            "days_to_goal": days_to_goal,
            "today_sessions": today_sessions,
            "today_exercises": today_exercises,
            "today_muscles": today_muscles,
            "today_plan": today_plan,
            "today_week": today_week,
            "today_day_idx": today_day_idx,
            "trend_json": trend_json,
            "kcal_today": kcal_today,
            "kcal_target": nutrition_targets["kcal"],
        },
    )


async def _get_today_plan_sessions(
    db: AsyncSession, user: User
) -> tuple[list[PlannedWorkout], Optional[TrainingPlan], Optional[int], Optional[int]]:
    """Ritorna (sessioni_oggi, piano_attivo, settimana_corrente, giorno_corrente)."""
    res = await db.execute(
        select(TrainingPlan)
        .where(TrainingPlan.user_id == user.id, TrainingPlan.is_active == True)
        .order_by(TrainingPlan.created_at.desc())
        .limit(1)
    )
    plan = res.scalar_one_or_none()
    if not plan or not plan.start_date:
        return [], plan, None, None

    today = date.today()
    days_elapsed = (today - plan.start_date).days
    if days_elapsed < 0 or days_elapsed >= plan.total_weeks * 7:
        return [], plan, None, None

    week_number = days_elapsed // 7 + 1
    day_number  = days_elapsed % 7 + 1  # 1=Lunedì … 7=Domenica

    res2 = await db.execute(
        select(PlannedWorkout)
        .where(
            PlannedWorkout.plan_id == plan.id,
            PlannedWorkout.week_number == week_number,
            PlannedWorkout.day_number == day_number,
        )
        .order_by(PlannedWorkout.id)
    )
    sessions = list(res2.scalars().all())
    return sessions, plan, week_number, day_number


def _norm_name(s: str | None) -> str:
    """Nome normalizzato per il match con la libreria PT (senza accenti/punteggiatura)."""
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z0-9 ]", " ", s.lower())
    return re.sub(r"\s+", " ", s).strip()


async def _get_today_exercises(
    db: AsyncSession,
    plan: Optional[TrainingPlan],
    week: Optional[int],
    sessions: list[PlannedWorkout],
) -> list[dict]:
    """
    Esercizi-guida (esecuzione dettagliata + eventuale video) per le sessioni di
    forza di oggi. Prende dalla libreria esercizi gli esercizi della fase corrente
    e vi collega il video della libreria PT (match per nome), se presente.
    """
    if not (plan and week) or not any(s.sport == "STRENGTH" for s in sessions):
        return []

    # Fase corrente (piano a 3 fasi su total_weeks)
    total = plan.total_weeks or 9
    per_phase = max(1, math.ceil(total / 3))
    phase = str(min(3, (week - 1) // per_phase + 1))

    ex_rows = list((await db.execute(
        select(Exercise)
        .where(Exercise.is_active.is_(True), Exercise.phase.in_([phase, "all"]))
        .order_by(Exercise.category, Exercise.name)
    )).scalars().all())
    if not ex_rows:
        return []

    # Schede PT collegate (fonte di video + descrizione), via FK esplicita
    pt_ids = {e.pt_esercizio_id for e in ex_rows if e.pt_esercizio_id}
    pt_map: dict[int, EsercizioPT] = {}
    if pt_ids:
        pt_rows = (await db.execute(
            select(EsercizioPT).where(EsercizioPT.id.in_(pt_ids))
        )).scalars().all()
        pt_map = {p.id: p for p in pt_rows}

    out: list[dict] = []
    for e in ex_rows:
        pt = pt_map.get(e.pt_esercizio_id) if e.pt_esercizio_id else None
        out.append({
            "name": e.name,
            "category": e.category or "other",
            "sets": e.sets,
            "reps": e.reps_or_duration or "",
            "muscles": e.muscles or (pt.muscoli_coinvolti if pt else "") or "",
            "description": e.description or (pt.descrizione if pt else "") or "",
            "focus": e.focus or "",
            "modifications": e.modifications or "",
            "video_url": e.video_url or (pt.video_url if pt else "") or "",
            "pt_id": pt.id if pt else None,
            "pt_has_video": bool(pt and pt.video_path),
        })
    return out


def _merge_session_muscles(sessions: list[PlannedWorkout]) -> dict[str, list[str]]:
    """Zone del corpo coinvolte oggi: unione dei muscoli delle sessioni non-REST
    (con fallback per sport). I primari prevalgono sui secondari."""
    primari: list[str] = []
    secondari: list[str] = []
    for s in sessions:
        if s.sport == "REST":
            continue
        mg = resolve_muscles(s.muscle_groups, s.detail, s.title, sport=s.sport)
        for m in mg.get("primari", []):
            if m not in primari:
                primari.append(m)
        for m in mg.get("secondari", []):
            if m not in secondari:
                secondari.append(m)
    secondari = [m for m in secondari if m not in primari]
    return {"primari": primari, "secondari": secondari}


@router.get("/api/pmc-data", response_class=JSONResponse, name="pmc_data")
async def pmc_data(
    request: Request,
    days: int = 180,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> JSONResponse:
    """
    Endpoint JSON per il Performance Management Chart.
    Restituisce serie temporali di CTL, ATL, TSB e TSS giornaliero.

    Query param:
        days: Numero di giorni da visualizzare (default 180).
    """
    days = min(max(days, 30), 730)  # clamp: 30 – 730 giorni
    end = date.today()
    # Calcola a partire da 84gg prima del range (per stabilizzare CTL iniziale)
    start_calc = end - timedelta(days=days + 84)
    start_display = end - timedelta(days=days)

    stmt = (
        select(Activity)
        .where(
            Activity.user_id == current_user.id,
            Activity.date >= start_calc,
            Activity.tss.is_not(None),
        )
        .order_by(Activity.date.asc())
    )
    result = await db.execute(stmt)
    activities = result.scalars().all()

    daily_tss = aggregate_daily_tss(activities)
    pmc_points = calculate_pmc(daily_tss, start_calc, end)

    # Filtra solo il range da visualizzare
    display_points = [p for p in pmc_points if p.date >= start_display]

    payload = {
        "dates": [p.date.isoformat() for p in display_points],
        "ctl":   [p.ctl for p in display_points],
        "atl":   [p.atl for p in display_points],
        "tsb":   [p.tsb for p in display_points],
        "tss":   [p.tss for p in display_points],
    }
    return JSONResponse(content=payload)


async def _compute_current_kpis(db: AsyncSession, user: User) -> dict:
    """Calcola i KPI correnti per le card della dashboard."""
    end = date.today()
    start = end - timedelta(days=84 + 42)  # abbastanza per stabilizzare CTL

    stmt = (
        select(Activity)
        .where(
            Activity.user_id == user.id,
            Activity.date >= start,
            Activity.tss.is_not(None),
        )
    )
    res = await db.execute(stmt)
    acts = res.scalars().all()

    daily_tss = aggregate_daily_tss(acts)
    pmc_points = calculate_pmc(daily_tss, start, end)

    # Settimana corrente TSS (ultimi 7 giorni)
    week_start = end - timedelta(days=6)
    weekly_tss = sum(
        daily_tss.get(end - timedelta(days=i), 0.0) for i in range(7)
    )

    if pmc_points:
        last = pmc_points[-1]
        return {
            "ctl": round(last.ctl, 1),
            "atl": round(last.atl, 1),
            "tsb": round(last.tsb, 1),
            "weekly_tss": round(weekly_tss, 1),
        }
    return {"ctl": 0.0, "atl": 0.0, "tsb": 0.0, "weekly_tss": 0.0}
