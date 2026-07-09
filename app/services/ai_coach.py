"""
IRON Coach – Servizio AI powered by Anthropic Claude.

Funzionalità:
  - build_athlete_context()   → system prompt ricco con dati PMC e attività
  - chat_stream()             → generatore async SSE per chat streaming
  - generate_training_plan()  → genera piano periodizzato in JSON strutturato
  - analyze_activity()        → feedback su singola sessione
"""

import json
import logging
import math
from datetime import date, timedelta
from typing import Any, AsyncGenerator

import anthropic

from app.config import settings
from app.models.activity import Activity
from app.models.user import User
from app.services.muscles import MUSCLE_GROUPS

logger = logging.getLogger(__name__)

# Vocabolario muscolare per i prompt (fonte unica in app/services/muscles.py)
_MUSCLE_VOCAB = ", ".join(MUSCLE_GROUPS)

# ── Costanti ──────────────────────────────────────────────────────────────────

_EVENT_DESCRIPTIONS: dict[str, str] = {
    "ironman_full":          "Ironman Full (3.8km nuoto · 180km bici · 42.2km corsa)",
    "ironman_70.3":          "Ironman 70.3 (1.9km nuoto · 90km bici · 21.1km corsa)",
    "olympic_triathlon":     "Triathlon Olimpico (1.5km nuoto · 40km bici · 10km corsa)",
    "sprint_triathlon":      "Triathlon Sprint (750m nuoto · 20km bici · 5km corsa)",
    "marathon":              "Maratona (42.195km)",
    "half_marathon":         "Mezza Maratona (21.1km)",
    "granfondo":             "Granfondo Ciclismo (100–200km)",
    "corsa":                 "Preparazione corsa",
    "ciclismo":              "Preparazione ciclismo",
    "nuoto":                 "Preparazione nuoto",
    "dimagrimento":          "Dimagrimento / perdita peso",
    "massa_muscolare":       "Aumento massa muscolare",
    "tonificazione":         "Tonificazione corporea",
    "ricomposizione":        "Ricomposizione corporea",
    "benessere_generale":    "Miglioramento benessere generale",
    "salute_cardiovascolare":"Miglioramento salute cardiovascolare",
    "riduzione_stress":      "Riduzione dello stress",
    "miglior_sonno":         "Miglioramento qualità del sonno",
    "energia_vitale":        "Aumento energia e vitalità",
    "forza_generale":        "Sviluppo forza generale",
    "postura":               "Miglioramento postura",
    "flessibilita":          "Aumento flessibilità",
    "atletismo":             "Preparazione atletica generale",
    "sport_specifico":       "Preparazione sport specifico",
    "riabilitazione":        "Riabilitazione da infortunio/patologia",
    "prevenzione_infortuni": "Prevenzione infortuni",
    "calisthenics":          "Calisthenics e ginnastica",
    "yoga":                  "Yoga e mindfulness",
    "other":                 "Obiettivo personale",
}

_TSB_LABELS: list[tuple[float, str]] = [
    (25.0,  "⚠️  Troppo fresco – rischio detraining"),
    (5.0,   "✅  Forma ottimale – pronto per gara/test"),
    (-5.0,  "⚡  Zona neutra – allenamento normale"),
    (-25.0, "💪  Fatica gestibile – progressione attiva"),
    (-999,  "🚨  Sovraccarico – riduci carico subito"),
]

_PLAN_JSON_SCHEMA = """
{
  "nome": "string – nome del piano",
  "descrizione": "string – sintesi obiettivo e approccio",
  "settimane_totali": number,
  "ctl_obiettivo": number,
  "volume_picco_ore": number,
  "fasi": [
    {
      "nome": "string",
      "settimane": [1, 2, 3],
      "obiettivo": "string",
      "tss_min": number,
      "tss_max": number
    }
  ],
  "settimane": [
    {
      "numero": number,
      "fase": "string",
      "tipo": "carico|recupero|test|taper|gara",
      "tss_target": number,
      "ore_target": number,
      "note": "string – focus della settimana",
      "sessioni": [
        {
          "giorno": number,
          "sport": "SWIM|BIKE|RUN|BRICK|STRENGTH|REST",
          "titolo": "string",
          "durata_min": number,
          "tss": number,
          "zona": "Z1|Z2|Z3|Z4|Z5|Threshold|VO2max|Gara|Recupero",
          "dettaglio": "string – descrizione dettagliata dell'allenamento",
          "muscoli_attivati": {
            "primari": ["string – muscoli principali dal vocabolario"],
            "secondari": ["string – muscoli secondari/stabilizzatori dal vocabolario"]
          }
        }
      ]
    }
  ],
  "libreria_esercizi": [
    {
      "nome": "string – nome univoco dell'esercizio",
      "categoria": "strength|core|mobility|cardio|other",
      "fase": "1|2|3|all",
      "serie": number,
      "ripetizioni": "string – es. 12, 30 sec, 10/gamba",
      "muscoli": "string – muscoli principali coinvolti",
      "descrizione": "string – istruzioni passo-passo dettagliate",
      "focus": "string – cue coaching e punti chiave",
      "modifiche": "string – varianti e note per infortuni"
    }
  ]
}"""


