"""Erzeugt die Beispiel-CSV-Dateien im Ordner 'beispieldaten'.

Aufruf (im Ordner PV_Webapp):  python -m beispieldaten.erzeuge_beispieldaten
"""
from pathlib import Path

import numpy as np
import pandas as pd

from pv_sim.lastprofil import LastParameter, erzeuge_haushaltslast, referenz_zeitachse

ORDNER = Path(__file__).parent


def main():
    z = referenz_zeitachse(2025)
    # Vier-Personen-Haushalt, andere Zufallsfolge als der Generator in der App
    p = LastParameter(grundlast_w=180, spitze_morgens_kw=0.9, spitze_mittags_kw=0.6,
                      spitze_abends_kw=1.2, winterzuschlag=30, seed=2025)
    last = erzeuge_haushaltslast(p, z)
    rng = np.random.default_rng(99)
    # Urlaub (2 Wochen im August): nur Grundlast
    urlaub = (z >= "2025-08-04") & (z < "2025-08-18")
    last[urlaub] = 0.16 + rng.normal(0, 0.02, urlaub.sum())
    df = pd.DataFrame({"Zeitstempel": z.strftime("%d.%m.%Y %H:%M"),
                       "Leistung_kW": last.round(3).to_numpy()})
    df.to_csv(ORDNER / "Lastgang_Haushalt_2025_15min.csv", sep=";", decimal=",", index=False)

    # Fehlerhafte Beispieldatei zur Demonstration der Warnhinweise
    kurz = df.iloc[: 96 * 30].copy()
    kurz.loc[100:111, "Leistung_kW"] = np.nan                  # Luecke
    kurz.loc[500, "Leistung_kW"] = -0.4                          # negativer Wert
    kurz = pd.concat([kurz, kurz.iloc[[800]]]).sort_index()      # doppelter Zeitstempel
    kurz.to_csv(ORDNER / "Lastgang_fehlerhaft_Demo.csv", sep=";", decimal=",", index=False)
    print("Jahresverbrauch Beispiel:", round(last.sum() * 0.25), "kWh")


if __name__ == "__main__":
    main()
