"""
Stuendliche PV-Ertragssimulation.

Modellkette je Stunde:
  Strahlung auf Modulebene (anisotropes Himmelsmodell nach Hay & Davies)
  -> Zelltemperatur (NOCT-Modell)
  -> DC-Leistung mit Temperaturkoeffizient
  -> AC-Leistung nach Systemverlusten und Wechselrichter-Begrenzung.
Anschliessend Umrechnung der Stundenwerte auf das 15-Minuten-Raster.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class PVParameter:
    leistung_kwp: float = 9.9          # Nennleistung STC [kWp]
    neigung_grad: float = 35.0         # Modulneigung beta (0 = waagerecht)
    azimut_grad: float = 0.0           # 0 = Sued, -90 = Ost, +90 = West
    temp_koeff: float = -0.35          # Temperaturkoeffizient Pmpp [%/K]
    noct: float = 45.0                 # Nominal Operating Cell Temperature [Grad C]
    systemverluste: float = 14.0       # Leitungen, WR, Verschmutzung, Mismatch [%]
    wr_leistung_kw: float = 0.0        # AC-Begrenzung Wechselrichter, 0 = keine
    albedo: float = 0.20               # Bodenreflexion


def strahlung_modulebene(wetter: pd.DataFrame, neigung_grad: float, azimut_grad: float,
                         albedo: float = 0.2) -> pd.DataFrame:
    """Strahlung auf die geneigte Flaeche (POA) in W/m^2."""
    beta = np.radians(neigung_grad)
    gamma = np.radians(azimut_grad)
    cos_z = wetter["cos_zenit"].to_numpy()
    sin_z = np.sqrt(np.maximum(1 - cos_z**2, 0.0))
    gamma_s = wetter["azimut_sonne"].to_numpy()

    # Einfallswinkel theta auf die Modulflaeche
    cos_theta = cos_z * np.cos(beta) + sin_z * np.sin(beta) * np.cos(gamma_s - gamma)
    cos_theta = np.where(cos_z > 0, np.maximum(cos_theta, 0.0), 0.0)

    dni = wetter["dni"].to_numpy()
    dhi = wetter["dhi"].to_numpy()
    direkt = dni * cos_theta
    # Hay-Davies: Anisotropieindex A = DNI / G0n teilt die Diffusstrahlung in einen
    # zirkumsolaren Anteil (verhaelt sich wie Direktstrahlung) und einen isotropen Anteil.
    a_index = np.clip(dni / wetter["g0n"].to_numpy(), 0.0, 1.0)
    rb = np.divide(cos_theta, cos_z, out=np.zeros_like(cos_theta), where=cos_z > 0.0872)
    diffus = dhi * ((1 - a_index) * (1 + np.cos(beta)) / 2 + a_index * rb)
    reflex = wetter["ghi"].to_numpy() * albedo * (1 - np.cos(beta)) / 2
    return pd.DataFrame({
        "poa_direkt": direkt, "poa_diffus": diffus, "poa_reflex": reflex,
        "poa": direkt + diffus + reflex,
    }, index=wetter.index)


def simuliere_pv_stuendlich(wetter: pd.DataFrame, p: PVParameter) -> pd.DataFrame:
    """Stuendliche Simulation. Ergebnis: POA [W/m^2], Zelltemperatur [Grad C],
    P_dc und P_ac [kW]."""
    poa = strahlung_modulebene(wetter, p.neigung_grad, p.azimut_grad, p.albedo)
    g = poa["poa"].to_numpy()
    t_zelle = wetter["t_luft"].to_numpy() + (p.noct - 20.0) / 800.0 * g
    temp_faktor = 1 + p.temp_koeff / 100.0 * (t_zelle - 25.0)
    p_dc = p.leistung_kwp * g / 1000.0 * temp_faktor
    p_dc = np.maximum(p_dc, 0.0)
    p_ac = p_dc * (1 - p.systemverluste / 100.0)
    if p.wr_leistung_kw and p.wr_leistung_kw > 0:
        p_ac = np.minimum(p_ac, p.wr_leistung_kw)
    return pd.DataFrame({
        "poa": g, "t_luft": wetter["t_luft"].to_numpy(), "t_zelle": t_zelle,
        "p_dc_kw": p_dc, "p_ac_kw": p_ac,
    }, index=wetter.index)


def stunden_auf_viertelstunden(stunden_kw: pd.Series) -> pd.Series:
    """Rechnet stuendliche Mittelleistungen auf 15-Minuten-Werte um.

    Lineare Interpolation zwischen den Stundenmitten, danach Korrektur je Stunde,
    damit die Energiemenge jeder Stunde exakt erhalten bleibt.
    """
    werte = stunden_auf_viertelstunden_array(stunden_kw.to_numpy())
    idx = pd.date_range(stunden_kw.index[0], periods=len(werte), freq="15min")
    return pd.Series(werte, index=idx, name=stunden_kw.name)


def stunden_auf_viertelstunden_array(p_h: np.ndarray) -> np.ndarray:
    n = len(p_h)
    t_h = np.arange(n) + 0.5                         # Stundenmitten
    t_q = np.arange(4 * n) / 4.0 + 0.125             # Viertelstundenmitten
    q = np.interp(t_q, t_h, p_h)
    q = np.where(np.repeat(p_h, 4) > 0, q, 0.0)       # nachts exakt 0
    q = np.maximum(q, 0.0)
    soll = p_h                                        # mittlere Leistung je Stunde
    ist = q.reshape(n, 4).mean(axis=1)
    k = np.divide(soll, ist, out=np.zeros_like(soll), where=ist > 1e-12)
    return q * np.repeat(k, 4)


def pv_auf_zeitachse(pv_stunde_kw: np.ndarray, zeitachse: pd.DatetimeIndex) -> np.ndarray:
    """Ordnet ein 15-min-Referenzjahr (35040 Werte) einer beliebigen 15-min-Zeitachse
    (z. B. aus einer CSV-Datei) ueber Tag des Jahres und Uhrzeit zu."""
    q = stunden_auf_viertelstunden_array(pv_stunde_kw)       # 35040 Werte
    doy = np.minimum(zeitachse.dayofyear.to_numpy(), 365)    # 31.12. im Schaltjahr -> 30.12.
    # Im Schaltjahr ab 1. Maerz um einen Tag verschieben
    schalt = zeitachse.is_leap_year & (zeitachse.month > 2)
    doy = np.where(schalt, zeitachse.dayofyear.to_numpy() - 1, doy)
    pos = (doy - 1) * 96 + zeitachse.hour.to_numpy() * 4 + zeitachse.minute.to_numpy() // 15
    return q[np.clip(pos, 0, len(q) - 1)]
