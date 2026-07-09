import asyncio
import os

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from fastapi.templating import Jinja2Templates

from app.database import AsyncSessionLocal, get_db
from app.models.cliente import Cliente
from app.models.esercizio_pt import EsercizioPT
from app.models.workout_pt import WorkoutPT, WorkoutPTEsercizio
from app.routers.deps import get_current_user
from app.services import video_service

templates = Jinja2Templates(directory="app/templates")

router = APIRouter(prefix="/pt/workout", tags=["PT - Workout"])


@router.get("/", response_class=HTMLResponse)
async def list_workout(
    request: Request,
    cliente_id: str = "",
    db: AsyncSession = Depends(get_db),
):
    user = await get_current_user(request, db)

    q = (
        select(WorkoutPT)
        .options(selectinload(WorkoutPT.esercizi))
        .order_by(WorkoutPT.created_at.desc())
    )
    if cliente_id:
        q = q.where(WorkoutPT.cliente_id == int(cliente_id))
    result = await db.execute(q)
    workouts = result.scalars().all()

    # Carica nomi clienti per display
    clienti_res = await db.execute(select(Cliente).order_by(Cliente.cognome))
    clienti = clienti_res.scalars().all()
    clienti_map = {c.id: c.nome_completo for c in clienti}

    return templates.TemplateResponse("pt/workout/list.html", {
        "request": request, "user": user,
        "workouts": workouts, "clienti": clienti,
        "clienti_map": clienti_map, "sel_cliente": cliente_id,
    })


@router.get("/new", response_class=HTMLResponse)
async def new_workout(request: Request, db: AsyncSession = Depends(get_db)):
    user = await get_current_user(request, db)
    clienti_res = await db.execute(select(Cliente).order_by(Cliente.cognome))
    clienti = clienti_res.scalars().all()
    esercizi_res = await db.execute(select(EsercizioPT).order_by(EsercizioPT.nome))
    esercizi = esercizi_res.scalars().all()
    return templates.TemplateResponse("pt/workout/form.html", {
        "request": request, "user": user,
        "workout": None, "clienti": clienti, "esercizi": esercizi,
    })


