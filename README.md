# PV-Simulator – Simulation & Dimensionierung von PV-Anlagen mit Batteriespeicher

Webanwendung (Python · Pandas · Streamlit · Plotly) für die Projektarbeit im Technikerstudium.
Sie verknüpft die **Analyse realer Lastgänge (CSV)** mit einem **interaktiven Last-Generator** und simuliert
das Zusammenspiel von **PV-Anlage, Batteriespeicher und Verbrauchern** in einer chronologischen
**15-Minuten-Energiebilanz** über ein ganzes Jahr.

## Start

**Windows:** Doppelklick auf `start_app.bat` (installiert beim ersten Mal die Pakete).

**Manuell (Terminal im Ordner `PV_Webapp`):**
```
pip install -r requirements.txt
streamlit run app.py
```
Die App öffnet sich im Browser unter http://localhost:8501.

**Online (Streamlit Community Cloud, kostenlos):**
1. Auf https://share.streamlit.io mit dem GitHub-Konto anmelden.
2. „Create app“ → „Deploy a public app from GitHub“ wählen.
3. Repository `marcusmichaelis97-code/pv-simulator`, Branch `main`, Main file path `app.py` eintragen.
4. „Deploy“ klicken – nach ein bis zwei Minuten ist die App unter einer eigenen Adresse erreichbar.

**Tests des Rechenkerns:**
```
python -m pytest -v
```

## Seiten der App

| Seite | Inhalt |
|---|---|
| Start | Überblick, Ergebnis-Kacheln, Sankey-Energiefluss, Arbeitsablauf, Anforderungsabgleich |
| 1 · Verbrauch & Lastprofil | CSV-Upload mit Prüfung **oder** Last-Generator (Slider Grundlast, Morgen-/Mittags-/Abendspitze, Winterzuschlag), E-Auto (Fahrleistung, Ladeleistung, Ladezeitpunkt); Tagesgang, Heatmap, Monatswerte, Statistik |
| 2 · PV-Anlage & Speicher | Standort, kWp, Neigung, Azimut, Temperaturkoeffizient, NOCT, Systemverluste, Wechselrichter; Speicherkapazität, Wirkungsgrad, Leistung, SoC-Grenze, Selbstentladung, Einspeisebegrenzung; Monatsertrag, Tagesverläufe, Ausrichtungsdiagramm |
| 3 · Energiefluss & Bilanz | Tag/Woche/Monat/Jahr: animiertes Energieflussbild mit Uhrzeit-Regler, Sankey, Leistungsverlauf mit Ladezustand, Monatsbilanz, Bilanzkontrolle, CSV-Export |
| 4 · Wirtschaftlichkeit | Investition, Stromgestehungskosten (LCOE), statische/dynamische Amortisation, Kapitalwert, IRR, Vergleich ohne PV / ohne Speicher / mit Speicher, Cashflow-Tabelle |
| 5 · Dimensionierung | Variantenrechnung kWp × kWh (bis 64 Jahressimulationen), Heatmaps, Sättigungskurven, Optimum übernehmen |
| Methodik & Formeln | Alle Gleichungen, Annahmen, Grenzen und Quellen |

## Projektstruktur

```
PV_Webapp/
├── app.py                  Einstieg: Seitenkonfiguration, Navigation, Seitenleiste
├── pv_sim/                 Rechenkern – reines Python/NumPy/Pandas, ohne Streamlit
│   ├── standorte.py        Monatsstrahlung und -temperatur für 5 Standorte
│   ├── wetter.py           Sonnenstand, synthetisches Wetterjahr (8.760 h), Erbs-Modell
│   ├── pv_ertrag.py        Hay-Davies-Strahlung, NOCT-Zelltemperatur, P_DC/P_AC, Stunde → 15 min
│   ├── lastprofil.py       Last-Generator und E-Auto-Ladeprofil
│   ├── speicher.py         Chronologische 15-min-Energiebilanz mit Speicher, Kennzahlen
│   ├── wirtschaft.py       LCOE, Cashflow, Amortisation, Kapitalwert, IRR
│   ├── csv_import.py       CSV-Erkennung, Umrechnung, Prüfung mit Warnhinweisen
│   └── modell.py           Verknüpfung der Teilmodelle
├── ui/                     Oberfläche: Zustand/Caching, Gestaltung, Diagramme
├── seiten/                 Die sieben Seiten
├── beispieldaten/          Beispiel-Lastgang (1 Jahr, 15 min) und fehlerhafte Demo-Datei
├── tests/                  26 automatisierte Tests (pytest)
└── .streamlit/config.toml  Farbschema
```

## Beispieldaten

* `Lastgang_Haushalt_2025_15min.csv` – 35.040 Viertelstundenwerte, ca. 4.800 kWh/a, mit Urlaub im August
* `Lastgang_fehlerhaft_Demo.csv` – 30 Tage mit Lücke, negativem Wert und doppeltem Zeitstempel zur
  Vorführung der Warnhinweise

Erwartetes CSV-Format (Trennzeichen `;` oder `,`, Dezimalkomma oder -punkt werden erkannt):
```
Zeitstempel;Leistung_kW
01.01.2025 00:00;0,132
01.01.2025 00:15;0,181
```

## Wichtige Annahmen

* Das Wetterjahr ist synthetisch, aber monatsgenau auf langjährige Strahlungssummen kalibriert.
  Spezifischer Ertrag Leipzig, Süd, 35°: ca. 966 kWh/kWp.
* Zeitangaben in MEZ ohne Sommerzeit, keine Verschattung, keine Speicheralterung.
* Betriebsstrategie: eigenverbrauchsoptimiertes Laden (Überschussladen).
