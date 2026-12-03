"""
PV-Simulator – Simulation & Dimensionierung von PV-Anlagen mit Batteriespeicher
================================================================================

Start:   streamlit run app.py

Aufbau
  app.py            Einstiegspunkt: Seitenkonfiguration, Navigation, Seitenleiste
  pv_sim/           Rechenkern (ohne Streamlit, mit pytest getestet)
  ui/               Zustandsverwaltung, Gestaltung, Diagramme
  seiten/           Die einzelnen Seiten der App
  beispieldaten/    Beispiel-Lastgaenge im CSV-Format
"""

import streamlit as st

from ui import zustand
from ui.stil import css_einbinden, zahl

st.set_page_config(page_title="PV-Simulator", page_icon="☀️", layout="wide",
                   initial_sidebar_state="expanded")
css_einbinden()
zustand.initialisiere()

seiten = {
    "Übersicht": [
        st.Page("seiten/start.py", title="Start", icon=":material/home:", default=True),
    ],
    "Eingaben": [
        st.Page("seiten/lastprofil.py", title="1 · Verbrauch & Lastprofil", icon=":material/electric_meter:"),
        st.Page("seiten/anlage.py", title="2 · PV-Anlage & Speicher", icon=":material/solar_power:"),
    ],
    "Ergebnisse": [
        st.Page("seiten/energiefluss.py", title="3 · Energiefluss & Bilanz", icon=":material/insights:"),
        st.Page("seiten/wirtschaft.py", title="4 · Wirtschaftlichkeit", icon=":material/euro:"),
        st.Page("seiten/dimensionierung.py", title="5 · Dimensionierung", icon=":material/tune:"),
    ],
    "Dokumentation": [
        st.Page("seiten/methodik.py", title="Methodik & Formeln", icon=":material/menu_book:"),
    ],
}
navigation = st.navigation(seiten)

# ----------------------------------------------------------------- Seitenleiste: Kurzstatus
with st.sidebar:
    st.markdown("### ☀️ PV-Simulator")
    try:
        erg = zustand.berechne()
        k = erg.kpi
        st.markdown(
            f"""
**Aktuelle Konfiguration**
- Last: {erg.last.quelle}
- Verbrauch: {zahl(k['last'] * erg.jahresfaktor)} kWh/a
- PV: {zahl(zustand.ss('kwp'), 1)} kWp · Speicher: {zahl(zustand.ss('kap_kwh'), 1)} kWh

**Ergebnis**
- Autarkiegrad: **{zahl(k['autarkie'], 1)} %**
- Eigenverbrauch: **{zahl(k['eigenverbrauchsquote'], 1)} %**
"""
        )
        n_warn = len([m for m in zustand.plausibilitaet(erg) if m[0] in ("warning", "error")])
        if erg.last.fehler or erg.last.hinweise or n_warn:
            st.markdown(f"⚠️ {n_warn + len(erg.last.hinweise) + (1 if erg.last.fehler else 0)} Hinweis(e) beachten")
    except Exception as e:      # noqa: BLE001 – Seitenleiste darf die App nie blockieren
        st.caption(f"Status nicht verfügbar: {e}")
    st.button("Alle Eingaben zurücksetzen", on_click=zustand.zuruecksetzen, icon=":material/restart_alt:")

navigation.run()
