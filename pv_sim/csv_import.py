"""
Einlesen und Pruefen von Lastgang-Dateien (CSV) mit verstaendlichen Fehlermeldungen.

Unterstuetzt:
  * Trennzeichen ; , Tab (automatische Erkennung)
  * Dezimalkomma oder Dezimalpunkt
  * Zeitstempel in deutschen oder ISO-Formaten
  * Leistungswerte (W, kW) oder Energiewerte je Intervall (Wh, kWh)
  * Aufloesungen von 1 min bis 1 h (werden auf 15 min umgerechnet)
"""

import io
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

EINHEITEN = {
    "kW (mittlere Leistung)": ("leistung", 1.0),
    "W (mittlere Leistung)": ("leistung", 0.001),
    "kWh je Intervall (Zählerwert)": ("energie", 1.0),
    "Wh je Intervall (Zählerwert)": ("energie", 0.001),
}


class CSVFehler(Exception):
    """Fehler, der dem Anwender als verständlicher Hinweis angezeigt wird."""


@dataclass
class CSVRohdaten:
    df: pd.DataFrame
    zeitspalte: str | None
    wertspalten: list
    trennzeichen: str
    dezimal: str
    hinweise: list = field(default_factory=list)


@dataclass
class Lastgang:
    leistung_kw: pd.Series           # 15-min-Mittelleistung
    hinweise: list                   # Warnungen fuer den Anwender
    aufloesung_min: float
    zeitraum_tage: float


def _dekodieren(inhalt: bytes) -> str:
    for kodierung in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return inhalt.decode(kodierung)
        except UnicodeDecodeError:
            continue
    raise CSVFehler("Die Datei konnte nicht als Text gelesen werden. Bitte als CSV (UTF-8) speichern.")


def _erkenne_format(text: str) -> tuple[str, str]:
    zeilen = [z for z in text.splitlines()[:30] if z.strip()]
    if not zeilen:
        raise CSVFehler("Die Datei ist leer.")
    kandidaten = {";": 0, "\t": 0, ",": 0}
    for t in kandidaten:
        anzahl = [z.count(t) for z in zeilen]
        # gleiche Anzahl in allen Zeilen -> konsistentes Trennzeichen
        if min(anzahl) > 0:
            kandidaten[t] = min(anzahl) + (10 if len(set(anzahl)) == 1 else 0)
    trenn = max(kandidaten, key=kandidaten.get)
    if kandidaten[trenn] == 0:
        raise CSVFehler("Es wurde kein Spaltentrennzeichen gefunden. Erwartet werden mindestens "
                        "zwei Spalten (Zeitstempel und Wert), getrennt durch ';' oder ','.")
    # Dezimalkomma, wenn Zahlen der Form 1,23 vorkommen und ',' nicht Trennzeichen ist
    dezimal = "," if trenn != "," and any(
        any(c.isdigit() for c in feld) and "," in feld and ":" not in feld
        for z in zeilen[1:] for feld in z.split(trenn)) else "."
    return trenn, dezimal


