"""
Importatore del piano "Road to 70.3 – Blocco Estivo" (9 settimane).

Funzione idempotente: se il piano esiste già viene saltato.
Chiama `seed_road_to_703(user_id, db)` per caricare il piano e gli esercizi nel DB.
"""

from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.exercise import Exercise
from app.models.training_plan import PlannedWorkout, TrainingPlan

# ── Dettaglio Cross-Training per livello ──────────────────────────────────────

_CT = {
    1: (
        "**3 Serie – Recupero 1 min tra le serie**\n\n"
        "1. **Air Squat × 12**\n"
        "2. **Ponte Glutei 2 gambe × 15**\n"
        "3. **Dead Bug × 12** (6/lato)\n"
        "4. **Superman solo busto × 12**\n\n"
        "⚠️ Zero appoggio/stress sulle braccia."
    ),
    2: (
        "**3 Serie – Recupero 1 min tra le serie**\n\n"
        "1. **Squat con Zaino (petto) × 12** – zaino 4-6 kg indossato sul petto\n"
        "2. **Ponte Glutei 1 gamba × 10/gamba**\n"
        "3. **Hollow Body Tuck × 30 sec**\n"
        "4. **Prone \"W\" Raises × 10**\n\n"
        "💡 Zaino sul petto → braccia libere e rilassate."
    ),
    3: (
        "**3 Serie – Recupero 1 min tra le serie**\n\n"
        "1. **Split Squat × 8-10/gamba**\n"
        "2. **Stacchi Rumeni × 12** (zaino o bottiglie se la presa è ok)\n"
        "3. **Hollow Body Hold completo × 30 sec**\n"
        "4. **Bird Dog × 10/lato** _(solo se il gomito è indolore, altrimenti Prone W)_\n\n"
        "💡 Zaino sul petto per squat e affondi."
    ),
}

# ── Schema settimane ──────────────────────────────────────────────────────────
# (week_num, run_mar_min, bike_mer_min, run_ven_min, bike_sab_min, ct_level)

_WEEKS = [
    (1,  25,  45,  25,  75,  1),
    (2,  30,  50,  30,  90,  1),
    (3,  35,  55,  35, 105,  1),
    (4,  40,  60,  40, 120,  2),
    (5,  40,  60,  40, 135,  2),
    (6,  45,  65,  45, 150,  2),
    (7,  45,  65,  45, 120,  3),   # scarico: sabato ridotto
    (8,  50,  70,  50, 165,  3),
    (9,  50,  75,  50, 180,  3),
]

_NUTRITION = {
    4: "Porta mezza barretta energetica ogni 45-60 min.",
    5: "Porta mezza barretta energetica ogni 45-60 min.",
    6: "Alimentati regolarmente ogni 45-60 min.",
    7: "Settimana di scarico – volume bici ridotto per assimilare il lavoro delle settimane precedenti.",
}

_PHASES = [
    {"nome": "Fase 1: Risveglio",      "settimane": [1,2,3],
     "obiettivo": "Riabituare muscoli e articolazioni senza sovraccarichi.", "tss_min": 100, "tss_max": 160},
    {"nome": "Fase 2: Costruzione",     "settimane": [4,5,6],
     "obiettivo": "Costruire forza specifica bici/corsa con zaino leggero.",  "tss_min": 160, "tss_max": 220},
    {"nome": "Fase 3: Consolidamento",  "settimane": [7,8,9],
     "obiettivo": "Massimizzare equilibrio gambe e core avanzato.",           "tss_min": 190, "tss_max": 270},
]

# ── TSS semplificati Z2 ───────────────────────────────────────────────────────

def _tss_run(min_: int) -> int:
    return round(min_ * 0.94)   # IF ≈ 0.97, Z2

def _tss_bike(min_: int) -> int:
    return round(min_ * 0.70)   # IF ≈ 0.84, Z2

def _tss_ct(level: int) -> int:
    return {1: 20, 2: 25, 3: 28}[level]


# ── Generazione sessioni ──────────────────────────────────────────────────────

