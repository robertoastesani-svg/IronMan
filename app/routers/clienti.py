from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.cliente import Cliente
from app.routers.deps import get_current_user

templates = Jinja2Templates(directory="app/templates")

router = APIRouter(prefix="/pt/clienti", tags=["PT - Clienti"])


@router.get("/", response_class=HTMLResponse)
async def list_clienti(request: Request, db: AsyncSession = Depends(get_db)):
    user = await get_current_user(request, db)
    result = await db.execute(select(Cliente).order_by(Cliente.cognome, Cliente.nome))
    clienti = result.scalars().all()
    return templates.TemplateResponse("pt/clienti/list.html", {
        "request": request, "user": user, "clienti": clienti,
    })


@router.get("/new", response_class=HTMLResponse)
async def new_cliente(request: Request, db: AsyncSession = Depends(get_db)):
    user = await get_current_user(request, db)
    return templates.TemplateResponse("pt/clienti/form.html", {
        "request": request, "user": user, "cliente": None,
    })


@router.post("/new")
async def create_cliente(
    request: Request,
    db: AsyncSession = Depends(get_db),
    nome: str = Form(...),
    cognome: str = Form(...),
    data_nascita: str = Form(""),
    sesso: str = Form(""),
    email: str = Form(""),
    telefono: str = Form(""),
    altezza_cm: str = Form(""),
    peso_kg: str = Form(""),
    perc_grasso: str = Form(""),
    massa_magra_kg: str = Form(""),
    massa_grassa_kg: str = Form(""),
    acqua_perc: str = Form(""),
    vita_cm: str = Form(""),
    fianchi_cm: str = Form(""),
    torace_cm: str = Form(""),
    spalle_cm: str = Form(""),
    braccio_dx_cm: str = Form(""),
    braccio_sx_cm: str = Form(""),
    coscia_dx_cm: str = Form(""),
    coscia_sx_cm: str = Form(""),
    polpaccio_dx_cm: str = Form(""),
    polpaccio_sx_cm: str = Form(""),
    patologie: str = Form(""),
    farmaci: str = Form(""),
    infortuni: str = Form(""),
    note_anamnesi: str = Form(""),
    livello_attivita: str = Form(""),
    livello_competenza: str = Form(""),
    obiettivo_principale: str = Form(""),
    obiettivo_note: str = Form(""),
    kcal_giornaliere: str = Form(""),
    proteine_g: str = Form(""),
    carboidrati_g: str = Form(""),
    grassi_g: str = Form(""),
):
    def f(v: str): return float(v) if v.strip() else None
    def i(v: str): return int(v) if v.strip() else None

    alt = f(altezza_cm)
    pes = f(peso_kg)
    bmi = round(pes / (alt / 100) ** 2, 1) if pes and alt else None

    cliente = Cliente(
        nome=nome, cognome=cognome,
        data_nascita=data_nascita or None, sesso=sesso or None,
        email=email or None, telefono=telefono or None,
        altezza_cm=alt, peso_kg=pes, bmi=bmi,
        perc_grasso=f(perc_grasso), massa_magra_kg=f(massa_magra_kg),
        massa_grassa_kg=f(massa_grassa_kg), acqua_perc=f(acqua_perc),
        vita_cm=f(vita_cm), fianchi_cm=f(fianchi_cm), torace_cm=f(torace_cm),
        spalle_cm=f(spalle_cm), braccio_dx_cm=f(braccio_dx_cm), braccio_sx_cm=f(braccio_sx_cm),
        coscia_dx_cm=f(coscia_dx_cm), coscia_sx_cm=f(coscia_sx_cm),
        polpaccio_dx_cm=f(polpaccio_dx_cm), polpaccio_sx_cm=f(polpaccio_sx_cm),
        patologie=patologie or None, farmaci=farmaci or None,
        infortuni=infortuni or None, note_anamnesi=note_anamnesi or None,
        livello_attivita=livello_attivita or None, livello_competenza=livello_competenza or None,
        obiettivo_principale=obiettivo_principale or None, obiettivo_note=obiettivo_note or None,
        kcal_giornaliere=i(kcal_giornaliere), proteine_g=i(proteine_g),
        carboidrati_g=i(carboidrati_g), grassi_g=i(grassi_g),
    )
    db.add(cliente)
    await db.commit()
    return RedirectResponse(url=f"/pt/clienti/{cliente.id}", status_code=303)


@router.get("/{cid}", response_class=HTMLResponse)
async def detail_cliente(cid: int, request: Request, db: AsyncSession = Depends(get_db)):
    user = await get_current_user(request, db)
    cliente = await db.get(Cliente, cid)
    if not cliente:
        return RedirectResponse(url="/pt/clienti/")
    return templates.TemplateResponse("pt/clienti/detail.html", {
        "request": request, "user": user, "cliente": cliente,
    })


