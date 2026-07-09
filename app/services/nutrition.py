"""
Motore nutrizionale periodizzato.

Target giornalieri = f(atleta, obiettivo, carico di allenamento del giorno):

1. BMR (Mifflin-St Jeor) da peso/altezza/età/sesso.
2. Fabbisogno base = BMR × fattore NEAT (vita quotidiana, SENZA allenamento
   strutturato — l'allenamento viene aggiunto esplicitamente al punto 3).
3. + kcal allenamento del giorno: attività reali registrate (Garmin) se
   presenti, altrimenti stima dalle sessioni pianificate del piano attivo
   (TSS o durata).
4. Aggiustamento obiettivo (deficit/surplus) sul totale.
5. Macros periodizzati: proteine fisse g/kg per obiettivo; carboidrati
   scalati sul carico del giorno (g/kg — linee guida sport nutrition);
   grassi = resto, con minimo 0.6 g/kg.

Override manuali sull'utente (target_kcal, target_*_g) hanno sempre precedenza.
"""

import json
import logging
from datetime import date
from typing import Any, Optional

import anthropic
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.activity import Activity
from app.models.daily_log import DailyLog
from app.models.training_plan import PlannedWorkout, TrainingPlan
from app.models.user import User

logger = logging.getLogger(__name__)

# Fattori NEAT: SOLO vita quotidiana (lavoro, spostamenti), senza sport.
# Più bassi dei classici fattori TDEE proprio perché lo sport è additivo.
_NEAT_FACTORS = {
    "sedentario":   1.25,
    "leggero":      1.35,
    "moderato":     1.45,
    "attivo":       1.50,
    "molto_attivo": 1.60,
}

# Aggiustamenti per obiettivo: (delta_kcal_pct, protein_g_per_kg)
_GOAL_NUTRITION = {
    "dimagrimento":     (-0.20, 2.0),
    "ricomposizione":   ( 0.00, 2.2),
    "tonificazione":    (-0.05, 1.8),
    "massa_muscolare":  (+0.12, 1.8),
    "ironman_full":     (+0.05, 1.6),
    "ironman_70.3":     (+0.05, 1.6),
    "olympic_triathlon":(+0.03, 1.6),
    "sprint_triathlon": (+0.03, 1.6),
    "marathon":         (+0.05, 1.6),
    "half_marathon":    (+0.03, 1.6),
    "granfondo":        (+0.03, 1.5),
    "corsa":            ( 0.00, 1.5),
    "ciclismo":         ( 0.00, 1.5),
    "nuoto":            ( 0.00, 1.5),
    "forza_generale":   (+0.05, 1.8),
    "atletismo":        (+0.05, 1.7),
    "calisthenics":     ( 0.00, 1.8),
    "_default":         ( 0.00, 1.4),
}

# Carboidrati periodizzati per carico giornaliero (g per kg peso corporeo).
# Soglie in kcal di allenamento del giorno. Linee guida: Burke et al.
_CARB_PERIODIZATION = [
    (0,    3.0, "riposo"),          # nessun allenamento
    (300,  4.5, "carico leggero"),  # < ~45min facili
    (600,  6.0, "carico medio"),    # ~1h qualità
    (1000, 8.0, "carico alto"),     # ~1.5-2h
    (1600, 10.0, "carico molto alto"),  # lunghi/gara
]

_MIN_FAT_G_PER_KG = 0.6

_MEAL_JSON_SCHEMA = """[
  {
    "descrizione": "string – nome alimento/piatto come indicato dall'utente",
    "quantita_g": number | null,
    "kcal": number,
    "proteine_g": number,
    "carboidrati_g": number,
    "zuccheri_g": number | null,
    "grassi_g": number,
    "saturi_g": number | null,
    "fibre_g": number | null,
    "sale_g": number | null
  }
]"""

_FOOD_JSON_SCHEMA = """{
  "kcal_100": number,
  "protein_100": number,
  "carbs_100": number,
  "sugars_100": number | null,
  "fat_100": number,
  "sat_fat_100": number | null,
  "fiber_100": number | null,
  "salt_100": number | null
}"""


# ── Stima kcal allenamento ────────────────────────────────────────────────────

def _estimate_workout_kcal(w: PlannedWorkout, weight_kg: float) -> float:
    """Stima kcal di una sessione pianificata: da TSS se presente, altrimenti durata."""
    if w.sport == "REST":
        return 0.0
    if w.target_tss:
        # ~1 kcal per TSS per 10kg di peso: 100 TSS ≈ 750 kcal per 75kg
        return w.target_tss * weight_kg / 10.0
    if w.target_duration_min:
        # intensità media ~8 kcal/min per 75kg, scalata sul peso
        return w.target_duration_min * 8.0 * (weight_kg / 75.0)
    return 0.0


