import os
import tempfile

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.esercizio_pt import EsercizioPT
from app.models.exercise import Exercise
from app.routers.deps import get_current_user
from app.services.video_service import save_exercise_video

# Mapping tipologia PT → category libreria endurance
_TIP_TO_CAT = {
    "Forza": "strength", "Cardio": "cardio", "Mobilità": "mobility",
    "Stretching": "mobility", "Funzionale": "other", "Postura": "core", "Altro": "other",
}

templates = Jinja2Templates(directory="app/templates")

router = APIRouter(prefix="/pt/esercizi", tags=["PT - Esercizi"])

TIPOLOGIE = ["Forza", "Cardio", "Mobilità", "Stretching", "Funzionale", "Postura", "Altro"]
LIVELLI = ["Principiante", "Intermedio", "Avanzato"]


@router.get("/", response_class=HTMLResponse)
async def list_esercizi(
    request: Request,
    tipologia: str = "",
    livello: str = "",
    q: str = "",
    solo_video: str = "",
    db: AsyncSession = Depends(get_db),
):
    user = await get_current_user(request, db)
    stmt = select(EsercizioPT).order_by(EsercizioPT.nome)
    if tipologia:
        stmt = stmt.where(EsercizioPT.tipologia == tipologia)
    if livello:
        stmt = stmt.where(EsercizioPT.livello == livello)
    if q.strip():
        stmt = stmt.where(EsercizioPT.nome.ilike(f"%{q.strip()}%"))
    if solo_video:
        stmt = stmt.where(or_(
            EsercizioPT.video_path.is_not(None), EsercizioPT.video_url.is_not(None)
        ))
    result = await db.execute(stmt)
    esercizi = list(result.scalars().all())
    con_video = sum(1 for e in esercizi if e.has_video)
    return templates.TemplateResponse("pt/esercizi/list.html", {
        "request": request, "user": user, "esercizi": esercizi,
        "tipologie": TIPOLOGIE, "livelli": LIVELLI,
        "sel_tipologia": tipologia, "sel_livello": livello,
        "sel_q": q, "sel_solo_video": solo_video,
        "count_total": len(esercizi), "count_video": con_video,
    })


@router.get("/new", response_class=HTMLResponse)
async def new_esercizio(request: Request, db: AsyncSession = Depends(get_db)):
    user = await get_current_user(request, db)
    return templates.TemplateResponse("pt/esercizi/form.html", {
        "request": request, "user": user, "esercizio": None,
        "tipologie": TIPOLOGIE, "livelli": LIVELLI,
    })


@router.post("/new")
async def create_esercizio(
    request: Request,
    db: AsyncSession = Depends(get_db),
    nome: str = Form(...),
    descrizione: str = Form(""),
    tipologia: str = Form(...),
    livello: str = Form(...),
    muscoli_coinvolti: str = Form(""),
    note: str = Form(""),
    video_url: str = Form(""),
    video: UploadFile = File(None),
):
    video_data = {}
    if video and video.filename:
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(video.filename)[1])
        try:
            content = await video.read()
            tmp.write(content)
            tmp.flush()
            tmp.close()
            video_data = await save_exercise_video(tmp.name, video.filename)
        except Exception:
            try:
                os.unlink(tmp.name)
            except OSError:
                pass

    esercizio = EsercizioPT(
        nome=nome, descrizione=descrizione or None,
        tipologia=tipologia, livello=livello,
        muscoli_coinvolti=muscoli_coinvolti or None,
        note=note or None,
        video_url=video_url.strip() or None,
        **video_data,
    )
    db.add(esercizio)
    await db.commit()
    return RedirectResponse(url="/pt/esercizi/", status_code=303)


@router.get("/{eid}/edit", response_class=HTMLResponse)
async def edit_esercizio(eid: int, request: Request, db: AsyncSession = Depends(get_db)):
    user = await get_current_user(request, db)
    esercizio = await db.get(EsercizioPT, eid)
    if not esercizio:
        return RedirectResponse(url="/pt/esercizi/")
    return templates.TemplateResponse("pt/esercizi/form.html", {
        "request": request, "user": user, "esercizio": esercizio,
        "tipologie": TIPOLOGIE, "livelli": LIVELLI,
    })


