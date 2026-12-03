"""
Zentrale Verwaltung der Eingabeparameter (Session State) und der
zwischengespeicherten Berechnungen (st.cache_data).

Alle Seiten lesen ihre Parameter ueber die hier definierten Schluessel. Dadurch
bleiben Eingaben beim Seitenwechsel erhalten und jede Berechnung wird nur
ausgefuehrt, wenn sich die zugehoerigen Parameter geaendert haben.
"""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

from pv_sim.csv_import import CSVFehler, erstelle_lastgang, lese_csv
from pv_sim.lastprofil import (EAutoParameter, LastParameter, erzeuge_eauto_last,
                               erzeuge_haushaltslast, referenz_zeitachse)
from pv_sim.pv_ertrag import PVParameter, simuliere_pv_stuendlich
from pv_sim.speicher import NetzParameter, SpeicherParameter
from pv_sim.standorte import STANDORTE
from pv_sim.modell import simuliere as _simuliere
from pv_sim.wetter import erzeuge_wetterjahr
from pv_sim.wirtschaft import WirtschaftParameter, wirtschaftlichkeit

BEISPIEL_CSV = Path(__file__).resolve().parent.parent / "beispieldaten" / "Lastgang_Haushalt_2025_15min.csv"

LASTQUELLEN = ["Last-Generator", "Beispiel-Lastgang (CSV)", "Eigene CSV-Datei"]

# Standardwerte aller Eingaben (Schluessel = Widget-Key)
DEFAULTS = {
    # Lastprofil
    "lastquelle": LASTQUELLEN[0],
    "csv_einheit": "kW (mittlere Leistung)",
    "csv_spalte": None,
    "grundlast_w": 150,
    "spitze_morgens_kw": 0.7,
    "spitze_mittags_kw": 0.5,
    "spitze_abends_kw": 1.0,
    "winterzuschlag": 25,
    "zufallsspitzen": True,
    "eauto_aktiv": False,
    "eauto_km": 12000,
    "eauto_verbrauch": 18.0,
    "eauto_ladeleistung": 11.0,
    "eauto_ladetage": 3,
    "eauto_strategie": "abends",
    # PV-Anlage
    "standort": "Leipzig",
    "kwp": 9.9,
    "neigung": 35,
    "azimut": 0,
    "temp_koeff": -0.35,
    "noct": 45,
    "systemverluste": 14.0,
    "wr_leistung": 0.0,
    # Speicher
    "kap_kwh": 10.0,
    "sp_wirkungsgrad": 92.0,
    "sp_leistung": 5.0,
    "soc_min": 10,
    "selbstentladung": 2.0,
    "einspeisegrenze": 100,
    # Wirtschaftlichkeit
    "invest_pv": 1300,
    "invest_sp": 600,
    "betriebskosten": 1.5,
    "strompreis": 35.0,
    "preissteigerung": 2.0,
    "verguetung": 7.9,
    "zins": 3.0,
    "degradation": 0.5,
    "laufzeit": 25,
}


def initialisiere():
    """Setzt Standardwerte und verhindert, dass Streamlit Widget-Werte beim
    Seitenwechsel verwirft (Neuzuweisung des eigenen Werts)."""
    for k, v in DEFAULTS.items():
        if k not in st.session_state:
            st.session_state[k] = v
        else:
            st.session_state[k] = st.session_state[k]
    st.session_state.setdefault("csv_bytes", None)
    st.session_state.setdefault("csv_name", None)


def zuruecksetzen():
    for k, v in DEFAULTS.items():
        st.session_state[k] = v
    st.session_state["csv_bytes"] = None
    st.session_state["csv_name"] = None


def ss(key):
    return st.session_state.get(key, DEFAULTS.get(key))


# --------------------------------------------------------------------------- Parameter
def last_parameter() -> LastParameter:
    return LastParameter(float(ss("grundlast_w")), float(ss("spitze_morgens_kw")),
                         float(ss("spitze_mittags_kw")), float(ss("spitze_abends_kw")),
                         float(ss("winterzuschlag")), bool(ss("zufallsspitzen")))


def eauto_parameter() -> EAutoParameter:
    return EAutoParameter(bool(ss("eauto_aktiv")), float(ss("eauto_km")), float(ss("eauto_verbrauch")),
                          float(ss("eauto_ladeleistung")), int(ss("eauto_ladetage")), str(ss("eauto_strategie")))


def pv_parameter() -> PVParameter:
    return PVParameter(float(ss("kwp")), float(ss("neigung")), float(ss("azimut")), float(ss("temp_koeff")),
                       float(ss("noct")), float(ss("systemverluste")), float(ss("wr_leistung")))


def speicher_parameter(kap: float | None = None) -> SpeicherParameter:
    return SpeicherParameter(float(ss("kap_kwh") if kap is None else kap), float(ss("sp_wirkungsgrad")),
                             float(ss("sp_leistung")), float(ss("soc_min")), 50.0, float(ss("selbstentladung")))


def netz_parameter() -> NetzParameter:
    return NetzParameter(float(ss("einspeisegrenze")))


