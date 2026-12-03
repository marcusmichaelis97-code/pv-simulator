"""
Automatisierte Tests des Rechenkerns (Aufruf im Ordner PV_Webapp:  python -m pytest -v)

Geprueft werden physikalische Plausibilitaet, Energieerhaltung, Grenzwerte des
Speichers, Wirtschaftlichkeitsformeln und die CSV-Pruefung.
"""

import numpy as np
import pandas as pd
import pytest

from pv_sim.csv_import import CSVFehler, erstelle_lastgang, lese_csv
from pv_sim.lastprofil import (EAutoParameter, LastParameter, erzeuge_eauto_last,
                               erzeuge_haushaltslast, referenz_zeitachse)
from pv_sim.modell import pv_stundenwerte, simuliere
from pv_sim.pv_ertrag import PVParameter, stunden_auf_viertelstunden_array
from pv_sim.speicher import NetzParameter, SpeicherParameter, kennzahlen, simuliere_energiebilanz
from pv_sim.standorte import STANDORTE
from pv_sim.wetter import erzeuge_wetterjahr, sonnenstand
from pv_sim.wirtschaft import WirtschaftParameter, amortisationszeit, lcoe, wirtschaftlichkeit


# ----------------------------------------------------------------------------- Wetter / Sonne
def test_sonnenhoechststand_sommer_leipzig():
    """Am 21.06. steht die Sonne mittags ca. 90 - 51,3 + 23,4 = 62 Grad hoch."""
    idx = pd.date_range("2025-06-21 00:00", periods=24 * 60, freq="min")
    s = sonnenstand(idx, 51.34, 12.37, offset_h=0.0)
    assert s["hoehe_grad"].max() == pytest.approx(62.1, abs=0.5)


def test_sonne_nachts_unter_horizont():
    idx = pd.date_range("2025-12-21 00:00", periods=1, freq="h")
    assert sonnenstand(idx, 51.34, 12.37)["g0h"].iloc[0] == 0


@pytest.mark.parametrize("ort", list(STANDORTE))
def test_monatssummen_globalstrahlung_kalibriert(ort):
    w = erzeuge_wetterjahr(STANDORTE[ort])
    monat = (w["ghi"].resample("MS").sum() / 1000).to_numpy()
    assert monat == pytest.approx(np.array(STANDORTE[ort].ghi_monat, dtype=float), rel=0.01)
    assert len(w) == 8760
    assert (w["dhi"] <= w["ghi"] + 1e-9).all()


# ----------------------------------------------------------------------------- PV-Ertrag
def test_spezifischer_ertrag_plausibel():
    h = pv_stundenwerte("Leipzig", PVParameter(leistung_kwp=1.0, neigung_grad=35, azimut_grad=0))
    assert 880 < h["p_ac_kw"].sum() < 1050          # kWh/kWp in Mitteldeutschland


def test_ausrichtung_sued_besser_als_ost_west_und_nord():
    ertrag = {az: pv_stundenwerte("Leipzig", PVParameter(1.0, 35, az))["p_ac_kw"].sum()
              for az in (0, -90, 90, 180)}
    assert ertrag[0] > ertrag[-90] > ertrag[180]
    assert ertrag[-90] == pytest.approx(ertrag[90], rel=0.03)   # Ost ~ West


def test_temperaturkoeffizient_wirkt():
    gut = pv_stundenwerte("Leipzig", PVParameter(temp_koeff=-0.25))["p_ac_kw"].sum()
    schlecht = pv_stundenwerte("Leipzig", PVParameter(temp_koeff=-0.50))["p_ac_kw"].sum()
    assert gut > schlecht


def test_viertelstunden_erhalten_energie_und_nacht():
    p_h = np.array([0, 0, 1.0, 3.0, 4.0, 2.0, 0.5, 0, 0])
    q = stunden_auf_viertelstunden_array(p_h)
    assert q.reshape(-1, 4).mean(axis=1) == pytest.approx(p_h)
    assert (q[:8] == 0).all() and (q >= 0).all()


# ----------------------------------------------------------------------------- Lastprofil
def test_eauto_jahresenergie():
    p = EAutoParameter(aktiv=True, fahrleistung_km=15000, verbrauch_kwh_100km=20, ladetage_woche=3)
    e = erzeuge_eauto_last(p).sum() * 0.25
    assert e == pytest.approx(3000, rel=0.01)


