"""Seite 1: Verbrauch & Lastprofil (CSV-Upload, Last-Generator, E-Auto)."""

import plotly.graph_objects as go
import streamlit as st

from pv_sim.csv_import import EINHEITEN
from ui import zustand
from ui.diagramme import MONATE, lastgang_heatmap, mittlerer_tag
from ui.stil import FARBEN, fusszeile, kacheln, layout, seitenkopf, tabelle, zahl, zeige

seitenkopf("1", "Verbrauch & Lastprofil",
           "Legen Sie fest, wie viel Strom wann verbraucht wird: aus einer gemessenen CSV-Datei oder "
           "mit dem interaktiven Last-Generator. Ein E-Auto kann in beiden Fällen ergänzt werden.")

links, rechts = st.columns([1, 1.9], gap="large")

# --------------------------------------------------------------------------- Eingaben
with links:
    st.markdown("#### Datenquelle")
    st.radio("Woher stammt der Haushaltsverbrauch?", zustand.LASTQUELLEN, key="lastquelle",
             captions=["Synthetisches Profil aus Reglern", "Mitgelieferter Jahreslastgang (4-Personen-Haushalt)",
                       "Eigener Lastgang, z. B. vom Smart Meter"])
    quelle = zustand.ss("lastquelle")

    if quelle == "Eigene CSV-Datei":
        datei = st.file_uploader("CSV-Datei hochladen", type=["csv", "txt"],
                                 help="Zeitstempel und Leistungs- oder Energiewerte, 1- bis 60-min-Raster.")
        if datei is not None:
            st.session_state["csv_bytes"] = datei.getvalue()
            st.session_state["csv_name"] = datei.name
        elif st.session_state.get("csv_name"):
            st.caption(f"Geladen: **{st.session_state['csv_name']}**")
        with st.expander("Erwartetes Dateiformat", icon=":material/help:"):
            st.markdown(
                """
- Eine Spalte mit **Zeitstempel** (z. B. `01.01.2025 00:15` oder `2025-01-01 00:15:00`)
- Mindestens eine Spalte mit **Zahlenwerten** (Leistung in W/kW oder Energie je Intervall in Wh/kWh)
- Trennzeichen `;` oder `,`, Dezimalkomma oder -punkt werden automatisch erkannt
- Auflösung 1 bis 60 Minuten, Zeitraum mindestens 7 Tage (ideal: 1 Jahr)
```
Zeitstempel;Leistung_kW
01.01.2025 00:00;0,132
01.01.2025 00:15;0,181
```
"""
            )
            for name in ["Lastgang_Haushalt_2025_15min.csv", "Lastgang_fehlerhaft_Demo.csv"]:
                pfad = zustand.BEISPIEL_CSV.parent / name
                st.download_button(f"{name} herunterladen", pfad.read_bytes(), file_name=name,
                                   mime="text/csv", icon=":material/download:")

    if quelle != "Last-Generator":
        inhalt, _ = zustand.csv_inhalt()
        if inhalt is not None:
            roh, fehler = zustand.csv_einlesen(inhalt)
            if roh is not None:
                if zustand.ss("csv_spalte") not in roh.wertspalten:
                    st.session_state["csv_spalte"] = roh.wertspalten[0]
                c1, c2 = st.columns(2)
                c1.selectbox("Wertespalte", roh.wertspalten, key="csv_spalte")
                c2.selectbox("Einheit der Werte", list(EINHEITEN), key="csv_einheit")
                st.caption(f"Erkannt: Trennzeichen „{roh.trennzeichen.replace(chr(9), 'Tab')}“, "
                           f"Dezimalzeichen „{roh.dezimal}“, Zeitspalte „{roh.zeitspalte or '–'}“, "
                           f"{len(roh.df):,} Zeilen".replace(",", "."))

    if quelle == "Last-Generator":
        st.markdown("#### Last-Generator")
        st.slider("Grundlast [W]", 0, 800, step=10, key="grundlast_w",
                  help="Dauerhaft anliegende Leistung: Kühlgeräte, Router, Standby, Umwälzpumpe.")
        st.slider("Morgenspitze [kW]", 0.0, 4.0, step=0.1, key="spitze_morgens_kw",
                  help="Frühstück, Kaffeemaschine, Föhn – werktags ca. 6:45 Uhr, am Wochenende später.")
        st.slider("Mittagsspitze [kW]", 0.0, 4.0, step=0.1, key="spitze_mittags_kw",
                  help="Kochen am Mittag (am Wochenende stärker).")
        st.slider("Abendspitze [kW]", 0.0, 5.0, step=0.1, key="spitze_abends_kw",
                  help="Kochen, Beleuchtung, Unterhaltung – ca. 19 Uhr.")
        st.slider("Mehrverbrauch im Winter [%]", 0, 80, step=5, key="winterzuschlag",
                  help="Saisonaler Unterschied zwischen Winter und Sommer (Licht, Aufenthalt im Haus).")
        st.toggle("Zufällige Lastspitzen (Wasserkocher, Waschmaschine …)", key="zufallsspitzen")

    st.markdown("#### E-Auto")
    st.toggle("E-Auto zuhause laden", key="eauto_aktiv")
    if zustand.ss("eauto_aktiv"):
        st.slider("Jahresfahrleistung [km]", 2000, 40000, step=1000, key="eauto_km")
        c1, c2 = st.columns(2)
        c1.slider("Verbrauch [kWh/100 km]", 12.0, 30.0, step=0.5, key="eauto_verbrauch")
        c2.select_slider("Ladeleistung [kW]", options=[2.3, 3.7, 7.4, 11.0, 22.0], key="eauto_ladeleistung")
        st.slider("Ladevorgänge pro Woche", 1, 7, key="eauto_ladetage")
        st.segmented_control("Ladezeitpunkt", ["abends", "mittags", "nachts"], key="eauto_strategie",
                             format_func={"abends": "Abends (18 Uhr)", "mittags": "Mittags (PV-optimiert)",
                                          "nachts": "Nachts (23 Uhr)"}.get,
                             help="Mittags laden erhöht den PV-Eigenverbrauch (Fahrzeug muss zuhause sein).")
        if not zustand.ss("eauto_strategie"):
            st.session_state["eauto_strategie"] = "abends"
        e = zustand.eauto_parameter().jahresenergie_kwh
        st.caption(f"Ladeenergie: **{zahl(e)} kWh/a** · je Ladevorgang ca. "
                   f"{zahl(e / (52 * zustand.ss('eauto_ladetage')), 1)} kWh")

