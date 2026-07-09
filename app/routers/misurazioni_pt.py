from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from fastapi.templating import Jinja2Templates

from app.database import get_db
from app.models.cliente import Cliente
from app.models.misurazione import Misurazione
from app.routers.deps import get_current_user

templates = Jinja2Templates(directory="app/templates")

router = APIRouter(prefix="/pt/misurazioni", tags=["PT - Misurazioni"])


@router.get("/{cid}", response_class=HTMLResponse)
async def list_misurazioni(cid: int, request: Request, db: AsyncSession = Depends(get_db)):
    user = await get_current_user(request, db)
    cliente = await db.get(Cliente, cid)
    if not cliente:
        return RedirectResponse(url="/pt/clienti/")

    result = await db.execute(
        select(Misurazione)
        .where(Misurazione.cliente_id == cid)
        .order_by(Misurazione.data.desc())
    )
    misurazioni = result.scalars().all()
    return templates.TemplateResponse("pt/misurazioni/list.html", {
        "request": request, "user": user,
        "cliente": cliente, "misurazioni": misurazioni,
    })


@router.get("/{cid}/new", response_class=HTMLResponse)
async def new_misurazione(cid: int, request: Request, db: AsyncSession = Depends(get_db)):
    user = await get_current_user(request, db)
    cliente = await db.get(Cliente, cid)
    if not cliente:
        return RedirectResponse(url="/pt/clienti/")
    return templates.TemplateResponse("pt/misurazioni/form.html", {
        "request": request, "user": user,
        "cliente": cliente, "misurazione": None,
    })


@router.post("/{cid}/new")
async def create_misurazione(
    cid: int,
    db: AsyncSession = Depends(get_db),
    data: str = Form(...),
    peso_kg: str = Form(""),
    altezza_cm: str = Form(""),
    perc_grasso: str = Form(""),
    massa_magra_kg: str = Form(""),
    massa_grassa_kg: str = Form(""),
    acqua_perc: str = Form(""),
    kcal_giornaliere: str = Form(""),
    proteine_g: str = Form(""),
    carboidrati_g: str = Form(""),
    grassi_g: str = Form(""),
    pressione_sistolica: str = Form(""),
    pressione_diastolica: str = Form(""),
    frequenza_cardiaca: str = Form(""),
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
    note: str = Form(""),
):
    def f(v: str): return float(v) if v.strip() else None
    def i(v: str): return int(v) if v.strip() else None

    alt = f(altezza_cm)
    pes = f(peso_kg)
    bmi = round(pes / (alt / 100) ** 2, 1) if pes and alt else None

    m = Misurazione(
        cliente_id=cid, data=data,
        peso_kg=pes, bmi=bmi,
        perc_grasso=f(perc_grasso), massa_magra_kg=f(massa_magra_kg),
        massa_grassa_kg=f(massa_grassa_kg), acqua_perc=f(acqua_perc),
        kcal_giornaliere=i(kcal_giornaliere), proteine_g=i(proteine_g),
        carboidrati_g=i(carboidrati_g), grassi_g=i(grassi_g),
        pressione_sistolica=i(pressione_sistolica), pressione_diastolica=i(pressione_diastolica),
        frequenza_cardiaca=i(frequenza_cardiaca),
        vita_cm=f(vita_cm), fianchi_cm=f(fianchi_cm), torace_cm=f(torace_cm),
        spalle_cm=f(spalle_cm), braccio_dx_cm=f(braccio_dx_cm), braccio_sx_cm=f(braccio_sx_cm),
        coscia_dx_cm=f(coscia_dx_cm), coscia_sx_cm=f(coscia_sx_cm),
        polpaccio_dx_cm=f(polpaccio_dx_cm), polpaccio_sx_cm=f(polpaccio_sx_cm),
        note=note or None,
    )
    db.add(m)
    await db.commit()
    return RedirectResponse(url=f"/pt/misurazioni/{cid}", status_code=303)


