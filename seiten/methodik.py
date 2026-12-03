"""Dokumentationsseite: Berechnungsmodell, Formeln, Annahmen und Grenzen."""

import pandas as pd
import streamlit as st

from pv_sim.standorte import STANDORT_NAMEN, STANDORTE
from ui.stil import fusszeile, seitenkopf, tabelle

seitenkopf(None, "Methodik & Formeln",
           "Dokumentation aller Berechnungsschritte der App – vom Sonnenstand bis zur Amortisationszeit.")

def _kette(titel: str, schritte: list[str], farbe: str) -> str:
    chips = '<span style="color:#94A3B8;font-weight:700">→</span>'.join(
        f'<span style="background:{farbe};border-radius:8px;padding:6px 10px;font-size:.88rem;'
        f'white-space:nowrap">{s}</span>' for s in schritte)
    return (f'<div style="margin:6px 0"><div style="font-size:.78rem;color:#64748B;font-weight:600;'
            f'text-transform:uppercase;letter-spacing:.04em;margin-bottom:4px">{titel}</div>'
            f'<div style="display:flex;flex-wrap:wrap;gap:6px;align-items:center">{chips}</div></div>')


st.markdown("#### Gesamtablauf")
st.markdown(
    '<div style="border:1px solid #E2E8F0;border-radius:14px;padding:10px 16px;background:#F8FAFC">'
    + _kette("PV-Erzeugung (stündlich)", ["Standortdaten", "Sonnenstand", "Wetterjahr 8.760 h", "Strahlung Modulebene",
                                          "Zelltemperatur", "P<sub>AC</sub> stündlich", "Umrechnung auf 15 min"], "#FEF3C7")
    + _kette("Verbrauch (15 min)", ["CSV-Lastgang oder Last-Generator", "+ E-Auto-Ladeprofil"], "#E2E8F0")
    + _kette("Simulation & Auswertung", ["Energiebilanz mit Speicher, 35.040 Schritte", "Autarkie & Eigenverbrauch",
                                         "LCOE, Amortisation, Kapitalwert", "Variantenvergleich"], "#D1FAE5")
    + "</div>", unsafe_allow_html=True)
st.write("")

t1, t2, t3, t4, t5, t6 = st.tabs(["1 Sonnenstand & Wetter", "2 PV-Ertrag", "3 Lastprofil",
                                  "4 Energiebilanz & Speicher", "5 Kennzahlen & Wirtschaft", "6 Annahmen & Grenzen"])

with t1:
    st.markdown("**Sonnendeklination** (Spencer 1971), mit dem Tageswinkel $B = 2\\pi\\,(n-1)/365$ und dem Tag des Jahres $n$:")
    st.latex(r"\delta = 0{,}006918 - 0{,}399912\cos B + 0{,}070257\sin B - 0{,}006758\cos 2B + \dots")
    st.markdown("**Wahre Ortszeit** aus Normalzeit (MEZ), Längengrad $\\lambda$ und Zeitgleichung $E$ in Minuten:")
    st.latex(r"t_{\mathrm{WOZ}} = t_{\mathrm{MEZ}} + \frac{4\,(\lambda - 15^\circ) + E}{60}, \qquad \omega = 15^\circ\cdot(t_{\mathrm{WOZ}} - 12)")
    st.markdown("**Sonnenzenitwinkel** bei der geographischen Breite $\\varphi$:")
    st.latex(r"\cos\theta_z = \sin\varphi\,\sin\delta + \cos\varphi\,\cos\delta\,\cos\omega")
    st.markdown("**Extraterrestrische Strahlung** auf die Horizontale:")
    st.latex(r"G_{0h} = 1367\,\tfrac{\mathrm{W}}{\mathrm{m^2}}\cdot\left(1 + 0{,}033\cos\frac{2\pi n}{365}\right)\cos\theta_z")
    st.markdown(
        """
**Globalstrahlung:** Ein täglicher Klarheitsindex $k_t$ wird als Zufallsprozess (AR(1), fester Startwert) erzeugt und je
Monat so skaliert, dass die Monatssumme der Globalstrahlung **exakt** den hinterlegten Standortwerten entspricht.
"""
    )
    st.latex(r"G_h = k_t \cdot G_{0h}, \qquad \sum_{\text{Monat}} G_h = H_{\text{Monat}}")
    st.markdown("**Aufteilung in Diffus- und Direktstrahlung** nach Erbs et al. (1982), z. B. für $0{,}22 < k_t \\le 0{,}8$:")
    st.latex(r"\frac{G_d}{G_h} = 0{,}9511 - 0{,}1604\,k_t + 4{,}388\,k_t^2 - 16{,}638\,k_t^3 + 12{,}336\,k_t^4")
    st.markdown("**Lufttemperatur:** Interpolation der Monatsmittel, Abweichung je Wetterlage und Tagesgang mit Maximum um 15 Uhr:")
    st.latex(r"T_a(t) = \bar T_{\text{Tag}} + 10\,\mathrm{K}\,(k_{t,\text{Tag}} - \bar k_{t,\text{Monat}}) + (2 + 7\,k_{t,\text{Tag}})\,\mathrm{K}\cdot\cos\frac{2\pi\,(h-15)}{24}")
    st.markdown("**Hinterlegte Standortdaten** (Richtwerte, angelehnt an langjährige Mittel):")

    tab = pd.DataFrame({STANDORT_NAMEN[k]: list(s.ghi_monat) + [s.ghi_jahr] for k, s in STANDORTE.items()},
                       index=["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez", "Jahr"]).T
    tabelle(tab.style.format("{:.0f}"))
    st.caption("Globalstrahlung horizontal in kWh/m².")