def wirtschaft_parameter() -> WirtschaftParameter:
    return WirtschaftParameter(float(ss("invest_pv")), float(ss("invest_sp")), float(ss("betriebskosten")),
                               float(ss("strompreis")), float(ss("preissteigerung")), float(ss("verguetung")),
                               20, float(ss("zins")), float(ss("degradation")), int(ss("laufzeit")))


# --------------------------------------------------------------------------- Caches
@st.cache_data(show_spinner=False)
def wetterjahr(standort: str) -> pd.DataFrame:
    return erzeuge_wetterjahr(STANDORTE[standort])


@st.cache_data(show_spinner=False)
def pv_stunden(standort: str, p: PVParameter) -> pd.DataFrame:
    return simuliere_pv_stuendlich(wetterjahr(standort), p)


@st.cache_data(show_spinner=False)
def csv_einlesen(inhalt: bytes):
    """Liefert (CSVRohdaten, Fehlertext)."""
    try:
        return lese_csv(inhalt), None
    except CSVFehler as e:
        return None, str(e)


@st.cache_data(show_spinner=False)
def csv_lastgang(inhalt: bytes, spalte: str, einheit: str):
    roh, fehler = csv_einlesen(inhalt)
    if fehler:
        return None, fehler
    try:
        return erstelle_lastgang(roh, spalte, einheit), None
    except CSVFehler as e:
        return None, str(e)


def achsen_schluessel(zeitachse: pd.DatetimeIndex) -> tuple[str, int]:
    """Hashbarer Schluessel einer lueckenlosen 15-min-Zeitachse (Start, Anzahl)."""
    return str(zeitachse[0]), len(zeitachse)


def achse(schluessel: tuple[str, int]) -> pd.DatetimeIndex:
    return pd.date_range(schluessel[0], periods=schluessel[1], freq="15min")


@st.cache_data(show_spinner=False)
def generator_last(p: LastParameter, achse_key: tuple[str, int]) -> pd.Series:
    return erzeuge_haushaltslast(p, achse(achse_key))


@st.cache_data(show_spinner=False)
def eauto_last(p: EAutoParameter, achse_key: tuple[str, int]) -> pd.Series:
    return erzeuge_eauto_last(p, achse(achse_key))


@st.cache_data(show_spinner=False)
def simulation(achse_key: tuple[str, int], last_kw: np.ndarray, pv_h: np.ndarray, kwp: float,
               sp: SpeicherParameter, netz: NetzParameter):
    return _simuliere(achse(achse_key), last_kw, pv_h, kwp, sp, netz)


# --------------------------------------------------------------------------- Gesamtablauf
@dataclass
class Lastdaten:
    df: pd.DataFrame            # Spalten haushalt, eauto, last [kW]
    quelle: str
    hinweise: list
    fehler: str | None
    roh: object | None          # CSVRohdaten (fuer Spaltenauswahl)


def csv_inhalt() -> tuple[bytes | None, str | None]:
    quelle = ss("lastquelle")
    if quelle == "Beispiel-Lastgang (CSV)":
        return BEISPIEL_CSV.read_bytes(), BEISPIEL_CSV.name
    if quelle == "Eigene CSV-Datei":
        return st.session_state.get("csv_bytes"), st.session_state.get("csv_name")
    return None, None


def lastdaten() -> Lastdaten:
    quelle = ss("lastquelle")
    hinweise, fehler, roh = [], None, None
    haushalt = None
    if quelle != "Last-Generator":
        inhalt, name = csv_inhalt()
        if inhalt is None:
            fehler = "Es wurde noch keine CSV-Datei hochgeladen. Bis dahin wird der Last-Generator verwendet."
        else:
            roh, fehler = csv_einlesen(inhalt)
            if roh is not None:
                spalte = ss("csv_spalte")
                if spalte not in roh.wertspalten:
                    spalte = roh.wertspalten[0]
                lg, fehler = csv_lastgang(inhalt, spalte, ss("csv_einheit"))
                if lg is not None:
                    haushalt = lg.leistung_kw
                    hinweise = lg.hinweise
        if fehler:
            fehler = f"{fehler} Es wird ersatzweise der Last-Generator verwendet."

    if haushalt is None:
        zeitachse = referenz_zeitachse()
        haushalt = generator_last(last_parameter(), achsen_schluessel(zeitachse))
        quelle_text = "Last-Generator"
    else:
        zeitachse = haushalt.index
        quelle_text = "Beispiel-Lastgang" if quelle.startswith("Beispiel") else f"CSV: {st.session_state.get('csv_name')}"

    auto = eauto_last(eauto_parameter(), achsen_schluessel(zeitachse))
    df = pd.DataFrame({"haushalt": haushalt.to_numpy(), "eauto": auto.to_numpy()}, index=zeitachse)
    df["last"] = df["haushalt"] + df["eauto"]
    return Lastdaten(df, quelle_text, hinweise, fehler, roh)


