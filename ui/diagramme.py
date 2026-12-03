"""Diagramm-Bausteine (Plotly) fuer alle Seiten."""

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from .stil import FARBEN, NAMEN, layout, zahl

MONATE = ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"]


def energiefluss_zeitreihe(df: pd.DataFrame, titel: str = "", soc: bool = True) -> go.Figure:
    """Leistungsverlauf: oberhalb der Nulllinie die Deckung des Verbrauchs,
    unterhalb die Verwendung des PV-Ueberschusses. Darunter der Speicher-Ladezustand."""
    zeilen = 2 if soc else 1
    fig = make_subplots(rows=zeilen, cols=1, shared_xaxes=True, vertical_spacing=0.06,
                        row_heights=[0.74, 0.26] if soc else [1.0])
    x = df.index
    for k in ["direkt", "entladen", "netzbezug"]:
        fig.add_trace(go.Scatter(x=x, y=df[k], name=NAMEN[k], stackgroup="deckung", mode="lines",
                                 line=dict(width=0.5, color=FARBEN[k]), fillcolor=FARBEN[k],
                                 hovertemplate="%{y:.2f} kW"), row=1, col=1)
    for k in ["laden", "einspeisung", "abregelung"]:
        if df[k].abs().sum() == 0 and k == "abregelung":
            continue
        fig.add_trace(go.Scatter(x=x, y=-df[k], name=NAMEN[k], stackgroup="ueberschuss", mode="lines",
                                 line=dict(width=0.5, color=FARBEN[k]), fillcolor=FARBEN[k],
                                 customdata=df[k], hovertemplate="%{customdata:.2f} kW"), row=1, col=1)
    fig.add_trace(go.Scatter(x=x, y=df["pv"], name=NAMEN["pv"], mode="lines",
                             line=dict(color=FARBEN["pv"], width=2.4), hovertemplate="%{y:.2f} kW"), row=1, col=1)
    fig.add_trace(go.Scatter(x=x, y=df["last"], name=NAMEN["last"], mode="lines",
                             line=dict(color=FARBEN["last"], width=1.6, dash="dot"),
                             hovertemplate="%{y:.2f} kW"), row=1, col=1)
    if soc:
        fig.add_trace(go.Scatter(x=x, y=df["soc_prozent"], name=NAMEN["soc"], mode="lines",
                                 line=dict(color=FARBEN["soc"], width=2), fill="tozeroy",
                                 fillcolor="rgba(16,185,129,.12)", hovertemplate="%{y:.0f} %",
                                 showlegend=False), row=2, col=1)
        fig.update_yaxes(title_text="SoC [%]", range=[0, 100], row=2, col=1)
    fig.update_yaxes(title_text="Leistung [kW]", row=1, col=1)
    layout(fig, hoehe=520 if soc else 400, title=titel or None, hovermode="x unified")
    return fig


def energiefluss_tagessummen(df: pd.DataFrame, freq: str = "D") -> go.Figure:
    """Gestapelte Energiesummen je Tag/Woche/Monat."""
    e = df[["direkt", "entladen", "netzbezug", "laden", "einspeisung", "abregelung", "pv", "last"]].resample(freq).sum() * 0.25
    fig = go.Figure()
    for k in ["direkt", "entladen", "netzbezug"]:
        fig.add_bar(x=e.index, y=e[k], name=NAMEN[k], marker_color=FARBEN[k], hovertemplate="%{y:.1f} kWh")
    for k in ["laden", "einspeisung", "abregelung"]:
        if k == "abregelung" and e[k].sum() == 0:
            continue
        fig.add_bar(x=e.index, y=-e[k], name=NAMEN[k], marker_color=FARBEN[k], customdata=e[k],
                    hovertemplate="%{customdata:.1f} kWh")
    fig.add_scatter(x=e.index, y=e["pv"], name=NAMEN["pv"], mode="lines+markers" if freq != "D" else "lines",
                    line=dict(color=FARBEN["pv"], width=2.2), hovertemplate="%{y:.1f} kWh")
    fig.update_layout(barmode="relative", bargap=0.08)
    fig.update_yaxes(title_text="Energie [kWh]")
    return layout(fig, hoehe=430, hovermode="x unified")


