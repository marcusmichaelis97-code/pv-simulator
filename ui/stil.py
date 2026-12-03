"""Gestaltung: Farben, CSS, Kennzahlen-Kacheln und einheitliches Diagramm-Layout."""

import html

import streamlit as st

FARBEN = {
    "pv": "#F5B301",
    "last": "#1E293B",
    "direkt": "#F59E0B",
    "laden": "#34D399",
    "entladen": "#059669",
    "netzbezug": "#EF4444",
    "einspeisung": "#3B82F6",
    "abregelung": "#A855F7",
    "soc": "#10B981",
    "verlust": "#94A3B8",
    "eauto": "#8B5CF6",
    "haushalt": "#475569",
}

NAMEN = {
    "pv": "PV-Erzeugung",
    "last": "Verbrauch",
    "direkt": "PV-Direktverbrauch",
    "laden": "Speicher laden",
    "entladen": "Speicher entladen",
    "netzbezug": "Netzbezug",
    "einspeisung": "Netzeinspeisung",
    "abregelung": "Abregelung",
    "soc": "Ladezustand",
    "verlust_speicher": "Speicherverluste",
}

CSS = """
<style>
:root { --pv-amber:#F59E0B; --pv-ink:#0F172A; --pv-muted:#64748B; --pv-line:#E2E8F0; }
.block-container { padding-top: 3.2rem; padding-bottom: 3rem; max-width: 1280px; }
h1, h2, h3 { letter-spacing: -0.01em; }
h1 { font-weight: 750 !important; }
[data-testid="stSidebar"] { background: linear-gradient(180deg,#0F172A 0%,#1E293B 100%); }
[data-testid="stSidebar"] * { color: #E2E8F0; }
[data-testid="stSidebar"] [data-testid="stSidebarNavSeparator"] { border-color:#334155; }
[data-testid="stSidebarNav"] a[aria-current="page"] { background: rgba(245,158,11,.18); }
[data-testid="stSidebarNav"] a[aria-current="page"] span { color:#FBBF24 !important; font-weight:600; }
[data-testid="stSidebarNav"] header, [data-testid="stNavSectionHeader"] { color:#94A3B8 !important; }
[data-testid="stSidebar"] button { background:#334155; border-color:#475569; }
.pv-hero { background: linear-gradient(120deg,#0F172A 0%,#1E3A5F 55%,#B45309 130%); border-radius:18px;
           padding:28px 32px; color:#F8FAFC; margin-bottom:1.2rem; position:relative; overflow:hidden; }
.pv-hero h1 { color:#F8FAFC !important; margin:0 0 .35rem 0; font-size:2.0rem; padding:0; }
.pv-hero p { color:#CBD5E1; margin:0; font-size:1.02rem; max-width:820px; }
.pv-hero .sonne { position:absolute; right:-40px; top:-40px; width:190px; height:190px; border-radius:50%;
                  background: radial-gradient(circle,#FCD34D 0%,#F59E0B 45%,rgba(245,158,11,0) 70%); opacity:.85; }
.pv-kopf { display:flex; align-items:center; gap:14px; margin-bottom:.4rem; }
.pv-kopf .nr { background:#F59E0B; color:#0F172A; font-weight:800; border-radius:10px; padding:4px 11px; font-size:.95rem; }
.pv-kopf h1 { margin:0; padding:0; font-size:1.85rem; }
.pv-unter { color:#64748B; margin:0 0 1.1rem 0; font-size:1.0rem; }
.kpi-grid { display:grid; grid-template-columns: repeat(auto-fit, minmax(148px, 1fr)); gap:12px; margin: .3rem 0 1.0rem 0; }
.kpi { background:#FFFFFF; border:1px solid #E2E8F0; border-radius:14px; padding:14px 16px 12px 16px;
       box-shadow: 0 1px 2px rgba(15,23,42,.04), 0 4px 14px rgba(15,23,42,.04); position:relative; overflow:hidden; }
.kpi::before { content:""; position:absolute; left:0; top:0; bottom:0; width:4px; background: var(--akzent,#F59E0B); }
.kpi .lbl { color:#64748B; font-size:.74rem; font-weight:650; text-transform:uppercase; letter-spacing:.03em; hyphens:manual; }
.kpi .val { color:#0F172A; font-size:clamp(1.15rem, 1.6vw, 1.55rem); font-weight:750; margin-top:2px; line-height:1.25; }
.kpi .val small { font-size:.9rem; font-weight:600; color:#475569; margin-left:3px; }
.kpi .sub { color:#64748B; font-size:.80rem; margin-top:2px; }
.schritt { background:#FFFFFF; border:1px solid #E2E8F0; border-radius:14px; padding:16px 18px; height:100%; }
.schritt .nr { display:inline-block; background:#FEF3C7; color:#B45309; font-weight:800; border-radius:8px;
               padding:2px 9px; margin-bottom:6px; }
.schritt h4 { margin:.1rem 0 .3rem 0; font-size:1.05rem; }
.schritt p { color:#475569; font-size:.92rem; margin:0; }
.formel-box { background:#F8FAFC; border:1px solid #E2E8F0; border-radius:12px; padding:6px 16px; }
div[data-testid="stExpander"] details { border-radius:12px; }
.stTabs [data-baseweb="tab-list"] { gap: 4px; }
.stTabs [data-baseweb="tab"] { padding: 8px 14px; }
.fuss { color:#94A3B8; font-size:.8rem; margin-top:2rem; text-align:center; }
</style>
"""


