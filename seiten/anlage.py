"""Seite 2: PV-Anlage & Speicher konfigurieren, PV-Ertrag analysieren."""

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from pv_sim.pv_ertrag import PVParameter, simuliere_pv_stuendlich
from pv_sim.standorte import STANDORT_NAMEN, STANDORTE
from ui import zustand
from ui.diagramme import MONATE, ausrichtungs_heatmap, monats_balken
from ui.stil import FARBEN, fusszeile, kacheln, layout, seitenkopf, zahl, zeige

seitenkopf("2", "PV-Anlage & Speicher",
           "Technische Parameter der Photovoltaikanlage und des Batteriespeichers. Der PV-Ertrag wird "
           "stündlich aus Sonnenstand, Strahlung, Ausrichtung, Neigung und Modultemperatur berechnet.")


@st.cache_data(show_spinner=False)
def ausrichtungs_tabelle(standort: str, temp_koeff: float) -> pd.DataFrame:
    """Relativer Jahresertrag fuer ein Raster aus Neigung und Azimut."""
    wetter = zustand.wetterjahr(standort)
    neigungen = list(range(0, 91, 10))
    azimute = list(range(-180, 181, 15))
    werte = np.zeros((len(neigungen), len(azimute)))
    for i, n in enumerate(neigungen):
        for j, a in enumerate(azimute):
            p = PVParameter(leistung_kwp=1.0, neigung_grad=n, azimut_grad=a, temp_koeff=temp_koeff)
            werte[i, j] = simuliere_pv_stuendlich(wetter, p)["p_ac_kw"].sum()
    tab = pd.DataFrame(werte / werte.max() * 100, index=neigungen, columns=azimute)
    return tab


links, rechts = st.columns([1, 1.9], gap="large")

with links:
    t_pv, t_sp = st.tabs(["☀️ PV-Anlage", "🔋 Speicher & Netz"])
    with t_pv:
        st.selectbox("Standort (Wetterdaten)", list(STANDORTE), key="standort", format_func=STANDORT_NAMEN.get,
                     help="Bestimmt Sonnenstand, Monatsstrahlung und Temperaturverlauf.")
        st.number_input("PV-Nennleistung [kWp]", min_value=0.5, max_value=100.0, step=0.1, key="kwp",
                        help="Summe der Modulleistungen unter Standard-Testbedingungen (STC).")
        st.slider("Neigung [°]", 0, 90, step=1, key="neigung", help="0° = waagerecht (Flachdach), 90° = senkrecht (Fassade).")
        st.slider("Ausrichtung / Azimut [°]", -180, 180, step=5, key="azimut",
                  help="0° = Süd, −90° = Ost, +90° = West, ±180° = Nord.")
        az = zustand.ss("azimut")
        richtung = ["Nord", "Nordost", "Ost", "Südost", "Süd", "Südwest", "West", "Nordwest", "Nord"][int(round((az + 180) / 45))]
        st.caption(f"Ausrichtung: **{richtung}**")
        st.slider("Temperaturkoeffizient Pmpp [%/K]", -0.60, -0.20, step=0.01, key="temp_koeff",
                  help="Leistungsänderung je Kelvin Zelltemperatur über 25 °C. Typisch: −0,26 (HJT) bis −0,40 (PERC).")
        with st.expander("Weitere Parameter", icon=":material/settings:"):
            st.slider("NOCT [°C]", 40, 50, key="noct", help="Nennbetriebstemperatur der Zelle bei 800 W/m², 20 °C, 1 m/s Wind.")
            st.slider("Systemverluste [%]", 5.0, 25.0, step=0.5, key="systemverluste",
                      help="Wechselrichter, Leitungen, Verschmutzung, Mismatch. PVGIS-Standard: 14 %.")
            st.number_input("Wechselrichter AC-Leistung [kW] (0 = unbegrenzt)", 0.0, 100.0, step=0.5, key="wr_leistung")

    with t_sp:
        st.slider("Speicherkapazität [kWh]", 0.0, 30.0, step=0.5, key="kap_kwh",
                  help="0 kWh = Anlage ohne Speicher.")
        st.slider("Speicherwirkungsgrad (Rundum) [%]", 70.0, 100.0, step=0.5, key="sp_wirkungsgrad",
                  help="Verhältnis entnommener zu eingespeicherter Energie inkl. Umrichter. Typisch: 88 bis 95 %.")
        st.slider("Max. Lade-/Entladeleistung [kW]", 0.5, 15.0, step=0.5, key="sp_leistung")
        st.slider("Minimaler Ladezustand (Tiefentladeschutz) [%]", 0, 50, key="soc_min")
        st.slider("Selbstentladung [% pro Monat]", 0.0, 10.0, step=0.5, key="selbstentladung")
        st.divider()
        st.slider("Einspeisebegrenzung [% der PV-Leistung]", 30, 100, step=5, key="einspeisegrenze",
                  help="100 % = keine Begrenzung. Z. B. 60 % bei Förderprogrammen oder Netzvorgaben.")

erg = zustand.berechne()
pvh = erg.pv_h
p = zustand.pv_parameter()