def lese_csv(inhalt: bytes) -> CSVRohdaten:
    """Liest die CSV-Datei und erkennt Zeit- und Wertspalten."""
    if not inhalt:
        raise CSVFehler("Die Datei ist leer.")
    if inhalt[:4] == b"PK\x03\x04":
        raise CSVFehler("Die Datei ist eine Excel-Datei (.xlsx). Bitte in Excel über "
                        "'Speichern unter -> CSV (Trennzeichen-getrennt)' exportieren.")
    text = _dekodieren(inhalt)
    trenn, dezimal = _erkenne_format(text)
    try:
        df = pd.read_csv(io.StringIO(text), sep=trenn, decimal=dezimal,
                         thousands="." if dezimal == "," else None, engine="python")
    except Exception as e:     # noqa: BLE001
        raise CSVFehler(f"Die CSV-Struktur ist fehlerhaft (z. B. unterschiedliche Spaltenanzahl). Details: {e}")
    df.columns = [str(c).strip() for c in df.columns]
    df = df.dropna(axis=1, how="all")
    if df.shape[1] < 1 or len(df) < 4:
        raise CSVFehler("Die Datei enthält zu wenige Daten (mindestens 4 Zeilen erforderlich).")

    zeitspalte = None
    hinweise = []
    for spalte in df.columns:
        if not pd.api.types.is_numeric_dtype(df[spalte]):
            probe = df[spalte].dropna().astype(str).head(50)
            zeit = _parse_zeit(probe)
            if zeit.notna().mean() > 0.9:
                zeitspalte = spalte
                break

    wertspalten = []
    for spalte in df.columns:
        if spalte == zeitspalte:
            continue
        werte = pd.to_numeric(df[spalte], errors="coerce")
        if werte.notna().mean() > 0.5:
            wertspalten.append(spalte)
    if not wertspalten:
        raise CSVFehler("Es wurde keine Spalte mit Zahlenwerten gefunden. Prüfen Sie Trennzeichen "
                        "und Dezimalzeichen (z. B. '1,25' oder '1.25').")
    if zeitspalte is None:
        hinweise.append("Keine Zeitstempel-Spalte erkannt. Die Werte werden als lückenlose "
                        "15-Minuten-Reihe ab dem 01.01. interpretiert.")
    return CSVRohdaten(df, zeitspalte, wertspalten, trenn, dezimal, hinweise)


def _parse_zeit(werte: pd.Series) -> pd.Series:
    formate = ["%d.%m.%Y %H:%M", "%d.%m.%Y %H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M",
               "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M", "%d.%m.%y %H:%M", "%d/%m/%Y %H:%M"]
    for f in formate:
        z = pd.to_datetime(werte, format=f, errors="coerce")
        if z.notna().mean() > 0.9:
            return z
    try:
        return pd.to_datetime(werte, errors="coerce", dayfirst=True, utc=False)
    except (ValueError, TypeError):
        return pd.Series(pd.NaT, index=werte.index)