def css_einbinden():
    st.markdown(CSS, unsafe_allow_html=True)


def seitenkopf(nummer: str | None, titel: str, untertitel: str = ""):
    nr = f'<span class="nr">{html.escape(nummer)}</span>' if nummer else ""
    st.markdown(f'<div class="pv-kopf">{nr}<h1>{html.escape(titel)}</h1></div>'
                + (f'<p class="pv-unter">{html.escape(untertitel)}</p>' if untertitel else ""),
                unsafe_allow_html=True)


def kacheln(eintraege: list[dict]):
    """eintraege: dict(label, wert, einheit, sub, farbe)."""
    teile = []
    for e in eintraege:
        einheit = f"<small>{html.escape(e.get('einheit', ''))}</small>" if e.get("einheit") else ""
        sub = f'<div class="sub">{html.escape(e["sub"])}</div>' if e.get("sub") else ""
        teile.append(f'<div class="kpi" style="--akzent:{e.get("farbe", "#F59E0B")}">'
                     f'<div class="lbl">{html.escape(e["label"])}</div>'
                     f'<div class="val">{html.escape(str(e["wert"]))}{einheit}</div>{sub}</div>')
    st.markdown(f'<div class="kpi-grid">{"".join(teile)}</div>', unsafe_allow_html=True)


def zahl(x: float, nachkomma: int = 0) -> str:
    """Deutsche Zahlenformatierung (Tausenderpunkt, Dezimalkomma)."""
    if x is None or x != x:     # NaN
        return "–"
    s = f"{x:,.{nachkomma}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def layout(fig, hoehe: int = 380, legende_unten: bool = True, **kw):
    fig.update_layout(
        template="plotly_white", height=hoehe,
        font=dict(family="Inter, Segoe UI, Helvetica, Arial, sans-serif", size=13, color="#0F172A"),
        margin=dict(l=10, r=10, t=40 if kw.get("title") else 20, b=10),
        hoverlabel=dict(bgcolor="white", font_size=12),
        separators=",.",
        **kw,
    )
    if legende_unten:
        fig.update_layout(legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0))
    fig.update_xaxes(showgrid=True, gridcolor="#EEF2F7", zeroline=False)
    fig.update_yaxes(showgrid=True, gridcolor="#EEF2F7", zeroline=True, zerolinecolor="#CBD5E1")
    return fig


def zeige(fig):
    """Diagramm in voller Breite anzeigen (kompatibel mit aelteren Streamlit-Versionen)."""
    konfig = {"displaylogo": False, "locale": "de",
              "toImageButtonOptions": {"format": "png", "scale": 2}}
    try:
        st.plotly_chart(fig, width="stretch", config=konfig)
    except TypeError:
        st.plotly_chart(fig, use_container_width=True, config=konfig)


def tabelle(df, **kw):
    try:
        st.dataframe(df, width="stretch", **kw)
    except TypeError:
        st.dataframe(df, use_container_width=True, **kw)


def fusszeile():
    st.markdown('<div class="fuss">PV-Simulator · Projektarbeit Technikerstudium · '
                'Berechnungsmodell siehe Seite „Methodik &amp; Formeln“</div>', unsafe_allow_html=True)
