"""
Router Diario atleta – log giornaliero RPE/sonno/umore/peso.

GET  /diary/              Form oggi + storico + grafico
GET  /diary/?date=YYYY-MM-DD  Form per una data specifica
POST /diary/              Salva/aggiorna voce per la data nel form
POST /diary/{id}/delete   Elimina voce
"""

import json
from datetime import date, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, Form, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.daily_log import DailyLog
from app.models.user import User
from app.routers.deps import get_current_user

router = APIRouter(prefix="/diary", tags=["Diario"])
templates = Jinja2Templates(directory="app/templates")


@router.get("/", response_class=HTMLResponse, name="diary_index")
async def diary_index(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    entry_date: Optional[str] = None,
) -> HTMLResponse:
    today = date.today()

    # Data selezionata (default: oggi, ma può essere qualsiasi giorno passato o futuro)
    try:
        selected_date = date.fromisoformat(entry_date) if entry_date else today
    except ValueError:
        selected_date = today

    # Voce del giorno selezionato (se esiste)
    res_today = await db.execute(
        select(DailyLog).where(DailyLog.user_id == current_user.id, DailyLog.date == selected_date)
    )
    today_entry = res_today.scalar_one_or_none()

    # Ultimi 60 giorni per grafico e tabella
    since = today - timedelta(days=60)
    res_hist = await db.execute(
        select(DailyLog)
        .where(DailyLog.user_id == current_user.id, DailyLog.date >= since)
        .order_by(DailyLog.date.desc())
        .limit(60)
    )
    history = list(res_hist.scalars().all())
    history_asc = sorted(history, key=lambda x: x.date)

    # Serie per Plotly
    dates = [h.date.isoformat() for h in history_asc]
    chart = {
        "data": [
            {
                "name": "RPE", "type": "scatter", "mode": "lines+markers",
                "x": dates, "y": [h.rpe for h in history_asc],
                "line": {"color": "#ef4444", "width": 2},
                "yaxis": "y",
                "connectgaps": True,
            },
            {
                "name": "Umore", "type": "scatter", "mode": "lines+markers",
                "x": dates, "y": [h.mood for h in history_asc],
                "line": {"color": "#10b981", "width": 2},
                "yaxis": "y",
                "connectgaps": True,
            },
            {
                "name": "Fatica gambe", "type": "scatter", "mode": "lines+markers",
                "x": dates, "y": [h.legs_fatigue for h in history_asc],
                "line": {"color": "#f59e0b", "width": 2, "dash": "dot"},
                "yaxis": "y",
                "connectgaps": True,
            },
            {
                "name": "Sonno (h)", "type": "bar",
                "x": dates, "y": [h.sleep_hours for h in history_asc],
                "marker": {"color": "rgba(59,130,246,0.4)"},
                "yaxis": "y2",
            },
        ],
        "layout": {
            "paper_bgcolor": "transparent", "plot_bgcolor": "transparent",
            "font": {"color": "#9ca3af", "size": 11},
            "legend": {"font": {"color": "#9ca3af"}, "bgcolor": "transparent", "orientation": "h"},
            "xaxis": {"gridcolor": "rgba(255,255,255,.06)"},
            "yaxis": {
                "gridcolor": "rgba(255,255,255,.06)", "title": "RPE / Umore / Fatica",
                "range": [0, 11], "tickvals": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
            },
            "yaxis2": {
                "title": "Ore sonno", "overlaying": "y", "side": "right",
                "range": [0, 12], "showgrid": False, "tickfont": {"color": "#3b82f6"},
            },
            "margin": {"l": 50, "r": 60, "t": 20, "b": 60},
            "height": 300,
            "barmode": "overlay",
        },
    }

    return templates.TemplateResponse(
        "diary/index.html",
        {
            "request": request, "user": current_user,
            "today": today,
            "selected_date": selected_date,
            "today_entry": today_entry,
            "history": history,
            "chart_json": json.dumps(chart),
        },
    )


@router.post("/", name="diary_save")
async def diary_save(
    entry_date: date = Form(...),
    rpe: int | None = Form(None),
    sleep_hours: float | None = Form(None),
    sleep_quality: int | None = Form(None),
    mood: int | None = Form(None),
    legs_fatigue: int | None = Form(None),
    body_weight: float | None = Form(None),
    energy_level: int | None = Form(None),
    stress_level: int | None = Form(None),
    hydration_glasses: int | None = Form(None),
    steps_count: int | None = Form(None),
    stretching_done: str = Form(""),
    notes: str = Form(""),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RedirectResponse:
    stretching = stretching_done == "on"
    res = await db.execute(
        select(DailyLog).where(DailyLog.user_id == current_user.id, DailyLog.date == entry_date)
    )
    log = res.scalar_one_or_none()

    fields = dict(
        rpe=rpe, sleep_hours=sleep_hours, sleep_quality=sleep_quality,
        mood=mood, legs_fatigue=legs_fatigue, body_weight=body_weight,
        energy_level=energy_level, stress_level=stress_level,
        hydration_glasses=hydration_glasses, steps_count=steps_count,
        stretching_done=stretching, notes=notes.strip() or None,
    )
    if log:
        for k, v in fields.items():
            setattr(log, k, v)
    else:
        db.add(DailyLog(user_id=current_user.id, date=entry_date, **fields))
    await db.commit()
    redirect = "/diary/"
    if entry_date != date.today():
        redirect += f"?entry_date={entry_date.isoformat()}"
    return RedirectResponse(redirect, status_code=status.HTTP_303_SEE_OTHER)


@router.post("/{log_id}/delete", name="diary_delete")
async def diary_delete(
    log_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RedirectResponse:
    res = await db.execute(
        select(DailyLog).where(DailyLog.id == log_id, DailyLog.user_id == current_user.id)
    )
    entry = res.scalar_one_or_none()
    if entry:
        await db.delete(entry)
        await db.commit()
    return RedirectResponse("/diary/", status_code=status.HTTP_303_SEE_OTHER)
