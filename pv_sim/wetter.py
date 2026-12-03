"""
Synthetisches, stuendliches Wetterjahr (Strahlung + Temperatur).

Vorgehen
--------
1. Sonnenstand fuer jede Stunde (Stundenmitte) aus Deklination, Zeitgleichung
   und Stundenwinkel (Spencer 1971 / Duffie & Beckman).
2. Extraterrestrische Horizontalstrahlung G0h.
3. Taeglicher Klarheitsindex kt (Zufallsprozess mit festem Seed), so skaliert,
   dass die Monatssumme der Globalstrahlung exakt den Standortdaten entspricht.
4. Aufteilung in Direkt- und Diffusstrahlung nach Erbs et al. (1982).
5. Lufttemperatur aus interpolierten Monatsmitteln + Tagesgang.

Alle Zeitangaben sind Normalzeit MEZ (UTC+1) ohne Sommerzeitumstellung.
"""

import numpy as np
import pandas as pd

from .standorte import Standort

SOLARKONSTANTE = 1367.0     # W/m^2
REFERENZJAHR = 2025         # kein Schaltjahr -> 8760 Stunden


def sonnenstand(index: pd.DatetimeIndex, breite: float, laenge: float,
                offset_h: float = 0.5) -> pd.DataFrame:
    """Berechnet Sonnenstand fuer Zeitpunkte (MEZ). offset_h verschiebt auf die
    Intervallmitte (bei Stundenwerten 0,5 h)."""
    doy = index.dayofyear.to_numpy()
    stunde = index.hour.to_numpy() + index.minute.to_numpy() / 60.0 + offset_h

    B = 2 * np.pi * (doy - 1) / 365.0
    # Deklination nach Spencer [rad]
    delta = (0.006918 - 0.399912 * np.cos(B) + 0.070257 * np.sin(B)
             - 0.006758 * np.cos(2 * B) + 0.000907 * np.sin(2 * B)
             - 0.002697 * np.cos(3 * B) + 0.00148 * np.sin(3 * B))
    # Zeitgleichung [min]
    eot = 229.18 * (0.000075 + 0.001868 * np.cos(B) - 0.032077 * np.sin(B)
                    - 0.014615 * np.cos(2 * B) - 0.040849 * np.sin(2 * B))
    # Wahre Ortszeit: MEZ-Meridian 15 Grad Ost
    wahre_ortszeit = stunde + (4.0 * (laenge - 15.0) + eot) / 60.0
    omega = np.radians(15.0 * (wahre_ortszeit - 12.0))      # Stundenwinkel
    phi = np.radians(breite)

    cos_zenit = np.sin(phi) * np.sin(delta) + np.cos(phi) * np.cos(delta) * np.cos(omega)
    cos_zenit = np.clip(cos_zenit, -1.0, 1.0)
    zenit = np.arccos(cos_zenit)
    sin_zenit = np.maximum(np.sin(zenit), 1e-6)

    # Sonnenazimut: 0 = Sued, negativ = Ost, positiv = West
    cos_az = (cos_zenit * np.sin(phi) - np.sin(delta)) / (sin_zenit * np.cos(phi))
    azimut = np.sign(omega) * np.arccos(np.clip(cos_az, -1.0, 1.0))

    g0n = SOLARKONSTANTE * (1 + 0.033 * np.cos(2 * np.pi * doy / 365.0))
    g0h = np.maximum(g0n * cos_zenit, 0.0)

    return pd.DataFrame({
        "cos_zenit": cos_zenit,
        "zenit": zenit,
        "azimut": azimut,
        "hoehe_grad": 90.0 - np.degrees(zenit),
        "g0h": g0h,
    }, index=index)


def erbs_diffusanteil(kt: np.ndarray) -> np.ndarray:
    """Diffusanteil der Globalstrahlung nach Erbs, Klein & Duffie (1982)."""
    kt = np.asarray(kt, dtype=float)
    kd = np.where(
        kt <= 0.22,
        1.0 - 0.09 * kt,
        np.where(
            kt <= 0.80,
            0.9511 - 0.1604 * kt + 4.388 * kt**2 - 16.638 * kt**3 + 12.336 * kt**4,
            0.165,
        ),
    )
    return np.clip(kd, 0.0, 1.0)


def _tagesmittel_temperatur(doy: np.ndarray, temp_monat) -> np.ndarray:
    """Periodische lineare Interpolation der Monatsmittel (Stuetzstellen Monatsmitte)."""
    mitte = np.array([15, 45, 74, 105, 135, 166, 196, 227, 258, 288, 319, 349], dtype=float)
    x = np.concatenate([mitte - 365, mitte, mitte + 365])
    y = np.tile(np.asarray(temp_monat, dtype=float), 3)
    return np.interp(doy, x, y)


