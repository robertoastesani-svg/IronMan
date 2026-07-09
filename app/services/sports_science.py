"""
Sports Science Engine – algoritmi di calcolo del carico di allenamento.

Implementa:
  ① TSS HR-based  → modello TRIMP di Banister (1991) normalizzato a scala 100-pt
  ② TSS potenza   → metodo Coggan (NP, IF, TSS)
  ③ rTSS corsa    → TSS basato sul ritmo (passo soglia)
  ④ PMC           → CTL (42gg EWA), ATL (7gg EWA), TSB = CTL − ATL

Riferimenti:
  Banister E.W. (1991) Modeling elite athletic performance.
  Coggan A.R.  (2003) Training and Racing with a Power Meter.
  Friel J.     (2009) The Triathlete's Training Bible.
"""

import math
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional

from app.models.enums import ActivityType, Gender

# ── Costanti PMC ──────────────────────────────────────────────────────────────
_CTL_DAYS: int = 42   # costante di tempo Fitness (giorni)
_ATL_DAYS: int = 7    # costante di tempo Fatica (giorni)

# Fattori di aggiornamento giornaliero (exponential decay)
_CTL_K: float = 1.0 - math.exp(-1.0 / _CTL_DAYS)   # ≈ 0.02326
_ATL_K: float = 1.0 - math.exp(-1.0 / _ATL_DAYS)   # ≈ 0.13307


# ── ① TSS HR-based (TRIMP Banister normalizzato) ──────────────────────────────
def calculate_tss_hr(
    duration_seconds: int,
    avg_hr: int,
    lthr: int,
    rest_hr: int = 40,
    gender: Gender = Gender.MALE,
) -> float:
    """
    TSS basato sulla frequenza cardiaca (TRIMP normalizzato).

    Il TRIMP di Banister viene scalato affinché 60 min alla soglia
    (avg_hr == LTHR) producano esattamente 100 TSS, in linea con
    la convenzione Coggan per il confronto cross-sport.

    Coefficienti Banister:
      Uomini: k=0.64,  b=1.92  → curva più ripida (risposta esponenziale)
      Donne:  k=0.86,  b=1.67

    Formula TRIMP:
      trimp = durata_min × ΔHR_ratio × k × e^(b × ΔHR_ratio)
      ΔHR_ratio = (avg_hr − rest_hr) / (lthr − rest_hr)

    Args:
        duration_seconds: Durata effettiva in secondi.
        avg_hr: FC media in bpm durante la sessione.
        lthr: Lactate Threshold Heart Rate in bpm.
        rest_hr: FC a riposo in bpm (default 40).
        gender: Usato per i coefficienti esponenziali.

    Returns:
        TSS ≥ 0 (arrotondato a 1 decimale).

    Raises:
        ValueError: Se LTHR ≤ rest_hr o la durata è 0.
    """
    if lthr <= rest_hr:
        raise ValueError(f"LTHR ({lthr}) deve essere > FC_riposo ({rest_hr}).")
    if duration_seconds <= 0:
        raise ValueError("La durata deve essere > 0 secondi.")

    duration_min = duration_seconds / 60.0
    delta_hr = max(0.0, (avg_hr - rest_hr) / (lthr - rest_hr))

    k, b = (0.86, 1.67) if gender == Gender.FEMALE else (0.64, 1.92)

    trimp = duration_min * delta_hr * k * math.exp(b * delta_hr)

    # Valore di riferimento: soglia per 60 min → 100 TSS
    trimp_ref = 60.0 * 1.0 * k * math.exp(b * 1.0)

    return round((trimp / trimp_ref) * 100.0, 1)


# ── ② TSS potenza (Coggan) ────────────────────────────────────────────────────
def calculate_tss_power(
    duration_seconds: int,
    normalized_power: float,
    ftp: int,
) -> tuple[float, float]:
    """
    TSS basato sulla potenza (metodo Coggan).

    Formula:
        IF  = NP / FTP
        TSS = (durata_s × NP × IF) / (FTP × 3600) × 100
            = (durata_s × IF²) / 3600 × 100

    Args:
        duration_seconds: Durata in secondi.
        normalized_power: Normalized Power in watt (NP).
        ftp: Functional Threshold Power in watt.

    Returns:
        Tuple (tss, intensity_factor).

    Raises:
        ValueError: Se FTP ≤ 0.
    """
    if ftp <= 0:
        raise ValueError(f"FTP deve essere > 0, ricevuto: {ftp}.")

    intensity_factor = normalized_power / ftp
    tss = (duration_seconds * normalized_power * intensity_factor) / (ftp * 3600.0) * 100.0

    return round(tss, 1), round(intensity_factor, 3)


# ── ③ rTSS corsa (pace-based) ─────────────────────────────────────────────────
def calculate_tss_pace(
    duration_seconds: int,
    avg_pace_sec_per_km: float,
    threshold_pace_sec_per_km: float,
) -> tuple[float, float]:
    """
    rTSS (running TSS) basato sul ritmo.

    IF è definito come rapporto tra passo soglia e passo medio:
        IF = passo_soglia / passo_medio
    (Valori di passo più bassi = velocità maggiore. IF > 1 → sopra soglia.)

    Formula:
        rTSS = (durata_s × IF²) / 3600 × 100

    Args:
        duration_seconds: Durata in secondi.
        avg_pace_sec_per_km: Passo medio in secondi/km.
        threshold_pace_sec_per_km: Passo soglia in secondi/km.

    Returns:
        Tuple (tss, intensity_factor).
    """
    if avg_pace_sec_per_km <= 0 or threshold_pace_sec_per_km <= 0:
        raise ValueError("I valori di passo devono essere > 0.")

    intensity_factor = threshold_pace_sec_per_km / avg_pace_sec_per_km
    tss = (duration_seconds * intensity_factor ** 2) / 3600.0 * 100.0

    return round(tss, 1), round(intensity_factor, 3)


