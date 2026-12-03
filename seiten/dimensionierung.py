"""Seite 5: Dimensionierung – Variantenrechnung ueber PV-Leistung und Speicherkapazitaet."""

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from pv_sim.modell import simuliere
from pv_sim.pv_ertrag import PVParameter
from pv_sim.wirtschaft import wirtschaftlichkeit
from ui import zustand
from ui.stil import FARBEN, fusszeile, kacheln, layout, seitenkopf, zahl, zeige

seitenkopf("5", "Dimensionierung",
           "Variantenrechnung: Für jede Kombination aus PV-Leistung und Speicherkapazität wird die komplette "
           "Jahressimulation durchgeführt. So lässt sich die technisch und wirtschaftlich sinnvolle Größe finden.")


@st.cache_data(show_spinner=False)
def variantenrechnung(achse_key, last_kw, standort, pv_basis: PVParameter, kwp_liste, kap_liste, extra_parameter):
    """extra_parameter: Tupel aller weiteren Parameter (Speicher, Netz, Wirtschaft), damit der Cache
    bei Aenderungen neu rechnet."""
    sp_basis, netz, w = extra_parameter
    pv_1kwp = zustand.pv_stunden(standort, PVParameter(1.0, pv_basis.neigung_grad, pv_basis.azimut_grad,
                                                       pv_basis.temp_koeff, pv_basis.noct, pv_basis.systemverluste, 0.0))
    zeitachse = zustand.achse(achse_key)
    faktor = 365.0 / (len(zeitachse) / 96.0)
    zeilen = []
    for kwp in kwp_liste:
        pv_h = pv_1kwp["p_ac_kw"].to_numpy() * kwp
        for kap in kap_liste:
            sp = type(sp_basis)(kap, sp_basis.wirkungsgrad, min(sp_basis.leistung_kw, max(kap, 0.5)) if kap > 0 else 0,
                                sp_basis.soc_min, sp_basis.soc_start, sp_basis.selbstentladung)
            _, k = simuliere(zeitachse, last_kw, pv_h, kwp, sp, netz)
            wi = wirtschaftlichkeit(kwp, kap, k, w, faktor)
            zeilen.append({"kwp": kwp, "kap": kap, "autarkie": k["autarkie"],
                           "eigenverbrauch": k["eigenverbrauchsquote"], "amortisation": wi["amortisation_statisch"],
                           "kapitalwert": wi["kapitalwert"], "rendite": wi["rendite"],
                           "invest": wi["invest"]["gesamt"], "lcoe": wi["lcoe_pv"] * 100,
                           "zyklen": k["vollzyklen"] * faktor})
    return pd.DataFrame(zeilen)


ld = zustand.lastdaten()
verbrauch_a = ld.df["last"].sum() * 0.25 * 365 / (len(ld.df) / 96)

with st.container(border=True):
    c1, c2, c3 = st.columns([1.2, 1.2, 1])
    kwp_bereich = c1.slider("PV-Leistung von … bis [kWp]", 1.0, 30.0, (3.0, 15.0), step=1.0)
    kap_bereich = c2.slider("Speicherkapazität von … bis [kWh]", 0.0, 30.0, (0.0, 15.0), step=1.0)
    stufen = c3.select_slider("Rasterpunkte je Achse", options=[4, 5, 6, 7, 8], value=6,
                              help="Mehr Punkte = feinere Auflösung, aber längere Rechenzeit.")
    st.caption(f"Grundlage: aktueller Verbrauch ({zahl(verbrauch_a)} kWh/a, {ld.quelle}), Standort, Ausrichtung, "
               "Speicherwirkungsgrad und Kostenparameter aus den Seiten 1, 2 und 4.")

kwp_liste = tuple(np.round(np.linspace(*kwp_bereich, stufen) * 2) / 2)   # 0,5-kWp-Raster
kap_liste = tuple(np.round(np.linspace(*kap_bereich, stufen) * 2) / 2)   # 0,5-kWh-Raster
pv = zustand.pv_parameter()
extra = (zustand.speicher_parameter(), zustand.netz_parameter(), zustand.wirtschaft_parameter())

with st.spinner(f"Simuliere {len(kwp_liste) * len(kap_liste)} Varianten mit je {len(ld.df):,} Zeitschritten …".replace(",", ".")):
    erg = variantenrechnung(zustand.achsen_schluessel(ld.df.index), ld.df["last"].to_numpy(), zustand.ss("standort"), pv,
                            kwp_liste, kap_liste, extra)

bestes = erg.loc[erg["kapitalwert"].idxmax()]
gueltig = erg.dropna(subset=["amortisation"])
schnellste = gueltig.loc[gueltig["amortisation"].idxmin()] if not gueltig.empty else None
# Effizienteste Autarkie: hoechste Autarkie, deren Kapitalwert >= 80 % des Optimums
grenze = bestes["kapitalwert"] * 0.8 if bestes["kapitalwert"] > 0 else bestes["kapitalwert"]
autark = erg[erg["kapitalwert"] >= grenze].sort_values("autarkie").iloc[-1]

