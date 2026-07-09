"""
Vocabolario muscolare canonico per la mappa anatomica-guida delle sessioni.

Fonte unica delle chiavi usate da:
  - il componente SVG nel modal sessione (attributi data-muscle)
  - l'IA (plan_command / generazione piano → campo "muscoli_attivati")
  - il fallback mapping da testo (Exercise.muscles / detail)

Le chiavi sono in italiano, minuscole, senza accenti particolari.
"""

from __future__ import annotations

# Vocabolario fisso (15 gruppi). L'ordine è quello dal collo ai piedi.
MUSCLE_GROUPS: tuple[str, ...] = (
    "trapezio",
    "deltoidi",
    "pettorali",
    "dorsali",
    "bicipiti",
    "tricipiti",
    "avambracci",
    "addominali",
    "obliqui",
    "lombari",
    "glutei",
    "quadricipiti",
    "femorali",
    "adduttori",
    "polpacci",
)

_VALID = set(MUSCLE_GROUPS)

# Sinonimi → chiave canonica, per il fallback mapping da testo libero.
_SYNONYMS: dict[str, str] = {
    "trapezio": "trapezio", "trapezi": "trapezio", "traps": "trapezio",
    "deltoide": "deltoidi", "deltoidi": "deltoidi", "spalle": "deltoidi", "spalla": "deltoidi",
    "pettorale": "pettorali", "pettorali": "pettorali", "petto": "pettorali", "pecs": "pettorali",
    "dorsale": "dorsali", "dorsali": "dorsali", "gran dorsale": "dorsali", "schiena": "dorsali",
    "lats": "dorsali", "latissimo": "dorsali",
    "bicipite": "bicipiti", "bicipiti": "bicipiti",
    "tricipite": "tricipiti", "tricipiti": "tricipiti",
    "avambraccio": "avambracci", "avambracci": "avambracci",
    "addominale": "addominali", "addominali": "addominali", "addome": "addominali",
    "core": "addominali", "retto addominale": "addominali",
    "obliquo": "obliqui", "obliqui": "obliqui",
    "lombare": "lombari", "lombari": "lombari", "erettori spinali": "lombari",
    "bassa schiena": "lombari", "zona lombare": "lombari",
    "gluteo": "glutei", "glutei": "glutei", "grande gluteo": "glutei",
    "quadricipite": "quadricipiti", "quadricipiti": "quadricipiti", "quadricipin": "quadricipiti",
    "cosce": "quadricipiti", "coscia": "quadricipiti",
    "femorale": "femorali", "femorali": "femorali", "bicipite femorale": "femorali",
    "ischiocrurali": "femorali", "hamstring": "femorali", "hamstrings": "femorali",
    "adduttore": "adduttori", "adduttori": "adduttori", "interno coscia": "adduttori",
    "polpaccio": "polpacci", "polpacci": "polpacci", "gastrocnemio": "polpacci",
    "soleo": "polpacci", "gemelli": "polpacci",
}


def clean_muscle_groups(data: dict | None) -> dict[str, list[str]]:
    """
    Normalizza e valida un dict {"primari": [...], "secondari": [...]}:
      - tiene solo le chiavi del vocabolario
      - rimuove duplicati preservando l'ordine
      - un muscolo primario non compare anche tra i secondari
    """
    if not isinstance(data, dict):
        return {"primari": [], "secondari": []}

    def _norm(lst) -> list[str]:
        out: list[str] = []
        for raw in lst or []:
            key = str(raw).strip().lower()
            key = _SYNONYMS.get(key, key)
            if key in _VALID and key not in out:
                out.append(key)
        return out

    primari = _norm(data.get("primari"))
    secondari = [m for m in _norm(data.get("secondari")) if m not in primari]
    return {"primari": primari, "secondari": secondari}


def muscles_from_text(*texts: str | None) -> dict[str, list[str]]:
    """
    Fallback mapping: estrae i gruppi muscolari citati in testo libero
    (campo `muscoli` o `detail` degli esercizi). Tutti classificati come
    primari (il testo non distingue il livello di coinvolgimento).
    """
    found: list[str] = []
    blob = " ".join(t.lower() for t in texts if t)
    for syn, key in _SYNONYMS.items():
        if syn in blob and key not in found:
            found.append(key)
    # Ordina secondo il vocabolario canonico
    ordered = [m for m in MUSCLE_GROUPS if m in found]
    return {"primari": ordered, "secondari": []}


def is_empty(mg: dict | None) -> bool:
    """True se il dict muscoli non contiene nessun gruppo."""
    if not isinstance(mg, dict):
        return True
    return not (mg.get("primari") or mg.get("secondari"))


# Muscoli tipici per sport endurance: fallback quando il testo non nomina muscoli
# (corsa, bici, nuoto non elencano esercizi). REST/OTHER → nessun default.
_SPORT_MUSCLES: dict[str, dict[str, list[str]]] = {
    "RUN":   {"primari": ["quadricipiti", "femorali", "glutei", "polpacci"],
              "secondari": ["addominali", "lombari"]},
    "BIKE":  {"primari": ["quadricipiti", "glutei"],
              "secondari": ["femorali", "polpacci", "lombari"]},
    "SWIM":  {"primari": ["dorsali", "deltoidi", "pettorali"],
              "secondari": ["trapezio", "tricipiti", "addominali"]},
    "BRICK": {"primari": ["quadricipiti", "glutei", "femorali"],
              "secondari": ["polpacci", "addominali", "dorsali"]},
}


def muscles_for_sport(sport: str | None) -> dict[str, list[str]] | None:
    """Muscoli di default per uno sport endurance, o None se non previsto."""
    return _SPORT_MUSCLES.get((sport or "").upper())


def resolve_muscles(
    stored: dict | None, *texts: str | None, sport: str | None = None
) -> dict[str, list[str]]:
    """
    Sorgente dati con fallback a cascata:
      1) muscoli forniti (IA o già salvati) se validi;
      2) muscoli ricavati dal testo esercizi;
      3) default per lo sport (corsa/bici/nuoto/brick), se indicato.
    Restituisce sempre un dict {"primari": [...], "secondari": [...]}.
    """
    cleaned = clean_muscle_groups(stored)
    if not is_empty(cleaned):
        return cleaned
    from_text = muscles_from_text(*texts)
    if not is_empty(from_text):
        return from_text
    if sport:
        sm = muscles_for_sport(sport)
        if sm:
            return clean_muscle_groups(sm)
    return {"primari": [], "secondari": []}