def test_eauto_ladestrategie_mittags():
    p = EAutoParameter(aktiv=True, strategie="mittags")
    s = erzeuge_eauto_last(p)
    assert s[s > 0].index.hour.min() >= 10


def test_generator_grundlast_und_spitzen():
    s = erzeuge_haushaltslast(LastParameter(grundlast_w=300, spitze_morgens_kw=0, spitze_mittags_kw=0,
                                            spitze_abends_kw=0, zufallsspitzen=False))
    assert s.to_numpy() == pytest.approx(0.3)
    mit = erzeuge_haushaltslast(LastParameter(zufallsspitzen=False))
    assert mit.groupby(mit.index.hour).mean().idxmax() in (18, 19, 20)


# ----------------------------------------------------------------------------- Speicher / Bilanz
@pytest.fixture(scope="module")
def jahr():
    z = referenz_zeitachse()
    last = erzeuge_haushaltslast(LastParameter(), z).to_numpy()
    pv = pv_stundenwerte("Leipzig", PVParameter())["p_ac_kw"].to_numpy()
    return z, last, pv


def test_energieerhaltung(jahr):
    z, last, pv = jahr
    sp = SpeicherParameter(kapazitaet_kwh=10, wirkungsgrad=90, selbstentladung=3)
    df, k = simuliere(z, last, pv, 9.9, sp, NetzParameter(einspeisegrenze=60))
    assert k["pv"] == pytest.approx(k["direkt"] + k["laden"] + k["einspeisung"] + k["abregelung"], rel=1e-9)
    assert k["last"] == pytest.approx(k["direkt"] + k["entladen"] + k["netzbezug"], rel=1e-9)
    # Speicherbilanz: Laden - Entladen - Verluste = Aenderung des Energieinhalts
    e0 = 10 * 0.5
    assert k["laden"] - k["entladen"] - k["verlust_speicher"] == pytest.approx(df["soc_kwh"].iloc[-1] - e0, abs=1e-6)


def test_speichergrenzen_eingehalten(jahr):
    z, last, pv = jahr
    sp = SpeicherParameter(kapazitaet_kwh=8, leistung_kw=3, soc_min=20)
    df, _ = simuliere(z, last, pv, 9.9, sp, NetzParameter())
    assert df["soc_kwh"].max() <= 8 + 1e-9
    assert df["soc_kwh"].min() >= 8 * 0.2 * 0.99          # nur Selbstentladung darf darunter fuehren
    assert df["laden"].max() <= 3 + 1e-9 and df["entladen"].max() <= 3 + 1e-9
    assert not ((df["laden"] > 0) & (df["entladen"] > 0)).any()


def test_ohne_speicher_und_ohne_pv():
    last = np.full(96, 1.0)
    pv = np.zeros(96)
    erg = simuliere_energiebilanz(pv, last, SpeicherParameter(kapazitaet_kwh=0), 0)
    k = kennzahlen(pd.DataFrame(erg))
    assert k["autarkie"] == 0 and k["netzbezug"] == pytest.approx(24.0)


def test_speicher_erhoeht_autarkie(jahr):
    z, last, pv = jahr
    _, k0 = simuliere(z, last, pv, 9.9, SpeicherParameter(kapazitaet_kwh=0), NetzParameter())
    _, k1 = simuliere(z, last, pv, 9.9, SpeicherParameter(kapazitaet_kwh=10), NetzParameter())
    assert k1["autarkie"] > k0["autarkie"] + 15
    assert k1["eigenverbrauchsquote"] > k0["eigenverbrauchsquote"]
    assert 0 <= k1["autarkie"] <= 100


def test_wirkungsgrad_verluste_handrechnung():
    """1 h laden mit 2 kW bei 81 % Rundum-Wirkungsgrad -> 2 kWh * 0,9 = 1,8 kWh gespeichert."""
    pv = np.array([2.0] * 4 + [0] * 4)
    last = np.array([0.0] * 4 + [10.0] * 4)
    sp = SpeicherParameter(kapazitaet_kwh=10, wirkungsgrad=81, leistung_kw=5, soc_min=0, soc_start=0,
                           selbstentladung=0)
    erg = simuliere_energiebilanz(pv, last, sp, 2.0)
    assert erg["soc_kwh"][3] == pytest.approx(1.8)
    assert erg["entladen"].sum() * 0.25 == pytest.approx(1.8 * 0.9)   # 1,62 kWh nutzbar