@router.post("/{eid}/edit")
async def update_esercizio(
    eid: int,
    db: AsyncSession = Depends(get_db),
    nome: str = Form(...),
    descrizione: str = Form(""),
    tipologia: str = Form(...),
    livello: str = Form(...),
    muscoli_coinvolti: str = Form(""),
    note: str = Form(""),
    video_url: str = Form(""),
    video: UploadFile = File(None),
):
    esercizio = await db.get(EsercizioPT, eid)
    if not esercizio:
        return RedirectResponse(url="/pt/esercizi/")

    esercizio.nome = nome
    esercizio.descrizione = descrizione or None
    esercizio.tipologia = tipologia
    esercizio.livello = livello
    esercizio.muscoli_coinvolti = muscoli_coinvolti or None
    esercizio.note = note or None
    esercizio.video_url = video_url.strip() or None

    if video and video.filename:
        # Rimuovi vecchio video
        if esercizio.video_path and os.path.exists(esercizio.video_path):
            try:
                os.unlink(esercizio.video_path)
            except OSError:
                pass
        if esercizio.thumbnail_path and os.path.exists(esercizio.thumbnail_path):
            try:
                os.unlink(esercizio.thumbnail_path)
            except OSError:
                pass
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(video.filename)[1])
        try:
            content = await video.read()
            tmp.write(content)
            tmp.flush()
            tmp.close()
            video_data = await save_exercise_video(tmp.name, video.filename)
            esercizio.video_filename = video_data.get("video_filename")
            esercizio.video_path = video_data.get("video_path")
            esercizio.thumbnail_path = video_data.get("thumbnail_path")
            esercizio.durata_secondi = video_data.get("durata_secondi")
        except Exception:
            try:
                os.unlink(tmp.name)
            except OSError:
                pass

    await db.commit()
    return RedirectResponse(url="/pt/esercizi/", status_code=303)


@router.post("/{eid}/delete")
async def delete_esercizio(eid: int, db: AsyncSession = Depends(get_db)):
    esercizio = await db.get(EsercizioPT, eid)
    if esercizio:
        if esercizio.video_path and os.path.exists(esercizio.video_path):
            try:
                os.unlink(esercizio.video_path)
            except OSError:
                pass
        if esercizio.thumbnail_path and os.path.exists(esercizio.thumbnail_path):
            try:
                os.unlink(esercizio.thumbnail_path)
            except OSError:
                pass
        await db.delete(esercizio)
        await db.commit()
    return RedirectResponse(url="/pt/esercizi/", status_code=303)


@router.get("/{eid}/video")
async def serve_video(eid: int, db: AsyncSession = Depends(get_db)):
    esercizio = await db.get(EsercizioPT, eid)
    if not esercizio or not esercizio.video_path or not os.path.exists(esercizio.video_path):
        return HTMLResponse("Video non trovato", status_code=404)
    return FileResponse(esercizio.video_path, media_type="video/mp4")


@router.get("/{eid}/thumbnail")
async def serve_thumbnail(eid: int, db: AsyncSession = Depends(get_db)):
    esercizio = await db.get(EsercizioPT, eid)
    if not esercizio or not esercizio.thumbnail_path or not os.path.exists(esercizio.thumbnail_path):
        return HTMLResponse("Thumbnail non trovata", status_code=404)
    return FileResponse(esercizio.thumbnail_path, media_type="image/jpeg")


@router.post("/{eid}/copy-to-libreria")
async def copy_to_libreria(
    eid: int,
    phase: str = Form("all"),
    db: AsyncSession = Depends(get_db),
):
    """Copia un esercizio PT nella Libreria Esercizi endurance."""
    esercizio = await db.get(EsercizioPT, eid)
    if not esercizio:
        return JSONResponse({"error": "Esercizio non trovato"}, status_code=404)

    # Controlla duplicati per nome
    existing = await db.execute(select(Exercise).where(Exercise.name == esercizio.nome))
    if existing.scalar_one_or_none():
        return RedirectResponse(
            url=f"/exercises/?error=Esercizio+'{esercizio.nome}'+già+presente+in+libreria",
            status_code=303,
        )

    categoria = _TIP_TO_CAT.get(esercizio.tipologia, "other")
    note_livello = f"Livello: {esercizio.livello}" if esercizio.livello else ""

    ex = Exercise(
        name=esercizio.nome,
        phase=phase,
        category=categoria,
        muscles=esercizio.muscoli_coinvolti,
        description=esercizio.descrizione,
        focus=note_livello,
        modifications=esercizio.note,
        video_url=esercizio.video_url,  # eredita il link YouTube
        pt_esercizio_id=esercizio.id,  # mantiene il collegamento alla scheda PT
        is_active=True,
    )
    db.add(ex)
    await db.commit()
    return RedirectResponse(url="/exercises/", status_code=303)
