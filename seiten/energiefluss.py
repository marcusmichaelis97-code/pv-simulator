"""Seite 3: Energiefluss & Energiebilanz (Tag / Woche / Monat / Jahr)."""

import datetime as dt

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from pv_sim.speicher import kennzahlen
from ui import zustand
from ui.diagramme import (energiefluss_svg, energiefluss_tagessummen, energiefluss_zeitreihe,
                          lastgang_heatmap, monatsbilanz, sankey)
from ui.stil import FARBEN, fusszeile, kacheln, seitenkopf, tabelle, zahl, zeige

MONATSNAMEN = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September",
               "Oktober", "November", "Dezember"]

seitenkopf("3", "Energiefluss & Energiebilanz",
           "Ergebnis der chronologischen 15-Minuten-Simulation: Wie wird der PV-Strom genutzt, "
           "wann lädt und entlädt der Speicher und wie viel Strom kommt noch aus dem Netz?")

erg = zustand.berechne()
df = erg.bilanz
kap = float(zustand.ss("kap_kwh"))
zustand.zeige_csv_hinweise(erg)
zustand.zeige_plausibilitaet(erg)

# --------------------------------------------------------------------------- Zeitraum
c1, c2, c3 = st.columns([1.3, 1, 2], vertical_alignment="bottom")
ansicht = c1.segmented_control("Zeitraum", ["Tag", "Woche", "Monat", "Jahr"], default="Tag", key="ansicht")
ansicht = ansicht or "Tag"
erster, letzter = df.index[0].date(), df.index[-1].date()


def _setze_datum(monat: int, tag: int):
    d = dt.date(erster.year, monat, tag)
    st.session_state["datum"] = min(max(d, erster), letzter)


st.session_state.setdefault("datum", min(max(dt.date(erster.year, 6, 21), erster), letzter))
if not (erster <= st.session_state["datum"] <= letzter):
    st.session_state["datum"] = erster
datum = c2.date_input("Datum", min_value=erster, max_value=letzter, key="datum", format="DD.MM.YYYY",
                      disabled=ansicht == "Jahr")
with c3:
    st.caption("Schnellauswahl")
    b1, b2, b3, b4 = st.columns(4)
    for spalte, (text, monat, tag) in zip([b1, b2, b3, b4], [("Sommer", 6, 21), ("Herbst", 9, 22),
                                                             ("Winter", 12, 21), ("Frühling", 3, 20)]):
        spalte.button(text, on_click=_setze_datum, args=(monat, tag), width="stretch")

start = pd.Timestamp(datum)
if ansicht == "Tag":
    ende = start + pd.Timedelta(days=1)
elif ansicht == "Woche":
    start = start - pd.Timedelta(days=start.dayofweek)
    ende = start + pd.Timedelta(days=7)
elif ansicht == "Monat":
    start = start.replace(day=1)
    ende = start + pd.offsets.MonthBegin(1)
else:
    start, ende = df.index[0], df.index[-1] + pd.Timedelta(minutes=15)
teil = df[(df.index >= start) & (df.index < ende)]
k = kennzahlen(teil, kapazitaet_kwh=kap)

titel = {"Tag": f"{start:%d.%m.%Y}", "Woche": f"Woche {start:%d.%m.} – {(ende - pd.Timedelta(days=1)):%d.%m.%Y}",
         "Monat": f"{MONATSNAMEN[start.month - 1]} {start.year}", "Jahr": "gesamter Simulationszeitraum"}[ansicht]

kacheln([
    {"label": "PV-Erzeugung", "wert": zahl(k["pv"], 1 if k["pv"] < 100 else 0), "einheit": "kWh", "farbe": FARBEN["pv"]},
    {"label": "Verbrauch", "wert": zahl(k["last"], 1 if k["last"] < 100 else 0), "einheit": "kWh", "farbe": FARBEN["last"]},
    {"label": "Autarkiegrad", "wert": zahl(k["autarkie"], 1), "einheit": "%", "farbe": FARBEN["entladen"],
     "sub": "Anteil Verbrauch aus PV + Speicher"},
    {"label": "Eigen\u00adverbrauchs\u00adquote", "wert": zahl(k["eigenverbrauchsquote"], 1), "einheit": "%",
     "farbe": FARBEN["direkt"], "sub": "Anteil PV-Strom vor Ort genutzt"},
    {"label": "Netzbezug", "wert": zahl(k["netzbezug"], 1 if k["netzbezug"] < 100 else 0), "einheit": "kWh",
     "farbe": FARBEN["netzbezug"], "sub": f"max. {zahl(k['max_netzbezug_kw'], 1)} kW"},
    {"label": "Einspeisung", "wert": zahl(k["einspeisung"], 1 if k["einspeisung"] < 100 else 0), "einheit": "kWh",
     "farbe": FARBEN["einspeisung"], "sub": f"max. {zahl(k['max_einspeisung_kw'], 1)} kW"},
])

t1, t2, t3, t4 = st.tabs(["Energieflussdiagramm", "Leistungsverlauf", "Energiebilanz", "Daten & Export"])