# ── Selezione automatica metodo TSS ───────────────────────────────────────────
def compute_activity_metrics(
    *,
    duration_seconds: int,
    activity_type: ActivityType,
    avg_hr: Optional[int],
    avg_pace_sec_per_km: Optional[float],
    avg_power_watts: Optional[float],
    normalized_power_watts: Optional[float],
    # Parametri fisiologici atleta
    lthr: Optional[int],
    rest_hr: int = 40,
    ftp: Optional[int],
    threshold_pace_sec_per_km: Optional[float],
    gender: Gender = Gender.MALE,
) -> tuple[Optional[float], Optional[float]]:
    """
    Seleziona il metodo TSS più preciso disponibile e restituisce
    (tss, intensity_factor).

    Priorità per BIKE:
      1. NP + FTP (Coggan)
      2. avg_power × 1.05 come proxy NP + FTP
      3. HR (TRIMP)

    Priorità per RUN:
      1. Passo medio + passo soglia (rTSS)
      2. HR (TRIMP)

    Priorità per SWIM / STRENGTH / altro:
      1. HR (TRIMP)

    Returns:
        (tss, intensity_factor) — entrambi None se nessun dato è sufficiente.
    """
    try:
        if activity_type == ActivityType.BIKE and ftp:
            np_val = normalized_power_watts or (
                avg_power_watts * 1.05 if avg_power_watts else None
            )
            if np_val:
                tss, if_val = calculate_tss_power(duration_seconds, np_val, ftp)
                return tss, if_val

        if activity_type == ActivityType.RUN and avg_pace_sec_per_km and threshold_pace_sec_per_km:
            tss, if_val = calculate_tss_pace(
                duration_seconds, avg_pace_sec_per_km, threshold_pace_sec_per_km
            )
            return tss, if_val

        # Fallback universale: TRIMP HR-based
        if avg_hr and lthr:
            tss = calculate_tss_hr(
                duration_seconds, avg_hr, lthr, rest_hr, gender
            )
            if_val = round(max(0.0, (avg_hr - rest_hr) / (lthr - rest_hr)), 3)
            return tss, if_val

    except (ValueError, ZeroDivisionError):
        pass

    return None, None


# ── ④ Performance Management Chart (PMC) ─────────────────────────────────────
@dataclass(frozen=True)
class PMCPoint:
    """Singolo punto del Performance Management Chart."""
    date: date
    tss: float
    ctl: float   # Chronic Training Load  – Fitness
    atl: float   # Acute Training Load    – Fatica
    tsb: float   # Training Stress Balance – Forma (TSB = CTL_ieri − ATL_ieri)

    def to_dict(self) -> dict:
        return {
            "date": self.date.isoformat(),
            "tss": round(self.tss, 1),
            "ctl": round(self.ctl, 1),
            "atl": round(self.atl, 1),
            "tsb": round(self.tsb, 1),
        }


def calculate_pmc(
    daily_tss: dict[date, float],
    start_date: date,
    end_date: date,
    initial_ctl: float = 0.0,
    initial_atl: float = 0.0,
) -> list[PMCPoint]:
    """
    Calcola CTL, ATL e TSB per ogni giorno in [start_date, end_date].

    Il TSB di ogni giorno rappresenta la "forma al mattino", calcolato
    sui valori del giorno precedente (convenzione TrainingPeaks):
        TSB_oggi    = CTL_ieri − ATL_ieri
        CTL_oggi    = CTL_ieri + (TSS_oggi − CTL_ieri) × k_ctl
        ATL_oggi    = ATL_ieri + (TSS_oggi − ATL_ieri) × k_atl

    Giorni senza attività → TSS = 0 (recupero puro, CTL/ATL decadono).

    Args:
        daily_tss: {data: TSS_totale_giornaliero}. Aggrega più attività
                   per lo stesso giorno prima di passarle.
        start_date: Primo giorno del calcolo.
        end_date: Ultimo giorno del calcolo (incluso).
        initial_ctl: CTL iniziale (per riprendere da un checkpoint).
        initial_atl: ATL iniziale.

    Returns:
        Lista di PMCPoint ordinata per data.
    """
    results: list[PMCPoint] = []
    ctl = initial_ctl
    atl = initial_atl
    current = start_date

    while current <= end_date:
        tsb = ctl - atl  # forma al mattino (prima dell'allenamento)
        tss = daily_tss.get(current, 0.0)

        ctl = ctl + (tss - ctl) * _CTL_K
        atl = atl + (tss - atl) * _ATL_K

        results.append(PMCPoint(date=current, tss=tss, ctl=ctl, atl=atl, tsb=tsb))
        current += timedelta(days=1)

    return results


def aggregate_daily_tss(activities: list) -> dict[date, float]:
    """
    Aggrega il TSS di più attività nello stesso giorno.
    Gestisce attività con TSS=None (non calcolato).

    Args:
        activities: Lista di oggetti Activity (ORM) con attributi .date e .tss.

    Returns:
        Dizionario {data: tss_totale_giorno}.
    """
    daily: dict[date, float] = {}
    for act in activities:
        if act.tss is not None:
            daily[act.date] = daily.get(act.date, 0.0) + act.tss
    return daily
