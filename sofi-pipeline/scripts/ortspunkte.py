#!/usr/bin/env python3
"""
Totalitätsdauer für mehrere Punkte innerhalb eines Ortes (Plan B, Handtexte).

Beispiel Djerba: Houmt Souk vs. Hotelzone vs. Inselsüden. Nutzt dieselbe
Rechnung wie eclipse_calc.py (skyfield / DE421) und dieselbe Distanzrechnung
zur Zentrallinie / Zonengrenze aus data/pfad.geojson.

Koordinaten = Ortszentren, auf 3 Nachkommastellen gerundet (ca. ±100 m).

Aufruf:  python scripts/ortspunkte.py djerba
Ausgabe: data/ortspunkte/<slug>.json
"""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import eclipse_calc as ec  # noqa: E402

BASE = Path(__file__).resolve().parent.parent

PUNKTE = {
    "djerba": [
        ("Houmt Souk", 33.876, 10.857),
        ("Midoun", 33.808, 10.992),
        ("Aghir", 33.766, 11.040),
        ("Guellala", 33.729, 10.866),
        ("Ajim", 33.719, 10.749),
    ],
    "sfax": [
        ("Sfax Zentrum", 34.740, 10.760),
        ("Thyna", 34.675, 10.705),
        ("Sakiet Ezzit", 34.805, 10.760),
        ("Agareb", 34.742, 10.528),
        ("Mahrès", 34.530, 10.500),
        ("Kerkennah, Sidi Youssef", 34.653, 11.000),
        ("Kerkennah, Remla", 34.712, 11.195),
        ("Kerkennah, El Attaya", 34.860, 11.280),
        ("El Jem", 35.296, 10.707),
    ],
    # Sousse liegt ausserhalb der Zone: Ausflugsziele, Distanz = Luftlinie ab Sousse
    "sousse": [
        ("Sousse", 35.826, 10.637),
        ("Port El Kantaoui", 35.892, 10.598),
        ("Monastir", 35.778, 10.826),
        ("Msaken", 35.733, 10.583),
        ("Moknine", 35.633, 10.900),
        ("Kairouan", 35.678, 10.096),
        ("Mahdia", 35.504, 11.062),
        ("Ksour Essef", 35.418, 10.997),
        ("El Jem", 35.296, 10.707),
        ("Sfax", 34.740, 10.760),
    ],
    # Marsa Alam: Hotelküste von Nord nach Süd. Koordinaten: Wikipedia /
    # Wikivoyage, Abu Dabbab laut marsaalam.com, Shams Alam (Wadi Gimal) genähert.
    "marsa-alam": [
        ("El Quseir", 26.104, 34.281),
        ("Coraya Bay", 25.601, 34.608),
        ("Flughafen Marsa Alam", 25.557, 34.584),
        ("Port Ghalib", 25.534, 34.637),
        ("Abu Dabbab", 25.338, 34.740),
        ("Marsa Alam Ort", 25.063, 34.890),
        ("Shams Alam (Wadi Gimal)", 24.690, 35.080),
        ("Hamata", 24.279, 35.379),
        ("Wadi Lahmy", 24.238, 35.413),
    ],
    # Tarifa: Küste rund um den Ort und Ausweichziele bei Levante (Küste / Hinterland)
    "tarifa": [
        ("Isla de Tarifa", 36.000, -5.610),
        ("Tarifa Ort", 36.014, -5.606),
        ("Los Lances", 36.036, -5.632),
        ("Valdevaqueros", 36.068, -5.683),
        ("Bolonia", 36.089, -5.767),
        ("Zahara", 36.135, -5.846),
        ("Algeciras", 36.140, -5.456),
        ("Gibraltar", 36.140, -5.353),
        ("Los Barrios", 36.185, -5.492),
        ("Castellar", 36.317, -5.453),
        ("Jimena de la Frontera", 36.434, -5.454),
        ("Alcalá de los Gazules", 36.462, -5.724),
        ("Medina Sidonia", 36.457, -5.927),
        ("Estepona", 36.428, -5.146),
        ("Cádiz", 36.529, -6.293),
    ],
}


def distanz_km(lat, lon, linie):
    """Kürzeste Distanz Punkt–Polylinie (lokale Projektion, genügt für <300 km)."""
    kx, ky = 111.32 * math.cos(math.radians(lat)), 110.57
    best = float("inf")
    for (x1, y1), (x2, y2) in zip(linie, linie[1:]):
        ax, ay = (x1 - lon) * kx, (y1 - lat) * ky
        bx, by = (x2 - lon) * kx, (y2 - lat) * ky
        dx, dy = bx - ax, by - ay
        t = max(0.0, min(1.0, -(ax * dx + ay * dy) / (dx * dx + dy * dy)))
        best = min(best, math.hypot(ax + t * dx, ay + t * dy))
    return best


def main(slug):
    pfad = json.loads((BASE / "data" / "pfad.geojson").read_text())
    linien = {f["properties"]["name"]: f["geometry"]["coordinates"]
              for f in pfad["features"] if f["geometry"]["type"] == "LineString"}
    out = []
    for name, lat, lon in PUNKTE[slug]:
        r = ec.circumstances(lat, lon, 5)
        tc = r["total_contacts_tt_jd"]
        dauer = round((tc[1] - tc[0]) * 86400, 1) if len(tc) == 2 else 0.0
        out.append({
            "name": name, "lat": lat, "lon": lon,
            "obscuration_pct": round(r["obscuration_max"] * 100, 2),
            "totality_s": dauer, "totality_str": ec.fmt_duration(dauer),
            "sun_alt_max_deg": r["sun_alt_max_deg"],
            "km_zentrallinie": round(distanz_km(lat, lon, linien["Zentrallinie"])),
            "km_suedgrenze": round(distanz_km(lat, lon, linien["Südgrenze"])),
            "km_nordgrenze": round(distanz_km(lat, lon, linien["Nordgrenze"])),
        })
        print(f"{name:12s} {ec.fmt_duration(dauer):>7s}  "
              f"Zentrallinie {out[-1]['km_zentrallinie']} km")
    ziel = BASE / "data" / "ortspunkte"
    ziel.mkdir(exist_ok=True)
    (ziel / f"{slug}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(f"→ data/ortspunkte/{slug}.json")


if __name__ == "__main__":
    main(sys.argv[1])
