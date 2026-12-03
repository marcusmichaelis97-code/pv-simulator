"""
Standortdaten fuer die PV-Ertragssimulation.

Die Monatswerte der Globalstrahlung (horizontal, kWh/m^2) und der mittleren
Lufttemperatur (Grad C) sind gerundete Richtwerte, angelehnt an langjaehrige
Mittelwerte (Groessenordnung PVGIS / DWD). Sie dienen als Kalibrierbasis fuer
das synthetische Wetterjahr (siehe wetter.py).
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Standort:
    name: str
    breite: float          # geographische Breite in Grad (Nord positiv)
    laenge: float          # geographische Laenge in Grad (Ost positiv)
    ghi_monat: tuple       # 12 Monatssummen Globalstrahlung horizontal [kWh/m^2]
    temp_monat: tuple      # 12 Monatsmittel Lufttemperatur [Grad C]

    @property
    def ghi_jahr(self) -> float:
        return float(sum(self.ghi_monat))


STANDORTE = {
    "Leipzig": Standort(
        "Leipzig", 51.34, 12.37,
        (22, 38, 75, 120, 150, 155, 155, 132, 90, 55, 25, 17),
        (0.5, 1.5, 5.0, 9.5, 14.0, 17.0, 19.0, 18.5, 14.5, 10.0, 5.0, 1.5),
    ),
    "Hamburg": Standort(
        "Hamburg", 53.55, 9.99,
        (18, 35, 70, 118, 152, 150, 150, 128, 85, 50, 22, 14),
        (1.5, 2.0, 5.0, 9.0, 13.0, 16.0, 18.0, 18.0, 14.5, 10.0, 5.5, 2.5),
    ),
    "Berlin": Standort(
        "Berlin", 52.52, 13.40,
        (21, 37, 74, 120, 152, 155, 156, 132, 89, 53, 24, 16),
        (0.5, 1.5, 5.0, 9.5, 14.0, 17.5, 19.5, 19.0, 14.5, 10.0, 5.0, 1.5),
    ),
    "Muenchen": Standort(
        "Muenchen", 48.14, 11.58,
        (30, 50, 90, 128, 155, 165, 168, 145, 105, 65, 33, 24),
        (-0.5, 1.0, 5.0, 9.0, 13.5, 17.0, 19.0, 18.5, 14.5, 9.5, 4.0, 0.5),
    ),
    "Freiburg": Standort(
        "Freiburg", 47.99, 7.85,
        (32, 52, 92, 128, 152, 163, 170, 148, 108, 66, 35, 25),
        (2.0, 3.0, 7.0, 10.5, 15.0, 18.5, 20.5, 20.0, 15.5, 11.0, 6.0, 3.0),
    ),
}

STANDORT_NAMEN = {
    "Leipzig": "Leipzig",
    "Hamburg": "Hamburg",
    "Berlin": "Berlin",
    "Muenchen": "München",
    "Freiburg": "Freiburg i. Br.",
}
