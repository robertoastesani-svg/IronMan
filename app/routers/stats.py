"""
Router Statistiche – analisi aggregata allenamenti.

GET  /stats/        Totali cumulativi per sport + streak + record personali
GET  /stats/zones   Distribuzione zone cardiache per sport
GET  /stats/weekly  Report settimane: TSS pianificato vs reale
"""

import json
from collections import defaultdict
from datetime import date, timedelta

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.activity import Activity
from app.models.training_plan import PlannedWorkout, TrainingPlan
from app.models.user import User
from app.routers.deps import get_current_user

router = APIRouter(prefix="/stats", tags=["Statistiche"])
templates = Jinja2Templates(directory="app/templates")


# ── Helpers ──────────────────────────────────────────────────────────────────

def _zone_from_hr(avg_hr: int | None, lthr: int | None, if_: float | None) -> str:
    if avg_hr and lthr:
        r = avg_hr / lthr
        if r < 0.68:   return "Z1"
        elif r < 0.83: return "Z2"
        elif r < 0.94: return "Z3"
        elif r < 1.05: return "Z4"
        else:          return "Z5"
    if if_:
        if if_ < 0.75:   return "Z1"
        elif if_ < 0.85: return "Z2"
        elif if_ < 0.95: return "Z3"
        elif if_ < 1.05: return "Z4"
        else:            return "Z5"
    return "?"


def _compute_streaks(activity_dates: list[date], today: date) -> tuple[int, int]:
    """Ritorna (streak_corrente, streak_migliore)."""
    if not activity_dates:
        return 0, 0
    date_set = set(activity_dates)
    # Streak corrente (conta all'indietro da oggi)
    current = 0
    d = today
    while d in date_set:
        current += 1
        d -= timedelta(days=1)

    # Streak migliore
    best = 0
    run = 0
    prev: date | None = None
    for d in sorted(date_set):
        if prev is None or (d - prev).days == 1:
            run += 1
        else:
            run = 1
        best = max(best, run)
        prev = d
    return current, best


# ── GET /stats/ ───────────────────────────────────────────────────────────────

