"""
Wirtschaftlichkeitsberechnung: Stromgestehungskosten (LCOE), Cashflow,
Amortisationszeit (statisch und dynamisch) sowie Kapitalwert.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class WirtschaftParameter:
    invest_pv_eur_kwp: float = 1300.0      # spezifische Investition PV inkl. Montage/WR [EUR/kWp]
    invest_speicher_eur_kwh: float = 600.0 # spezifische Investition Speicher [EUR/kWh]
    betriebskosten_prozent: float = 1.5    # jaehrliche Betriebskosten [% der Investition]
    strompreis_ct: float = 35.0            # Arbeitspreis Netzbezug [ct/kWh]
    preissteigerung: float = 2.0           # jaehrliche Strompreissteigerung [%]
    einspeiseverguetung_ct: float = 7.9    # Verguetung fuer Einspeisung [ct/kWh]
    verguetungsdauer: int = 20             # Jahre mit fester Verguetung
    zinssatz: float = 3.0                  # Kalkulationszins [%]
    degradation: float = 0.5               # Leistungsminderung PV [%/a]
    laufzeit: int = 25                     # Betrachtungszeitraum [a]


def investition(kwp: float, kap_kwh: float, w: WirtschaftParameter) -> dict:
    pv = kwp * w.invest_pv_eur_kwp
    sp = kap_kwh * w.invest_speicher_eur_kwh
    return {"pv": pv, "speicher": sp, "gesamt": pv + sp}


def lcoe(invest_eur: float, betrieb_eur_a: float, energie_kwh_a: float,
         zins: float, degradation: float, laufzeit: int) -> float:
    """Stromgestehungskosten nach der Annuitaeten-/Barwertmethode [EUR/kWh]:

        LCOE = (I0 + sum_t B_t / (1+i)^t) / (sum_t E_t / (1+i)^t)
        E_t  = E_1 * (1 - d)^(t-1)
    """
    t = np.arange(1, laufzeit + 1)
    q = (1 + zins / 100.0) ** t
    e_t = energie_kwh_a * (1 - degradation / 100.0) ** (t - 1)
    nenner = np.sum(e_t / q)
    if nenner <= 0:
        return float("nan")
    return float((invest_eur + np.sum(betrieb_eur_a / q)) / nenner)


def cashflow_tabelle(invest_eur: float, eigenverbrauch_kwh_a: float, einspeisung_kwh_a: float,
                     w: WirtschaftParameter) -> pd.DataFrame:
    """Jahresweiser Cashflow. Einsparung = vermiedener Netzbezug * Strompreis
    + Einspeiseerloes - Betriebskosten."""
    jahre = np.arange(1, w.laufzeit + 1)
    deg = (1 - w.degradation / 100.0) ** (jahre - 1)
    preis = w.strompreis_ct / 100.0 * (1 + w.preissteigerung / 100.0) ** (jahre - 1)
    verguetung = np.where(jahre <= w.verguetungsdauer, w.einspeiseverguetung_ct / 100.0, 0.0)

    ersparnis = eigenverbrauch_kwh_a * deg * preis
    erloes = einspeisung_kwh_a * deg * verguetung
    betrieb = np.full(len(jahre), invest_eur * w.betriebskosten_prozent / 100.0)
    netto = ersparnis + erloes - betrieb
    abzins = (1 + w.zinssatz / 100.0) ** jahre

    df = pd.DataFrame({
        "Jahr": jahre,
        "Strompreis_ct": preis * 100,
        "Ersparnis_EUR": ersparnis,
        "Einspeiseerloes_EUR": erloes,
        "Betriebskosten_EUR": betrieb,
        "Netto_Cashflow_EUR": netto,
        "Barwert_Cashflow_EUR": netto / abzins,
    })
    df["Kumuliert_EUR"] = -invest_eur + df["Netto_Cashflow_EUR"].cumsum()
    df["Kumuliert_Barwert_EUR"] = -invest_eur + df["Barwert_Cashflow_EUR"].cumsum()
    return df


def amortisationszeit(kumuliert: np.ndarray, invest_eur: float) -> float:
    """Zeitpunkt (in Jahren, linear interpoliert), an dem der kumulierte Cashflow
    erstmals >= 0 wird. NaN, wenn keine Amortisation im Betrachtungszeitraum."""
    werte = np.concatenate([[-invest_eur], np.asarray(kumuliert, dtype=float)])
    for j in range(1, len(werte)):
        if werte[j] >= 0 > werte[j - 1]:
            return float(j - 1 + (-werte[j - 1]) / (werte[j] - werte[j - 1]))
        if werte[j - 1] >= 0:
            return float(j - 1)
    return float("nan")


def wirtschaftlichkeit(kwp: float, kap_kwh: float, energie: dict, w: WirtschaftParameter,
                       jahresfaktor: float = 1.0) -> dict:
    """Gesamtauswertung. energie: Kennzahlen aus speicher.kennzahlen().
    jahresfaktor rechnet einen kuerzeren Simulationszeitraum auf ein Jahr hoch."""
    inv = investition(kwp, kap_kwh, w)
    betrieb = inv["gesamt"] * w.betriebskosten_prozent / 100.0
    pv_a = energie["pv"] * jahresfaktor
    eigen_a = energie["eigendeckung"] * jahresfaktor      # vermiedener Netzbezug
    einsp_a = energie["einspeisung"] * jahresfaktor
    last_a = energie["last"] * jahresfaktor
    bezug_a = energie["netzbezug"] * jahresfaktor

    cf = cashflow_tabelle(inv["gesamt"], eigen_a, einsp_a, w)
    lcoe_pv = lcoe(inv["pv"], inv["pv"] * w.betriebskosten_prozent / 100.0, pv_a,
                   w.zinssatz, w.degradation, w.laufzeit)
    # Gestehungskosten des selbst genutzten Stroms inkl. Speicher
    lcoe_system = lcoe(inv["gesamt"], betrieb, eigen_a, w.zinssatz, w.degradation, w.laufzeit)

    preis = w.strompreis_ct / 100.0
    kosten_ohne = last_a * preis
    kosten_mit = bezug_a * preis - einsp_a * w.einspeiseverguetung_ct / 100.0 + betrieb
    return {
        "invest": inv,
        "betriebskosten_a": betrieb,
        "cashflow": cf,
        "lcoe_pv": lcoe_pv,
        "lcoe_system": lcoe_system,
        "amortisation_statisch": amortisationszeit(cf["Kumuliert_EUR"].to_numpy(), inv["gesamt"]),
        "amortisation_dynamisch": amortisationszeit(cf["Kumuliert_Barwert_EUR"].to_numpy(), inv["gesamt"]),
        "kapitalwert": float(cf["Kumuliert_Barwert_EUR"].iloc[-1]),
        "ersparnis_jahr1": float(cf["Netto_Cashflow_EUR"].iloc[0]),
        "stromkosten_ohne_pv": kosten_ohne,
        "stromkosten_mit_pv": kosten_mit,
        "rendite": _interner_zinsfuss(inv["gesamt"], cf["Netto_Cashflow_EUR"].to_numpy()),
    }


def _interner_zinsfuss(invest: float, cashflows: np.ndarray) -> float:
    """Interner Zinsfuss (IRR) per Bisektion [%]. NaN, falls nicht bestimmbar."""
    def npv(r):
        t = np.arange(1, len(cashflows) + 1)
        return -invest + np.sum(cashflows / (1 + r) ** t)
    lo, hi = -0.5, 1.0
    if invest <= 0 or npv(lo) * npv(hi) > 0:
        return float("nan")
    for _ in range(100):
        mid = (lo + hi) / 2
        if npv(lo) * npv(mid) <= 0:
            hi = mid
        else:
            lo = mid
    return float(mid * 100)