def erzeuge_wetterjahr(standort: Standort, seed: int = 7) -> pd.DataFrame:
    """Erzeugt 8760 Stundenwerte: GHI, DHI, DNI [W/m^2], Lufttemperatur [Grad C]
    sowie den Sonnenstand."""
    idx = pd.date_range(f"{REFERENZJAHR}-01-01 00:00", periods=8760, freq="h")
    sonne = sonnenstand(idx, standort.breite, standort.laenge)
    rng = np.random.default_rng(seed)

    monat = idx.month.to_numpy()
    tag = idx.dayofyear.to_numpy()
    g0h = sonne["g0h"].to_numpy()

    # --- 1) Taeglicher Klarheitsindex: AR(1)-Prozess fuer realistische Wetterlagen
    n_tage = 365
    z = np.zeros(n_tage)
    for d in range(1, n_tage):
        z[d] = 0.55 * z[d - 1] + rng.normal(0, 1)
    z = z / z.std()
    faktor_tag = np.exp(0.75 * z)          # log-normal um 1

    kt_tag = np.zeros(n_tage)
    tage_monat = pd.date_range(f"{REFERENZJAHR}-01-01", periods=n_tage, freq="D").month.to_numpy()
    g0_tag = np.bincount(tag - 1, weights=g0h, minlength=n_tage) / 1000.0   # kWh/m^2

    for m in range(1, 13):
        sel = tage_monat == m
        ziel = standort.ghi_monat[m - 1]
        g0 = g0_tag[sel]
        f = faktor_tag[sel]
        # iterative Skalierung mit Begrenzung physikalisch sinnvoller kt-Werte
        s = ziel / max(np.sum(g0 * f), 1e-9)
        for _ in range(30):
            k = np.clip(f * s, 0.04, 0.76)
            summe = np.sum(g0 * k)
            if abs(summe - ziel) < 1e-6:
                break
            s *= ziel / max(summe, 1e-9)
        kt_tag[sel] = np.clip(f * s, 0.04, 0.76)

    # --- 2) Stundenwerte: leichte Variation innerhalb des Tages (Wolkenzug)
    kt_h = kt_tag[tag - 1] * np.exp(rng.normal(0, 0.12, len(idx)))
    kt_h = np.clip(kt_h, 0.02, 0.80)
    ghi = kt_h * g0h
    # Tagessumme wieder auf den Tageswert normieren (Energieerhaltung)
    tag_soll = kt_tag * g0_tag * 1000.0
    tag_ist = np.bincount(tag - 1, weights=ghi, minlength=n_tage)
    korrektur = np.divide(tag_soll, tag_ist, out=np.ones_like(tag_soll), where=tag_ist > 0)
    ghi = ghi * korrektur[tag - 1]
    ghi = np.minimum(ghi, 0.85 * g0h)       # nie mehr als 85 % extraterrestrisch

    # --- 3) Aufteilung Direkt/Diffus (Erbs)
    kt_ist = np.divide(ghi, g0h, out=np.zeros_like(ghi), where=g0h > 1.0)
    kd = erbs_diffusanteil(kt_ist)
    dhi = kd * ghi
    bhi = ghi - dhi
    cos_z = sonne["cos_zenit"].to_numpy()
    # Bei sehr flachem Sonnenstand (< 5 Grad) Direktanteil dem Diffusanteil zuschlagen
    flach = cos_z < 0.0872
    dhi = np.where(flach, ghi, dhi)
    bhi = np.where(flach, 0.0, bhi)
    dni = np.divide(bhi, cos_z, out=np.zeros_like(bhi), where=~flach)

    # --- 4) Lufttemperatur: Tagesmittel + Abweichung je Wetterlage + Tagesgang
    t_mittel = _tagesmittel_temperatur(tag.astype(float), standort.temp_monat)
    kt_mon_mittel = np.array([kt_tag[tage_monat == m].mean() for m in range(1, 13)])
    abweichung = 10.0 * (kt_tag[tag - 1] - kt_mon_mittel[monat - 1])
    amplitude = 2.0 + 7.0 * kt_tag[tag - 1]
    stunde = idx.hour.to_numpy() + 0.5
    t_luft = t_mittel + abweichung + amplitude * np.cos(2 * np.pi * (stunde - 15.0) / 24.0)

    return pd.DataFrame({
        "ghi": ghi, "dhi": dhi, "dni": dni, "t_luft": t_luft,
        "kt": kt_ist,
        "cos_zenit": cos_z, "g0n": SOLARKONSTANTE * (1 + 0.033 * np.cos(2 * np.pi * tag / 365.0)),
        "azimut_sonne": sonne["azimut"].to_numpy(),
        "hoehe_grad": sonne["hoehe_grad"].to_numpy(),
    }, index=idx)