with t2:
    st.markdown("**Einfallswinkel** auf die Modulfläche mit Neigung $\\beta$ und Azimut $\\gamma$ (0° = Süd), Sonnenazimut $\\gamma_s$:")
    st.latex(r"\cos\theta = \cos\theta_z\cos\beta + \sin\theta_z\sin\beta\,\cos(\gamma_s - \gamma)")
    st.markdown("**Strahlung auf Modulebene** (anisotropes Himmelsmodell nach Hay & Davies, Bodenreflexion $\\rho = 0{,}2$):")
    st.latex(r"G_{\mathrm{POA}} = G_{b,n}\cos\theta + G_d\left[(1-A_i)\frac{1+\cos\beta}{2} + A_i\,R_b\right] + G_h\,\rho\,\frac{1-\cos\beta}{2}")
    st.latex(r"A_i = \frac{G_{b,n}}{G_{0n}}, \qquad R_b = \frac{\cos\theta}{\cos\theta_z}")
    st.markdown("**Zelltemperatur** (NOCT-Modell):")
    st.latex(r"T_{\mathrm{Zelle}} = T_a + \frac{\mathrm{NOCT} - 20\,^\circ\mathrm{C}}{800\,\mathrm{W/m^2}}\cdot G_{\mathrm{POA}}")
    st.markdown("**DC-Leistung** mit Temperaturkoeffizient $\\gamma_P$ (z. B. −0,35 %/K) und **AC-Leistung** nach Systemverlusten $L_{\\mathrm{sys}}$:")
    st.latex(r"P_{\mathrm{DC}} = P_{\mathrm{STC}}\cdot\frac{G_{\mathrm{POA}}}{1000\,\mathrm{W/m^2}}\cdot\left[1 + \gamma_P\,(T_{\mathrm{Zelle}} - 25\,^\circ\mathrm{C})\right]")
    st.latex(r"P_{\mathrm{AC}} = \min\left(P_{\mathrm{DC}}\cdot(1 - L_{\mathrm{sys}}),\; P_{\mathrm{WR}}\right)")
    st.markdown(
        """
**Umrechnung Stunde → Viertelstunde:** lineare Interpolation zwischen den Stundenmitten, anschließend Korrektur je Stunde,
sodass die Energie jeder Stunde exakt erhalten bleibt. Nachts ist die Leistung exakt null.

**Performance Ratio:** $PR = E_{\\mathrm{AC}} / (P_{\\mathrm{STC}}\\cdot H_{\\mathrm{POA}})$
"""
    )