@router.get("/{cid}/edit/{mid}", response_class=HTMLResponse)
async def edit_misurazione(cid: int, mid: int, request: Request, db: AsyncSession = Depends(get_db)):
    user = await get_current_user(request, db)
    cliente = await db.get(Cliente, cid)
    misurazione = await db.get(Misurazione, mid)
    if not cliente or not misurazione:
        return RedirectResponse(url=f"/pt/misurazioni/{cid}")
    return templates.TemplateResponse("pt/misurazioni/form.html", {
        "request": request, "user": user,
        "cliente": cliente, "misurazione": misurazione,
    })


@router.post("/{cid}/edit/{mid}")
async def update_misurazione(
    cid: int, mid: int,
    db: AsyncSession = Depends(get_db),
    data: str = Form(...),
    peso_kg: str = Form(""),
    altezza_cm: str = Form(""),
    perc_grasso: str = Form(""),
    massa_magra_kg: str = Form(""),
    massa_grassa_kg: str = Form(""),
    acqua_perc: str = Form(""),
    kcal_giornaliere: str = Form(""),
    proteine_g: str = Form(""),
    carboidrati_g: str = Form(""),
    grassi_g: str = Form(""),
    pressione_sistolica: str = Form(""),
    pressione_diastolica: str = Form(""),
    frequenza_cardiaca: str = Form(""),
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
    note: str = Form(""),
):
    def f(v: str): return float(v) if v.strip() else None
    def i(v: str): return int(v) if v.strip() else None

    m = await db.get(Misurazione, mid)
    if not m:
        return RedirectResponse(url=f"/pt/misurazioni/{cid}")

    alt = f(altezza_cm)
    pes = f(peso_kg)

    m.data = data
    m.peso_kg = pes
    m.bmi = round(pes / (alt / 100) ** 2, 1) if pes and alt else None
    m.perc_grasso = f(perc_grasso)
    m.massa_magra_kg = f(massa_magra_kg)
    m.massa_grassa_kg = f(massa_grassa_kg)
    m.acqua_perc = f(acqua_perc)
    m.kcal_giornaliere = i(kcal_giornaliere)
    m.proteine_g = i(proteine_g)
    m.carboidrati_g = i(carboidrati_g)
    m.grassi_g = i(grassi_g)
    m.pressione_sistolica = i(pressione_sistolica)
    m.pressione_diastolica = i(pressione_diastolica)
    m.frequenza_cardiaca = i(frequenza_cardiaca)
    m.vita_cm = f(vita_cm)
    m.fianchi_cm = f(fianchi_cm)
    m.torace_cm = f(torace_cm)
    m.spalle_cm = f(spalle_cm)
    m.braccio_dx_cm = f(braccio_dx_cm)
    m.braccio_sx_cm = f(braccio_sx_cm)
    m.coscia_dx_cm = f(coscia_dx_cm)
    m.coscia_sx_cm = f(coscia_sx_cm)
    m.polpaccio_dx_cm = f(polpaccio_dx_cm)
    m.polpaccio_sx_cm = f(polpaccio_sx_cm)
    m.note = note or None

    await db.commit()
    return RedirectResponse(url=f"/pt/misurazioni/{cid}", status_code=303)


@router.post("/{cid}/delete/{mid}")
async def delete_misurazione(cid: int, mid: int, db: AsyncSession = Depends(get_db)):
    m = await db.get(Misurazione, mid)
    if m:
        await db.delete(m)
        await db.commit()
    return RedirectResponse(url=f"/pt/misurazioni/{cid}", status_code=303)


@router.get("/{cid}/json")
async def misurazioni_json(cid: int, db: AsyncSession = Depends(get_db)):
    """Endpoint JSON per grafici Plotly."""
    result = await db.execute(
        select(Misurazione)
        .where(Misurazione.cliente_id == cid)
        .order_by(Misurazione.data)
    )
    rows = result.scalars().all()
    return JSONResponse([
        {
            "data": r.data, "peso_kg": r.peso_kg, "bmi": r.bmi,
            "perc_grasso": r.perc_grasso, "massa_magra_kg": r.massa_magra_kg,
            "pressione_sistolica": r.pressione_sistolica,
            "pressione_diastolica": r.pressione_diastolica,
            "frequenza_cardiaca": r.frequenza_cardiaca,
        }
        for r in rows
    ])
