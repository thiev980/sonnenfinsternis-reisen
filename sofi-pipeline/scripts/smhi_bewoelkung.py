#!/usr/bin/env python3
"""
Gemessene Bewoelkung (SMHI Open Data, Parameter 16 "Total molnmaengd") als
Gegenprobe zur ERA5-Klimatologie der Nordlicht-Orte Abisko und Kiruna.

Nachtfenster und Schwelle wie in nordlicht_cloud_era5.py: 17-07 Uhr MEZ
(16-05 UTC), klar = unter 25 % Bewoelkung. Wert 113 (Himmel nicht erkennbar)
zaehlt als nicht klar. Mittel ueber alle Stunden, Quelle: SMHI.

Sensorausfaelle: Automatische Stationen melden bei Defekt teils wochenlang 0 %
(Nikkaluokta Feb-Apr 2024). Ununterbrochene Null-Laeufe ueber 96 h fliegen raus.
Abisko: Saison 2019/20 ausgelassen (Sensor im Nov/Dez 2019 unplausibel).

Grenzen: Der Sensor misst vom Boden und unterschaetzt duenne hohe Wolken. Der
Flughafen Kiruna (bis 1993) beruht auf Beobachtern, nicht direkt vergleichbar.

Aufruf:  python smhi_bewoelkung.py     -> data/smhi_bewoelkung.json
"""
import datetime as dt
import json
import urllib.request
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
CACHE = DATA / "smhi_cache"
URL = ("https://opendata-download-metobs.smhi.se/api/version/1.0/parameter/16"
       "/station/{}/period/corrected-archive/data.csv")
MONATE = {9: "sep", 10: "okt", 11: "nov", 12: "dez", 1: "jan", 2: "feb", 3: "mär"}
NACHT = set(range(16, 24)) | set(range(0, 6))   # UTC
ABEND = {20, 21, 22, 23}                         # UTC = 21-01 Uhr MEZ
KLAR = 25
MAX_NULL_H = 96


def lade(station):
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / f"{station}.csv"
    if not f.exists():
        urllib.request.urlretrieve(URL.format(station), f)
    werte = {}
    for zeile in f.read_text(encoding="utf-8-sig").splitlines():
        c = zeile.split(";")
        if len(c) > 3 and len(c[0]) == 10 and c[0][4] == "-" and c[2]:
            werte[dt.datetime.fromisoformat(f"{c[0]} {c[1]}")] = int(float(c[2]))
    return werte


def ohne_ausfaelle(r):
    zeiten = sorted(r)
    raus, start, vor = set(), 0, zeiten[0]
    for i in range(1, len(zeiten) + 1):
        ende = i == len(zeiten) or r[zeiten[i]] != r[zeiten[start]] \
            or zeiten[i] - vor > dt.timedelta(hours=6)
        if ende:
            if r[zeiten[start]] == 0 and (vor - zeiten[start]).total_seconds() / 3600 > MAX_NULL_H:
                raus.update(zeiten[start:i])
            start = i
        if i < len(zeiten):
            vor = zeiten[i]
    return {t: v for t, v in r.items() if t not in raus}


def saison(t):
    return t.year if t.month >= 9 else t.year - 1


def waehle(r, von, bis):
    return {t: v for t, v in r.items() if t.month in MONATE and von <= saison(t) <= bis}


def anteil(werte):
    werte = list(werte)
    return round(sum(v < KLAR for v in werte) / len(werte), 3)


def monate(r):
    return {m: anteil(v for t, v in r.items() if t.month == n and t.hour in NACHT)
            for n, m in MONATE.items()}


def winter(r, nur=None):
    """Okt-Maerz, optional nur Stunden, in denen auch die andere Station misst."""
    return anteil(v for t, v in r.items()
                  if t.month != 9 and t.hour in NACHT and (nur is None or t in nur))


def abende(r):
    tage = {}
    for t, v in r.items():
        if t.hour in ABEND and t.month != 9:
            tage.setdefault(t.date(), []).append(v < KLAR)
    klar = {d: any(v) for d, v in tage.items() if len(v) >= 3}
    aus = {}
    for n in (1, 2, 3, 4, 5):
        fenster = [[d + dt.timedelta(days=i) for i in range(n)] for d in klar]
        fenster = [f for f in fenster if all(x in klar for x in f)]
        aus[n] = round(sum(any(klar[x] for x in f) for f in fenster) / len(fenster), 3)
    return aus


if __name__ == "__main__":
    abisko = waehle(ohne_ausfaelle(lade(188790)), 2020, 2025)
    nikk_alle = ohne_ausfaelle(lade(179960))
    nikk = waehle(nikk_alle, 2020, 2025)
    kiruna = waehle(lade(180940), 1965, 1992)
    gemeinsam = set(abisko) & set(nikk)
    ohne_jan26 = {t: v for t, v in abisko.items() if (t.year, t.month) != (2026, 1)}
    ergebnis = {
        "quelle": "SMHI Open Data, Total molnmaengd (Parameter 16)",
        "abisko_2020_2025": {
            "monate": monate(abisko), "okt_maerz": winter(abisko),
            "okt_maerz_ohne_jan_2026": winter(ohne_jan26),
            "jan_ohne_2026": monate(ohne_jan26)["jan"],
            "abende_mit_klarer_stunde": abende(abisko),
        },
        "gleiche_stunden_okt_maerz": {"abisko": winter(abisko, gemeinsam),
                                      "nikkaluokta": winter(nikk, gemeinsam)},
        "nikkaluokta_2004_2025": monate(waehle(nikk_alle, 2004, 2025)),
        "kiruna_flughafen_1965_1992": monate(kiruna),
    }
    out = DATA / "smhi_bewoelkung.json"
    out.write_text(json.dumps(ergebnis, ensure_ascii=False, indent=2) + "\n")
    print(out.read_text())