with t3:
    st.markdown("**Last-Generator** – Summe aus Grundlast, drei Gauß-förmigen Lastspitzen und Saisonfaktor:")
    st.latex(r"P_{\mathrm{Last}}(t) = P_{\mathrm{Grund}} + s(n)\sum_{i\in\{\text{morgens, mittags, abends}\}} \hat P_i \, e^{-\frac{(h-h_i)^2}{2\sigma_i^2}}")
    st.latex(r"s(n) = 1 + \frac{w}{2}\cos\frac{2\pi\,(n - 355)}{365}")
    st.markdown(
        """
- $h_i$: 6:45 / 12:30 / 19:00 Uhr (am Wochenende Frühstück 8:45 Uhr, Mittagsspitze × 1,4), $\\sigma_i$ = 0,9 / 1,0 / 1,6 h
- $w$: Mehrverbrauch im Winter; optional ±12 % Rauschen und zufällige Kurzzeitspitzen (0,8 bis 2,5 kW)

**E-Auto:** Jahresenergie $E = s_{\\mathrm{km}}\\cdot e_{100}/100$ wird gleichmäßig auf die Ladetage verteilt. Ab dem Ladezeitpunkt
wird mit konstanter Wallbox-Leistung geladen, bis die Energie je Ladevorgang erreicht ist.

**CSV-Import:** Erkennung von Trennzeichen, Dezimalzeichen und Zeitformat; Umrechnung W/Wh/kWh → kW;
1- bis 14-min-Werte werden gemittelt, 30/60-min-Werte stufenförmig verteilt; Lücken bis 20 % werden linear interpoliert,
doppelte Zeitstempel gemittelt, negative Werte auf 0 gesetzt – jeweils mit Hinweis an den Anwender.
"""
    )

with t4:
    st.markdown("Für jeden Zeitschritt $\\Delta t = 0{,}25\\,\\mathrm{h}$ (Betriebsstrategie: eigenverbrauchsoptimiert):")
    st.latex(r"P_{\mathrm{direkt}} = \min(P_{\mathrm{PV}}, P_{\mathrm{Last}}), \quad P_{\ddot u} = P_{\mathrm{PV}} - P_{\mathrm{direkt}}, \quad P_{\mathrm{def}} = P_{\mathrm{Last}} - P_{\mathrm{direkt}}")
    st.markdown("**Laden** (Wirkungsgrad je Richtung $\\eta = \\sqrt{\\eta_{\\mathrm{rt}}}$):")
    st.latex(r"P_{\mathrm{lade}} = \min\left(P_{\ddot u},\; P_{\max},\; \frac{E_{\max} - E(t)}{\eta\,\Delta t}\right), \qquad E(t+\Delta t) = E(t) + \eta\,P_{\mathrm{lade}}\,\Delta t")
    st.markdown("**Entladen** (Tiefentladeschutz $E_{\\min} = \\mathrm{SoC}_{\\min}\\cdot E_{\\max}$):")
    st.latex(r"P_{\mathrm{entl}} = \min\left(P_{\mathrm{def}},\; P_{\max},\; \frac{(E(t) - E_{\min})\,\eta}{\Delta t}\right), \qquad E(t+\Delta t) = E(t) - \frac{P_{\mathrm{entl}}\,\Delta t}{\eta}")
    st.markdown("**Selbstentladung** $s$ (in %/Monat, 1 Monat = 730 h) vor jedem Schritt:")
    st.latex(r"E(t) \leftarrow E(t)\cdot(1 - s)^{\Delta t / 730\,\mathrm{h}}")
    st.markdown("**Netz:**")
    st.latex(r"P_{\mathrm{Einsp}} = \min\left(P_{\ddot u} - P_{\mathrm{lade}},\; f_{\mathrm{Einsp}}\cdot P_{\mathrm{STC}}\right), \qquad P_{\mathrm{Bezug}} = P_{\mathrm{def}} - P_{\mathrm{entl}}")
    st.markdown("Die Differenz zur Einspeisegrenze wird als **Abregelung** ausgewiesen. Die Energieerhaltung wird auf Seite 3 "
                "(Tab „Energiebilanz“) sowie in den automatisierten Tests nachgewiesen.")

