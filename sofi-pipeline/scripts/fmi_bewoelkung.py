#!/usr/bin/env python3
"""
Gemessene Bewoelkung (FMI Open Data, Parameter n_man, Achtel) als Gegenprobe
zur ERA5-Klimatologie von Saariselkae. In Saariselkae selbst misst keine
Station die Bewoelkung; naechste sind Ivalo Flughafen und Vuotso.

Nachtfenster und Schwelle wie in nordlicht_cloud_era5.py: 17-07 Uhr OEZ,
klar = unter 25 % (0-1 Achtel, Wert 9 = Himmel nicht erkennbar = nicht klar).
Sensorausfaelle wie in smhi_bewoelkung.py: Null-Laeufe ueber 96 h fliegen raus
(hier keine gefunden). Der Sensor unterschaetzt duenne hohe Wolken.

Die API erlaubt 168 h pro Anfrage; der erste Lauf dauert einige Minuten,
danach liegen die Werte in data/fmi_cache/.

Aufruf:  python fmi_bewoelkung.py     -> data/fmi_bewoelkung.json
"""
import datetime as dt
import json
import re
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
CACHE = DATA / "fmi_cache"
URL = ("https://opendata.fmi.fi/wfs?service=WFS&version=2.0.0&request=getFeature"
       "&storedquery_id=fmi::observations::weather::simple&parameters=n_man&timestep=60"
       "&fmisid={}&starttime={:%Y-%m-%dT%H:00:00Z}&endtime={:%Y-%m-%dT%H:00:00Z}")
STATIONEN = {"ivalo": 102033, "vuotso": 102001, "rovaniemi_flughafen": 137190}
VON, BIS = 2010, 2025                      # Saisons (Beginn im September)
MONATE = {9: "sep", 10: "okt", 11: "nov", 12: "dez", 1: "jan", 2: "feb", 3: "mär"}
NACHT = {(h - 2) % 24 for h in [*range(17, 24), *range(0, 7)]}   # OEZ -> UTC
ABEND = {18, 19, 20, 21}                   # UTC = 20-24 Uhr OEZ
WINTER = {10, 11, 12, 1, 2, 3}
KLAR = 2


def hole(auftrag):
    for versuch in range(4):
        try:
            x = urllib.request.urlopen(URL.format(*auftrag), timeout=60).read().decode()
            return re.findall(r"<BsWfs:Time>(.*?)</BsWfs:Time>.*?<BsWfs:ParameterValue>(.*?)<", x, re.S)
        except (urllib.error.URLError, TimeoutError):
            time.sleep(3 * (versuch + 1))
    raise RuntimeError(f"FMI-Abfrage fehlgeschlagen: {auftrag}")


def lade(station):
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / f"{station}.json"
    if not f.exists():
        auftraege = []
        for y in range(VON, BIS + 1):
            t, ende = dt.datetime(y, 9, 1), dt.datetime(y + 1, 4, 1)
            while t < ende:
                auftraege.append((station, t, min(t + dt.timedelta(hours=167), ende - dt.timedelta(hours=1))))
                t += dt.timedelta(hours=168)
        with ThreadPoolExecutor(6) as p:
            werte = {a: float(b) for teil in p.map(hole, auftraege) for a, b in teil if b != "NaN"}
        f.write_text(json.dumps(werte))
    return ohne_ausfaelle({dt.datetime.fromisoformat(k[:-1]): v
                           for k, v in json.loads(f.read_text()).items()})


def ohne_ausfaelle(r, max_h=96):
    z, raus, i = sorted(r), set(), 0
    for j in range(1, len(z) + 1):
        if j == len(z) or r[z[j]] != r[z[i]] or z[j] - z[j - 1] > dt.timedelta(hours=6):
            if r[z[i]] == 0 and (z[j - 1] - z[i]).total_seconds() / 3600 > max_h:
                raus.update(z[i:j])
            i = j
    return {t: v for t, v in r.items() if t not in raus}


def saison(t):
    return t.year if t.month >= 9 else t.year - 1


def anteil(werte):
    werte = list(werte)
    return round(sum(v < KLAR for v in werte) / len(werte), 3) if werte else None


def monat(r, n, jahr=None):
    return anteil(v for t, v in r.items() if t.month == n and t.hour in NACHT
                  and (jahr is None or saison(t) == jahr))


def abende(r, monate, stunden=ABEND, tage=range(1, 32)):
    d = {}
    for t, v in r.items():
        if t.hour in stunden and t.month in monate and t.day in tage:
            d.setdefault(t.date(), []).append(v < KLAR)
    klar = {k: any(v) for k, v in d.items() if len(v) >= 3}
    aus = {}
    for n in (1, 2, 3, 4, 5):
        fenster = [[k + dt.timedelta(days=i) for i in range(n)] for k in klar]
        fenster = [f for f in fenster if all(x in klar for x in f)]
        aus[n] = round(sum(any(klar[x] for x in f) for f in fenster) / len(fenster), 3)
    return aus


if __name__ == "__main__":
    R = {n: lade(s) for n, s in STATIONEN.items()}
    iv, ro = R["ivalo"], R["rovaniemi_flughafen"]
    paare = [(monat(iv, 12, y), monat(iv, 3, y)) for y in range(VON, BIS + 1)]
    gleiche = set(iv) & set(ro)
    ergebnis = {
        "quelle": "Finnish Meteorological Institute, Open Data, n_man", "saisons": [VON, BIS],
        "monate": {n: {m: monat(r, k) for k, m in MONATE.items()} for n, r in R.items()},
        "ivalo_maerz_klarer_als_dezember": [sum(m > d for d, m in paare), len(paare)],
        "ivalo_abende": {"dezember": abende(iv, {12}), "maerz": abende(iv, {3}),
                         "maerz_1_15": abende(iv, {3}, tage=range(1, 16)),
                         "weihnachten_20_31": abende(iv, {12}, tage=range(20, 32))},
        "gleiche_stunden_okt_maerz": {
            n: anteil(v for t, v in r.items() if t in gleiche and t.month in WINTER and t.hour in NACHT)
            for n, r in (("ivalo", iv), ("rovaniemi_flughafen", ro))},
    }
    out = DATA / "fmi_bewoelkung.json"
    out.write_text(json.dumps(ergebnis, ensure_ascii=False, indent=2) + "\n")
    print(out.read_text())
    print("Maerz 21-01 Uhr OEZ:", abende(iv, {3}, stunden={19, 20, 21, 22}), "1.-15.:",
          abende(iv, {3}, stunden={19, 20, 21, 22}, tage=range(1, 16)), "Dez:", abende(iv, {12}, stunden={19, 20, 21, 22}))