def _carb_level(training_kcal: float) -> tuple[float, str]:
    """Ritorna (g_carbo_per_kg, etichetta carico) per le kcal di allenamento."""
    g_per_kg, label = _CARB_PERIODIZATION[0][1], _CARB_PERIODIZATION[0][2]
    for threshold, g, lbl in _CARB_PERIODIZATION:
        if training_kcal >= threshold:
            g_per_kg, label = g, lbl
    return g_per_kg, label


# ── Calcolo target ────────────────────────────────────────────────────────────

def compute_targets(
    user: User,
    weight_kg: float | None,
    training_kcal: float = 0.0,
    training_source: str | None = None,
) -> dict[str, Any]:
    """
    Target nutrizionali del giorno.

    Ritorna: bmr, tdee_base, training_kcal, training_source, load_label,
    kcal, protein_g, carbs_g, fat_g, fiber_g, salt_g_max,
    source ('auto'/'override'/'incomplete'), missing.
    """
    missing: list[str] = []
    if not weight_kg:
        missing.append("peso (check-in diario)")
    if not user.height_cm:
        missing.append("altezza (profilo)")
    if not user.date_of_birth:
        missing.append("data di nascita (profilo)")

    result: dict[str, Any] = {
        "bmr": None, "tdee_base": None,
        "training_kcal": round(training_kcal),
        "training_source": training_source,
        "load_label": None,
        "kcal": user.target_kcal,
        "protein_g": user.target_protein_g,
        "carbs_g": user.target_carbs_g,
        "fat_g": user.target_fat_g,
        "fiber_g": 30,       # raccomandazione generale
        "salt_g_max": 5,     # limite OMS
        "source": "incomplete",
        "missing": missing,
    }

    goal = user.goal_event_type.value if user.goal_event_type else "_default"
    delta_pct, prot_per_kg = _GOAL_NUTRITION.get(goal, _GOAL_NUTRITION["_default"])

    if not missing:
        age = (date.today() - user.date_of_birth).days // 365
        bmr = 10 * weight_kg + 6.25 * user.height_cm - 5 * age
        bmr += 5 if (user.gender and user.gender.value == "male") else -161

        neat = _NEAT_FACTORS.get(user.lifestyle or "moderato", 1.45)
        tdee_base = bmr * neat
        kcal = (tdee_base + training_kcal) * (1 + delta_pct)

        protein_g = prot_per_kg * weight_kg

        carb_per_kg, load_label = _carb_level(training_kcal)
        carbs_g = carb_per_kg * weight_kg

        # Grassi = resto, con pavimento fisiologico
        fat_g = (kcal - protein_g * 4 - carbs_g * 4) / 9
        min_fat = _MIN_FAT_G_PER_KG * weight_kg
        if fat_g < min_fat:
            fat_g = min_fat
            # Ricalcola carbo per far quadrare le kcal
            carbs_g = max(0, (kcal - protein_g * 4 - fat_g * 9) / 4)

        result.update(
            bmr=round(bmr), tdee_base=round(tdee_base),
            load_label=load_label, source="auto",
            kcal=round(kcal), protein_g=round(protein_g),
            carbs_g=round(carbs_g), fat_g=round(fat_g),
        )

    # Override manuali
    overrides = {
        "kcal": user.target_kcal,
        "protein_g": user.target_protein_g,
        "carbs_g": user.target_carbs_g,
        "fat_g": user.target_fat_g,
    }
    if any(v is not None for v in overrides.values()):
        for k, v in overrides.items():
            if v is not None:
                result[k] = v
        result["source"] = "override" if result["source"] != "incomplete" else "override_partial"

    return result