@router.get("/{cid}/edit", response_class=HTMLResponse)
async def edit_cliente(cid: int, request: Request, db: AsyncSession = Depends(get_db)):
    user = await get_current_user(request, db)
    cliente = await db.get(Cliente, cid)
    if not cliente:
        return RedirectResponse(url="/pt/clienti/")
    return templates.TemplateResponse("pt/clienti/form.html", {
        "request": request, "user": user, "cliente": cliente,
    })


@router.post("/{cid}/edit")
async def update_cliente(
    cid: int, request: Request,
    db: AsyncSession = Depends(get_db),
    nome: str = Form(...),
    cognome: str = Form(...),
    data_nascita: str = Form(""),
    sesso: str = Form(""),
    email: str = Form(""),
    telefono: str = Form(""),
    altezza_cm: str = Form(""),
    peso_kg: str = Form(""),
    perc_grasso: str = Form(""),
    massa_magra_kg: str = Form(""),
    massa_grassa_kg: str = Form(""),
    acqua_perc: str = Form(""),
    vita_cm: str = Form(""),
    fianchi_cm: str = Form(""),
    torace_cm: str = Form(""),
    spalle_cm: str = Form(""),
    braccio_dx_cm: str = Form(""),
    braccio_sx_cm: str = Form(""),
    coscia_dx_cm: str = Form(""),
    coscia_sx_cm: str = Form(""),
    polpaccio_dx_cm: str = Form(""),
    polpaccio_sx_cm: str = Form(""),
    patologie: str = Form(""),
    farmaci: str = Form(""),
    infortuni: str = Form(""),
    note_anamnesi: str = Form(""),
    livello_attivita: str = Form(""),
    livello_competenza: str = Form(""),
    obiettivo_principale: str = Form(""),
    obiettivo_note: str = Form(""),
    kcal_giornaliere: str = Form(""),
    proteine_g: str = Form(""),
    carboidrati_g: str = Form(""),
    grassi_g: str = Form(""),
):
    def f(v: str): return float(v) if v.strip() else None
    def i(v: str): return int(v) if v.strip() else None

    cliente = await db.get(Cliente, cid)
    if not cliente:
        return RedirectResponse(url="/pt/clienti/")

    alt = f(altezza_cm)
    pes = f(peso_kg)

    cliente.nome = nome
    cliente.cognome = cognome
    cliente.data_nascita = data_nascita or None
    cliente.sesso = sesso or None
    cliente.email = email or None
    cliente.telefono = telefono or None
    cliente.altezza_cm = alt
    cliente.peso_kg = pes
    cliente.bmi = round(pes / (alt / 100) ** 2, 1) if pes and alt else None
    cliente.perc_grasso = f(perc_grasso)
    cliente.massa_magra_kg = f(massa_magra_kg)
    cliente.massa_grassa_kg = f(massa_grassa_kg)
    cliente.acqua_perc = f(acqua_perc)
    cliente.vita_cm = f(vita_cm)
    cliente.fianchi_cm = f(fianchi_cm)
    cliente.torace_cm = f(torace_cm)
    cliente.spalle_cm = f(spalle_cm)
    cliente.braccio_dx_cm = f(braccio_dx_cm)
    cliente.braccio_sx_cm = f(braccio_sx_cm)
    cliente.coscia_dx_cm = f(coscia_dx_cm)
    cliente.coscia_sx_cm = f(coscia_sx_cm)
    cliente.polpaccio_dx_cm = f(polpaccio_dx_cm)
    cliente.polpaccio_sx_cm = f(polpaccio_sx_cm)
    cliente.patologie = patologie or None
    cliente.farmaci = farmaci or None
    cliente.infortuni = infortuni or None
    cliente.note_anamnesi = note_anamnesi or None
    cliente.livello_attivita = livello_attivita or None
    cliente.livello_competenza = livello_competenza or None
    cliente.obiettivo_principale = obiettivo_principale or None
    cliente.obiettivo_note = obiettivo_note or None
    cliente.kcal_giornaliere = i(kcal_giornaliere)
    cliente.proteine_g = i(proteine_g)
    cliente.carboidrati_g = i(carboidrati_g)
    cliente.grassi_g = i(grassi_g)

    await db.commit()
    return RedirectResponse(url=f"/pt/clienti/{cid}", status_code=303)


@router.post("/{cid}/delete")
async def delete_cliente(cid: int, db: AsyncSession = Depends(get_db)):
    cliente = await db.get(Cliente, cid)
    if cliente:
        await db.delete(cliente)
        await db.commit()
    return RedirectResponse(url="/pt/clienti/", status_code=303)