# ── Helper ────────────────────────────────────────────────────────────────────

def _get_client() -> anthropic.AsyncAnthropic:
    return anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)


def _format_pace(sec_per_km: int | None) -> str:
    if not sec_per_km:
        return "n/d"
    return f"{sec_per_km // 60}:{sec_per_km % 60:02d} /km"


def _tsb_label(tsb: float) -> str:
    for threshold, label in _TSB_LABELS:
        if tsb > threshold:
            return label
    return _TSB_LABELS[-1][1]


def _zones_section(lthr: int) -> str:
    return (
        f"  Z1 Recupero:   < {int(lthr * 0.68)} bpm\n"
        f"  Z2 Fondo:      {int(lthr * 0.68)}–{int(lthr * 0.83)} bpm\n"
        f"  Z3 Tempo:      {int(lthr * 0.83)}–{int(lthr * 0.94)} bpm\n"
        f"  Z4 Soglia:     {int(lthr * 0.94)}–{int(lthr * 1.05)} bpm\n"
        f"  Z5 VO2max:     > {int(lthr * 1.05)} bpm"
    )


# ── System prompt (contesto atleta) ───────────────────────────────────────────

def _nutrition_section(nut: dict[str, Any] | None) -> str:
    """Formatta la sezione nutrizione del contesto (assunto oggi vs target)."""
    if not nut:
        return "  (nessun pasto registrato oggi)"
    t = nut.get("targets") or {}
    def _fmt(key: str, unit: str) -> str:
        val = nut.get(key, 0)
        tgt = t.get(key)
        return f"{val:.0f}{unit}" + (f" / {tgt}{unit} target" if tgt else "")
    return (
        f"  Calorie:       {_fmt('kcal', ' kcal')}\n"
        f"  Proteine:      {_fmt('protein_g', 'g')}\n"
        f"  Carboidrati:   {_fmt('carbs_g', 'g')}\n"
        f"  Grassi:        {_fmt('fat_g', 'g')}"
    )