@router.get("/", response_class=HTMLResponse, name="stats_totals")
async def stats_totals(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HTMLResponse:
    res = await db.execute(
        select(Activity)
        .where(Activity.user_id == current_user.id)
        .order_by(Activity.date.asc())
    )
    activities = list(res.scalars().all())

    # ── Totali per sport ──────────────────────────────────────────────────────
    sport_totals: dict[str, dict] = {}
    for a in activities:
        sp = a.activity_type.value.upper()
        if sp not in sport_totals:
            sport_totals[sp] = {"count": 0, "seconds": 0, "meters": 0.0, "tss": 0.0}
        t = sport_totals[sp]
        t["count"] += 1
        t["seconds"] += a.duration_seconds
        t["meters"] += a.distance_meters or 0
        t["tss"] += a.tss or 0

    # ── Record personali ──────────────────────────────────────────────────────
    prs: dict[str, dict | None] = {
        "max_tss": None, "max_run_km": None, "max_bike_km": None,
        "max_swim_km": None, "best_run_pace": None,
    }
    for a in activities:
        sp = a.activity_type.value.upper()
        if a.tss and (prs["max_tss"] is None or a.tss > prs["max_tss"]["tss"]):  # type: ignore[index]
            prs["max_tss"] = {"tss": a.tss, "title": a.title or sp, "date": a.date, "sport": sp}
        if sp == "RUN" and a.distance_meters:
            km = a.distance_meters / 1000
            if prs["max_run_km"] is None or km > prs["max_run_km"]["km"]:  # type: ignore[index]
                prs["max_run_km"] = {"km": km, "title": a.title or "Corsa", "date": a.date}
        if sp == "BIKE" and a.distance_meters:
            km = a.distance_meters / 1000
            if prs["max_bike_km"] is None or km > prs["max_bike_km"]["km"]:  # type: ignore[index]
                prs["max_bike_km"] = {"km": km, "title": a.title or "Bici", "date": a.date}
        if sp == "SWIM" and a.distance_meters:
            km = a.distance_meters / 1000
            if prs["max_swim_km"] is None or km > prs["max_swim_km"]["km"]:  # type: ignore[index]
                prs["max_swim_km"] = {"km": km, "title": a.title or "Nuoto", "date": a.date}
        if sp == "RUN" and a.avg_pace_seconds_per_km:
            if prs["best_run_pace"] is None or a.avg_pace_seconds_per_km < prs["best_run_pace"]["pace"]:  # type: ignore[index]
                m, s = divmod(int(a.avg_pace_seconds_per_km), 60)
                prs["best_run_pace"] = {
                    "pace": a.avg_pace_seconds_per_km,
                    "label": f"{m}'{s:02d}\"/km",
                    "title": a.title or "Corsa", "date": a.date,
                }

    # ── Streak ────────────────────────────────────────────────────────────────
    all_dates = [a.date for a in activities]
    streak_current, streak_best = _compute_streaks(all_dates, date.today())

    # ── TSS mensile (ultimi 12 mesi) per grafico ──────────────────────────────
    today = date.today()
    monthly: dict[str, dict[str, float]] = {}
    for a in activities:
        if (today - a.date).days > 365:
            continue
        key = a.date.strftime("%Y-%m")
        sp = a.activity_type.value.upper()
        monthly.setdefault(key, {})
        monthly[key][sp] = monthly[key].get(sp, 0) + (a.tss or 0)

    months_sorted = sorted(monthly)
    chart_sports = ["RUN", "BIKE", "SWIM", "STRENGTH"]
    sport_colors = {"RUN": "#10b981", "BIKE": "#3b82f6", "SWIM": "#06b6d4", "STRENGTH": "#f59e0b"}
    monthly_chart = {
        "data": [
            {
                "name": sp, "type": "bar",
                "x": months_sorted,
                "y": [monthly.get(m, {}).get(sp, 0) for m in months_sorted],
                "marker": {"color": sport_colors[sp]},
            }
            for sp in chart_sports
        ],
        "layout": {
            "barmode": "stack",
            "paper_bgcolor": "transparent", "plot_bgcolor": "transparent",
            "font": {"color": "#9ca3af", "size": 11},
            "legend": {"font": {"color": "#9ca3af"}, "bgcolor": "transparent", "orientation": "h"},
            "xaxis": {"gridcolor": "rgba(255,255,255,.06)"},
            "yaxis": {"gridcolor": "rgba(255,255,255,.06)", "title": "TSS"},
            "margin": {"l": 50, "r": 20, "t": 20, "b": 60},
            "height": 260,
        },
    }

    return templates.TemplateResponse(
        "stats/index.html",
        {
            "request": request, "user": current_user,
            "sport_totals": sport_totals,
            "prs": prs,
            "streak_current": streak_current,
            "streak_best": streak_best,
            "total_activities": len(activities),
            "monthly_chart_json": json.dumps(monthly_chart),
        },
    )


# ── GET /stats/zones ──────────────────────────────────────────────────────────

@router.get("/zones", response_class=HTMLResponse, name="stats_zones")
async def stats_zones(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HTMLResponse:
    lthr = current_user.lactate_threshold_hr
    res = await db.execute(
        select(Activity)
        .where(Activity.user_id == current_user.id)
        .order_by(Activity.date.desc())
    )
    activities = list(res.scalars().all())

    # Raggruppa per sport → zona → secondi totali
    zone_data: dict[str, dict[str, float]] = {}
    for a in activities:
        sp = a.activity_type.value.upper()
        if sp not in ("RUN", "BIKE", "SWIM"):
            continue
        zone = _zone_from_hr(a.avg_heart_rate, lthr, a.intensity_factor)
        zone_data.setdefault(sp, {})
        zone_data[sp][zone] = zone_data[sp].get(zone, 0) + a.duration_seconds

    ZONE_COLORS = {
        "Z1": "#6b7280", "Z2": "#10b981", "Z3": "#3b82f6",
        "Z4": "#f59e0b", "Z5": "#ef4444", "?": "#374151",
    }
    ZONE_LABELS = {
        "Z1": "Z1 – Recupero", "Z2": "Z2 – Aerobico",
        "Z3": "Z3 – Tempo", "Z4": "Z4 – Soglia", "Z5": "Z5 – VO₂max", "?": "Non classificato",
    }
    ZONES_ORDER = ["Z1", "Z2", "Z3", "Z4", "Z5", "?"]

    charts = {}
    for sp, zones in zone_data.items():
        total_s = sum(zones.values())
        labels = [ZONE_LABELS.get(z, z) for z in ZONES_ORDER if zones.get(z, 0) > 0]
        values = [round(zones.get(z, 0) / 3600, 2) for z in ZONES_ORDER if zones.get(z, 0) > 0]
        colors = [ZONE_COLORS.get(z, "#374151") for z in ZONES_ORDER if zones.get(z, 0) > 0]
        charts[sp] = {
            "data": [{
                "type": "pie", "hole": 0.55,
                "labels": labels, "values": values,
                "marker": {"colors": colors},
                "textinfo": "percent", "textfont": {"color": "#fff", "size": 11},
                "hovertemplate": "%{label}<br>%{value:.1f}h (%{percent})<extra></extra>",
            }],
            "layout": {
                "paper_bgcolor": "transparent", "plot_bgcolor": "transparent",
                "font": {"color": "#9ca3af"},
                "showlegend": True,
                "legend": {"font": {"color": "#9ca3af", "size": 11}, "bgcolor": "transparent"},
                "margin": {"l": 10, "r": 10, "t": 10, "b": 10},
                "height": 260,
                "annotations": [{
                    "text": f"{total_s/3600:.0f}h", "x": 0.5, "y": 0.5,
                    "showarrow": False, "font": {"size": 20, "color": "#e2e8f0"},
                }],
            },
            "table": [
                {
                    "zone": z, "label": ZONE_LABELS.get(z, z),
                    "hours": round(zones.get(z, 0) / 3600, 1),
                    "pct": round(zones.get(z, 0) / total_s * 100) if total_s else 0,
                    "color": ZONE_COLORS.get(z, "#374151"),
                }
                for z in ZONES_ORDER if zones.get(z, 0) > 0
            ],
        }

    z2_pct: dict[str, int] = {}
    for sp, zones in zone_data.items():
        total = sum(zones.values())
        z2_pct[sp] = round(zones.get("Z2", 0) / total * 100) if total else 0

    return templates.TemplateResponse(
        "stats/zones.html",
        {
            "request": request, "user": current_user,
            "charts": charts, "z2_pct": z2_pct,
            "lthr": lthr,
            "has_data": bool(zone_data),
        },
    )


# ── GET /stats/weekly ─────────────────────────────────────────────────────────

@router.get("/weekly", response_class=HTMLResponse, name="stats_weekly")
async def stats_weekly(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HTMLResponse:
    today = date.today()

    # Piano attivo
    plan_res = await db.execute(
        select(TrainingPlan)
        .where(TrainingPlan.user_id == current_user.id, TrainingPlan.is_active == True)
        .limit(1)
    )
    plan = plan_res.scalar_one_or_none()

    # Attività ultimi 120 gg
    since = today - timedelta(days=120)
    act_res = await db.execute(
        select(Activity)
        .where(Activity.user_id == current_user.id, Activity.date >= since)
        .order_by(Activity.date)
    )
    activities = list(act_res.scalars().all())
    act_by_date: dict[date, list[Activity]] = defaultdict(list)
    for a in activities:
        act_by_date[a.date].append(a)

    # Sessioni pianificate del piano
    pw_by_week: dict[int, list] = defaultdict(list)
    if plan:
        pw_res = await db.execute(
            select(PlannedWorkout).where(PlannedWorkout.plan_id == plan.id)
        )
        for pw in pw_res.scalars().all():
            pw_by_week[pw.week_number].append(pw)

    # Costruisci settimane
    weeks = []
    if plan and plan.start_date:
        for wn in range(1, plan.total_weeks + 1):
            w_start = plan.start_date + timedelta(weeks=wn - 1)
            w_end   = w_start + timedelta(days=6)
            planned_tss  = sum(pw.target_tss or 0 for pw in pw_by_week[wn] if pw.sport != "REST")
            planned_done = sum(1 for pw in pw_by_week[wn] if pw.completed and pw.sport != "REST")
            planned_tot  = sum(1 for pw in pw_by_week[wn] if pw.sport != "REST")
            actual_tss   = sum(a.tss or 0 for d in (w_start + timedelta(i) for i in range(7)) for a in act_by_date.get(d, []))
            actual_km: dict[str, float] = defaultdict(float)
            for d in (w_start + timedelta(i) for i in range(7)):
                for a in act_by_date.get(d, []):
                    actual_km[a.activity_type.value.upper()] += (a.distance_meters or 0) / 1000
            weeks.append({
                "week": wn, "start": w_start, "end": w_end,
                "planned_tss": round(planned_tss),
                "actual_tss": round(actual_tss, 1),
                "delta": round(actual_tss - planned_tss, 1),
                "adherence": round(planned_done / planned_tot * 100) if planned_tot else None,
                "actual_km": dict(actual_km),
                "is_future": w_start > today,
                "is_current": w_start <= today <= w_end,
            })
    else:
        # Ultime 12 settimane ISO senza piano
        monday = today - timedelta(days=today.weekday())
        for i in range(12, -1, -1):
            w_start = monday - timedelta(weeks=i)
            w_end   = w_start + timedelta(days=6)
            actual_tss = sum(a.tss or 0 for d in (w_start + timedelta(j) for j in range(7)) for a in act_by_date.get(d, []))
            weeks.append({
                "week": 13 - i, "start": w_start, "end": w_end,
                "planned_tss": 0, "actual_tss": round(actual_tss, 1),
                "delta": round(actual_tss), "adherence": None,
                "actual_km": {},
                "is_future": w_start > today,
                "is_current": w_start <= today <= w_end,
            })

    # Plotly bar chart
    past_weeks = [w for w in weeks if not w["is_future"]]
    chart = {
        "data": [
            {
                "name": "Pianificato", "type": "bar",
                "x": [w["start"].strftime("%d/%m") for w in past_weeks],
                "y": [w["planned_tss"] for w in past_weeks],
                "marker": {"color": "rgba(107,114,128,0.5)"},
            },
            {
                "name": "Effettivo", "type": "bar",
                "x": [w["start"].strftime("%d/%m") for w in past_weeks],
                "y": [w["actual_tss"] for w in past_weeks],
                "marker": {"color": "rgba(59,130,246,0.85)"},
            },
        ],
        "layout": {
            "barmode": "group",
            "paper_bgcolor": "transparent", "plot_bgcolor": "transparent",
            "font": {"color": "#9ca3af", "size": 11},
            "legend": {"font": {"color": "#9ca3af"}, "bgcolor": "transparent", "orientation": "h"},
            "xaxis": {"gridcolor": "rgba(255,255,255,.06)"},
            "yaxis": {"gridcolor": "rgba(255,255,255,.06)", "title": "TSS"},
            "margin": {"l": 50, "r": 20, "t": 20, "b": 60},
            "height": 280,
        },
    }

    return templates.TemplateResponse(
        "stats/weekly.html",
        {
            "request": request, "user": current_user,
            "weeks": weeks, "plan": plan,
            "chart_json": json.dumps(chart),
            "today": today,
        },
    )