# --------------------------------------------------------------------------- Ergebnisse
ld = zustand.lastdaten()
with rechts:
    if ld.fehler:
        st.error(ld.fehler, icon=":material/error:")
    for h in ld.hinweise:
        st.warning(h, icon=":material/warning:")

    df = ld.df
    tage = len(df) / 96
    f = 365 / tage
    e_ges = df["last"].sum() * 0.25
    e_auto = df["eauto"].sum() * 0.25
    kacheln([
        {"label": "Jahresverbrauch", "wert": zahl(e_ges * f), "einheit": "kWh",
         "sub": "hochgerechnet" if abs(f - 1) > 0.02 else ld.quelle, "farbe": FARBEN["last"]},
        {"label": "davon E-Auto", "wert": zahl(e_auto * f), "einheit": "kWh",
         "sub": f"{zahl(e_auto / e_ges * 100 if e_ges else 0, 1)} % Anteil", "farbe": FARBEN["eauto"]},
        {"label": "Spitzenlast", "wert": zahl(df["last"].max(), 2), "einheit": "kW",
         "sub": f"am {df['last'].idxmax():%d.%m. %H:%M} Uhr", "farbe": FARBEN["netzbezug"]},
        {"label": "Grundlast (5 %-Quantil)", "wert": zahl(df["haushalt"].quantile(0.05) * 1000), "einheit": "W",
         "sub": f"Mittel {zahl(df['last'].mean() * 1000)} W", "farbe": FARBEN["haushalt"]},
    ])

    t1, t2, t3, t4 = st.tabs(["Mittlerer Tagesgang", "Lastgang-Heatmap", "Monatsverbrauch", "Statistik & Daten"])
    with t1:
        zeige(mittlerer_tag(df["last"]))
        st.caption("Durchgezogen: Werktag, gepunktet: Wochenende. Mittelwert über alle Tage der jeweiligen Jahreszeit.")
    with t2:
        zeige(lastgang_heatmap(df["last"], einheit="kW"))
        st.caption("Jede Spalte ist ein Tag, jede Zeile eine Viertelstunde. Helle Felder = geringe, "
                   "dunkle Felder = hohe Leistung.")
    with t3:
        m = df[["haushalt", "eauto"]].resample("MS").sum() * 0.25
        fig = go.Figure()
        x = [MONATE[d.month - 1] for d in m.index]
        fig.add_bar(x=x, y=m["haushalt"], name="Haushalt", marker_color=FARBEN["haushalt"],
                    hovertemplate="%{y:.0f} kWh")
        if m["eauto"].sum() > 0:
            fig.add_bar(x=x, y=m["eauto"], name="E-Auto", marker_color=FARBEN["eauto"], hovertemplate="%{y:.0f} kWh")
        fig.update_layout(barmode="stack")
        fig.update_yaxes(title_text="Energie [kWh]")
        zeige(layout(fig, hoehe=360))
    with t4:
        st.markdown("**Statistische Kennwerte der 15-min-Leistung (Pandas `describe()`)**")
        stat = df.rename(columns={"haushalt": "Haushalt [kW]", "eauto": "E-Auto [kW]", "last": "Gesamt [kW]"}).describe()
        stat.index = ["Anzahl", "Mittelwert", "Std.-Abw.", "Minimum", "25 %", "Median", "75 %", "Maximum"]
        tabelle(stat.style.format("{:.3f}"))
        st.markdown("**Auszug der Zeitreihe**")
        tabelle(df.head(96).rename(columns={"haushalt": "Haushalt [kW]", "eauto": "E-Auto [kW]",
                                            "last": "Gesamt [kW]"}), height=260)
        st.download_button("Lastprofil als CSV exportieren",
                           df.to_csv(sep=";", decimal=",", index_label="Zeitstempel").encode("utf-8-sig"),
                           file_name="lastprofil_15min.csv", mime="text/csv", icon=":material/download:")

st.page_link("seiten/anlage.py", label="Weiter zu 2 · PV-Anlage & Speicher", icon=":material/arrow_forward:")
fusszeile()