def monatsbilanz(df: pd.DataFrame) -> go.Figure:
    """Energiebilanz je Monat: Erzeugung vs. Verbrauch und deren Aufteilung."""
    m = df.resample("MS").sum() * 0.25
    x = [MONATE[d.month - 1] + (f" {d.year % 100:02d}" if df.index[0].year != df.index[-1].year else "") for d in m.index]
    fig = make_subplots(rows=1, cols=2, subplot_titles=("Wohin geht der PV-Strom?", "Woher kommt der Strom für den Verbrauch?"),
                        horizontal_spacing=0.08)
    for k in ["direkt", "laden", "einspeisung", "abregelung"]:
        if k == "abregelung" and m[k].sum() == 0:
            continue
        fig.add_bar(x=x, y=m[k], name=NAMEN[k], marker_color=FARBEN[k], legendgroup=k,
                    hovertemplate="%{y:.0f} kWh", row=1, col=1)
    for k in ["direkt", "entladen", "netzbezug"]:
        fig.add_bar(x=x, y=m[k], name=NAMEN[k], marker_color=FARBEN[k], legendgroup=k,
                    showlegend=k != "direkt", hovertemplate="%{y:.0f} kWh", row=1, col=2)
    fig.update_layout(barmode="stack", bargap=0.18)
    fig.update_yaxes(title_text="Energie [kWh]", row=1, col=1)
    return layout(fig, hoehe=420)


def sankey(kpi: dict, titel: str = "") -> go.Figure:
    """Energiefluss-Sankey fuer einen Zeitraum (kWh)."""
    knoten = ["PV-Anlage", "Netz (Bezug)", "Speicher", "Verbraucher", "Netz (Einspeisung)",
              "Speicherverluste", "Abregelung"]
    farben_k = [FARBEN["pv"], FARBEN["netzbezug"], FARBEN["entladen"], FARBEN["last"],
                FARBEN["einspeisung"], FARBEN["verlust"], FARBEN["abregelung"]]
    fluesse = [
        (0, 3, kpi["direkt"], FARBEN["direkt"]),
        (0, 2, kpi["laden"], FARBEN["laden"]),
        (0, 4, kpi["einspeisung"], FARBEN["einspeisung"]),
        (0, 6, kpi["abregelung"], FARBEN["abregelung"]),
        (2, 3, kpi["entladen"], FARBEN["entladen"]),
        (2, 5, max(kpi["verlust_speicher"], 0), FARBEN["verlust"]),
        (1, 3, kpi["netzbezug"], FARBEN["netzbezug"]),
    ]
    fluesse = [f for f in fluesse if f[2] > 0.005]

    def rgba(h, a=0.45):
        h = h.lstrip("#")
        return f"rgba({int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)},{a})"

    summen = [kpi["pv"], kpi["netzbezug"], kpi["laden"], kpi["last"], kpi["einspeisung"],
              max(kpi["verlust_speicher"], 0), kpi["abregelung"]]
    beschr = [f"{n}<br><b>{zahl(summen[i], 1 if summen[i] < 100 else 0)} kWh</b>" for i, n in enumerate(knoten)]

    fig = go.Figure(go.Sankey(
        arrangement="snap",
        node=dict(label=beschr, color=farben_k, pad=22, thickness=18, line=dict(width=0),
                  hovertemplate="%{label}<extra></extra>"),
        link=dict(source=[f[0] for f in fluesse], target=[f[1] for f in fluesse],
                  value=[f[2] for f in fluesse], color=[rgba(f[3]) for f in fluesse],
                  hovertemplate="%{source.label} → %{target.label}<br>%{value:.1f} kWh<extra></extra>"),
    ))
    return layout(fig, hoehe=400, legende_unten=False, title=titel or None)