with rechts:
    zustand.zeige_plausibilitaet(erg)
    jahresertrag = pvh["p_ac_kw"].sum()
    ideal_dc = (p.leistung_kwp * pvh["poa"] / 1000).sum()
    temp_verlust = (1 - pvh["p_dc_kw"].sum() / ideal_dc) * 100 if ideal_dc > 0 else 0
    kacheln([
        {"label": "PV-Jahresertrag", "wert": zahl(jahresertrag), "einheit": "kWh", "farbe": FARBEN["pv"],
         "sub": f"Standort {STANDORT_NAMEN[zustand.ss('standort')]}"},
        {"label": "Spezifischer Ertrag", "wert": zahl(jahresertrag / p.leistung_kwp), "einheit": "kWh/kWp",
         "sub": "Deutschland typisch 850–1.100", "farbe": "#F97316"},
        {"label": "Einstrahlung Modulebene", "wert": zahl(pvh["poa"].sum() / 1000), "einheit": "kWh/m²",
         "sub": f"horizontal {zahl(STANDORTE[zustand.ss('standort')].ghi_jahr)} kWh/m²", "farbe": "#EAB308"},
        {"label": "Temperaturverluste", "wert": zahl(temp_verlust, 1), "einheit": "%",
         "sub": f"max. Zelltemp. {zahl(pvh['t_zelle'].max())} °C", "farbe": FARBEN["netzbezug"]},
        {"label": "Performance Ratio", "wert": zahl(jahresertrag / max(ideal_dc, 1e-9) * 100, 1), "einheit": "%",
         "sub": "Ertrag / (kWp · Einstrahlung)", "farbe": FARBEN["entladen"]},
    ])

    t1, t2, t3 = st.tabs(["Monatsertrag", "Tagesverläufe", "Einfluss der Ausrichtung"])
    with t1:
        m = pvh["p_ac_kw"].resample("MS").sum()
        zeige(monats_balken(m, FARBEN["pv"], "PV-Ertrag"))
    with t2:
        fig = go.Figure()
        farben = {6: "#F59E0B", 3: "#10B981", 9: "#14B8A6", 12: "#3B82F6"}
        namen = {6: "Juni", 3: "März", 9: "September", 12: "Dezember"}
        for mon in [6, 3, 9, 12]:
            sel = pvh[pvh.index.month == mon]
            mittel = sel.groupby(sel.index.hour)["p_ac_kw"].mean()
            maxi = sel.groupby(sel.index.hour)["p_ac_kw"].max()
            fig.add_scatter(x=mittel.index + 0.5, y=mittel.to_numpy(), name=f"{namen[mon]} – Mittel",
                            line=dict(color=farben[mon], width=2.5), hovertemplate="%{y:.2f} kW")
            fig.add_scatter(x=maxi.index + 0.5, y=maxi.to_numpy(), name=f"{namen[mon]} – bester Tag",
                            line=dict(color=farben[mon], width=1, dash="dot"), hovertemplate="%{y:.2f} kW")
        fig.update_xaxes(title_text="Uhrzeit (MEZ) [h]", range=[3, 22], tickvals=list(range(3, 23, 3)))
        fig.update_yaxes(title_text="AC-Leistung [kW]")
        zeige(layout(fig, hoehe=380, hovermode="x unified"))
        st.caption("Stündliche Mittelwerte bzw. Maximalwerte je Uhrzeit innerhalb des Monats.")
    with t3:
        with st.spinner("Berechne 250 Ausrichtungsvarianten …"):
            tab = ausrichtungs_tabelle(zustand.ss("standort"), float(zustand.ss("temp_koeff")))
        zeige(ausrichtungs_heatmap(tab, float(zustand.ss("neigung")), float(zustand.ss("azimut"))))
        opt = tab.stack().idxmax()
        st.caption(f"Optimum am Standort: Neigung {opt[0]}°, Azimut {opt[1]}°. Ihre Anlage erreicht "
                   f"ca. {zahl(np.interp(zustand.ss('azimut'), tab.columns, tab.loc[min(tab.index, key=lambda n: abs(n - zustand.ss('neigung')))]), 0)} % "
                   "des maximal möglichen Ertrags (Rasterwert).")

    with st.expander("Speicher: Kennwerte", icon=":material/battery_charging_full:", expanded=False):
        k = erg.kpi
        kap = zustand.ss("kap_kwh")
        kacheln([
            {"label": "Nutzbare Kapazität", "wert": zahl(kap * (1 - zustand.ss("soc_min") / 100), 1), "einheit": "kWh",
             "sub": f"brutto {zahl(kap, 1)} kWh", "farbe": FARBEN["entladen"]},
            {"label": "C-Rate", "wert": zahl(zustand.ss("sp_leistung") / kap if kap else 0, 2), "einheit": "1/h",
             "sub": "Leistung / Kapazität", "farbe": FARBEN["laden"]},
            {"label": "Vollzyklen", "wert": zahl(k["vollzyklen"] * erg.jahresfaktor), "einheit": "pro Jahr",
             "sub": "Entladeenergie / Kapazität", "farbe": "#0EA5E9"},
            {"label": "Speicherverluste", "wert": zahl(k["verlust_speicher"] * erg.jahresfaktor), "einheit": "kWh/a",
             "sub": "Wandlung + Selbstentladung", "farbe": FARBEN["verlust"]},
        ])

st.page_link("seiten/energiefluss.py", label="Weiter zu 3 · Energiefluss & Bilanz", icon=":material/arrow_forward:")
fusszeile()
