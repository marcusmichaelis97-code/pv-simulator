"""Startseite: Projektueberblick, Arbeitsablauf und Schnellergebnis."""

import streamlit as st

from ui import zustand
from ui.diagramme import sankey
from ui.stil import FARBEN, fusszeile, kacheln, zahl, zeige

st.markdown(
    """
<div class="pv-hero"><div class="sonne"></div>
<h1>Simulation &amp; Dimensionierung von PV-Anlagen mit Batteriespeicher</h1>
<p>Die App verknüpft die Analyse realer Lastgänge (CSV) mit einem interaktiven Last-Generator und simuliert
das Zusammenspiel von PV-Anlage, Batteriespeicher und Verbrauchern in einer chronologischen
15-Minuten-Energiebilanz über ein ganzes Jahr – inklusive Wirtschaftlichkeit und Dimensionierungshilfe.</p>
</div>
""",
    unsafe_allow_html=True,
)

erg = zustand.berechne()
k, w = erg.kpi, erg.wirtschaft
f = erg.jahresfaktor

st.subheader("Ergebnis der aktuellen Konfiguration")
kacheln([
    {"label": "PV-Ertrag", "wert": zahl(k["pv"] * f), "einheit": "kWh/a",
     "sub": f"{zahl(k['pv'] * f / max(zustand.ss('kwp'), 0.01))} kWh/kWp", "farbe": FARBEN["pv"]},
    {"label": "Verbrauch", "wert": zahl(k["last"] * f), "einheit": "kWh/a", "sub": erg.last.quelle,
     "farbe": FARBEN["last"]},
    {"label": "Autarkiegrad", "wert": zahl(k["autarkie"], 1), "einheit": "%",
     "sub": f"ohne Speicher: {zahl(erg.kpi_ohne_speicher['autarkie'], 1)} %", "farbe": FARBEN["entladen"]},
    {"label": "Eigen\u00adverbrauchs\u00adquote", "wert": zahl(k["eigenverbrauchsquote"], 1), "einheit": "%",
     "sub": f"ohne Speicher: {zahl(erg.kpi_ohne_speicher['eigenverbrauchsquote'], 1)} %", "farbe": FARBEN["direkt"]},
    {"label": "Amortisation", "wert": zahl(w["amortisation_statisch"], 1), "einheit": "Jahre",
     "sub": f"Invest {zahl(w['invest']['gesamt'])} €", "farbe": "#0EA5E9"},
])

c1, c2 = st.columns([1.15, 1])
with c1:
    zeige(sankey(k, "Energiefluss im Simulationszeitraum"))
with c2:
    st.markdown("#### So arbeiten Sie mit der App")
    schritte = [
        ("1", "Verbrauch festlegen", "CSV-Lastgang hochladen oder Haushaltslast mit Reglern für Grundlast, "
                                     "Lastspitzen und E-Auto erzeugen.", "seiten/lastprofil.py"),
        ("2", "Anlage konfigurieren", "Standort, PV-Leistung, Ausrichtung, Neigung, Temperaturkoeffizient "
                                      "sowie Speicherkapazität und -wirkungsgrad eingeben.", "seiten/anlage.py"),
        ("3", "Energiefluss analysieren", "Tages- und Jahresverläufe, Energiebilanz und Kennzahlen.",
         "seiten/energiefluss.py"),
        ("4", "Wirtschaftlichkeit bewerten", "Stromgestehungskosten, Amortisation und Kapitalwert.",
         "seiten/wirtschaft.py"),
        ("5", "Dimensionieren", "Variantenvergleich verschiedener PV- und Speichergrößen.",
         "seiten/dimensionierung.py"),
    ]
    for nr, titel, text, seite in schritte:
        with st.container(border=True):
            a, b = st.columns([5, 2], vertical_alignment="center")
            a.markdown(f"**{nr} · {titel}**  \n<span style='color:#475569;font-size:.9rem'>{text}</span>",
                       unsafe_allow_html=True)
            b.page_link(seite, label="Öffnen", icon=":material/arrow_forward:")

zustand.zeige_csv_hinweise(erg)
zustand.zeige_plausibilitaet(erg)

with st.expander("Über dieses Projekt", icon=":material/school:"):
    st.markdown(
        """
**Projektarbeit im Rahmen des Technikerstudiums (Lernfeld 10 – Python, Pandas, Streamlit)**

| Anforderung | Umsetzung in der App |
|---|---|
| CSV-Upload | Seite 1: automatische Erkennung von Trennzeichen, Dezimalzeichen, Zeitformat und Einheit; Prüfung mit Warnhinweisen |
| Slider für Grundlast, Peaks, E-Auto | Seite 1: interaktiver Last-Generator und E-Auto-Ladeprofil (auch zusätzlich zur CSV) |
| Parameter PV und Speicher | Seite 2: PV-Leistung, Ausrichtung/Neigung, Temperaturkoeffizient, Speicherkapazität, Wirkungsgrad; Seite 4: Strompreis |
| Chronologische 15-min-Energiebilanz | Rechenkern `pv_sim/speicher.py` – 35.040 Zeitschritte pro Jahr |
| Stündliche PV-Ertragssimulation | `pv_sim/wetter.py` + `pv_sim/pv_ertrag.py` – Sonnenstand, Hay-Davies-Modell, Temperatur |
| Batteriedynamik mit Verlusten | Lade-/Entladewirkungsgrad, Leistungsgrenze, Tiefentladeschutz, Selbstentladung |
| Autarkie, Eigenverbrauch, LCOE, Amortisation | Seiten 3 und 4 |
| Dynamisches Tages-/Jahres-Energieflussdiagramm | Seite 3: Flussbild mit Zeitregler, Leistungsverläufe, Sankey-Diagramm |
| Chart für die Energiebilanz, Kennzahlen-Kacheln | Seiten 3 bis 5 |
| Verständliche Warnhinweise | CSV-Prüfung und Plausibilitätsprüfung aller Eingaben |
"""
    )
fusszeile()
