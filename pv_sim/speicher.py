"""
Chronologische Energiebilanz im 15-Minuten-Raster mit Batteriespeicher.

Betriebsstrategie (eigenverbrauchsoptimiert, "Ueberschussladen"):
  1. PV-Leistung deckt zuerst die Last direkt (Direktverbrauch).
  2. Ueberschuss laedt den Speicher (begrenzt durch Ladeleistung und freie Kapazitaet).
  3. Restlicher Ueberschuss wird eingespeist (ggf. begrenzt -> Abregelung).
  4. Fehlbetrag wird aus dem Speicher gedeckt (begrenzt durch Entladeleistung
     und nutzbaren Ladezustand), der Rest aus dem Netz bezogen.

Verluste: Der Rundum-Wirkungsgrad eta_rt wird symmetrisch auf Laden und
Entladen aufgeteilt (eta_lade = eta_entlade = sqrt(eta_rt)). Zusaetzlich wird
eine Selbstentladung pro Monat beruecksichtigt.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class SpeicherParameter:
    kapazitaet_kwh: float = 10.0       # nutzbare Bruttokapazitaet [kWh]
    wirkungsgrad: float = 92.0         # Rundum-Wirkungsgrad (round trip) [%]
    leistung_kw: float = 5.0           # max. Lade-/Entladeleistung [kW]
    soc_min: float = 10.0              # minimaler Ladezustand (Tiefentladeschutz) [%]
    soc_start: float = 50.0            # Ladezustand zu Beginn [%]
    selbstentladung: float = 2.0       # Selbstentladung [% pro Monat]


@dataclass(frozen=True)
class NetzParameter:
    einspeisegrenze: float = 100.0     # max. Einspeisung in % der PV-Nennleistung


def simuliere_energiebilanz(pv_kw: np.ndarray, last_kw: np.ndarray, sp: SpeicherParameter,
                            kwp: float, netz: NetzParameter = NetzParameter(),
                            dt_h: float = 0.25) -> dict:
    """Fuehrt die Simulation durch. Alle Leistungen in kW (Mittelwert je Intervall).
    Rueckgabe: dict mit numpy-Arrays (Leistungen in kW, SoC in kWh)."""
    pv = np.asarray(pv_kw, dtype=float)
    last = np.asarray(last_kw, dtype=float)
    n = len(pv)

    kap = max(sp.kapazitaet_kwh, 0.0)
    eta = np.sqrt(np.clip(sp.wirkungsgrad / 100.0, 0.01, 1.0))
    e_min = kap * sp.soc_min / 100.0
    e = kap * np.clip(sp.soc_start, sp.soc_min, 100.0) / 100.0
    p_max = max(sp.leistung_kw, 0.0) if kap > 0 else 0.0
    # Selbstentladung als Faktor pro Zeitschritt (Monat = 730 h)
    k_selbst = (1 - sp.selbstentladung / 100.0) ** (dt_h / 730.0)
    p_einsp_max = kwp * netz.einspeisegrenze / 100.0 if netz.einspeisegrenze < 100 else np.inf

    direkt = np.minimum(pv, last)
    ueberschuss = pv - direkt
    defizit = last - direkt

    laden = np.zeros(n)
    entladen = np.zeros(n)
    soc = np.zeros(n)
    verlust = np.zeros(n)
    selbst = np.zeros(n)

    # Sequenzielle Schleife: der Ladezustand haengt vom vorherigen Schritt ab
    ue_l = ueberschuss.tolist()
    de_l = defizit.tolist()
    for i in range(n):
        e_alt = e
        e *= k_selbst
        selbst[i] = (e_alt - e) / dt_h
        if ue_l[i] > 0 and kap > 0:
            frei = (kap - e) / eta / dt_h                     # max. Eingangsleistung
            p = min(ue_l[i], p_max, max(frei, 0.0))
            laden[i] = p
            e += p * dt_h * eta
            verlust[i] = p * (1 - eta)
        elif de_l[i] > 0 and kap > 0:
            verfuegbar = (e - e_min) * eta / dt_h             # max. Ausgangsleistung
            p = min(de_l[i], p_max, max(verfuegbar, 0.0))
            entladen[i] = p
            e -= p * dt_h / eta
            verlust[i] = p * (1 / eta - 1)
        soc[i] = e

    rest_ueberschuss = ueberschuss - laden
    einspeisung = np.minimum(rest_ueberschuss, p_einsp_max)
    abregelung = rest_ueberschuss - einspeisung
    netzbezug = defizit - entladen

    return {
        "pv": pv, "last": last, "direkt": direkt,
        "laden": laden, "entladen": entladen,
        "einspeisung": einspeisung, "abregelung": abregelung,
        "netzbezug": netzbezug, "soc_kwh": soc,
        "soc_prozent": soc / kap * 100.0 if kap > 0 else np.zeros(n),
        "verlust_speicher": verlust + selbst,
    }


def bilanz_dataframe(ergebnis: dict, zeitachse: pd.DatetimeIndex) -> pd.DataFrame:
    spalten = ["pv", "last", "direkt", "laden", "entladen", "einspeisung",
               "abregelung", "netzbezug", "soc_kwh", "soc_prozent", "verlust_speicher"]
    return pd.DataFrame({k: ergebnis[k] for k in spalten}, index=zeitachse)


def kennzahlen(df: pd.DataFrame, dt_h: float = 0.25, kapazitaet_kwh: float = 0.0) -> dict:
    """Energiesummen [kWh] und Kennzahlen aus der Zeitreihe."""
    e = {k: float(df[k].sum() * dt_h) for k in
         ["pv", "last", "direkt", "laden", "entladen", "einspeisung", "abregelung",
          "netzbezug", "verlust_speicher"]}
    eigenverbrauch = e["direkt"] + e["laden"]          # PV-Energie, die nicht ins Netz geht
    gedeckt = e["direkt"] + e["entladen"]               # aus PV/Speicher gedeckte Last
    e["eigenverbrauch"] = eigenverbrauch
    e["eigendeckung"] = gedeckt
    e["autarkie"] = gedeckt / e["last"] * 100.0 if e["last"] > 0 else 0.0
    e["eigenverbrauchsquote"] = eigenverbrauch / e["pv"] * 100.0 if e["pv"] > 0 else 0.0
    e["vollzyklen"] = e["entladen"] / kapazitaet_kwh if kapazitaet_kwh > 0 else 0.0
    e["max_netzbezug_kw"] = float(df["netzbezug"].max())
    e["max_einspeisung_kw"] = float(df["einspeisung"].max())
    return e