def lastgang_heatmap(serie: pd.Series, titel: str = "", farbskala: str = "YlOrRd",
                     einheit: str = "kW") -> go.Figure:
    """Teppichdiagramm: Tage (x) gegen Uhrzeit (y)."""
    s = serie.copy()
    tab = pd.DataFrame({"tag": s.index.normalize(), "zeit": s.index.hour + s.index.minute / 60, "w": s.to_numpy()})
    piv = tab.pivot_table(index="zeit", columns="tag", values="w", aggfunc="mean")
    fig = go.Figure(go.Heatmap(z=piv.to_numpy(), x=piv.columns, y=piv.index, colorscale=farbskala,
                               colorbar=dict(title=einheit, thickness=12),
                               hovertemplate="%{x|%d.%m.%Y}, %{y:.2f} h<br>%{z:.2f} " + einheit + "<extra></extra>"))
    fig.update_yaxes(title_text="Uhrzeit [h]", tickvals=[0, 6, 12, 18, 24], range=[0, 24])
    return layout(fig, hoehe=360, legende_unten=False, title=titel or None)


def mittlerer_tag(serie: pd.Series) -> go.Figure:
    """Mittlerer Tagesgang je Jahreszeit, Werktag/Wochenende."""
    s = serie
    jz = {12: "Winter", 1: "Winter", 2: "Winter", 3: "Übergang", 4: "Übergang", 5: "Sommer", 6: "Sommer",
          7: "Sommer", 8: "Sommer", 9: "Übergang", 10: "Übergang", 11: "Winter"}
    df = pd.DataFrame({"w": s.to_numpy(), "zeit": s.index.hour + s.index.minute / 60,
                       "jz": [jz[m] for m in s.index.month],
                       "typ": np.where(s.index.dayofweek >= 5, "Wochenende", "Werktag")})
    farben = {"Winter": "#3B82F6", "Übergang": "#10B981", "Sommer": "#F59E0B"}
    fig = go.Figure()
    for j in ["Winter", "Übergang", "Sommer"]:
        for t, strich in [("Werktag", "solid"), ("Wochenende", "dot")]:
            d = df[(df.jz == j) & (df.typ == t)].groupby("zeit")["w"].mean()
            if d.empty:
                continue
            fig.add_scatter(x=d.index, y=d.to_numpy(), name=f"{j} – {t}", mode="lines",
                            line=dict(color=farben[j], dash=strich, width=2), hovertemplate="%{y:.2f} kW")
    fig.update_xaxes(title_text="Uhrzeit [h]", tickvals=list(range(0, 25, 3)), range=[0, 24])
    fig.update_yaxes(title_text="mittlere Leistung [kW]")
    return layout(fig, hoehe=380, hovermode="x unified")


def monats_balken(serie_kwh: pd.Series, farbe: str, name: str, einheit: str = "kWh") -> go.Figure:
    x = [MONATE[d.month - 1] for d in serie_kwh.index]
    fig = go.Figure(go.Bar(x=x, y=serie_kwh.to_numpy(), marker_color=farbe, name=name,
                           text=[zahl(v) for v in serie_kwh.to_numpy()], textposition="outside",
                           hovertemplate="%{y:.0f} " + einheit + "<extra></extra>"))
    fig.update_yaxes(title_text=f"{name} [{einheit}]")
    fig.update_layout(yaxis_range=[0, serie_kwh.max() * 1.18 if len(serie_kwh) else 1])
    return layout(fig, hoehe=340, legende_unten=False)


