"""
Router Nutrizione – piano alimentare, catalogo alimenti, ricette, statistiche.

Registro pasti:
  GET  /nutrition/                 Vista giornaliera (pasti + totali vs target periodizzati)
  POST /nutrition/add              Alimento manuale
  POST /nutrition/ai-add           Stima macros via AI e salva
  POST /nutrition/add-from-food    Da catalogo (food_id + grammi)
  POST /nutrition/add-from-recipe  Da ricetta (recipe_id + porzioni)
  POST /nutrition/{id}/delete      Elimina voce
  POST /nutrition/targets          Override target manuali

Catalogo alimenti:
  GET  /nutrition/foods            Lista + ricerca
  POST /nutrition/foods/save       Crea/aggiorna alimento (id opzionale)
  POST /nutrition/foods/{id}/delete
  POST /nutrition/foods/ai-estimate  Stima valori 100g via AI (JSON)

Ricette:
  GET  /nutrition/recipes          Lista ricette
  POST /nutrition/recipes/save     Crea/aggiorna ricetta (nome, porzioni)
  GET  /nutrition/recipes/{id}     Dettaglio + ingredienti
  POST /nutrition/recipes/{id}/items/add
  POST /nutrition/recipes/{id}/items/{iid}/delete
  POST /nutrition/recipes/{id}/delete

Statistiche:
  GET  /nutrition/stats            Trend kcal/macros/peso + aderenza
"""

import json
import logging
from datetime import date, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, Form, Request, status
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models.daily_log import DailyLog
from app.models.food import FOOD_CATEGORIES, Food, Recipe, RecipeItem
from app.models.meal import MEAL_TYPES, MealEntry
from app.models.user import User
from app.routers.deps import get_current_user
from app.services import nutrition as nutrition_svc

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/nutrition", tags=["Nutrizione"])
templates = Jinja2Templates(directory="app/templates")


def _day_totals(entries: list[MealEntry]) -> dict:
    def _sum_opt(key: str) -> float | None:
        vals = [getattr(e, key) for e in entries if getattr(e, key) is not None]
        return round(sum(vals), 1) if vals else None
    return {
        "kcal":      round(sum(e.kcal for e in entries)),
        "protein_g": round(sum(e.protein_g for e in entries)),
        "carbs_g":   round(sum(e.carbs_g for e in entries)),
        "fat_g":     round(sum(e.fat_g for e in entries)),
        "sugars_g":  _sum_opt("sugars_g"),
        "sat_fat_g": _sum_opt("sat_fat_g"),
        "fiber_g":   _sum_opt("fiber_g"),
        "salt_g":    _sum_opt("salt_g"),
    }


# ══════════════════════════════════════════════════════════════════════════════
# Registro pasti
# ══════════════════════════════════════════════════════════════════════════════

