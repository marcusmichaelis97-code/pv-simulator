"""
Verknuepfung der Teilmodelle zu einer Gesamtsimulation.

    Wetterjahr -> PV-Ertrag (stuendlich) -> 15-min-Raster
    Lastprofil (CSV und/oder Generator + E-Auto)
    -> chronologische Energiebilanz mit Speicher -> Kennzahlen -> Wirtschaftlichkeit
"""

import numpy as np
import pandas as pd

from .lastprofil import EAutoParameter, LastParameter, erzeuge_eauto_last, erzeuge_haushaltslast
from .pv_ertrag import PVParameter, pv_auf_zeitachse, simuliere_pv_stuendlich
from .speicher import NetzParameter, SpeicherParameter, bilanz_dataframe, kennzahlen, simuliere_energiebilanz
from .standorte import STANDORTE
from .wetter import erzeuge_wetterjahr


def pv_stundenwerte(standort_key: str, pv: PVParameter) -> pd.DataFrame:
    wetter = erzeuge_wetterjahr(STANDORTE[standort_key])
    return simuliere_pv_stuendlich(wetter, pv)


def gesamtlast(zeitachse: pd.DatetimeIndex, csv_kw: pd.Series | None,
               last_p: LastParameter | None, auto_p: EAutoParameter) -> pd.DataFrame:
    """Haushaltslast aus CSV (falls vorhanden) sonst Generator, plus E-Auto."""
    if csv_kw is not None:
        haushalt = csv_kw.reindex(zeitachse).to_numpy()
    else:
        haushalt = erzeuge_haushaltslast(last_p, zeitachse).to_numpy()
    auto = erzeuge_eauto_last(auto_p, zeitachse).to_numpy()
    return pd.DataFrame({"haushalt": haushalt, "eauto": auto, "last": haushalt + auto},
                        index=zeitachse)


def simuliere(zeitachse: pd.DatetimeIndex, last_kw: np.ndarray, pv_stunden_kw: np.ndarray,
              kwp: float, sp: SpeicherParameter, netz: NetzParameter) -> tuple[pd.DataFrame, dict]:
    pv15 = pv_auf_zeitachse(pv_stunden_kw, zeitachse)
    erg = simuliere_energiebilanz(pv15, last_kw, sp, kwp, netz)
    df = bilanz_dataframe(erg, zeitachse)
    return df, kennzahlen(df, kapazitaet_kwh=sp.kapazitaet_kwh)
