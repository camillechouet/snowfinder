#!/usr/bin/env python3
"""
SnowFinder — Neige naturelle simulée par Météo-France, comparée à la normale  →  nivo.json
==========================================================================================
Source : « Données de Modèle de Simulation Nivologique » (Météo-France, data.gouv.fr,
Licence Ouverte 2.0). Hauteur de neige au sol (cm) simulée par massif, par tranche de 300 m
d'altitude, pour le terrain plat (exposition -1, pente 0), un fichier CSV par année.

Trois modes :
  --mode map    Rattache chaque station FRANÇAISE à son massif Météo-France (contours officiels
                du jeu « Archive des bulletins avalanches »). Une station à moins de 0,5 km
                d'une limite de massif, ou hors de tout massif, n'est PAS rattachée : aucune
                donnée plutôt qu'une donnée peut-être fausse.        → _scripts/station-massifs.json
  --mode clim   Calcule la normale 1991-2025 (moyenne, 1er et 3e quartiles, fenêtre de ±3 jours,
                35 saisons) pour chaque massif × altitude × jour.        → _data/nivo-clim.json
                (long : ~35 fichiers de 90 Mo ; à relancer rarement, jamais nécessaire en cours
                de saison)
  --mode daily  (défaut) Lit le fichier de l'année en cours (mis à jour chaque jour par
                Météo-France), garde la valeur du dernier jour et la normale du même jour.
                                                                          → nivo.json

La page d'une station lit nivo.json, interpole à l'altitude du village et du sommet, et compare
la neige d'aujourd'hui à SA PROPRE normale (modèle contre modèle) : c'est ce qui rend le
pourcentage fiable. Ce n'est pas le relevé de la station (qui inclut neige de culture et
damage) : le relevé officiel est affiché à part, tel quel.
"""
import argparse
import datetime as dt
import gzip
import json
import math
import os
import re
import statistics
import sys
import time
import urllib.request
from array import array

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get("SF_ROOT") or os.path.dirname(SCRIPT_DIR)
MAP_FILE = os.path.join(SCRIPT_DIR, "station-massifs.json")
CLIM_FILE = os.path.join(ROOT, "_data", "nivo-clim.json")
OUT_FILE = os.path.join(ROOT, "nivo.json")

URL = "https://meteofrance.s3.sbg.io.cloud.ovh.net/data/REF_CC/NIVO/donnees_nivologiques_%d.csv.gz"
MASSIFS_API = "https://www.data.gouv.fr/api/1/datasets/archive-des-bulletins-avalanches/"
BANDS = [600, 900, 1200, 1500, 1800, 2100, 2400, 2700, 3000, 3300, 3600, 3900]
CLIM_FIRST, CLIM_LAST = 1991, 2025
WINDOW = 3            # ± jours autour de la date
MIN_KM = 0.5          # distance minimale à la limite d'un massif pour rattacher une station
UA = "Mozilla/5.0 (X11; Linux x86_64) SnowFinder/1.0 (+https://snowfinder.fr)"
NAN = float("nan")

# Jours d'une année non bissextile (0 = 1er janvier). Le 29 février est ignoré / ramené au 28.
CUM = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]


def doy(month, day):
    if month == 2 and day == 29:
        day = 28
    return CUM[month - 1] + day - 1


def opener(url, tries=4):
    err = None
    for i in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=180)
        except Exception as e:  # noqa: BLE001
            err = e
            time.sleep(4 * (i + 1))
    raise err


def get_json(url):
    with opener(url) as r:
        return json.load(r)


def log(*a):
    print(*a, flush=True)


# ──────────────────────────────────────────────────────────────────
# Mode map : stations → massifs
# ──────────────────────────────────────────────────────────────────
def _polys(geom):
    return [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]


def _inside(pt, poly):
    x, y = pt
    ring = poly[0]
    c = False
    n = len(ring)
    for i in range(n):
        x1, y1 = ring[i][:2]
        x2, y2 = ring[(i + 1) % n][:2]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1 + 1e-18) + x1:
            c = not c
    if not c:
        return False
    for hole in poly[1:]:        # trous éventuels
        h = False
        m = len(hole)
        for i in range(m):
            x1, y1 = hole[i][:2]
            x2, y2 = hole[(i + 1) % m][:2]
            if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1 + 1e-18) + x1:
                h = not h
        if h:
            return False
    return True