with t1:
    a, b = st.columns([1.05, 1], gap="large")
    with a:
        st.markdown("##### Momentaufnahme")
        if ansicht == "Jahr":
            st.info("Für die Momentaufnahme bitte Zeitraum „Tag“, „Woche“ oder „Monat“ wählen.")
        else:
            tag_df = df[(df.index >= pd.Timestamp(datum)) & (df.index < pd.Timestamp(datum) + pd.Timedelta(days=1))]
            zeiten = [t.strftime("%H:%M") for t in tag_df.index]
            standard = "12:00" if "12:00" in zeiten else zeiten[len(zeiten) // 2]
            uhrzeit = st.select_slider("Uhrzeit am gewählten Datum", options=zeiten, value=standard, key="uhrzeit")
            z = tag_df.iloc[zeiten.index(uhrzeit)]
            components.html(energiefluss_svg(z["pv"], z["last"], z["laden"], z["entladen"], z["netzbezug"],
                                     z["einspeisung"], z["soc_prozent"], kap,
                                     f"{pd.Timestamp(datum):%d.%m.%Y}, {uhrzeit} Uhr"), height=440)
            st.caption("Mittlere Leistungen der gewählten Viertelstunde. Die Linienstärke entspricht der Leistung, "
                       "die Bewegung zeigt die Flussrichtung.")
    with b:
        zeige(sankey(k, f"Energieflüsse · {titel}"))

with t2:
    if ansicht in ("Tag", "Woche"):
        st.markdown(f"##### Leistungsverlauf · {titel}")
        zeige(energiefluss_zeitreihe(teil, soc=kap > 0))
        st.caption("Oberhalb der Nulllinie: Woher kommt die Leistung für den Verbrauch? "
                   "Unterhalb: Wohin fließt der PV-Überschuss? Gelbe Linie = PV-Erzeugung, gepunktet = Verbrauch.")
    else:
        st.markdown(f"##### Energiesummen · {titel}")
        zeige(energiefluss_tagessummen(teil, "D" if ansicht == "Monat" else "W-MON"))
        st.caption(("Tagessummen" if ansicht == "Monat" else "Wochensummen") +
                   ": positiv = Deckung des Verbrauchs, negativ = Verwendung des PV-Überschusses.")
        if ansicht == "Jahr" and kap > 0:
            st.markdown("##### Ladezustand des Speichers über den gesamten Zeitraum")
            zeige(lastgang_heatmap(df["soc_prozent"], farbskala="Greens", einheit="%"))

with t3:
    zeige(monatsbilanz(df))
    a, b = st.columns(2)
    ko, kj = erg.kpi_ohne_speicher, erg.kpi
    vergleich = pd.DataFrame({
        "ohne Speicher": [ko["pv"], ko["last"], ko["direkt"], 0, 0, ko["einspeisung"], ko["netzbezug"],
                          ko["autarkie"], ko["eigenverbrauchsquote"]],
        f"mit Speicher ({zahl(kap, 1)} kWh)": [kj["pv"], kj["last"], kj["direkt"], kj["laden"], kj["entladen"],
                                               kj["einspeisung"], kj["netzbezug"], kj["autarkie"],
                                               kj["eigenverbrauchsquote"]],
    }, index=["PV-Erzeugung [kWh]", "Verbrauch [kWh]", "Direktverbrauch [kWh]", "Speicher geladen [kWh]",
              "Speicher entladen [kWh]", "Einspeisung [kWh]", "Netzbezug [kWh]", "Autarkiegrad [%]",
              "Eigenverbrauchsquote [%]"])
    with a:
        st.markdown("**Jahresbilanz: Einfluss des Speichers**")
        tabelle(vergleich.style.format("{:,.1f}", decimal=",", thousands="."))
    with b:
        st.markdown("**Bilanzkontrolle (Energieerhaltung)**")
        pv_summe = kj["direkt"] + kj["laden"] + kj["einspeisung"] + kj["abregelung"]
        last_summe = kj["direkt"] + kj["entladen"] + kj["netzbezug"]
        st.markdown(
            f"""
| Bilanz | Wert |
|---|---|
| PV = Direkt + Laden + Einspeisung + Abregelung | {zahl(kj['pv'], 1)} = {zahl(pv_summe, 1)} kWh |
| Verbrauch = Direkt + Entladen + Netzbezug | {zahl(kj['last'], 1)} = {zahl(last_summe, 1)} kWh |
| Speicher: Laden − Entladen − Verluste | {zahl(kj['laden'] - kj['entladen'] - kj['verlust_speicher'], 1)} kWh (= Änderung Ladezustand) |
| Vollzyklen des Speichers | {zahl(kj['vollzyklen'], 0)} |
"""
        )

with t4:
    export = df.rename(columns={"pv": "PV_kW", "last": "Verbrauch_kW", "direkt": "Direktverbrauch_kW",
                                "laden": "Speicher_laden_kW", "entladen": "Speicher_entladen_kW",
                                "einspeisung": "Einspeisung_kW", "abregelung": "Abregelung_kW",
                                "netzbezug": "Netzbezug_kW", "soc_kwh": "SoC_kWh", "soc_prozent": "SoC_Prozent",
                                "verlust_speicher": "Speicherverlust_kW"})
    tabelle(export.loc[teil.index].round(3), height=360)
    st.download_button("Gesamte Zeitreihe als CSV exportieren (15 min)",
                        export.round(4).to_csv(sep=";", decimal=",", index_label="Zeitstempel").encode("utf-8-sig"),
                        file_name="pv_simulation_15min.csv", mime="text/csv", icon=":material/download:")

st.page_link("seiten/wirtschaft.py", label="Weiter zu 4 · Wirtschaftlichkeit", icon=":material/arrow_forward:")
fusszeile()