def ausrichtungs_heatmap(tab: pd.DataFrame, akt_neigung: float, akt_azimut: float) -> go.Figure:
    """tab: Index = Neigung, Spalten = Azimut, Werte = relativer Ertrag [%]."""
    fig = go.Figure(go.Contour(
        z=tab.to_numpy(), x=tab.columns, y=tab.index, colorscale="RdYlGn",
        contours=dict(start=50, end=100, size=5, showlabels=True,
                      labelfont=dict(size=11, color="#0F172A")),
        colorbar=dict(title="% vom Optimum", thickness=12),
        hovertemplate="Azimut %{x}°, Neigung %{y}°<br>%{z:.1f} % vom Optimum<extra></extra>",
    ))
    fig.add_scatter(x=[akt_azimut], y=[akt_neigung], mode="markers+text", text=["Ihre Anlage"],
                    textposition="top center", marker=dict(size=14, color="#0F172A", symbol="x"),
                    textfont=dict(color="#0F172A", size=12), showlegend=False, hoverinfo="skip")
    fig.update_xaxes(title_text="Azimut [°]  (−90 = Ost, 0 = Süd, +90 = West)",
                     tickvals=[-180, -135, -90, -45, 0, 45, 90, 135, 180])
    fig.update_yaxes(title_text="Neigung [°]")
    return layout(fig, hoehe=400, legende_unten=False)


def cashflow_diagramm(cf: pd.DataFrame, invest: float, cf_ohne: pd.DataFrame | None = None) -> go.Figure:
    fig = make_subplots(specs=[[{"secondary_y": False}]])
    fig.add_bar(x=cf["Jahr"], y=cf["Netto_Cashflow_EUR"], name="Jährlicher Netto-Cashflow",
                marker_color="#CBD5E1", hovertemplate="%{y:,.0f} €")
    x = np.concatenate([[0], cf["Jahr"].to_numpy()])
    fig.add_scatter(x=x, y=np.concatenate([[-invest], cf["Kumuliert_EUR"].to_numpy()]),
                    name="Kumuliert (nominal)", mode="lines+markers", line=dict(color="#F59E0B", width=3),
                    hovertemplate="%{y:,.0f} €")
    fig.add_scatter(x=x, y=np.concatenate([[-invest], cf["Kumuliert_Barwert_EUR"].to_numpy()]),
                    name="Kumuliert (abgezinst)", mode="lines", line=dict(color="#0F172A", width=2, dash="dash"),
                    hovertemplate="%{y:,.0f} €")
    if cf_ohne is not None:
        inv0 = -cf_ohne["Kumuliert_EUR"].iloc[0] + cf_ohne["Netto_Cashflow_EUR"].iloc[0]
        fig.add_scatter(x=x, y=np.concatenate([[-inv0], cf_ohne["Kumuliert_EUR"].to_numpy()]),
                        name="Vergleich: PV ohne Speicher", mode="lines", line=dict(color="#3B82F6", width=2, dash="dot"),
                        hovertemplate="%{y:,.0f} €")
    fig.add_hline(y=0, line_color="#64748B", line_width=1)
    fig.update_xaxes(title_text="Betriebsjahr")
    fig.update_yaxes(title_text="Euro [€]", tickformat=",.0f")
    return layout(fig, hoehe=430, hovermode="x unified")