@dataclass
class Ergebnis:
    last: Lastdaten
    pv_h: pd.DataFrame
    bilanz: pd.DataFrame
    kpi: dict
    bilanz_ohne_speicher: pd.DataFrame
    kpi_ohne_speicher: dict
    wirtschaft: dict
    wirtschaft_ohne_speicher: dict
    jahresfaktor: float


def berechne() -> Ergebnis:
    ld = lastdaten()
    pv_h = pv_stunden(ss("standort"), pv_parameter())
    z = achsen_schluessel(ld.df.index)
    last = ld.df["last"].to_numpy()
    kwp = float(ss("kwp"))
    bilanz, kpi = simulation(z, last, pv_h["p_ac_kw"].to_numpy(), kwp, speicher_parameter(), netz_parameter())
    bilanz0, kpi0 = simulation(z, last, pv_h["p_ac_kw"].to_numpy(), kwp, speicher_parameter(0.0), netz_parameter())
    faktor = 365.0 / (len(ld.df) / 96.0)
    w = wirtschaft_parameter()
    wi = wirtschaftlichkeit(kwp, float(ss("kap_kwh")), kpi, w, faktor)
    wi0 = wirtschaftlichkeit(kwp, 0.0, kpi0, w, faktor)
    return Ergebnis(ld, pv_h, bilanz, kpi, bilanz0, kpi0, wi, wi0, faktor)


# --------------------------------------------------------------------------- Plausibilitaet
def plausibilitaet(erg: Ergebnis | None = None) -> list[tuple[str, str]]:
    """Prueft die Eingaben auf unpassende Kombinationen. Rueckgabe: (Stufe, Text)."""
    m = []
    kwp, kap = float(ss("kwp")), float(ss("kap_kwh"))
    if kwp <= 0:
        m.append(("error", "Die PV-Leistung muss größer als 0 kWp sein."))
    if ss("azimut") is not None and abs(float(ss("azimut"))) > 135 and float(ss("neigung")) > 15:
        m.append(("warning", "Die Module sind nach Norden ausgerichtet. Das reduziert den Ertrag deutlich "
                             "(ca. 25 bis 40 %). Bitte Ausrichtung prüfen."))
    wr = float(ss("wr_leistung"))
    if 0 < wr < 0.6 * kwp:
        m.append(("warning", f"Der Wechselrichter ({wr:.1f} kW) ist im Verhältnis zur PV-Leistung sehr klein. "
                             "Es kommt zu hohen Abregelungsverlusten."))
    if kap > 0:
        if float(ss("sp_leistung")) < 0.2 * kap:
            m.append(("warning", "Die Speicherleistung ist im Verhältnis zur Kapazität sehr gering (< 0,2 C). "
                                 "Der Speicher kann abends nicht schnell genug entladen werden."))
        if float(ss("sp_wirkungsgrad")) < 80:
            m.append(("warning", "Ein Speicherwirkungsgrad unter 80 % ist für Lithium-Speicher unüblich "
                                 "(typisch 88 bis 95 %)."))
        if kwp > 0 and kap > 2.0 * kwp:
            m.append(("warning", f"Die Speicherkapazität ({kap:.1f} kWh) ist sehr groß im Verhältnis zur "
                                 f"PV-Leistung ({kwp:.1f} kWp). Faustregel: ca. 1 bis 1,5 kWh je kWp."))
    if float(ss("verguetung")) >= float(ss("strompreis")):
        m.append(("warning", "Die Einspeisevergütung ist größer als der Strompreis. Eigenverbrauch lohnt sich dann "
                             "nicht. Bitte Eingaben prüfen."))
    if erg is not None:
        e_tag = erg.kpi["last"] / (len(erg.bilanz) / 96.0)
        if kap > 0 and kap > 1.5 * e_tag:
            m.append(("info", f"Die Speicherkapazität übersteigt den 1,5-fachen mittleren Tagesverbrauch "
                              f"({e_tag:.1f} kWh/Tag). Der Speicher wird selten vollständig genutzt."))
        if erg.kpi["abregelung"] > 0.03 * max(erg.kpi["pv"], 1):
            m.append(("info", f"Durch Einspeise- oder Wechselrichterbegrenzung gehen "
                              f"{erg.kpi['abregelung']:.0f} kWh PV-Energie verloren (Abregelung)."))
    return m


def zeige_csv_hinweise(erg: Ergebnis):
    """Fasst die Hinweise zur CSV-Datei in einem Kasten zusammen (Ergebnisseiten)."""
    if erg.last.fehler:
        st.error(erg.last.fehler, icon=":material/error:")
    if erg.last.hinweise:
        st.warning(f"**Hinweise zum Lastgang ({erg.last.quelle})**\n\n"
                   + "\n".join(f"- {h}" for h in erg.last.hinweise), icon=":material/warning:")


def zeige_plausibilitaet(erg: Ergebnis | None = None):
    for stufe, text in plausibilitaet(erg):
        {"error": st.error, "warning": st.warning, "info": st.info}[stufe](text, icon={
            "error": ":material/error:", "warning": ":material/warning:", "info": ":material/info:"}[stufe])