@router.post("/new")
async def create_workout(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    form = await request.form()
    # Mono-utente: il cliente non è richiesto, si usa quello di default.
    cliente_id = int(form.get("cliente_id") or 0) or await _default_cliente_id(db)
    nome = form["nome"]
    data_workout = form.get("data_workout") or None
    note = form.get("note") or None
    numero_round = int(form.get("numero_round") or 1)
    pausa_tra_round_secondi = int(form.get("pausa_tra_round_secondi") or 60)
    testo_fine = form.get("testo_fine") or None

    workout = WorkoutPT(
        cliente_id=cliente_id, nome=nome, data_workout=data_workout,
        note=note, numero_round=numero_round,
        pausa_tra_round_secondi=pausa_tra_round_secondi, testo_fine=testo_fine,
    )
    db.add(workout)
    await db.flush()

    # Salva esercizi
    await _save_esercizi(db, workout.id, form)

    await db.commit()
    return RedirectResponse(url=f"/pt/workout/{workout.id}", status_code=303)


@router.get("/{wid}", response_class=HTMLResponse)
async def detail_workout(wid: int, request: Request, db: AsyncSession = Depends(get_db)):
    user = await get_current_user(request, db)
    workout = await _get_workout(db, wid)
    if not workout:
        return RedirectResponse(url="/pt/workout/")
    cliente = await db.get(Cliente, workout.cliente_id)

    # Carica nomi esercizi
    esercizi_ids = [we.esercizio_id for we in workout.esercizi]
    esercizi_map: dict[int, EsercizioPT] = {}
    if esercizi_ids:
        res = await db.execute(select(EsercizioPT).where(EsercizioPT.id.in_(esercizi_ids)))
        esercizi_map = {e.id: e for e in res.scalars()}

    return templates.TemplateResponse("pt/workout/detail.html", {
        "request": request, "user": user,
        "workout": workout, "cliente": cliente, "esercizi_map": esercizi_map,
    })


@router.get("/{wid}/edit", response_class=HTMLResponse)
async def edit_workout(wid: int, request: Request, db: AsyncSession = Depends(get_db)):
    user = await get_current_user(request, db)
    workout = await _get_workout(db, wid)
    if not workout:
        return RedirectResponse(url="/pt/workout/")
    clienti_res = await db.execute(select(Cliente).order_by(Cliente.cognome))
    esercizi_res = await db.execute(select(EsercizioPT).order_by(EsercizioPT.nome))
    return templates.TemplateResponse("pt/workout/form.html", {
        "request": request, "user": user,
        "workout": workout, "clienti": clienti_res.scalars().all(),
        "esercizi": esercizi_res.scalars().all(),
    })


@router.post("/{wid}/edit")
async def update_workout(wid: int, request: Request, db: AsyncSession = Depends(get_db)):
    form = await request.form()
    workout = await _get_workout(db, wid)
    if not workout:
        return RedirectResponse(url="/pt/workout/")

    if form.get("cliente_id"):
        workout.cliente_id = int(form["cliente_id"])
    workout.nome = form["nome"]
    workout.data_workout = form.get("data_workout") or None
    workout.note = form.get("note") or None
    workout.numero_round = int(form.get("numero_round") or 1)
    workout.pausa_tra_round_secondi = int(form.get("pausa_tra_round_secondi") or 60)
    workout.testo_fine = form.get("testo_fine") or None

    # Rimuovi esercizi vecchi e reinserisci
    for we in list(workout.esercizi):
        await db.delete(we)
    await db.flush()
    await _save_esercizi(db, wid, form)

    await db.commit()
    return RedirectResponse(url=f"/pt/workout/{wid}", status_code=303)


@router.post("/{wid}/delete")
async def delete_workout(wid: int, db: AsyncSession = Depends(get_db)):
    workout = await _get_workout(db, wid)
    if workout:
        if workout.video_path and os.path.exists(workout.video_path):
            try:
                os.unlink(workout.video_path)
            except OSError:
                pass
        await db.delete(workout)
        await db.commit()
    return RedirectResponse(url="/pt/workout/", status_code=303)


@router.post("/{wid}/render")
async def start_render(wid: int, db: AsyncSession = Depends(get_db)):
    workout = await _get_workout(db, wid)
    if not workout:
        return JSONResponse({"error": "Workout non trovato"}, status_code=404)
    if not workout.esercizi:
        return JSONResponse({"error": "Nessun esercizio nel workout"}, status_code=400)

    # Recupera dati esercizi per il render
    esercizi_ids = [we.esercizio_id for we in workout.esercizi]
    res = await db.execute(select(EsercizioPT).where(EsercizioPT.id.in_(esercizi_ids)))
    esercizi_map = {e.id: e for e in res.scalars()}

    missing = next(
        (we for we in workout.esercizi
         if not esercizi_map.get(we.esercizio_id) or not esercizi_map[we.esercizio_id].video_path
         or not os.path.exists(esercizi_map[we.esercizio_id].video_path)),
        None,
    )
    if missing:
        nome = esercizi_map.get(missing.esercizio_id, EsercizioPT(nome="?")).nome
        return JSONResponse({"error": f"Video mancante per: {nome}"}, status_code=400)

    cliente = await db.get(Cliente, workout.cliente_id)
    cliente_nome = cliente.nome_completo if cliente else "cliente"

    esercizi_data = [
        {
            "esercizio_nome": esercizi_map[we.esercizio_id].nome,
            "video_path": esercizi_map[we.esercizio_id].video_path,
            "serie": we.serie,
            "ripetizioni": we.ripetizioni,
            "durata_secondi": we.durata_secondi,
            "pausa_dopo_secondi": we.pausa_dopo_secondi,
            "testo_istruzione": we.testo_istruzione,
        }
        for we in sorted(workout.esercizi, key=lambda x: x.ordine)
    ]

    workout.stato = "rendering"
    await db.commit()

    # Avvia rendering in background
    async def on_done(filename: str, path: str) -> None:
        async with AsyncSessionLocal() as s:
            w = await s.get(WorkoutPT, wid)
            if w:
                w.stato = "completato"
                w.video_filename = filename
                w.video_path = path
                await s.commit()

    async def on_error(msg: str) -> None:
        async with AsyncSessionLocal() as s:
            w = await s.get(WorkoutPT, wid)
            if w:
                w.stato = "errore"
                await s.commit()

    asyncio.create_task(video_service.render_workout(
        workout_id=wid,
        workout_nome=workout.nome,
        cliente_nome=cliente_nome,
        data_workout=workout.data_workout,
        numero_round=workout.numero_round,
        pausa_tra_round_secondi=workout.pausa_tra_round_secondi,
        testo_fine=workout.testo_fine,
        esercizi=esercizi_data,
        on_done=on_done,
        on_error=on_error,
    ))

    return JSONResponse({"ok": True, "message": "Rendering avviato"})


@router.get("/{wid}/render-status")
async def render_status(wid: int, db: AsyncSession = Depends(get_db)):
    workout = await db.get(WorkoutPT, wid)
    if not workout:
        return JSONResponse({"error": "Non trovato"}, status_code=404)
    return JSONResponse({"stato": workout.stato, "video_filename": workout.video_filename})


@router.get("/{wid}/video")
async def serve_video(wid: int, db: AsyncSession = Depends(get_db)):
    workout = await db.get(WorkoutPT, wid)
    if not workout or not workout.video_path or not os.path.exists(workout.video_path):
        return HTMLResponse("Video non trovato", status_code=404)
    return FileResponse(workout.video_path, media_type="video/mp4")


# ── Helpers ───────────────────────────────────────────────────────────────────

async def _default_cliente_id(db: AsyncSession) -> int:
    """Mono-utente: usa il primo cliente esistente o ne crea uno di default."""
    res = await db.execute(select(Cliente).order_by(Cliente.id).limit(1))
    c = res.scalar_one_or_none()
    if c:
        return c.id
    c = Cliente(nome="Atleta", cognome="(io)")
    db.add(c)
    await db.flush()
    return c.id


async def _get_workout(db: AsyncSession, wid: int) -> WorkoutPT | None:
    result = await db.execute(
        select(WorkoutPT)
        .where(WorkoutPT.id == wid)
        .options(selectinload(WorkoutPT.esercizi))
    )
    return result.scalar_one_or_none()


async def _save_esercizi(db: AsyncSession, workout_id: int, form) -> None:
    """
    Legge dal form i campi esercizi_ids[], serie[], ripetizioni[],
    durata_secondi[], pausa_dopo_secondi[], testo_istruzione[].
    """
    ids = form.getlist("esercizi_ids[]")
    serie = form.getlist("serie[]")
    rip = form.getlist("ripetizioni[]")
    dur = form.getlist("durata_secondi[]")
    pausa = form.getlist("pausa_dopo_secondi[]")
    istr = form.getlist("testo_istruzione[]")

    for i, eid in enumerate(ids):
        if not eid:
            continue
        we = WorkoutPTEsercizio(
            workout_id=workout_id,
            esercizio_id=int(eid),
            ordine=i,
            serie=int(serie[i]) if i < len(serie) and serie[i].strip() else None,
            ripetizioni=int(rip[i]) if i < len(rip) and rip[i].strip() else None,
            durata_secondi=int(dur[i]) if i < len(dur) and dur[i].strip() else None,
            pausa_dopo_secondi=int(pausa[i]) if i < len(pausa) and pausa[i].strip() else 10,
            testo_istruzione=istr[i].strip() if i < len(istr) and istr[i].strip() else None,
        )
        db.add(we)