def build_athlete_context(
    user: User,
    recent_activities: list[Activity],
    pmc_today: dict[str, Any] | None = None,
    week_tss: float = 0.0,
    today_log: Any | None = None,
    nutrition_today: dict[str, Any] | None = None,
) -> str:
    today = date.today()

    # Tempo alla gara / target
    weeks_to_race = "non specificata"
    if user.goal_event_date:
        days = (user.goal_event_date - today).days
        weeks_to_race = (
            f"{days // 7} settimane e {days % 7} giorni"
            if days > 0 else "⚠️ Data target già passata"
        )

    lthr    = user.lactate_threshold_hr
    ftp     = user.functional_threshold_power
    hrmax   = user.max_heart_rate
    hr_rest = user.resting_heart_rate

    zones = _zones_section(lthr) if lthr else "  (LTHR non impostato)"

    # PMC
    if pmc_today:
        ctl, atl, tsb = pmc_today.get("ctl", 0), pmc_today.get("atl", 0), pmc_today.get("tsb", 0)
        pmc_str = (
            f"CTL (Fitness, 42gg):  {ctl:.1f}\n"
            f"  ATL (Fatica, 7gg):   {atl:.1f}\n"
            f"  TSB (Forma):          {tsb:+.1f}  → {_tsb_label(tsb)}"
        )
    else:
        pmc_str = "Nessun dato PMC disponibile"

    # Attività recenti
    lines: list[str] = []
    for a in recent_activities[:14]:
        dur = getattr(a, "duration_seconds", None) or (getattr(a, "duration_min", 0) * 60)
        h, m = divmod(int(dur or 0), 3600)
        m //= 60
        tss_s = f"TSS {a.tss:.0f}" if a.tss else "TSS n/d"
        dist  = f" · {a.distance_km:.1f}km" if getattr(a, "distance_km", None) else ""
        title = f" · {a.title}" if a.title else ""
        lines.append(f"  {a.date} | {a.activity_type.value:<10} {h}h{m:02d}m{dist} | {tss_s}{title}")
    acts = "\n".join(lines) or "  Nessuna attività registrata."

    event_str = user.goal_event_type.value if user.goal_event_type else "other"
    event_desc = _EVENT_DESCRIPTIONS.get(event_str, "Obiettivo personale")

    # Obiettivo esteso
    goal_extra = ""
    if user.goal_target_value:
        goal_extra += f"\nValore target:  {user.goal_target_value}"
    if user.goal_custom_description:
        goal_extra += f"\nDescr. obiet.:  {user.goal_custom_description}"

    # Stile di vita e salute
    lifestyle_str = user.lifestyle or "non specificato"
    health_str    = user.health_notes or "nessuna nota"

    # Check-in di oggi
    if today_log:
        log_str = (
            f"  Sonno:          {today_log.sleep_hours or '—'}h  "
            f"(qualità {today_log.sleep_quality or '—'}/5)\n"
            f"  Energia:        {today_log.energy_level or '—'}/10\n"
            f"  Stress:         {today_log.stress_level or '—'}/10\n"
            f"  Umore:          {today_log.mood or '—'}/5\n"
            f"  RPE giornata:   {today_log.rpe or '—'}/10\n"
            f"  Idratazione:    {today_log.hydration_glasses or '—'} bicchieri\n"
            f"  Passi:          {today_log.steps_count or '—'}\n"
            f"  Stretching:     {'✓ fatto' if today_log.stretching_done else '✗ non fatto'}"
        )
        if today_log.notes:
            log_str += f"\n  Note:           {today_log.notes[:200]}"
    else:
        log_str = "  (check-in non ancora completato oggi)"

    return f"""Sei "IRON Coach", il coach virtuale AI per salute, fitness e benessere a 360°.
Parli SEMPRE in italiano. Sei diretto, preciso, empatico e motivante.
Usa i dati dell'atleta per risposte personalizzate. Struttura con punti elenco quando utile.
Adatta i consigli all'obiettivo specifico dell'atleta – non solo endurance.

╔══════════════════════════════════════════════════════╗
║  PROFILO ATLETA – {today.strftime("%d/%m/%Y")}                     ║
╚══════════════════════════════════════════════════════╝

Nome:           {user.full_name or user.username}
Obiettivo:      {event_desc}
Evento/Target:  {user.goal_event_name or "—"}{goal_extra}
Data target:    {user.goal_event_date or "—"}
Tempo mancante: {weeks_to_race}
Stile di vita:  {lifestyle_str}
Note salute:    {health_str}

CHECK-IN OGGI ({today.strftime("%d/%m/%Y")})
──────────────────────
{log_str}

NUTRIZIONE OGGI
──────────────────────
{_nutrition_section(nutrition_today)}

PARAMETRI FISIOLOGICI
──────────────────────
  FCmax:         {hrmax or "n/d"} bpm
  FC riposo:     {hr_rest or "n/d"} bpm
  LTHR:          {lthr or "n/d"} bpm
  FTP ciclismo:  {ftp or "n/d"} W
  Passo soglia:  {_format_pace(user.threshold_pace_per_km)}

ZONE FC (basate su LTHR)
─────────────────────────
{zones}

STATO PMC (Performance Management Chart)
─────────────────────────────────────────
  {pmc_str}
  TSS settimana corrente: {week_tss:.0f}

ULTIME SESSIONI
────────────────
{acts}

══════════════════════════════════════════════════════
Conosci questi dati a memoria. Usali in ogni risposta."""


# ── Chat streaming ────────────────────────────────────────────────────────────

async def chat_stream(
    system_prompt: str,
    messages: list[dict[str, str]],
    max_tokens: int = 2048,
) -> AsyncGenerator[str, None]:
    """
    Generatore async che produce eventi SSE dal flusso di testo di Claude.
    Formato: `data: <json>\n\n`
    """
    client = _get_client()
    try:
        async with client.messages.stream(
            model=settings.ai_coach_model,
            max_tokens=max_tokens,
            system=system_prompt,
            messages=messages,
        ) as stream:
            async for text in stream.text_stream:
                yield f"data: {json.dumps({'type': 'text', 'content': text})}\n\n"
        yield f"data: {json.dumps({'type': 'done'})}\n\n"
    except anthropic.APIError as e:
        logger.error("Errore Anthropic API: %s", e)
        yield f"data: {json.dumps({'type': 'error', 'content': str(e)})}\n\n"


# ── Generazione piano ─────────────────────────────────────────────────────────