def _dist_km(pt, poly):
    x, y = pt
    kx = 111.32 * math.cos(math.radians(y))
    ky = 110.57
    best = 1e9
    for ring in poly:
        for i in range(len(ring) - 1):
            ax, ay = ring[i][:2]
            bx, by = ring[i + 1][:2]
            dx, dy = (bx - ax) * kx, (by - ay) * ky
            den = dx * dx + dy * dy
            t = 0 if den == 0 else max(0, min(1, (((x - ax) * kx) * dx + ((y - ay) * ky) * dy) / den))
            px, py = ax * kx + t * dx, ay * ky + t * dy
            best = min(best, math.hypot(x * kx - px, y * ky - py))
    return best


def load_stations():
    src = open(os.path.join(ROOT, "stations-data.js"), encoding="utf-8").read()
    data = json.loads(re.search(r"window\.SF_DATA\s*=\s*(\[.*\]);", src, re.DOTALL).group(1))
    idx = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    coords = json.loads(re.search(r"const COORDS = (\{[^;]+?\});", idx, re.DOTALL).group(1))
    return data, coords


def mode_map():
    api = get_json(MASSIFS_API)
    url = next(r["url"] for r in api["resources"] if "geojson" in (r.get("format") or "").lower())
    log("contours des massifs :", url)
    feats = get_json(url)["features"]
    massifs = {str(f["properties"]["code"]): f["properties"]["title"] for f in feats}
    log(len(feats), "massifs :", massifs)
    data, coords = load_stations()
    out, rejected, none = {}, [], []
    for s in data:
        if s.get("pays"):            # étrangères : hors périmètre
            continue
        c = coords.get(s["name"])
        if not c:
            none.append(s["name"])
            continue
        pt = (c[1], c[0])
        hit = None
        for f in feats:
            if any(_inside(pt, p) for p in _polys(f["geometry"])):
                hit = f
                break
        if not hit:
            none.append(s["name"])
            continue
        d = min(_dist_km(pt, p) for p in _polys(hit["geometry"]))
        if d < MIN_KM:
            rejected.append(f"{s['name']} ({hit['properties']['title']}, {d:.2f} km de la limite)")
            continue
        out[s["name"]] = hit["properties"]["code"]
    used = sorted({str(v) for v in out.values()}, key=int)
    res = {
        "_comment": "Généré par _scripts/generate_nivo.py --mode map. Station française → numéro de massif Météo-France. "
                    "Stations absentes = hors massif ou trop près d'une limite : aucune donnée affichée.",
        "_massifs": {k: massifs[k] for k in used},
        "stations": dict(sorted(out.items())),
    }
    with open(MAP_FILE, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
        f.write("\n")
    log(f"\n✓ {len(out)} stations rattachées à {len(used)} massifs : {res['_massifs']}")
    log(f"⚠ {len(rejected)} trop près d'une limite (non rattachées) :")
    for r in rejected:
        log("   -", r)
    log(f"– {len(none)} hors massif / sans coordonnées :", ", ".join(none))


# ──────────────────────────────────────────────────────────────────
# Lecture d'un fichier annuel
# ──────────────────────────────────────────────────────────────────
def iter_year(year, massifs):
    """Génère (massif:str, altitude:int, date:str AAAAMMJJ, hauteur_cm:float), terrain plat uniquement."""
    want_m = {m.encode() for m in massifs}
    want_a = {str(a).encode() for a in BANDS}
    with opener(URL % year) as resp, gzip.GzipFile(fileobj=resp) as f:
        header = f.readline().decode().strip().split(";")
        if header[:6] != ["num_massif", "dat", "altitude", "exposition", "pente", "neigetot"]:
            raise RuntimeError("Format inattendu : " + ";".join(header))
        for line in f:
            p = line.split(b";", 6)
            if len(p) < 6 or p[3] != b"-1" or p[4] != b"0" or p[0] not in want_m or p[2] not in want_a:
                continue
            try:
                yield p[0].decode(), int(p[2]), p[1].decode(), float(p[5])
            except ValueError:
                continue


def load_map():
    with open(MAP_FILE, encoding="utf-8") as f:
        return json.load(f)


# ──────────────────────────────────────────────────────────────────
# Mode clim : normale 1991-2025
# ──────────────────────────────────────────────────────────────────
def mode_clim():
    mp = load_map()
    massifs = sorted(mp["_massifs"], key=int)
    years = list(range(CLIM_FIRST, CLIM_LAST + 1))
    ny = len(years)
    store = {(m, a): array("f", [NAN]) * (365 * ny) for m in massifs for a in BANDS}
    t0 = time.time()
    for yi, y in enumerate(years):
        n = 0
        for m, a, d, v in iter_year(y, massifs):
            store[(m, a)][doy(int(d[4:6]), int(d[6:8])) * ny + yi] = v
            n += 1
        log(f"{y} : {n} valeurs ({round(time.time() - t0)} s)")
    out = {}
    for (m, a), arr in store.items():
        means, q1s, q3s = [], [], []
        for d in range(365):
            vals = []
            for off in range(-WINDOW, WINDOW + 1):
                dd = (d + off) % 365
                vals.extend(v for v in arr[dd * ny:(dd + 1) * ny] if v == v)
            if len(vals) >= 20:
                q = statistics.quantiles(vals, n=4, method="inclusive")
                means.append(round(statistics.mean(vals)))
                q1s.append(round(q[0]))
                q3s.append(round(q[2]))
            else:
                means.append(None)
                q1s.append(None)
                q3s.append(None)
        out.setdefault(m, {})[str(a)] = [means, q1s, q3s]
    res = {
        "periode": f"{CLIM_FIRST}-{CLIM_LAST}",
        "fenetre_jours": WINDOW,
        "note": "m[massif][altitude] = [moyennes, 1er quartiles, 3e quartiles] en cm, 365 jours (0 = 1er janvier, 29 février ignoré)",
        "m": out,
    }
    os.makedirs(os.path.dirname(CLIM_FILE), exist_ok=True)
    with open(CLIM_FILE, "w", encoding="utf-8") as f:
        json.dump(res, f, separators=(",", ":"))
    log(f"✓ {CLIM_FILE} écrit ({os.path.getsize(CLIM_FILE) // 1024} Ko)")
    d8 = doy(12, 8)
    for a in (1800, 2100, 2400, 3300):
        e = out.get("10", {}).get(str(a))
        if e:
            log(f"contrôle Vanoise {a} m au 8 déc. : moyenne {e[0][d8]} cm, quartiles {e[1][d8]}–{e[2][d8]}")


# ──────────────────────────────────────────────────────────────────
# Mode daily : valeur du jour + normale
# ──────────────────────────────────────────────────────────────────
def mode_daily(dry=False):
    mp = load_map()
    with open(CLIM_FILE, encoding="utf-8") as f:
        clim = json.load(f)["m"]
    massifs = sorted(mp["_massifs"], key=int)
    today = dt.date.today()
    rows, last = None, None
    for y in (today.year, today.year - 1):
        try:
            cur = {}
            latest = ""
            for m, a, d, v in iter_year(y, massifs):
                cur.setdefault(d, {})[(m, a)] = v
                if d > latest:
                    latest = d
            if latest:
                rows, last = cur[latest], latest
                break
        except Exception as e:  # noqa: BLE001
            log(f"✗ fichier {y} : {e}")
    if not rows:
        log("Aucune donnée lue : nivo.json conservé tel quel.")
        return 1
    day = dt.date(int(last[:4]), int(last[4:6]), int(last[6:8]))
    if (today - day).days > 8:
        log(f"⚠ dernier jour disponible trop ancien ({day}) : nivo.json conservé.")
        return 1
    di = doy(day.month, day.day)
    out_m = {}
    for m in massifs:
        bands = {}
        for a in BANDS:
            now = rows.get((m, a))
            c = clim.get(m, {}).get(str(a))
            if now is None or not c or c[0][di] is None:
                continue
            bands[str(a)] = [round(now), c[0][di], c[1][di], c[2][di]]
        if bands:
            out_m[m] = {"nom": mp["_massifs"][m], "b": bands}
    res = {
        "date": day.isoformat(),
        "periode": f"{CLIM_FIRST}-{CLIM_LAST}",
        "format": "b[altitude] = [aujourd'hui, moyenne, 1er quartile, 3e quartile] en cm, neige naturelle simulée, terrain plat",
        "source": "Météo-France, Données de Modèle de Simulation Nivologique (Licence Ouverte 2.0)",
        "massifs": out_m,
    }
    for a in ("1800", "2100", "3300"):
        b = out_m.get("10", {}).get("b", {}).get(a)
        if b:
            log(f"Vanoise {a} m au {day} : {b[0]} cm (moyenne {b[1]}, quartiles {b[2]}–{b[3]})")
    txt = json.dumps(res, ensure_ascii=False, separators=(",", ":"))
    if dry:
        log(txt[:400], "…")
        return 0
    with open(OUT_FILE, "w", encoding="utf-8") as f:
        f.write(txt + "\n")
    log(f"✓ nivo.json écrit — {len(out_m)} massifs, données du {day}")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["map", "clim", "daily"], default="daily")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    if a.mode == "map":
        mode_map()
    elif a.mode == "clim":
        mode_clim()
    else:
        sys.exit(mode_daily(a.dry_run))