@router.get("/", response_class=HTMLResponse, name="nutrition_index")
async def nutrition_index(
    request: Request,
    entry_date: Optional[str] = None,
    error: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HTMLResponse:
    today = date.today()
    try:
        selected = date.fromisoformat(entry_date) if entry_date else today
    except ValueError:
        selected = today

    res = await db.execute(
        select(MealEntry)
        .where(MealEntry.user_id == current_user.id, MealEntry.date == selected)
        .order_by(MealEntry.id)
    )
    entries = list(res.scalars().all())

    by_meal: dict[str, list[MealEntry]] = {mt: [] for mt, _ in MEAL_TYPES}
    for e in entries:
        by_meal.setdefault(e.meal_type, []).append(e)

    targets = await nutrition_svc.get_daily_targets(db, current_user, selected)
    totals = _day_totals(entries)

    # Catalogo per quick-select
    r_foods = await db.execute(
        select(Food).where(Food.user_id == current_user.id).order_by(Food.name)
    )
    foods = list(r_foods.scalars().all())
    r_recipes = await db.execute(
        select(Recipe)
        .where(Recipe.user_id == current_user.id)
        .options(selectinload(Recipe.items).selectinload(RecipeItem.food))
        .order_by(Recipe.name)
    )
    recipes = list(r_recipes.scalars().all())

    return templates.TemplateResponse(
        "nutrition/index.html",
        {
            "request": request, "user": current_user,
            "today": today, "selected_date": selected,
            "by_meal": by_meal, "meal_types": MEAL_TYPES,
            "totals": totals, "targets": targets,
            "foods": foods, "recipes": recipes,
            "error": error,
        },
    )


@router.post("/add", name="nutrition_add")
async def nutrition_add(
    entry_date: date = Form(...),
    meal_type: str = Form("altro"),
    description: str = Form(...),
    quantity_g: float | None = Form(None),
    kcal: float = Form(...),
    protein_g: float = Form(0),
    carbs_g: float = Form(0),
    sugars_g: float | None = Form(None),
    fat_g: float = Form(0),
    sat_fat_g: float | None = Form(None),
    fiber_g: float | None = Form(None),
    salt_g: float | None = Form(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RedirectResponse:
    db.add(MealEntry(
        user_id=current_user.id, date=entry_date, meal_type=meal_type,
        description=description.strip()[:500], quantity_g=quantity_g,
        kcal=kcal, protein_g=protein_g, carbs_g=carbs_g, sugars_g=sugars_g,
        fat_g=fat_g, sat_fat_g=sat_fat_g, fiber_g=fiber_g, salt_g=salt_g,
        ai_estimated=False,
    ))
    await db.commit()
    return RedirectResponse(
        f"/nutrition/?entry_date={entry_date.isoformat()}",
        status_code=status.HTTP_303_SEE_OTHER,
    )


@router.post("/ai-add", name="nutrition_ai_add")
async def nutrition_ai_add(
    entry_date: date = Form(...),
    meal_type: str = Form("altro"),
    description: str = Form(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RedirectResponse:
    redirect_base = f"/nutrition/?entry_date={entry_date.isoformat()}"
    try:
        items = await nutrition_svc.estimate_meal_macros(description)
    except Exception:
        logger.exception("Stima AI pasto fallita")
        return RedirectResponse(
            redirect_base + "&error=Stima+AI+non+riuscita.+Riprova+o+inserisci+manualmente.",
            status_code=status.HTTP_303_SEE_OTHER,
        )

    for it in items:
        db.add(MealEntry(
            user_id=current_user.id, date=entry_date, meal_type=meal_type,
            ai_estimated=True, **it,
        ))
    await db.commit()
    return RedirectResponse(redirect_base, status_code=status.HTTP_303_SEE_OTHER)


@router.post("/add-from-food", name="nutrition_add_from_food")
async def nutrition_add_from_food(
    entry_date: date = Form(...),
    meal_type: str = Form("altro"),
    food_id: int = Form(...),
    grams: float = Form(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RedirectResponse:
    res = await db.execute(
        select(Food).where(Food.id == food_id, Food.user_id == current_user.id)
    )
    food = res.scalar_one_or_none()
    redirect = f"/nutrition/?entry_date={entry_date.isoformat()}"
    if not food or grams <= 0:
        return RedirectResponse(
            redirect + "&error=Alimento+non+trovato.", status_code=status.HTTP_303_SEE_OTHER
        )
    m = food.macros_for(grams)
    db.add(MealEntry(
        user_id=current_user.id, date=entry_date, meal_type=meal_type,
        description=food.name, quantity_g=grams, food_id=food.id,
        kcal=m["kcal"], protein_g=m["protein_g"], carbs_g=m["carbs_g"],
        sugars_g=m["sugars_g"], fat_g=m["fat_g"], sat_fat_g=m["sat_fat_g"],
        fiber_g=m["fiber_g"], salt_g=m["salt_g"],
    ))
    await db.commit()
    return RedirectResponse(redirect, status_code=status.HTTP_303_SEE_OTHER)


@router.post("/add-from-recipe", name="nutrition_add_from_recipe")
async def nutrition_add_from_recipe(
    entry_date: date = Form(...),
    meal_type: str = Form("altro"),
    recipe_id: int = Form(...),
    servings_qty: float = Form(1),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RedirectResponse:
    res = await db.execute(
        select(Recipe)
        .where(Recipe.id == recipe_id, Recipe.user_id == current_user.id)
        .options(selectinload(Recipe.items).selectinload(RecipeItem.food))
    )
    recipe = res.scalar_one_or_none()
    redirect = f"/nutrition/?entry_date={entry_date.isoformat()}"
    if not recipe or servings_qty <= 0:
        return RedirectResponse(
            redirect + "&error=Ricetta+non+trovata.", status_code=status.HTTP_303_SEE_OTHER
        )
    ps = recipe.per_serving()
    q = servings_qty
    def _mul(v): return round(v * q, 1) if v is not None else None
    db.add(MealEntry(
        user_id=current_user.id, date=entry_date, meal_type=meal_type,
        description=f"{recipe.name} ({q:g} porz.)", recipe_id=recipe.id,
        kcal=_mul(ps["kcal"]) or 0, protein_g=_mul(ps["protein_g"]) or 0,
        carbs_g=_mul(ps["carbs_g"]) or 0, sugars_g=_mul(ps["sugars_g"]),
        fat_g=_mul(ps["fat_g"]) or 0, sat_fat_g=_mul(ps["sat_fat_g"]),
        fiber_g=_mul(ps["fiber_g"]), salt_g=_mul(ps["salt_g"]),
    ))
    await db.commit()
    return RedirectResponse(redirect, status_code=status.HTTP_303_SEE_OTHER)


@router.post("/{entry_id}/delete", name="nutrition_delete")
async def nutrition_delete(
    entry_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RedirectResponse:
    res = await db.execute(
        select(MealEntry).where(
            MealEntry.id == entry_id, MealEntry.user_id == current_user.id
        )
    )
    entry = res.scalar_one_or_none()
    target = "/nutrition/"
    if entry:
        target += f"?entry_date={entry.date.isoformat()}"
        await db.delete(entry)
        await db.commit()
    return RedirectResponse(target, status_code=status.HTTP_303_SEE_OTHER)


@router.post("/targets", name="nutrition_targets")
async def nutrition_targets(
    target_kcal: int | None = Form(None),
    target_protein_g: int | None = Form(None),
    target_carbs_g: int | None = Form(None),
    target_fat_g: int | None = Form(None),
    height_cm: int | None = Form(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RedirectResponse:
    current_user.target_kcal = target_kcal
    current_user.target_protein_g = target_protein_g
    current_user.target_carbs_g = target_carbs_g
    current_user.target_fat_g = target_fat_g
    if height_cm:
        current_user.height_cm = height_cm
    await db.commit()
    return RedirectResponse("/nutrition/", status_code=status.HTTP_303_SEE_OTHER)


# ══════════════════════════════════════════════════════════════════════════════
# Catalogo alimenti
# ══════════════════════════════════════════════════════════════════════════════

@router.get("/foods", response_class=HTMLResponse, name="nutrition_foods")
async def foods_list(
    request: Request,
    q: str = "",
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HTMLResponse:
    stmt = select(Food).where(Food.user_id == current_user.id)
    if q.strip():
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Food.name.ilike(like), Food.brand.ilike(like)))
    stmt = stmt.order_by(Food.category, Food.name)
    res = await db.execute(stmt)
    foods = list(res.scalars().all())

    return templates.TemplateResponse(
        "nutrition/foods.html",
        {
            "request": request, "user": current_user,
            "foods": foods, "q": q, "categories": FOOD_CATEGORIES,
        },
    )


@router.post("/foods/save", name="nutrition_food_save")
async def food_save(
    food_id: int | None = Form(None),
    name: str = Form(...),
    brand: str = Form(""),
    category: str = Form("altro"),
    kcal_100: float = Form(...),
    protein_100: float = Form(0),
    carbs_100: float = Form(0),
    sugars_100: float | None = Form(None),
    fat_100: float = Form(0),
    sat_fat_100: float | None = Form(None),
    fiber_100: float | None = Form(None),
    salt_100: float | None = Form(None),
    ai_estimated: str = Form(""),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RedirectResponse:
    food = None
    if food_id:
        res = await db.execute(
            select(Food).where(Food.id == food_id, Food.user_id == current_user.id)
        )
        food = res.scalar_one_or_none()
    if food is None:
        food = Food(user_id=current_user.id)
        db.add(food)

    food.name = name.strip()[:200]
    food.brand = brand.strip()[:100] or None
    food.category = category
    food.kcal_100 = kcal_100
    food.protein_100 = protein_100
    food.carbs_100 = carbs_100
    food.sugars_100 = sugars_100
    food.fat_100 = fat_100
    food.sat_fat_100 = sat_fat_100
    food.fiber_100 = fiber_100
    food.salt_100 = salt_100
    food.ai_estimated = ai_estimated == "on"

    await db.commit()
    return RedirectResponse("/nutrition/foods", status_code=status.HTTP_303_SEE_OTHER)


@router.post("/foods/{food_id}/delete", name="nutrition_food_delete")
async def food_delete(
    food_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RedirectResponse:
    res = await db.execute(
        select(Food).where(Food.id == food_id, Food.user_id == current_user.id)
    )
    food = res.scalar_one_or_none()
    if food:
        await db.delete(food)
        await db.commit()
    return RedirectResponse("/nutrition/foods", status_code=status.HTTP_303_SEE_OTHER)


@router.post("/foods/ai-estimate", name="nutrition_food_ai_estimate")
async def food_ai_estimate(
    name: str = Form(...),
    brand: str = Form(""),
    current_user: User = Depends(get_current_user),
) -> JSONResponse:
    """Stima i valori per 100g via AI. Ritorna JSON per compilare il form."""
    try:
        values = await nutrition_svc.estimate_food_values(name, brand)
        return JSONResponse({"ok": True, "values": values})
    except Exception as e:
        logger.exception("Stima AI alimento fallita")
        return JSONResponse({"ok": False, "error": str(e)}, status_code=502)


# ══════════════════════════════════════════════════════════════════════════════
# Ricette
# ══════════════════════════════════════════════════════════════════════════════

@router.get("/recipes", response_class=HTMLResponse, name="nutrition_recipes")
async def recipes_list(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HTMLResponse:
    res = await db.execute(
        select(Recipe)
        .where(Recipe.user_id == current_user.id)
        .options(selectinload(Recipe.items).selectinload(RecipeItem.food))
        .order_by(Recipe.name)
    )
    recipes = list(res.scalars().all())
    return templates.TemplateResponse(
        "nutrition/recipes.html",
        {"request": request, "user": current_user, "recipes": recipes},
    )


@router.post("/recipes/save", name="nutrition_recipe_save")
async def recipe_save(
    recipe_id: int | None = Form(None),
    name: str = Form(...),
    description: str = Form(""),
    servings: float = Form(1),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RedirectResponse:
    recipe = None
    if recipe_id:
        res = await db.execute(
            select(Recipe).where(Recipe.id == recipe_id, Recipe.user_id == current_user.id)
        )
        recipe = res.scalar_one_or_none()
    if recipe is None:
        recipe = Recipe(user_id=current_user.id)
        db.add(recipe)

    recipe.name = name.strip()[:200]
    recipe.description = description.strip() or None
    recipe.servings = max(servings, 0.5)
    await db.commit()
    await db.refresh(recipe)
    return RedirectResponse(
        f"/nutrition/recipes/{recipe.id}", status_code=status.HTTP_303_SEE_OTHER
    )


@router.get("/recipes/{recipe_id}", response_class=HTMLResponse, name="nutrition_recipe_detail")
async def recipe_detail(
    recipe_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HTMLResponse:
    res = await db.execute(
        select(Recipe)
        .where(Recipe.id == recipe_id, Recipe.user_id == current_user.id)
        .options(selectinload(Recipe.items).selectinload(RecipeItem.food))
    )
    recipe = res.scalar_one_or_none()
    if recipe is None:
        return RedirectResponse("/nutrition/recipes", status_code=status.HTTP_303_SEE_OTHER)

    r_foods = await db.execute(
        select(Food).where(Food.user_id == current_user.id).order_by(Food.name)
    )
    foods = list(r_foods.scalars().all())

    return templates.TemplateResponse(
        "nutrition/recipe_detail.html",
        {
            "request": request, "user": current_user,
            "recipe": recipe, "foods": foods,
            "totals": recipe.totals(), "per_serving": recipe.per_serving(),
        },
    )


@router.post("/recipes/{recipe_id}/items/add", name="nutrition_recipe_item_add")
async def recipe_item_add(
    recipe_id: int,
    food_id: int = Form(...),
    quantity_g: float = Form(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RedirectResponse:
    res = await db.execute(
        select(Recipe).where(Recipe.id == recipe_id, Recipe.user_id == current_user.id)
    )
    recipe = res.scalar_one_or_none()
    r_food = await db.execute(
        select(Food).where(Food.id == food_id, Food.user_id == current_user.id)
    )
    food = r_food.scalar_one_or_none()
    if recipe and food and quantity_g > 0:
        db.add(RecipeItem(recipe_id=recipe.id, food_id=food.id, quantity_g=quantity_g))
        await db.commit()
    return RedirectResponse(
        f"/nutrition/recipes/{recipe_id}", status_code=status.HTTP_303_SEE_OTHER
    )


@router.post("/recipes/{recipe_id}/items/{item_id}/delete", name="nutrition_recipe_item_delete")
async def recipe_item_delete(
    recipe_id: int,
    item_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RedirectResponse:
    res = await db.execute(
        select(RecipeItem)
        .join(Recipe, Recipe.id == RecipeItem.recipe_id)
        .where(
            RecipeItem.id == item_id,
            RecipeItem.recipe_id == recipe_id,
            Recipe.user_id == current_user.id,
        )
    )
    item = res.scalar_one_or_none()
    if item:
        await db.delete(item)
        await db.commit()
    return RedirectResponse(
        f"/nutrition/recipes/{recipe_id}", status_code=status.HTTP_303_SEE_OTHER
    )


@router.post("/recipes/{recipe_id}/delete", name="nutrition_recipe_delete")
async def recipe_delete(
    recipe_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RedirectResponse:
    res = await db.execute(
        select(Recipe).where(Recipe.id == recipe_id, Recipe.user_id == current_user.id)
    )
    recipe = res.scalar_one_or_none()
    if recipe:
        await db.delete(recipe)
        await db.commit()
    return RedirectResponse("/nutrition/recipes", status_code=status.HTTP_303_SEE_OTHER)


# ══════════════════════════════════════════════════════════════════════════════
# Statistiche
# ══════════════════════════════════════════════════════════════════════════════

@router.get("/stats", response_class=HTMLResponse, name="nutrition_stats")
async def nutrition_stats(
    request: Request,
    days: int = 30,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HTMLResponse:
    days = min(max(days, 7), 180)
    today = date.today()
    since = today - timedelta(days=days - 1)

    res = await db.execute(
        select(
            MealEntry.date,
            func.sum(MealEntry.kcal),
            func.sum(MealEntry.protein_g),
            func.sum(MealEntry.carbs_g),
            func.sum(MealEntry.fat_g),
            func.sum(MealEntry.fiber_g),
        )
        .where(MealEntry.user_id == current_user.id, MealEntry.date >= since)
        .group_by(MealEntry.date)
        .order_by(MealEntry.date)
    )
    rows = res.all()

    res_w = await db.execute(
        select(DailyLog.date, DailyLog.body_weight)
        .where(
            DailyLog.user_id == current_user.id,
            DailyLog.date >= since,
            DailyLog.body_weight.is_not(None),
        )
        .order_by(DailyLog.date)
    )
    weight_rows = res_w.all()

    targets = await nutrition_svc.get_daily_targets(db, current_user, today)

    n_days = len(rows)
    avg = {
        "kcal":      round(sum(r[1] for r in rows) / n_days) if n_days else 0,
        "protein_g": round(sum(r[2] for r in rows) / n_days) if n_days else 0,
        "carbs_g":   round(sum(r[3] for r in rows) / n_days) if n_days else 0,
        "fat_g":     round(sum(r[4] for r in rows) / n_days) if n_days else 0,
        "fiber_g":   round(sum(r[5] or 0 for r in rows) / n_days) if n_days else 0,
    }
    adherence = None
    if targets["kcal"] and n_days:
        t = targets["kcal"]
        ok = sum(1 for r in rows if 0.9 * t <= r[1] <= 1.1 * t)
        adherence = round(ok / n_days * 100)

    chart = {
        "dates":   [r[0].isoformat() for r in rows],
        "kcal":    [round(r[1]) for r in rows],
        "protein": [round(r[2]) for r in rows],
        "carbs":   [round(r[3]) for r in rows],
        "fat":     [round(r[4]) for r in rows],
        "w_dates": [r[0].isoformat() for r in weight_rows],
        "weight":  [r[1] for r in weight_rows],
        "target_kcal": targets["kcal"],
    }

    return templates.TemplateResponse(
        "nutrition/stats.html",
        {
            "request": request, "user": current_user,
            "days": days, "n_days": n_days,
            "avg": avg, "targets": targets, "adherence": adherence,
            "chart_json": json.dumps(chart),
        },
    )