def _build_sessions() -> list[dict]:
    sessions: list[dict] = []

    for week, run_mar, bike_mer, run_ven, bike_sab, ct in _WEEKS:
        h, m = divmod(bike_sab, 60)
        long_label = f"{h}h{m:02d}m" if h else f"{m}min"
        ct_detail = _CT[ct]

        long_extra = _NUTRITION.get(week, "Bevi un sorso ogni 15-20 minuti.")

        week_sessions = [
            # Lun – Riposo
            dict(week=week, day=1, sport="REST",     title="Riposo totale",
                 dur=0,       tss=0,             zone=None,  detail="Recupero completo."),
            # Mar – Corsa
            dict(week=week, day=2, sport="RUN",
                 title=f"Corsa facile Z2 – {run_mar} min",
                 dur=run_mar,  tss=_tss_run(run_mar), zone="Z2",
                 detail=f"Zona 2 rigorosa (sforzo 5/10, riesci a parlare). "
                         f"Passo naturale, corpo rilassato. {run_mar} min continui."),
            # Mar – Cross-Training
            dict(week=week, day=2, sport="STRENGTH",
                 title=f"Cross-Training Livello {ct}",
                 dur=35,       tss=_tss_ct(ct),   zone=None,  detail=ct_detail),
            # Mer – Bici media
            dict(week=week, day=3, sport="BIKE",
                 title=f"Bici Gravel/Strada agile – {bike_mer} min",
                 dur=bike_mer, tss=_tss_bike(bike_mer), zone="Z2",
                 detail=f"Uscita in Z2, cadenza agile 85-95 rpm. "
                         f"Nessun sforzo. {bike_mer} min totali."),
            # Gio – Riposo attivo
            dict(week=week, day=4, sport="REST",     title="Riposo attivo – passeggiata/mobilità",
                 dur=30,       tss=8,             zone=None,
                 detail="Passeggiata leggera 30-40 min o mobilità/stretching. Nessuno sforzo CV."),
            # Ven – Corsa
            dict(week=week, day=5, sport="RUN",
                 title=f"Corsa facile Z2 – {run_ven} min",
                 dur=run_ven,  tss=_tss_run(run_ven), zone="Z2",
                 detail=f"Come martedì: Z2 costante. {run_ven} min a passo confortevole."),
            # Ven – Cross-Training
            dict(week=week, day=5, sport="STRENGTH",
                 title=f"Cross-Training Livello {ct}",
                 dur=35,       tss=_tss_ct(ct),   zone=None,  detail=ct_detail),
            # Sab – Bici lungo
            dict(week=week, day=6, sport="BIKE",
                 title=f"Bici Lungo – {long_label}",
                 dur=bike_sab, tss=_tss_bike(bike_sab), zone="Z2",
                 detail=f"Uscita lunga in Z2. Ritmo costante per tutta la durata ({long_label}). "
                         f"{long_extra}"),
            # Dom – Riposo
            dict(week=week, day=7, sport="REST",     title="Riposo",
                 dur=0,        tss=0,             zone=None,  detail="Riposo completo. Recupero."),
        ]
        sessions.extend(week_sessions)

    return sessions


# ── Esercizi libreria ─────────────────────────────────────────────────────────