kacheln([
    {"label": "Wirtschaftliches Optimum", "wert": f"{zahl(bestes['kwp'], 1)} kWp · {zahl(bestes['kap'], 1)} kWh",
     "sub": f"Kapitalwert {zahl(bestes['kapitalwert'])} € · Autarkie {zahl(bestes['autarkie'], 0)} %",
     "farbe": FARBEN["entladen"]},
    {"label": "Schnellste Amortisation",
     "wert": f"{zahl(schnellste['kwp'], 1)} kWp · {zahl(schnellste['kap'], 1)} kWh" if schnellste is not None else "–",
     "sub": f"{zahl(schnellste['amortisation'], 1)} Jahre" if schnellste is not None else "keine Amortisation",
     "farbe": "#0EA5E9"},
    {"label": "Hohe Autarkie, wirtschaftlich", "wert": f"{zahl(autark['kwp'], 1)} kWp · {zahl(autark['kap'], 1)} kWh",
     "sub": f"Autarkie {zahl(autark['autarkie'], 0)} % bei ≥ 80 % des max. Kapitalwerts", "farbe": FARBEN["pv"]},
    {"label": "Faustregel", "wert": f"{zahl(verbrauch_a / 1000, 1)} kWp · {zahl(verbrauch_a / 1000, 1)} kWh",
     "sub": "je 1.000 kWh Verbrauch ca. 1 kWp und 1 kWh", "farbe": FARBEN["verlust"]},
])

GROESSEN = {
    "Autarkiegrad [%]": ("autarkie", "Greens", ".0f"),
    "Eigenverbrauchsquote [%]": ("eigenverbrauch", "Oranges", ".0f"),
    "Kapitalwert [€]": ("kapitalwert", "RdYlGn", ",.0f"),
    "Amortisationszeit [Jahre]": ("amortisation", "RdYlGn_r", ".1f"),
    "Rendite IRR [%]": ("rendite", "RdYlGn", ".1f"),
    "Vollzyklen Speicher [1/a]": ("zyklen", "Blues", ".0f"),
}

a, b = st.columns([1.35, 1], gap="large")
with a:
    groesse = st.selectbox("Bewertungsgröße", list(GROESSEN), index=0)
    spalte, skala, fmt = GROESSEN[groesse]
    piv = erg.pivot(index="kap", columns="kwp", values=spalte)
    text = [[("–" if v != v else format(v, fmt).replace(",", "X").replace(".", ",").replace("X", "."))
             for v in zeile] for zeile in piv.to_numpy()]
    fig = go.Figure(go.Heatmap(z=piv.to_numpy(), x=[zahl(v, 1) for v in piv.columns], y=[zahl(v, 1) for v in piv.index],
                               colorscale=skala, text=text, texttemplate="%{text}", textfont=dict(size=11),
                               colorbar=dict(title=groesse.split(" [")[0], thickness=12),
                               hovertemplate="PV %{x} kWp, Speicher %{y} kWh<br>%{text}<extra></extra>"))
    fig.add_scatter(x=[zahl(bestes['kwp'], 1)], y=[zahl(bestes['kap'], 1)], mode="markers",
                    marker=dict(symbol="star", size=20, color="#0F172A", line=dict(color="white", width=1.5)),
                    name="wirtschaftliches Optimum", hoverinfo="skip")
    fig.update_xaxes(title_text="PV-Leistung [kWp]", type="category")
    fig.update_yaxes(title_text="Speicherkapazität [kWh]", type="category")
    zeige(layout(fig, hoehe=470))
with b:
    st.markdown("##### Autarkiegrad in Abhängigkeit der Speichergröße")
    fig2 = go.Figure()
    farben = ["#FDE68A", "#FCD34D", "#FBBF24", "#F59E0B", "#D97706", "#B45309", "#92400E", "#78350F"]
    for i, kwp in enumerate(kwp_liste):
        d = erg[erg["kwp"] == kwp]
        fig2.add_scatter(x=d["kap"], y=d["autarkie"], name=f"{zahl(kwp, 1)} kWp", mode="lines+markers",
                         line=dict(color=farben[min(i + (8 - len(kwp_liste)), 7)], width=2.2),
                         hovertemplate="%{y:.1f} %")
    fig2.update_xaxes(title_text="Speicherkapazität [kWh]")
    fig2.update_yaxes(title_text="Autarkiegrad [%]", range=[0, 100])
    zeige(layout(fig2, hoehe=420, hovermode="x unified"))
    st.caption("Der Zugewinn an Autarkie flacht mit wachsender Speichergröße ab (Sättigung): "
               "Ein großer Speicher wird im Winter mangels PV-Überschuss kaum gefüllt.")

with st.expander("Ergebnistabelle aller Varianten", icon=":material/table:"):
    zeigen = erg.rename(columns={"kwp": "PV [kWp]", "kap": "Speicher [kWh]", "autarkie": "Autarkie [%]",
                                 "eigenverbrauch": "Eigenverbrauch [%]", "amortisation": "Amortisation [a]",
                                 "kapitalwert": "Kapitalwert [€]", "rendite": "IRR [%]", "invest": "Investition [€]",
                                 "lcoe": "LCOE PV [ct/kWh]", "zyklen": "Vollzyklen [1/a]"})
    st.dataframe(zeigen.style.format("{:,.1f}", decimal=",", thousands=".", na_rep="–"), hide_index=True)

if st.button("Wirtschaftliches Optimum übernehmen", icon=":material/check_circle:", type="primary"):
    st.session_state["kwp"] = float(bestes["kwp"])
    st.session_state["kap_kwh"] = float(bestes["kap"])
    st.success(f"Übernommen: {zahl(bestes['kwp'], 1)} kWp und {zahl(bestes['kap'], 1)} kWh. "
               "Die Ergebnisse auf den Seiten 3 und 4 sind aktualisiert.")
fusszeile()
