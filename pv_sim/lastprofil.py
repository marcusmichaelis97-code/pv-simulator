"""
Interaktiver Last-Generator (15-Minuten-Raster) und E-Auto-Ladeprofil.

Das Haushaltsprofil setzt sich zusammen aus
  * Grundlast (Kuehlschrank, Standby, Heizungspumpe ...)
  * Lastspitzen morgens, mittags und abends (Gauss-Glocken)
  * saisonalem Faktor (im Winter mehr Licht und Aufenthalt im Haus)
  * zufaelligen Kurzzeit-Spitzen (Wasserkocher, Waschmaschine ...) mit festem Seed.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .wetter import REFERENZJAHR


@dataclass(frozen=True)
class LastParameter:
    grundlast_w: float = 150.0         # dauerhafte Grundlast [W]
    spitze_morgens_kw: float = 0.7     # Morgenspitze ca. 7 Uhr [kW]
    spitze_mittags_kw: float = 0.5     # Mittagsspitze ca. 12:30 Uhr [kW]
    spitze_abends_kw: float = 1.0      # Abendspitze ca. 19 Uhr [kW]
    winterzuschlag: float = 25.0       # Mehrverbrauch im Winter gegenueber Sommer [%]
    zufallsspitzen: bool = True        # kurze Lastspitzen zufaellig verteilen
    seed: int = 11


@dataclass(frozen=True)
class EAutoParameter:
    aktiv: bool = False
    fahrleistung_km: float = 12000.0   # Jahresfahrleistung [km]
    verbrauch_kwh_100km: float = 18.0  # inkl. Ladeverluste [kWh/100 km]
    ladeleistung_kw: float = 11.0      # Wallbox-Leistung [kW]
    ladetage_woche: int = 3            # Ladevorgaenge pro Woche
    strategie: str = "abends"          # "abends" | "mittags" | "nachts"

    @property
    def jahresenergie_kwh(self) -> float:
        return self.fahrleistung_km * self.verbrauch_kwh_100km / 100.0


LADESTART = {"abends": 18.0, "mittags": 10.5, "nachts": 23.0}


def referenz_zeitachse(jahr: int = REFERENZJAHR) -> pd.DatetimeIndex:
    return pd.date_range(f"{jahr}-01-01 00:00", f"{jahr}-12-31 23:45", freq="15min")


def _glocke(h: np.ndarray, mitte: float, breite: float) -> np.ndarray:
    return np.exp(-0.5 * ((h - mitte) / breite) ** 2)


def erzeuge_haushaltslast(p: LastParameter, zeitachse: pd.DatetimeIndex | None = None) -> pd.Series:
    """Haushaltslast in kW (mittlere Leistung je 15 Minuten)."""
    if zeitachse is None:
        zeitachse = referenz_zeitachse()
    h = zeitachse.hour.to_numpy() + zeitachse.minute.to_numpy() / 60.0 + 0.125
    doy = zeitachse.dayofyear.to_numpy()
    wochenende = zeitachse.dayofweek.to_numpy() >= 5

    # Wochenende: spaeteres Fruehstueck, staerkere Mittagsspitze
    t_morgen = np.where(wochenende, 8.75, 6.75)
    f_mittag = np.where(wochenende, 1.4, 1.0)

    profil = (p.spitze_morgens_kw * _glocke(h, t_morgen, 0.9)
              + p.spitze_mittags_kw * f_mittag * _glocke(h, 12.5, 1.0)
              + p.spitze_abends_kw * _glocke(h, 19.0, 1.6))

    # Saisonfaktor: Maximum Ende Dezember, Minimum Ende Juni
    saison = 1 + (p.winterzuschlag / 100.0) / 2 * np.cos(2 * np.pi * (doy - 355) / 365.0)
    # Nachtabsenkung ueber Grundlast hinaus nicht noetig -> Grundlast konstant
    last = p.grundlast_w / 1000.0 + profil * saison

    if p.zufallsspitzen:
        rng = np.random.default_rng(p.seed)
        rauschen = rng.normal(1.0, 0.12, len(last))
        last = last * np.clip(rauschen, 0.6, 1.5)
        # kurze Spitzen (z. B. Wasserkocher, Herd, Waschmaschine) tagsueber
        n = len(last)
        anzahl = int(n / 96 * 2.5)
        pos = rng.integers(0, n, anzahl)
        tagsueber = (h[pos] > 6) & (h[pos] < 22)
        pos = pos[tagsueber]
        last[pos] += rng.uniform(0.8, 2.5, len(pos))
    return pd.Series(np.maximum(last, 0.0), index=zeitachse, name="Haushalt_kW")


def erzeuge_eauto_last(p: EAutoParameter, zeitachse: pd.DatetimeIndex | None = None) -> pd.Series:
    """Ladeleistung des E-Autos in kW auf 15-min-Basis."""
    if zeitachse is None:
        zeitachse = referenz_zeitachse()
    last = np.zeros(len(zeitachse))
    if not p.aktiv or p.jahresenergie_kwh <= 0 or p.ladetage_woche <= 0 or p.ladeleistung_kw <= 0:
        return pd.Series(last, index=zeitachse, name="EAuto_kW")

    # Ladetage gleichmaessig ueber die Woche verteilen (Mo = 0)
    muster = {1: [2], 2: [1, 4], 3: [0, 2, 4], 4: [0, 1, 3, 4], 5: [0, 1, 2, 3, 4],
              6: [0, 1, 2, 3, 4, 5], 7: [0, 1, 2, 3, 4, 5, 6]}[int(p.ladetage_woche)]
    tage = pd.DatetimeIndex(np.unique(zeitachse.normalize()))
    ladetage = tage[np.isin(tage.dayofweek, muster)]
    if len(ladetage) == 0:
        return pd.Series(last, index=zeitachse, name="EAuto_kW")

    dauer_jahr = (zeitachse[-1] - zeitachse[0]).total_seconds() / 86400 + 1 / 96
    energie_zeitraum = p.jahresenergie_kwh * dauer_jahr / 365.0
    energie_je_ladung = energie_zeitraum / len(ladetage)

    start_h = LADESTART.get(p.strategie, 18.0)
    viertel = energie_je_ladung / (p.ladeleistung_kw * 0.25)   # benoetigte Viertelstunden
    voll = int(np.floor(viertel))
    rest = viertel - voll

    for tag in ladetage:
        start = tag + pd.Timedelta(hours=start_h)
        i0 = zeitachse.searchsorted(start)
        if i0 >= len(last):
            continue
        i1 = min(i0 + voll, len(last))
        last[i0:i1] += p.ladeleistung_kw
        if rest > 0 and i1 < len(last):
            last[i1] += p.ladeleistung_kw * rest
    return pd.Series(last, index=zeitachse, name="EAuto_kW")