_EXERCISES: list[dict] = [
    # FASE 1
    dict(
        name="Air Squat",
        phase="1", category="strength", sets=3, reps_or_duration="12",
        muscles="Quadricipiti, glutei, polpacci",
        description=(
            "Piedi leggermente più larghi delle spalle, punte in fuori. "
            "Spingi il bacino indietro e scendi finché le cosce sono parallele al pavimento "
            "(o fin dove riesci senza sollevare i talloni). "
            "Tieni il petto alto e lo sguardo avanti. "
            "Risali contraendo i glutei."
        ),
        focus=(
            "Peso distribuito su tutto il piede, enfasi sui talloni. "
            "Le ginocchia non cedono verso l'interno."
        ),
        modifications="Scendi meno in profondità se hai problemi alle ginocchia.",
    ),
    dict(
        name="Ponte Glutei 2 gambe",
        phase="1", category="strength", sets=3, reps_or_duration="15",
        muscles="Glutei, femorali, core",
        description=(
            "Sdraiato a pancia in su, braccia rilassate ai fianchi. "
            "Piega le ginocchia, piante dei piedi a terra vicino ai glutei. "
            "Spingi sui talloni e solleva il bacino finché ginocchia-bacino-spalle formano "
            "una linea retta. Tieni 1 sec stringendo i glutei, poi scendi lentamente."
        ),
        focus="Non inarcare la zona lombare. Il movimento parte e finisce nei glutei.",
        modifications="Riduci il range di movimento se ci sono fastidi al ginocchio.",
    ),
    dict(
        name="Dead Bug",
        phase="1", category="core", sets=3, reps_or_duration="12 tot (6/lato)",
        muscles="Core, trasverso addominale",
        description=(
            "Sdraiato supino. Solleva le gambe a 90° (tibia parallela al pavimento) "
            "e tieni le braccia verso il soffitto. "
            "Distendi lentamente la gamba destra verso il pavimento, fermandoti a pochi cm da terra, "
            "poi riportala su. Ripeti con la sinistra."
        ),
        focus="La bassa schiena deve restare incollata al pavimento. Se si inarca, non scendere troppo.",
        modifications="Scendi solo di qualche cm per iniziare, aumenta il range progressivamente.",
    ),
    dict(
        name="Superman solo busto",
        phase="1", category="strength", sets=3, reps_or_duration="12",
        muscles="Erettori spinali, glutei, dorsali",
        description=(
            "Sdraiato prono, braccia distese lungo i fianchi o piegate dolcemente. "
            "Solleva contemporaneamente petto e spalle di qualche cm da terra "
            "usando i muscoli della bassa schiena. "
            "Mantieni la contrazione 1 sec e scendi con controllo."
        ),
        focus="Sguardo al pavimento per non forzare la cervicale. Movimento fluido, senza strattoni.",
        modifications="Nessun appoggio sulle braccia richiesto.",
    ),
    # FASE 2
    dict(
        name="Squat con Zaino sul petto",
        phase="2", category="strength", sets=3, reps_or_duration="12",
        muscles="Quadricipiti, glutei, core",
        description=(
            "Identico all'Air Squat ma con zaino (4-6 kg) indossato sul petto anziché sulla schiena. "
            "Il peso frontale simula il Goblet Squat e ti costringe a tenere il busto dritto. "
            "Le braccia restano completamente libere e rilassate."
        ),
        focus="Il peso extra migliora naturalmente la postura. Ginocchia allineate sulle punte dei piedi.",
        modifications="Riduci il peso dello zaino se senti instabilità.",
    ),
    dict(
        name="Ponte Glutei 1 gamba",
        phase="2", category="strength", sets=3, reps_or_duration="10/gamba",
        muscles="Glutei, femorali, core",
        description=(
            "Come il Ponte Glutei 2 gambe ma con una gamba distesa verso l'alto (o piegata sollevata). "
            "Esegui tutte le ripetizioni su un lato prima di cambiare."
        ),
        focus="Il bacino deve salire simmetricamente, senza cadere dal lato della gamba sollevata.",
        modifications="Tieni la gamba sollevata meno in alto se senti tremori eccessivi.",
    ),
    dict(
        name="Hollow Body Tuck",
        phase="2", category="core", sets=3, reps_or_duration="30 sec",
        muscles="Addominali, flessori anca, core",
        description=(
            "Sdraiato supino. Premi la zona lombare a terra. "
            "Solleva testa e spalle (come un addominale) e contemporaneamente "
            "stacca i piedi raccogliendo le ginocchia verso il petto. "
            "Tieni la posizione isometrica respirando regolarmente."
        ),
        focus="L'addome deve tremare. Se la schiena si stacca, raccogli le ginocchia più vicino al petto.",
        modifications="Inizia con ginocchia piegate a 90° e avvicinale progressivamente.",
    ),
    dict(
        name='Prone "W" Raises',
        phase="2", category="strength", sets=3, reps_or_duration="10",
        muscles="Romboidi, trapezio medio, rotatori della cuffia",
        description=(
            "Sdraiato prono. Piega i gomiti posizionando le braccia a formare una \"W\" ai lati della testa. "
            "Solleva leggermente il petto e, contemporaneamente, "
            "stacca le braccia da terra stringendo le scapole tra loro. "
            "Tieni 2 sec e scendi."
        ),
        focus="Ottimo per correggere la postura curva della bici e preparare i muscoli per il nuoto.",
        modifications="Nessun appoggio sulle mani richiesto.",
    ),
    # FASE 3
    dict(
        name="Split Squat / Affondo sul posto",
        phase="3", category="strength", sets=3, reps_or_duration="8-10/gamba",
        muscles="Quadricipiti, glutei, femorali, stabilizzatori",
        description=(
            "Fai un passo lungo in avanti (piede destro avanti, sinistro dietro con tallone sollevato). "
            "Mantieni il busto dritto e piega entrambe le ginocchia scendendo verso il pavimento: "
            "ginocchio posteriore sfiora terra, coscia anteriore parallela al pavimento. "
            "Spingi forte sul tallone del piede anteriore per risalire (senza muovere i piedi)."
        ),
        focus="Movimento puramente verticale come un ascensore. Il ginocchio anteriore non supera la punta del piede.",
        modifications="Usa una sedia o un muro per l'equilibrio nelle prime sessioni.",
    ),
    dict(
        name="Stacchi Rumeni (RDL)",
        phase="3", category="strength", sets=3, reps_or_duration="12",
        muscles="Femorali, glutei, erettori spinali",
        description=(
            "In piedi, gambe a larghezza fianchi, ginocchia leggermente sbloccate. "
            "Tieni zaino o bottiglie (se la presa è ok). "
            "Spingi il bacino indietro mantenendo la schiena perfettamente diritta e il petto in fuori. "
            "Il busto si inclina in avanti. Scendi finché senti tirare i femorali. "
            "Stringi i glutei e torna dritto."
        ),
        focus="Immagina di dover chiudere la portiera dell'auto con il sedere. Il movimento è nell'anca, non nella schiena.",
        modifications="Se la presa è scomoda, usa lo zaino tenendolo per la maniglia con entrambe le mani.",
    ),
    dict(
        name="Hollow Body Hold completo",
        phase="3", category="core", sets=3, reps_or_duration="30 sec",
        muscles="Core completo, flessori anca",
        description=(
            "Parte dalla posizione Hollow Body Tuck della Fase 2. "
            "Ora distendi le gambe in avanti e allontana le braccia. "
            "Più gambe e braccia sono vicine al pavimento, più è intenso."
        ),
        focus="Trova l'angolazione esatta dove le gambe tese NON fanno inarcare la schiena.",
        modifications="Alza le gambe verso il soffitto se la schiena si solleva da terra.",
    ),
    dict(
        name="Bird Dog",
        phase="3", category="core", sets=3, reps_or_duration="10/lato",
        muscles="Core, glutei, stabilizzatori lombari",
        description=(
            "Quadrupedia: mani sotto le spalle, ginocchia sotto il bacino. "
            "Allunga simultaneamente il braccio sinistro in avanti e la gamba destra indietro, "
            "portandoli paralleli al pavimento. Tieni 2 sec, torna e cambia lato."
        ),
        focus="Immagina un bicchiere d'acqua sulla bassa schiena: non deve cadere mentre muovi gli arti.",
        modifications="⚠️ SOLO se l'appoggio sul gomito è completamente indolore. Altrimenti esegui Prone W Raises.",
    ),
]


