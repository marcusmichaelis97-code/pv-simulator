"""Seite 4: Wirtschaftlichkeit (LCOE, Amortisation, Kapitalwert)."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from ui import zustand
from ui.diagramme import cashflow_diagramm
from ui.stil import FARBEN, fusszeile, kacheln, layout, seitenkopf, tabelle, zahl, zeige

seitenkopf("4", "Wirtschaftlichkeit",
           "Stromgestehungskosten, Amortisationszeit und Kapitalwert auf Basis der simulierten Energiebilanz. "
           "Vergleich der Anlage mit und ohne Batteriespeicher.")

links, rechts = st.columns([1, 1.9], gap="large")
with links:
    st.markdown("#### Kosten & Preise")
    st.number_input("Investition PV inkl. Montage [€/kWp]", 500, 3000, step=50, key="invest_pv")
    st.number_input("Investition Speicher [€/kWh]", 200, 1500, step=25, key="invest_sp")
    st.slider("Strompreis Netzbezug [ct/kWh]", 15.0, 60.0, step=0.5, key="strompreis")
    st.slider("Einspeisevergütung [ct/kWh]", 0.0, 15.0, step=0.1, key="verguetung",
              help="Feste Vergütung über 20 Jahre, danach 0 ct/kWh (konservative Annahme).")
    with st.expander("Weitere Annahmen", icon=":material/settings:"):
        st.slider("Strompreissteigerung [%/a]", 0.0, 6.0, step=0.5, key="preissteigerung")
        st.slider("Betriebskosten [% der Investition pro Jahr]", 0.0, 4.0, step=0.1, key="betriebskosten",
                  help="Versicherung, Wartung, Zählermiete, Rücklage Wechselrichter.")
        st.slider("Kalkulationszinssatz [%]", 0.0, 8.0, step=0.25, key="zins")
        st.slider("Degradation der Module [%/a]", 0.0, 1.0, step=0.05, key="degradation")
        st.slider("Betrachtungszeitraum [Jahre]", 10, 30, key="laufzeit")

erg = zustand.berechne()
w, w0 = erg.wirtschaft, erg.wirtschaft_ohne_speicher
f = erg.jahresfaktor

with rechts:
    zustand.zeige_csv_hinweise(erg)
    zustand.zeige_plausibilitaet(erg)
    if abs(f - 1) > 0.02:
        st.warning(f"Der Lastgang umfasst nur {zahl(len(erg.bilanz) / 96)} Tage. Die Energiemengen wurden mit dem "
                   f"Faktor {zahl(f, 2)} auf ein Jahr hochgerechnet.", icon=":material/warning:")
    amort = w["amortisation_statisch"]
    kacheln([
        {"label": "Investition", "wert": zahl(w["invest"]["gesamt"]), "einheit": "€",
         "sub": f"PV {zahl(w['invest']['pv'])} € · Speicher {zahl(w['invest']['speicher'])} €", "farbe": "#0F172A"},
        {"label": "Stromgestehungskosten PV", "wert": zahl(w["lcoe_pv"] * 100, 1), "einheit": "ct/kWh",
         "sub": f"Netzstrom: {zahl(zustand.ss('strompreis'), 1)} ct/kWh", "farbe": FARBEN["pv"]},
        {"label": "Amortisation", "wert": "> " + str(zustand.ss("laufzeit")) if amort != amort else zahl(amort, 1),
         "einheit": "Jahre", "sub": f"dynamisch: {zahl(w['amortisation_dynamisch'], 1)} Jahre", "farbe": "#0EA5E9"},
        {"label": "Ersparnis im 1. Jahr", "wert": zahl(w["ersparnis_jahr1"]), "einheit": "€",
         "sub": f"Stromkosten {zahl(w['stromkosten_ohne_pv'])} → {zahl(w['stromkosten_mit_pv'])} €",
         "farbe": FARBEN["entladen"]},
        {"label": "Kapitalwert", "wert": zahl(w["kapitalwert"]), "einheit": "€",
         "sub": f"Rendite (IRR) {zahl(w['rendite'], 1)} %",
         "farbe": FARBEN["entladen"] if w["kapitalwert"] >= 0 else FARBEN["netzbezug"]},
    ])
    if amort != amort:
        st.error("Die Anlage amortisiert sich innerhalb des Betrachtungszeitraums nicht. Prüfen Sie Investitionskosten, "
                 "Strompreis und Dimensionierung.", icon=":material/error:")

    t1, t2, t3 = st.tabs(["Cashflow & Amortisation", "Variantenvergleich", "Cashflow-Tabelle"])
    with t1:
        zeige(cashflow_diagramm(w["cashflow"], w["invest"]["gesamt"],
                                w0["cashflow"] if zustand.ss("kap_kwh") > 0 else None))
        st.caption("Die Anlage hat sich amortisiert, sobald die kumulierte Kurve die Nulllinie schneidet. "
                   "Abgezinst: Zahlungen werden mit dem Kalkulationszins auf heute bezogen (dynamische Amortisation).")
    with t2:
        preis = zustand.ss("strompreis") / 100
        last_a = erg.kpi["last"] * f
        varianten = pd.DataFrame({
            "Ohne PV": [0, last_a * preis, 0, float("nan"), float("nan"), 0, 0],
            "PV ohne Speicher": [w0["invest"]["gesamt"], w0["stromkosten_mit_pv"], erg.kpi_ohne_speicher["autarkie"],
                                 w0["lcoe_pv"] * 100, w0["amortisation_statisch"], w0["kapitalwert"], w0["rendite"]],
            f"PV + {zahl(zustand.ss('kap_kwh'), 1)} kWh Speicher": [
                w["invest"]["gesamt"], w["stromkosten_mit_pv"], erg.kpi["autarkie"], w["lcoe_system"] * 100,
                w["amortisation_statisch"], w["kapitalwert"], w["rendite"]],
        }, index=["Investition [€]", "Stromkosten Jahr 1 [€]", "Autarkiegrad [%]", "Gestehungskosten [ct/kWh]",
                  "Amortisation [a]", "Kapitalwert [€]", "Rendite IRR [%]"])
        tabelle(varianten.style.format("{:,.1f}", decimal=",", thousands=".", na_rep="–"))
        st.caption("Gestehungskosten: bei „PV ohne Speicher“ bezogen auf die gesamte PV-Erzeugung, bei „PV + Speicher“ "
                   "bezogen auf den selbst genutzten Strom (inkl. Speicherkosten).")
        fig = go.Figure()
        namen = list(varianten.columns)
        fig.add_bar(x=namen, y=varianten.loc["Stromkosten Jahr 1 [€]"], marker_color=["#94A3B8", "#3B82F6", "#059669"],
                    text=[zahl(v) + " €" for v in varianten.loc["Stromkosten Jahr 1 [€]"]], textposition="outside",
                    hovertemplate="%{y:,.0f} €<extra></extra>")
        fig.update_yaxes(title_text="Stromkosten im 1. Jahr [€]")
        fig.update_layout(yaxis_range=[0, varianten.loc["Stromkosten Jahr 1 [€]"].max() * 1.2])
        zeige(layout(fig, hoehe=330, legende_unten=False))
    with t3:
        cf = w["cashflow"].rename(columns={
            "Strompreis_ct": "Strompreis [ct/kWh]", "Ersparnis_EUR": "Ersparnis [€]",
            "Einspeiseerloes_EUR": "Einspeiseerlös [€]", "Betriebskosten_EUR": "Betriebskosten [€]",
            "Netto_Cashflow_EUR": "Netto-Cashflow [€]", "Barwert_Cashflow_EUR": "Barwert [€]",
            "Kumuliert_EUR": "Kumuliert [€]", "Kumuliert_Barwert_EUR": "Kumuliert abgezinst [€]"}).set_index("Jahr")
        tabelle(cf.style.format("{:,.0f}", decimal=",", thousands=".").format(
            {"Strompreis [ct/kWh]": "{:,.1f}"}, decimal=",", thousands="."), height=420)
        st.download_button("Cashflow-Tabelle als CSV", cf.to_csv(sep=";", decimal=",").encode("utf-8-sig"),
                           file_name="cashflow.csv", mime="text/csv", icon=":material/download:")

st.page_link("seiten/dimensionierung.py", label="Weiter zu 5 · Dimensionierung", icon=":material/arrow_forward:")
fusszeile()