# ----------------------------------------------------------------------------- Wirtschaftlichkeit
def test_lcoe_ohne_zins_und_degradation():
    # 10.000 EUR + 20 * 100 EUR Betrieb, 20 * 5.000 kWh -> 12.000 / 100.000 = 0,12 EUR/kWh
    assert lcoe(10000, 100, 5000, 0, 0, 20) == pytest.approx(0.12)


def test_amortisation_interpoliert():
    # Invest 1000, jaehrlich +300 -> 3,33 Jahre
    kum = -1000 + 300 * np.arange(1, 11)
    assert amortisationszeit(kum, 1000) == pytest.approx(10 / 3)
    assert np.isnan(amortisationszeit(-1000 + 10 * np.arange(1, 11), 1000))


def test_wirtschaftlichkeit_konsistent():
    energie = {"pv": 9000, "eigendeckung": 3000, "einspeisung": 5500, "last": 4500, "netzbezug": 1500}
    w = WirtschaftParameter(preissteigerung=0, degradation=0, betriebskosten_prozent=0, zinssatz=0)
    erg = wirtschaftlichkeit(10, 0, energie, w)
    ersparnis = 3000 * 0.35 + 5500 * 0.079
    assert erg["ersparnis_jahr1"] == pytest.approx(ersparnis)
    assert erg["amortisation_statisch"] == pytest.approx(13000 / ersparnis)


# ----------------------------------------------------------------------------- CSV-Import
def _csv(text: str) -> bytes:
    return text.encode("utf-8")


def test_csv_deutsches_format_mit_dezimalkomma():
    z = pd.date_range("2025-03-01", periods=96 * 10, freq="15min")
    text = "Zeit;Leistung\n" + "\n".join(f"{t:%d.%m.%Y %H:%M};0,5" for t in z)
    roh = lese_csv(_csv(text))
    lg = erstelle_lastgang(roh, "Leistung", "kW (mittlere Leistung)")
    assert roh.trennzeichen == ";" and roh.dezimal == ","
    assert len(lg.leistung_kw) == 960 and lg.leistung_kw.mean() == pytest.approx(0.5)
    assert any("hochgerechnet" in h for h in lg.hinweise)       # Zeitraum < 1 Jahr


def test_csv_stundenwerte_in_wh():
    z = pd.date_range("2025-01-01", periods=24 * 8, freq="h")
    text = "timestamp,energy_wh\n" + "\n".join(f"{t:%Y-%m-%d %H:%M:%S},1000" for t in z)
    lg = erstelle_lastgang(lese_csv(_csv(text)), "energy_wh", "Wh je Intervall (Zählerwert)")
    assert lg.leistung_kw.mean() == pytest.approx(1.0)          # 1000 Wh pro Stunde = 1 kW
    assert lg.leistung_kw.sum() * 0.25 == pytest.approx(24 * 8)  # Energie bleibt erhalten


def test_csv_fehlerhafte_dateien():
    with pytest.raises(CSVFehler):
        lese_csv(b"")
    with pytest.raises(CSVFehler):
        lese_csv(b"PK\x03\x04binaer")
    with pytest.raises(CSVFehler):
        lese_csv(_csv("nur eine spalte\nabc\ndef\nghi\njkl"))
    kurz = "Zeit;Wert\n" + "\n".join(f"01.01.2025 {h:02d}:00;1" for h in range(10))
    with pytest.raises(CSVFehler, match="zu kurz"):
        erstelle_lastgang(lese_csv(_csv(kurz)), "Wert", "kW (mittlere Leistung)")


def test_csv_luecken_und_negative_werte_werden_gemeldet():
    z = pd.date_range("2025-01-01", periods=96 * 8, freq="15min")
    werte = ["0,4"] * len(z)
    werte[10] = ""
    werte[20] = "-0,2"
    text = "Zeit;P\n" + "\n".join(f"{t:%d.%m.%Y %H:%M};{w}" for t, w in zip(z, werte))
    lg = erstelle_lastgang(lese_csv(_csv(text)), "P", "kW (mittlere Leistung)")
    assert (lg.leistung_kw >= 0).all() and not lg.leistung_kw.isna().any()
    assert any("negative" in h for h in lg.hinweise)