# ── Funzione principale ───────────────────────────────────────────────────────

async def seed_road_to_703(user_id: int, db: AsyncSession) -> tuple[bool, str]:
    """
    Inserisce il piano 'Road to 70.3' e la libreria esercizi nel DB.
    Ritorna (created: bool, message: str).
    È idempotente: se il piano esiste già viene saltato.
    """
    plan_name = "Road to 70.3 – Blocco Estivo"

    # Controlla se esiste già
    existing = await db.execute(
        select(TrainingPlan).where(
            TrainingPlan.user_id == user_id,
            TrainingPlan.name == plan_name,
        )
    )
    if existing.scalar_one_or_none():
        return False, f"Il piano '{plan_name}' esiste già."

    # Disattiva piani precedenti
    from sqlalchemy import update
    await db.execute(
        update(TrainingPlan)
        .where(TrainingPlan.user_id == user_id)
        .values(is_active=False)
    )

    # Crea TrainingPlan
    plan_data = {
        "nome": plan_name,
        "descrizione": (
            "9 settimane in 3 fasi verso l'Ironman 70.3. "
            "Tutto il cardio rigorosamente in Zona 2. "
            "Cross-training progressivo a 3 livelli."
        ),
        "settimane_totali": 9,
        "ctl_obiettivo": 55,
        "volume_picco_ore": 6.5,
        "fasi": _PHASES,
        "settimane": [],  # non necessario, le sessioni sono in PlannedWorkout
    }

    plan = TrainingPlan(
        user_id=user_id,
        name=plan_name,
        goal_event_type="ironman_703",
        goal_event_date=date(2026, 9, 30),  # gara autunno 2026
        total_weeks=9,
        is_active=True,
        plan_data=plan_data,
        description=(
            "Piano Blocco Estivo 29 Giu – 30 Ago 2026. "
            "3 fasi: Risveglio (sett 1-3), Costruzione (4-6), Consolidamento (7-9). "
            "Cardio tutto in Z2. Cross-training a livelli crescenti."
        ),
    )
    db.add(plan)
    await db.flush()

    # Crea sessioni
    for s in _build_sessions():
        pw = PlannedWorkout(
            plan_id=plan.id,
            week_number=s["week"],
            day_number=s["day"],
            sport=s["sport"],
            title=s["title"],
            detail=s["detail"],
            zone=s["zone"],
            target_duration_min=s["dur"] or None,
            target_tss=s["tss"] or None,
        )
        db.add(pw)

    # Seed esercizi (skip duplicati)
    for ex_data in _EXERCISES:
        existing_ex = await db.execute(
            select(Exercise).where(Exercise.name == ex_data["name"])
        )
        if existing_ex.scalar_one_or_none():
            continue
        db.add(Exercise(**ex_data))

    await db.commit()
    return True, f"Piano '{plan_name}' importato con successo (9 settimane, 81 sessioni, 12 esercizi)."