async def get_daily_targets(
    db: AsyncSession, user: User, day: Optional[date] = None
) -> dict[str, Any]:
    """
    Helper centralizzato: raccoglie peso, allenamento del giorno
    (attività reali > sessioni pianificate) e calcola i target.
    """
    day = day or date.today()

    # Peso più recente
    r_w = await db.execute(
        select(DailyLog.body_weight)
        .where(DailyLog.user_id == user.id, DailyLog.body_weight.is_not(None))
        .order_by(DailyLog.date.desc())
        .limit(1)
    )
    weight = r_w.scalar_one_or_none()

    training_kcal = 0.0
    training_source: str | None = None

    # 1) Attività reali del giorno con calorie
    r_act = await db.execute(
        select(
            func.coalesce(func.sum(Activity.calories), 0),
            func.count(Activity.id),
        ).where(Activity.user_id == user.id, Activity.date == day)
    )
    act_kcal, act_count = r_act.one()
    if act_kcal:
        training_kcal = float(act_kcal)
        training_source = "attività"
    elif act_count == 0 and weight:
        # 2) Sessioni pianificate del giorno dal piano attivo
        r_plan = await db.execute(
            select(TrainingPlan)
            .where(TrainingPlan.user_id == user.id, TrainingPlan.is_active == True)  # noqa: E712
            .order_by(TrainingPlan.created_at.desc())
            .limit(1)
        )
        plan = r_plan.scalar_one_or_none()
        if plan and plan.start_date:
            elapsed = (day - plan.start_date).days
            if 0 <= elapsed < plan.total_weeks * 7:
                week, dow = elapsed // 7 + 1, elapsed % 7 + 1
                r_pw = await db.execute(
                    select(PlannedWorkout).where(
                        PlannedWorkout.plan_id == plan.id,
                        PlannedWorkout.week_number == week,
                        PlannedWorkout.day_number == dow,
                    )
                )
                sessions = list(r_pw.scalars().all())
                planned = sum(_estimate_workout_kcal(w, weight) for w in sessions)
                if planned:
                    training_kcal = planned
                    training_source = "piano"

    return compute_targets(user, weight, training_kcal, training_source)


# ── Stime AI ──────────────────────────────────────────────────────────────────

def _parse_ai_json(text: str) -> Any:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("```")[1]
        if text.startswith("json"):
            text = text[4:]
    return json.loads(text.strip())


async def estimate_meal_macros(description: str) -> list[dict[str, Any]]:
    """Stima kcal e macros completi da descrizione libera del pasto via Claude."""
    client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)

    prompt = f"""Sei un nutrizionista. Analizza questa descrizione di un pasto e stima
i valori nutrizionali di OGNI alimento/piatto menzionato.

Descrizione del pasto:
\"\"\"{description.strip()}\"\"\"

Regole:
- Se la quantità non è indicata, assumi una porzione media italiana e indica i grammi in quantita_g.
- Stime realistiche basate su tabelle nutrizionali (CREA/USDA).
- Includi anche zuccheri, grassi saturi, fibre e sale quando stimabili.
- Rispondi SOLO con JSON valido, nessun testo prima o dopo.

Schema:
{_MEAL_JSON_SCHEMA}"""

    resp = await client.messages.create(
        model=settings.ai_coach_model,
        max_tokens=2500,
        messages=[{"role": "user", "content": prompt}],
    )
    items = _parse_ai_json(resp.content[0].text)
    if not isinstance(items, list):
        raise ValueError("Risposta AI non è una lista")

    cleaned = []
    for it in items:
        cleaned.append({
            "description": str(it.get("descrizione", "Alimento"))[:500],
            "quantity_g": it.get("quantita_g"),
            "kcal": float(it.get("kcal", 0)),
            "protein_g": float(it.get("proteine_g", 0)),
            "carbs_g": float(it.get("carboidrati_g", 0)),
            "sugars_g": it.get("zuccheri_g"),
            "fat_g": float(it.get("grassi_g", 0)),
            "sat_fat_g": it.get("saturi_g"),
            "fiber_g": it.get("fibre_g"),
            "salt_g": it.get("sale_g"),
        })
    return cleaned


async def estimate_food_values(name: str, brand: str = "") -> dict[str, Any]:
    """Stima i valori per 100g di un alimento via Claude (per il catalogo)."""
    client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)

    prompt = f"""Sei un nutrizionista. Fornisci i valori nutrizionali PER 100 GRAMMI di:
"{name}"{f' (marca: {brand})' if brand else ''}

Usa tabelle nutrizionali standard (CREA/USDA). Rispondi SOLO con JSON valido:
{_FOOD_JSON_SCHEMA}"""

    resp = await client.messages.create(
        model=settings.ai_coach_model,
        max_tokens=500,
        messages=[{"role": "user", "content": prompt}],
    )
    data = _parse_ai_json(resp.content[0].text)
    if not isinstance(data, dict):
        raise ValueError("Risposta AI non è un oggetto")
    return {
        "kcal_100": float(data.get("kcal_100", 0)),
        "protein_100": float(data.get("protein_100", 0)),
        "carbs_100": float(data.get("carbs_100", 0)),
        "sugars_100": data.get("sugars_100"),
        "fat_100": float(data.get("fat_100", 0)),
        "sat_fat_100": data.get("sat_fat_100"),
        "fiber_100": data.get("fiber_100"),
        "salt_100": data.get("salt_100"),
    }