with t5:
    st.markdown("**Autarkiegrad** und **Eigenverbrauchsquote**:")
    st.latex(r"a = \frac{E_{\mathrm{direkt}} + E_{\mathrm{entl}}}{E_{\mathrm{Last}}}, \qquad e = \frac{E_{\mathrm{direkt}} + E_{\mathrm{lade}}}{E_{\mathrm{PV}}}")
    st.markdown("**Stromgestehungskosten** (Barwertmethode, Zins $i$, Degradation $d$, Laufzeit $N$):")
    st.latex(r"\mathrm{LCOE} = \frac{I_0 + \sum_{t=1}^{N} \frac{B_t}{(1+i)^t}}{\sum_{t=1}^{N} \frac{E_1\,(1-d)^{t-1}}{(1+i)^t}}")
    st.markdown("**Jährlicher Netto-Cashflow** (Strompreis $p$ mit Steigerung $r$, Vergütung $v$ für 20 Jahre):")
    st.latex(r"CF_t = E_{\mathrm{eigen}}(1-d)^{t-1}\,p\,(1+r)^{t-1} + E_{\mathrm{Einsp}}(1-d)^{t-1}\,v - B_t")
    st.markdown("**Amortisationszeit**: Zeitpunkt $T$ mit $-I_0 + \\sum_{t=1}^{T} CF_t = 0$ (linear interpoliert); "
                "dynamisch mit abgezinsten Cashflows $CF_t/(1+i)^t$. **Kapitalwert**:")
    st.latex(r"C_0 = -I_0 + \sum_{t=1}^{N}\frac{CF_t}{(1+i)^t}")
    st.markdown("**Interner Zinsfuß (IRR)**: Zinssatz, bei dem $C_0 = 0$ gilt (numerisch per Bisektion).")

with t6:
    st.markdown(
        """
| Annahme / Vereinfachung | Auswirkung |
|---|---|
| Synthetisches Wetterjahr statt gemessener Strahlungsdaten | Monats- und Jahressummen stimmen, einzelne Tage sind „typisch“, nicht real |
| Keine Verschattung, keine Schneebedeckung | Ertrag eher etwas zu hoch |
| Konstanter Wirkungsgrad von Speicher und Wechselrichter | keine Teillast-Effekte |
| Speicheralterung und Ersatzinvestition nicht modelliert | Wirtschaftlichkeit des Speichers eher optimistisch |
| Zeitangaben in MEZ ohne Sommerzeit | CSV-Daten in Sommerzeit verschieben sich um 1 h |
| Einspeisevergütung nach 20 Jahren = 0 ct/kWh | konservativ |
| E-Auto steht während der Ladezeit zu Hause | Mittagsladen nur bei Homeoffice/Zweitwagen realistisch |

**Plausibilisierung:** Der simulierte spezifische Ertrag (Leipzig, Süd, 35°, 14 % Systemverluste) liegt bei rund
950 bis 970 kWh/kWp und damit im Bereich der für Mitteldeutschland üblichen Werte (ca. 900 bis 1.000 kWh/kWp).

**Quellen**
- Duffie, J. A.; Beckman, W. A.: *Solar Engineering of Thermal Processes*, Wiley (Sonnenstand, Hay-Davies-Modell)
- Erbs, D. G.; Klein, S. A.; Duffie, J. A. (1982): Estimation of the diffuse radiation fraction …, *Solar Energy* 28
- Spencer, J. W. (1971): Fourier series representation of the position of the sun, *Search* 2
- Quaschning, V.: *Regenerative Energiesysteme*, Hanser (Autarkie, Eigenverbrauch, Wirtschaftlichkeit)
- Weniger, J.; Quaschning, V. u. a.: *Stromspeicher-Inspektion*, HTW Berlin (Kennzahlen von PV-Speichern)
- Europäische Kommission: PVGIS (Größenordnung Strahlung, Standard-Systemverluste 14 %)
"""
    )

fusszeile()