def erstelle_lastgang(roh: CSVRohdaten, wertspalte: str, einheit: str,
                      startjahr: int = 2025) -> Lastgang:
    """Erzeugt eine lückenlose 15-min-Leistungsreihe [kW] und sammelt Warnhinweise."""
    if einheit not in EINHEITEN:
        raise CSVFehler(f"Unbekannte Einheit: {einheit}")
    art, faktor = EINHEITEN[einheit]
    hinweise = list(roh.hinweise)
    df = roh.df

    werte = pd.to_numeric(df[wertspalte], errors="coerce")
    n_fehlend = int(werte.isna().sum())

    if roh.zeitspalte is not None:
        zeit = _parse_zeit(df[roh.zeitspalte].astype(str))
        ungültig = int(zeit.isna().sum())
        if ungültig > 0:
            hinweise.append(f"{ungültig} Zeile(n) mit ungültigem Zeitstempel wurden verworfen.")
        s = pd.Series(werte.to_numpy(), index=zeit).loc[zeit.notna().to_numpy()]
        if getattr(s.index, "tz", None) is not None:
            s.index = s.index.tz_convert("Europe/Berlin").tz_localize(None)
        s = s.sort_index()
        doppelt = int(s.index.duplicated().sum())
        if doppelt:
            hinweise.append(f"{doppelt} doppelte Zeitstempel (z. B. Zeitumstellung) wurden gemittelt.")
            s = s.groupby(level=0).mean()
    else:
        idx = pd.date_range(f"{startjahr}-01-01", periods=len(werte), freq="15min")
        s = pd.Series(werte.to_numpy(), index=idx)

    if len(s) < 4:
        raise CSVFehler("Nach der Prüfung sind zu wenige gültige Messwerte vorhanden.")

    # Aufloesung bestimmen (Median der Zeitabstaende)
    abstand_min = float(pd.Series(s.index).diff().dt.total_seconds().median() / 60.0)
    if not np.isfinite(abstand_min) or abstand_min <= 0:
        raise CSVFehler("Die zeitliche Auflösung konnte nicht bestimmt werden.")
    if abstand_min > 60.5:
        raise CSVFehler(f"Die Auflösung von {abstand_min:.0f} min ist zu grob. Für die "
                        "Viertelstundenbilanz werden Werte im Abstand von max. 60 min benötigt.")

    # Einheit umrechnen -> mittlere Leistung in kW
    if art == "energie":
        s = s * faktor / (abstand_min / 60.0)
    else:
        s = s * faktor

    negativ = int((s < 0).sum())
    if negativ:
        hinweise.append(f"{negativ} negative Werte wurden auf 0 gesetzt (Verbrauch kann nicht negativ sein). "
                        "Enthält die Datei evtl. eine Einspeisung oder einen Saldo?")
        s = s.clip(lower=0)

    # Auf 15-min-Raster bringen
    if abstand_min < 14.5:
        s15 = s.resample("15min").mean()
        hinweise.append(f"Die Daten ({abstand_min:.0f}-min-Werte) wurden auf 15-min-Mittelwerte zusammengefasst.")
    elif abstand_min > 15.5:
        start = s.index[0].floor("15min")
        ende = s.index[-1].floor("h") + pd.Timedelta(minutes=45)
        s15 = s.reindex(pd.date_range(start, ende, freq="15min")).ffill()
        hinweise.append(f"Die Daten ({abstand_min:.0f}-min-Werte) wurden stufenförmig auf 15 min verteilt. "
                        "Kurzzeitige Lastspitzen sind damit nicht abgebildet.")
    else:
        s15 = s.copy()
        s15.index = s15.index.floor("15min")
        s15 = s15.groupby(level=0).mean()
        s15 = s15.reindex(pd.date_range(s15.index[0], s15.index[-1], freq="15min"))

    luecken = int(s15.isna().sum())
    if luecken or n_fehlend:
        anteil = luecken / max(len(s15), 1) * 100
        if anteil > 20:
            raise CSVFehler(f"Die Datei enthält zu viele Lücken ({anteil:.0f} % der Viertelstunden fehlen).")
        if luecken:
            anteil_txt = f"{anteil:.1f}".replace(".", ",")
            hinweise.append(f"{luecken} fehlende Viertelstunden ({anteil_txt} %) wurden linear interpoliert.")
        s15 = s15.interpolate(limit_direction="both")

    if s15.max() > 50:
        hinweise.append(f"Sehr hohe Leistungswerte (max. {s15.max():.0f} kW). Ist die Einheit korrekt gewählt? "
                        "Für W-Werte bitte 'W (mittlere Leistung)' auswählen.")
    if s15.max() < 0.05:
        hinweise.append("Sehr kleine Leistungswerte (max. < 50 W). Ist die Einheit korrekt gewählt?")

    tage = len(s15) / 96.0
    if tage < 7:
        tage_txt = f"{tage:.1f}".replace(".", ",")
        raise CSVFehler(f"Der Zeitraum ist mit {tage_txt} Tagen zu kurz. Bitte mindestens eine Woche hochladen.")
    if tage < 360:
        hinweise.append(f"Die Datei umfasst nur {tage:.0f} Tage. Jahreswerte (Wirtschaftlichkeit) werden "
                        "hochgerechnet und sind daher nur eingeschränkt aussagekräftig.")
    if tage > 367:
        s15 = s15.iloc[: 366 * 96]
        hinweise.append("Die Datei umfasst mehr als ein Jahr. Es werden nur die ersten 366 Tage verwendet.")

    s15.name = "CSV_kW"
    return Lastgang(s15.astype(float), hinweise, abstand_min, len(s15) / 96.0)