def energiefluss_svg(pv: float, last: float, laden: float, entladen: float, bezug: float,
                     einsp: float, soc: float, kap: float, zeit: str) -> str:
    """Schematisches Energieflussbild (Momentaufnahme) mit animierten Flusslinien."""
    def linie(x1, y1, x2, y2, p, farbe, rueckwaerts=False):
        if p < 0.005:
            return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#E2E8F0" '
                    f'stroke-width="3" stroke-linecap="round"/>')
        b = 3 + min(p, 10) * 1.3
        dauer = max(0.35, 2.2 - min(p, 10) * 0.18)
        richt = "fluss-r" if rueckwaerts else "fluss"
        return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{farbe}" stroke-opacity=".25" '
                f'stroke-width="{b + 4:.1f}" stroke-linecap="round"/>'
                f'<line class="{richt}" style="animation-duration:{dauer:.2f}s" x1="{x1}" y1="{y1}" x2="{x2}" '
                f'y2="{y2}" stroke="{farbe}" stroke-width="{b:.1f}" stroke-linecap="round" stroke-dasharray="2 14"/>')

    def knoten(x, y, titel, wert, farbe, symbol, titel_oben=False):
        ty = y - 56 if titel_oben else y + 68
        return (f'<g><circle cx="{x}" cy="{y}" r="46" fill="#fff" stroke="{farbe}" stroke-width="4"/>'
                f'<text x="{x}" y="{y - 6}" text-anchor="middle" font-size="26">{symbol}</text>'
                f'<text x="{x}" y="{y + 22}" text-anchor="middle" font-size="14" font-weight="700" fill="#0F172A">{wert}</text>'
                f'<text x="{x}" y="{ty}" text-anchor="middle" font-size="13" fill="#475569">{titel}</text></g>')

    cx, cy = 300, 190
    netz_p = bezug - einsp
    sp_p = entladen - laden
    netz_txt = f"{abs(netz_p):.2f} kW".replace(".", ",")
    sp_txt = f"{abs(sp_p):.2f} kW".replace(".", ",")
    netz_titel = "Netz: Bezug" if netz_p > 0.005 else ("Netz: Einspeisung" if netz_p < -0.005 else "Netz")
    sp_titel = (f"Speicher entlädt · {soc:.0f} %" if sp_p > 0.005 else
                f"Speicher lädt · {soc:.0f} %" if sp_p < -0.005 else f"Speicher · {soc:.0f} %")
    if kap <= 0:
        sp_titel = "kein Speicher"
    teile = [
        linie(cx, 60, cx, cy, pv, FARBEN["pv"]),                                     # PV -> Mitte
        linie(80, cy, cx, cy, bezug, FARBEN["netzbezug"]),                           # Netz -> Mitte
        linie(80, cy, cx, cy, einsp, FARBEN["einspeisung"], rueckwaerts=True),      # Mitte -> Netz
        linie(cx, cy, 520, cy, last, FARBEN["last"]),                                # Mitte -> Haus
        linie(cx, 320, cx, cy, entladen, FARBEN["entladen"]),                        # Speicher -> Mitte
        linie(cx, 320, cx, cy, laden, FARBEN["laden"], rueckwaerts=True),           # Mitte -> Speicher
        f'<circle cx="{cx}" cy="{cy}" r="9" fill="#0F172A"/>',
        knoten(cx, 60, "PV-Anlage", f"{pv:.2f} kW".replace(".", ","), FARBEN["pv"], "☀️", titel_oben=True),
        knoten(80, cy, netz_titel, netz_txt, FARBEN["netzbezug"] if netz_p > 0 else FARBEN["einspeisung"], "🔌"),
        knoten(520, cy, "Verbrauch", f"{last:.2f} kW".replace(".", ","), FARBEN["last"], "🏠"),
        knoten(cx, 320, sp_titel, sp_txt, FARBEN["entladen"], "🔋"),
    ]
    return f"""
<style>
html,body {{ margin:0; padding:0; background:transparent; }}
@keyframes pvfluss {{ to {{ stroke-dashoffset: -32; }} }}
@keyframes pvfluss-r {{ to {{ stroke-dashoffset: 32; }} }}
.fluss {{ animation: pvfluss 1s linear infinite; }}
.fluss-r {{ animation: pvfluss-r 1s linear infinite; }}
</style>
<div style="display:flex;justify-content:center;background:#F8FAFC;border:1px solid #E2E8F0;border-radius:16px;padding:8px 0;box-sizing:border-box;">
<svg viewBox="0 -30 600 430" style="width:100%;max-width:560px;height:auto;font-family:Inter,Segoe UI,Arial,sans-serif">
<text x="10" y="-12" font-size="13" fill="#64748B">{zeit}</text>
{''.join(teile)}
</svg></div>"""