async def generate_training_plan(
    user: User,
    total_weeks: int,
    event_type: str,
    race_date: date,
    current_ctl: float = 0.0,
    max_weekly_hours: float = 12.0,
) -> dict[str, Any]:
    """
    Genera un piano di allenamento periodizzato via Claude.
    Restituisce il JSON del piano (da salvare in TrainingPlan.plan_data).
    """
    event_desc = _EVENT_DESCRIPTIONS.get(event_type, "Evento endurance")
    lthr = user.lactate_threshold_hr
    ftp  = user.functional_threshold_power
    pace = _format_pace(user.threshold_pace_per_km)

    profile_str = (
        f"Atleta: {user.full_name or user.username}\n"
        f"Genere: {user.gender.value if user.gender else 'non specificato'}\n"
        f"LTHR: {lthr or 'n/d'} bpm | FTP: {ftp or 'n/d'} W | Passo soglia: {pace}\n"
        f"CTL attuale: {current_ctl:.1f}\n"
        f"Disponibilità max: {max_weekly_hours}h/settimana"
    )

    # Linee guida TSS per evento
    tss_guidelines = {
        "ironman_full":      "TSS gara ~850. Piano a blocchi 3:1 (3 settimane carico + 1 recupero). "
                             "CTL obiettivo 80-100. Volume picco 14-18h/settimana.",
        "ironman_703":       "TSS gara ~450. Piano a blocchi 3:1. CTL obiettivo 60-80. "
                             "Volume picco 10-14h/settimana.",
        "olympic_triathlon": "TSS gara ~280. Piano a blocchi 2:1 o 3:1. CTL obiettivo 50-70. "
                             "Volume picco 8-12h/settimana.",
        "sprint_triathlon":  "TSS gara ~150. Piano intenso, breve. CTL obiettivo 40-55. "
                             "Volume picco 6-9h/settimana.",
        "marathon":          "TSS gara ~550. Piano 18-24 settimane. CTL obiettivo 70-90. "
                             "Volume picco 80-100km/settimana.",
        "half_marathon":     "TSS gara ~300. Piano 12-16 settimane. CTL obiettivo 55-70.",
        "granfondo":         "TSS gara ~400-600. Piano 12-16 settimane. CTL obiettivo 65-85.",
    }
    guidelines = tss_guidelines.get(event_type, "Costruisci il piano in modo periodizzato.")

    # Piani lunghi: formato compatto per stare nei limiti di token
    compact = total_weeks > 20

    if compact:
        session_instructions = (
            "2. Ogni settimana include SOLO le sessioni di allenamento (non i giorni REST – "
            "i giorni senza sessione sono automaticamente riposo)\n"
            "3. Ogni sessione ha un campo 'dettaglio' di MAX 80 caratteri (es: '4x10min Z4 rec 3min')\n"
            "4. Media 4-5 sessioni/settimana (swim+bike+run+strength)"
        )
    else:
        session_instructions = (
            "2. Ogni settimana deve avere sessioni per tutti i 7 giorni "
            "(usa sport \"REST\" per i giorni di riposo)\n"
            "3. Includi sessioni specifiche con dettagli pratici (riscaldamento, serie, defaticamento)"
        )

    prompt = f"""Sei un coach di triathlon/endurance esperto. Genera un piano di allenamento periodizzato COMPLETO.

ATLETA
======
{profile_str}

GARA OBIETTIVO
==============
Tipo:          {event_desc}
Data gara:     {race_date.strftime('%d/%m/%Y')}
Settimane disponibili: {total_weeks}

LINEE GUIDA
===========
{guidelines}

ISTRUZIONI
==========
1. Genera ESATTAMENTE {total_weeks} settimane nel campo "settimane"
{session_instructions}
5. Distribuisci: swim ~20% TSS, bike ~50% TSS, run ~25% TSS, strength ~5%
6. Progressione 3:1 (3 carico + 1 recupero) ogni 4 settimane
7. Ultime 2 settimane: taper – volume -50%, intensità mantenuta
8. Nel campo "libreria_esercizi" includi gli esercizi STRENGTH principali (max 12) \
con descrizione, muscoli coinvolti, focus tecnico e varianti
9. Per OGNI sessione (tranne REST) compila "muscoli_attivati" scegliendo SOLO da questo \
vocabolario: {_MUSCLE_VOCAB}. Metti in "primari" i motori principali e in "secondari" \
stabilizzatori/ausiliari (es. corsa → primari femorali, quadricipiti, glutei, polpacci; \
nuoto → primari dorsali, deltoidi, pettorali). Usa esattamente queste chiavi.

RISPOSTA: Solo JSON valido (nessun altro testo, nessun markdown):
{_PLAN_JSON_SCHEMA}"""

    client = _get_client()
    # Piani compatti usano meno token; piani dettagliati (≤20 settimane) possono andare oltre
    max_tok = 32000 if compact else 16000
    try:
        response = await client.messages.create(
            model=settings.ai_plan_model,
            max_tokens=max_tok,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = response.content[0].text.strip()
        logger.debug("Risposta piano raw (primi 200 char): %s", raw[:200])

        # Rimuovi eventuali markdown code fences
        if raw.startswith("```"):
            lines = raw.split("\n", 1)
            raw = lines[1] if len(lines) > 1 else ""
        if raw.endswith("```"):
            raw = raw.rsplit("```", 1)[0].strip()

        if not raw:
            raise ValueError("Il modello ha restituito una risposta vuota. "
                             "Prova con meno settimane o riprova.")

        plan_data = json.loads(raw)
        logger.info("Piano generato: %d settimane, %d fasi",
                    len(plan_data.get("settimane", [])),
                    len(plan_data.get("fasi", [])))
        return plan_data

    except json.JSONDecodeError as e:
        logger.error("JSON non valido (primi 500 char): %s…", raw[:500])
        raise ValueError(f"Il modello ha restituito JSON non valido: {e}") from e
    except anthropic.APIError as e:
        logger.error("Errore API Anthropic durante generazione piano: %s", e)
        raise


# ── Analisi attività ──────────────────────────────────────────────────────────

async def analyze_activity(
    user: User,
    activity: Activity,
    pmc_today: dict[str, Any] | None = None,
) -> str:
    """
    Analisi di una singola sessione di allenamento.
    Restituisce testo markdown con feedback, interpretazione e suggerimenti.
    """
    h, m = divmod(activity.duration_seconds, 3600)
    m //= 60
    dist = f" · {activity.distance_meters/1000:.1f}km" if activity.distance_meters else ""
    tss_s = f"{activity.tss:.0f}" if activity.tss else "n/d"

    context = build_athlete_context(user, [], pmc_today)

    prompt = f"""Analizza questa sessione di allenamento dell'atleta:

SESSIONE
────────
Data:          {activity.date}
Tipo:          {activity.activity_type.value}
Titolo:        {activity.title or '—'}
Durata:        {h}h{m:02d}m{dist}
TSS:           {tss_s}
FC media:      {activity.avg_heart_rate or '—'} bpm
FC max:        {activity.max_heart_rate or '—'} bpm
Potenza media: {activity.avg_power or '—'} W
Passo medio:   {_format_pace(int(1000 / (activity.avg_speed or 1) * 60) if activity.avg_speed else None)}
Note atleta:   {activity.notes or '—'}

Fornisci:
1. **Valutazione** – Intensità, carico (TSS), adeguatezza rispetto al profilo
2. **Punti di forza** – Cosa è andato bene
3. **Aree di miglioramento** – Suggerimenti tecnici/tattici
4. **Recupero** – Quante ore prima del prossimo allenamento intenso
5. **Prossimo step** – Cosa fare nella sessione successiva dello stesso sport"""

    client = _get_client()
    response = await client.messages.create(
        model=settings.ai_coach_model,
        max_tokens=1000,
        system=context,
        messages=[{"role": "user", "content": prompt}],
    )
    return response.content[0].text


# ── Adattamento piano attivo ─────────────────────────────────────────────────

_ADAPT_JSON_SCHEMA = """
{
  "analisi": "string – valutazione del progresso in 3-5 frasi",
  "adattamenti": [
    {
      "workout_id": number,
      "titolo": "string – es. 'Riduci TSS sessione martedì sett.5'",
      "campo": "target_tss|target_duration_min|detail|zone",
      "valore_proposto": "string|number",
      "motivazione": "string – spiegazione breve"
    }
  ]
}"""


async def adapt_plan(
    user: User,
    plan_data: dict[str, Any],
    workouts: list[Any],
    recent_activities: list[Activity],
    plan_start_date: date,
    pmc_today: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Analizza il progresso del piano e propone adattamenti alle sessioni future.
    """
    today = date.today()
    current_week = max(1, (today - plan_start_date).days // 7 + 1)

    # Separazione sessioni passate / future
    def _session_date(w: Any) -> date:
        return plan_start_date + timedelta(weeks=w.week_number - 1, days=w.day_number - 1)

    past = [w for w in workouts if _session_date(w) < today]
    upcoming = [w for w in workouts if today <= _session_date(w) <= today + timedelta(weeks=3)]

    completed_count = sum(1 for w in past if getattr(w, "completed", False))
    non_rest_past   = [w for w in past if w.sport != "REST"]
    completion_rate = (
        round(completed_count / len(non_rest_past) * 100) if non_rest_past else 100
    )

    missed_lines = "\n".join(
        f"  • Sett.{w.week_number} G{w.day_number} [{w.sport}] {w.title}"
        for w in non_rest_past if not getattr(w, "completed", False)
    ) or "  Nessuna sessione mancata"

    recent_lines = "\n".join(
        f"  • {a.date} [{a.activity_type.value}] "
        f"{a.duration_seconds // 3600}h{(a.duration_seconds % 3600) // 60:02d}m "
        f"TSS {f'{a.tss:.0f}' if a.tss else 'n/d'}"
        for a in recent_activities[:10]
    ) or "  Nessuna attività recente"

    upcoming_lines = "\n".join(
        f"  [id:{w.id}] Sett.{w.week_number} G{w.day_number} [{w.sport}] {w.title} "
        f"– {w.target_duration_min or '?'}min TSS {w.target_tss or '?'}"
        for w in upcoming[:15]
    ) or "  Nessuna sessione pianificata nei prossimi 21gg"

    pmc_str = "n/d"
    if pmc_today:
        pmc_str = (
            f"CTL {pmc_today.get('ctl', 0):.1f} | "
            f"ATL {pmc_today.get('atl', 0):.1f} | "
            f"TSB {pmc_today.get('tsb', 0):+.1f}"
        )

    # Determina la fase corrente dal piano
    current_phase = "—"
    for fase in plan_data.get("fasi", []):
        if current_week in fase.get("settimane", []):
            current_phase = fase.get("nome", "—")
            break

    total_weeks = plan_data.get("settimane_totali", "?")

    prompt = f"""Analizza il progresso del piano di allenamento e proponi adattamenti concreti.

PIANO: {plan_data.get('nome', 'Piano')}
Settimana corrente: {current_week} / {total_weeks}
Fase attuale: {current_phase}
Completamento ultime sessioni: {completion_rate}%
PMC: {pmc_str}

SESSIONI MANCATE:
{missed_lines}

ATTIVITÀ REALI (ultimi 14gg):
{recent_lines}

SESSIONI PIANIFICATE PROSSIMI 21gg:
{upcoming_lines}

REGOLE DI ADATTAMENTO:
- TSB < -30: riduci carico delle prossime sessioni intense del 20-30%
- TSB > +10 con molte sessioni mancate: valuta recupero progressivo
- Sessioni mancate consecutive: salta, non accumulare
- Tasso completamento < 70%: riduci volume complessivo
- Mantieni coerenza con la fase corrente ({current_phase})
- Non modificare sessioni di recupero o REST
- Massimo 5 adattamenti, ordinati per priorità

RISPOSTA: Solo JSON valido, nessun testo aggiuntivo:
{_ADAPT_JSON_SCHEMA}"""

    client = _get_client()
    try:
        response = await client.messages.create(
            model=settings.ai_plan_model,
            max_tokens=4000,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = response.content[0].text.strip()
        if raw.startswith("```"):
            raw = raw.split("\n", 1)[1]
        if raw.endswith("```"):
            raw = raw.rsplit("```", 1)[0]

        result = json.loads(raw)
        logger.info("Adattamento piano: %d proposte", len(result.get("adattamenti", [])))
        return result

    except json.JSONDecodeError as e:
        logger.error("JSON non valido nell'adattamento piano: %s", e)
        raise ValueError(f"Il modello ha restituito JSON non valido: {e}") from e
    except anthropic.APIError as e:
        logger.error("Errore API Anthropic durante adattamento piano: %s", e)
        raise


# ── Editor piano a comandi in linguaggio naturale ────────────────────────────

_COMMAND_JSON_SCHEMA = """
{
  "interpretazione": "string – cosa ho capito della richiesta, in 1-2 frasi",
  "operazioni": [
    {
      "tipo": "aggiungi | modifica | elimina | sposta",
      "workout_id": number | null,
      "settimana": number | null,
      "giorno": number | null,
      "sport": "RUN | BIKE | SWIM | STRENGTH | BRICK | REST | OTHER | null",
      "titolo": "string | null",
      "dettaglio": "string | null – se modifichi gli esercizi, elenco COMPLETO aggiornato (non solo il delta)",
      "muscoli_attivati": { "primari": ["string"], "secondari": ["string"] } | null,
      "zona": "Z1 | Z2 | Z3 | Z4 | Z5 | null",
      "durata_min": number | null,
      "tss": number | null,
      "distanza_km": number | null,
      "descrizione": "string – descrizione leggibile della singola modifica"
    }
  ]
}"""


async def plan_command(
    user: User,
    plan_data: dict[str, Any],
    workouts: list[Any],
    instruction: str,
    plan_start_date: date | None,
    total_weeks: int,
) -> dict[str, Any]:
    """
    Traduce un'istruzione in linguaggio naturale in operazioni strutturate
    sul piano (aggiungi/modifica/elimina/sposta sessioni).

    Restituisce {"interpretazione": str, "operazioni": [...]}.
    L'applicazione effettiva sul DB avviene nel router dopo conferma utente.
    """
    today = date.today()
    current_week = None
    if plan_start_date:
        current_week = max(1, (today - plan_start_date).days // 7 + 1)

    # Elenco sessioni esistenti con id, così l'AI può riferirsi a workout_id precisi
    def _wk_line(w: Any) -> str:
        meta = []
        if w.target_duration_min:
            meta.append(f"{w.target_duration_min}min")
        if w.zone:
            meta.append(w.zone)
        if w.target_tss:
            meta.append(f"TSS{w.target_tss:.0f}")
        meta_s = " ".join(meta)
        line = (
            f"  [id:{w.id}] S{w.week_number}G{w.day_number} {w.sport} "
            f"\"{w.title}\" {meta_s}"
        )
        # Includi il dettaglio attuale (elenco esercizi + istruzioni-guida) così che,
        # quando l'atleta chiede di aggiungere/togliere un esercizio, l'AI possa
        # riscrivere l'elenco COMPLETO senza perdere gli esercizi già presenti.
        if w.detail and w.detail.strip():
            d = w.detail.strip()
            if len(d) > 1200:
                d = d[:1200] + "…"
            indent = "\n".join("        " + ln for ln in d.splitlines())
            line += f"\n      dettaglio attuale:\n{indent}"
        return line

    workouts_sorted = sorted(workouts, key=lambda w: (w.week_number, w.day_number, w.id))
    workouts_lines = "\n".join(_wk_line(w) for w in workouts_sorted) or "  (nessuna sessione)"

    goal = user.goal_event_type.value if user.goal_event_type else "obiettivo generico"
    week_info = f"Settimana corrente: {current_week}" if current_week else "Piano non ancora avviato (nessuna data di inizio)"

    prompt = f"""Sei l'assistente di editing del piano di allenamento. L'atleta ti dà
un'istruzione in linguaggio naturale e tu la traduci in operazioni STRUTTURATE
da applicare al piano.

CONTESTO
========
Obiettivo atleta: {goal}
Piano: "{plan_data.get('nome', 'Piano')}" – {total_weeks} settimane
{week_info}

SESSIONI ATTUALI (giorno: 1=Lun … 7=Dom):
{workouts_lines}

ISTRUZIONE DELL'ATLETA
======================
"{instruction.strip()}"

REGOLE
======
- Genera SOLO le operazioni necessarie a soddisfare l'istruzione, nient'altro.
- "modifica", "elimina", "sposta" richiedono un workout_id ESISTENTE dalla lista sopra.
- "aggiungi" richiede almeno settimana, giorno, sport, titolo. Puoi creare settimane
  nuove oltre le {total_weeks} attuali (es. per blocchi di richiamo): usa numeri di
  settimana successivi.
- "sposta" cambia settimana/giorno di una sessione esistente (indica i nuovi valori).
- Nelle "modifica" indica SOLO i campi che cambiano, lascia null gli altri.
- ESERCIZI / SCHEDA GIORNALIERA: se l'istruzione aggiunge, toglie o sostituisce
  esercizi di una sessione, usa "modifica" sul suo workout_id e nel campo "dettaglio"
  scrivi l'ELENCO COMPLETO E AGGIORNATO. Parti dal "dettaglio attuale" mostrato sopra:
  mantieni TUTTI gli esercizi già presenti con le loro descrizioni dettagliate
  (serie, ripetizioni, muscoli, esecuzione, note), rimuovi SOLO quelli richiesti e
  aggiungi i nuovi con lo STESSO livello di dettaglio.
- Il "dettaglio" deve restare una guida completa e autosufficiente per l'allenamento:
  NON sostituirlo mai con il solo esercizio aggiunto né con un riassunto generico, e
  preserva il formato (una riga/blocco per esercizio) del dettaglio attuale.
- MUSCOLI: quando aggiungi una sessione o ne modifichi gli esercizi, compila
  "muscoli_attivati" (primari + secondari) scegliendo SOLO da questo vocabolario:
  {_MUSCLE_VOCAB}. Coerente con gli esercizi effettivi della sessione. Se l'operazione
  non tocca gli esercizi, lascia "muscoli_attivati" a null.
- Per ridurre/aumentare carico usa durata_min e/o tss coerenti.
- Rispetta l'obiettivo dell'atleta e la logica di periodizzazione.
- Campo "descrizione": frase breve e chiara di cosa fa quell'operazione.

RISPOSTA: solo JSON valido, nessun testo aggiuntivo:
{_COMMAND_JSON_SCHEMA}"""

    client = _get_client()
    try:
        response = await client.messages.create(
            model=settings.ai_plan_model,
            # Le schede esercizi complete producono JSON voluminosi: serve margine.
            max_tokens=16000,
            messages=[{"role": "user", "content": prompt}],
        )
        # Se la risposta è stata troncata, il JSON è incompleto: meglio un messaggio
        # chiaro che un criptico "Unterminated string".
        if response.stop_reason == "max_tokens":
            raise ValueError(
                "La richiesta genera troppe schede in una volta e la risposta è stata "
                "troncata. Riprova con un comando più mirato: p.es. una settimana o "
                "poche sessioni per volta (\"completa gli esercizi delle sessioni forza "
                "della settimana 1\")."
            )
        raw = response.content[0].text.strip()
        if raw.startswith("```"):
            raw = raw.split("\n", 1)[1]
        if raw.endswith("```"):
            raw = raw.rsplit("```", 1)[0].strip()
        result = json.loads(raw)
        logger.info("plan_command: %d operazioni", len(result.get("operazioni", [])))
        return result
    except json.JSONDecodeError as e:
        logger.error("JSON non valido in plan_command: %s", e)
        raise ValueError(f"Il modello ha restituito JSON non valido: {e}") from e
    except anthropic.APIError as e:
        logger.error("Errore API Anthropic durante plan_command: %s", e)
        raise


# ── Suggerimento esercizi in libreria ────────────────────────────────────────

_EXERCISE_JSON_SCHEMA = """[
  {
    "nome": "string – nome univoco",
    "categoria": "strength|core|mobility|cardio|other",
    "fase": "1|2|3|all",
    "serie": number or null,
    "ripetizioni": "string – es. '12', '30 sec', '10/gamba'",
    "muscoli": "string",
    "descrizione": "string – istruzioni passo-passo",
    "focus": "string – cue tecnici e punti chiave",
    "modifiche": "string – varianti e adattamenti per infortuni"
  }
]"""


async def suggest_exercises(
    obiettivo: str,
    esercizi_esistenti: list[str],
    user: "User",
) -> list[dict]:
    """
    Chiede a Claude di suggerire nuovi esercizi da aggiungere in fondo alla libreria.
    Restituisce una lista di dict pronti per creare oggetti Exercise.
    """
    lista_esistenti = "\n".join(f"  - {n}" for n in esercizi_esistenti) or "  (nessuno)"

    prompt = f"""Sei un coach esperto di forza e condizionamento per atleti endurance.

OBIETTIVO DELL'ATLETA: {obiettivo}

ESERCIZI GIÀ PRESENTI IN LIBRERIA (non ripetere):
{lista_esistenti}

ISTRUZIONI:
- Suggerisci da 3 a 8 esercizi NUOVI (non già presenti) che aiutino a raggiungere l'obiettivo
- Scegli esercizi specifici e pratici, non generici
- Ogni esercizio deve avere descrizione dettagliata passo-passo, cue tecnici e varianti
- Assegna categoria coerente: strength, core, mobility, cardio, other
- Assegna fase: 1 (risveglio/base), 2 (costruzione), 3 (consolidamento), all (sempre utile)
- Gli esercizi devono essere complementari tra loro e progressivi

RISPOSTA: Solo JSON valido (array), nessun testo aggiuntivo:
{_EXERCISE_JSON_SCHEMA}"""

    client = _get_client()
    try:
        response = await client.messages.create(
            model=settings.ai_plan_model,
            max_tokens=4000,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = response.content[0].text.strip()
        if raw.startswith("```"):
            raw = raw.split("\n", 1)[1]
        if raw.endswith("```"):
            raw = raw.rsplit("```", 1)[0].strip()
        return json.loads(raw)
    except json.JSONDecodeError as e:
        logger.error("JSON non valido suggest_exercises: %s", e)
        raise ValueError(f"Risposta AI non valida: {e}") from e
    except anthropic.APIError as e:
        logger.error("Errore API suggest_exercises: %s", e)
        raise


# ── Raccomandazione giornaliera ───────────────────────────────────────────────

async def daily_recommendation(
    user: User,
    recent_activities: list[Activity],
    pmc_today: dict[str, Any] | None = None,
    week_tss: float = 0.0,
) -> str:
    """
    Risponde alla domanda 'Cosa devo fare oggi?' con un piano specifico.
    """
    context = build_athlete_context(user, recent_activities, pmc_today, week_tss)
    today_name = ["Lunedì", "Martedì", "Mercoledì", "Giovedì", "Venerdì", "Sabato", "Domenica"][
        date.today().weekday()
    ]

    prompt = (
        f"Oggi è {today_name} {date.today().strftime('%d/%m/%Y')}. "
        "Cosa dovrei fare oggi per ottimizzare il mio allenamento? "
        "Dammi una sessione specifica (tipo, durata, zone, descrizione dettagliata) "
        "oppure dimmi esplicitamente di riposare se è il momento giusto. "
        "Considera il mio TSB e le sessioni degli ultimi giorni."
    )

    client = _get_client()
    response = await client.messages.create(
        model=settings.ai_coach_model,
        max_tokens=800,
        system=context,
        messages=[{"role": "user", "content": prompt}],
    )
    return response.content[0].text
