#!/usr/bin/env python3
"""
Test (temporaire) des sources de « neige moyenne » pour les fiches stations.
Ne modifie rien sur le site : affiche seulement un rapport dans la sortie du workflow.

1. data.gouv.fr : la réanalyse de neige Météo-France (S2M) est-elle publiée et téléchargeable ?
2. Open-Meteo : valeur « actuelle » du modèle vs réanalyse ERA5-Land vs relevés réels (neige.json)
3. ERA5-Land : moyenne de la hauteur de neige sur 30 ans pour la même date (début décembre) et en février
"""
import json
import statistics
import sys
import time
import urllib.parse
import urllib.request

UA = "SnowFinder-test/1.0 (contact.snowfinder@gmail.com)"

STATIONS = {
    "Val Thorens": (45.2986, 6.5797),
    "Tignes": (45.4685, 6.9057),
    "Val d'Isère": (45.4486, 6.9803),
    "Les Menuires": (45.3207, 6.5367),
}


def get(url, timeout=60):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(), dict(r.headers)


def get_json(url, timeout=60):
    body, _ = get(url, timeout)
    return json.loads(body)


def titre(t):
    print("\n" + "=" * 70 + "\n" + t + "\n" + "=" * 70, flush=True)


# ── 1. data.gouv.fr ────────────────────────────────────────────────
def test_datagouv():
    titre("1. data.gouv.fr — réanalyse neige Météo-France (S2M)")
    for q in ["S2M réanalyse neige", "SAFRAN Crocus", "hauteur de neige massif altitude Météo-France", "bulletin estimation risque avalanche"]:
        try:
            d = get_json("https://www.data.gouv.fr/api/1/datasets/?q=" + urllib.parse.quote(q) + "&page_size=6")
            print(f"\n> recherche « {q} » : {d.get('total')} résultat(s)")
            for ds in d.get("data", []):
                org = (ds.get("organization") or {}).get("name", "?")
                print(f"  - {ds.get('title')} [{org}] id={ds.get('id')} maj={ds.get('last_modified', '')[:10]}")
                for r in (ds.get("resources") or [])[:4]:
                    print(f"       · {r.get('title')} ({r.get('format')}, {r.get('filesize')} o) {r.get('url')}")
        except Exception as e:
            print(f"  ✗ échec « {q} » : {e}")


# ── 2 & 3. Open-Meteo ─────────────────────────────────────────────
def om_noon(lat, lon, start, end, archive=True, model="era5_land"):
    base = "https://archive-api.open-meteo.com/v1/archive" if archive else "https://api.open-meteo.com/v1/forecast"
    p = {"latitude": lat, "longitude": lon, "hourly": "snow_depth", "timezone": "Europe/Paris"}
    if archive:
        p.update({"start_date": start, "end_date": end, "models": model})
    d = get_json(base + "?" + urllib.parse.urlencode(p))
    h = d["hourly"]
    out = {}
    for t, v in zip(h["time"], h["snow_depth"]):
        if t.endswith("T12:00"):
            out[t[:10]] = v
    return d.get("elevation"), out


def test_openmeteo():
    titre("2. Valeur actuelle : modèle prévision vs ERA5-Land vs relevé réel (neige.json)")
    try:
        neige = json.load(open("neige.json"))["stations"]
    except Exception:
        neige = {}
    for nom, (lat, lon) in STATIONS.items():
        print(f"\n— {nom} ({lat}, {lon})")
        r = neige.get(nom)
        if r:
            print(f"  relevé réel {r['date']} : haut {r['haut']} cm ({r['alt_haut']} m) / bas {r['bas']} cm ({r['alt_bas']} m)")
        try:
            elev, vals = om_noon(lat, lon, "2026-11-28", "2026-12-09", archive=True)
            print(f"  ERA5-Land (altitude de la maille : {elev} m), midi, en cm :",
                  {k: (None if v is None else round(v * 100)) for k, v in vals.items()})
        except Exception as e:
            print(f"  ✗ ERA5-Land : {e}")
        try:
            d = get_json("https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode(
                {"latitude": lat, "longitude": lon, "current": "snow_depth", "timezone": "Europe/Paris"}))
            sd = d["current"]["snow_depth"]
            print(f"  modèle de prévision (celui du site) : {None if sd is None else round(sd*100)} cm, altitude {d.get('elevation')} m")
        except Exception as e:
            print(f"  ✗ prévision : {e}")
        time.sleep(1)


def clim(lat, lon, mm_start, mm_end, y0=1991, y1=2025):
    res = {}
    for y in range(y0, y1 + 1):
        try:
            _, vals = om_noon(lat, lon, f"{y}-{mm_start}", f"{y}-{mm_end}")
            v = [x for x in vals.values() if x is not None]
            if v:
                res[y] = round(statistics.mean(v) * 100)
        except Exception as e:
            res[y] = f"err {e}"
        time.sleep(0.4)
    return res


def test_clim():
    titre("3. Moyenne ERA5-Land sur 1991-2025 (cm, hauteur de neige à midi)")
    for nom in ["Val Thorens", "Tignes", "Les Menuires"]:
        lat, lon = STATIONS[nom]
        print(f"\n— {nom}")
        for label, a, b in [("6→12 décembre", "12-06", "12-12"), ("10→20 février", "02-10", "02-20")]:
            c = clim(lat, lon, a, b)
            nums = [v for v in c.values() if isinstance(v, int)]
            if nums:
                print(f"  {label} : moyenne {round(statistics.mean(nums))} cm, médiane {round(statistics.median(nums))} cm, "
                      f"min {min(nums)}, max {max(nums)} ({len(nums)} années)")
                print("     par année :", c)
            else:
                print(f"  {label} : aucune donnée", c)


if __name__ == "__main__":
    for f in (test_datagouv, test_openmeteo, test_clim):
        try:
            f()
        except Exception as e:
            print("ERREUR", f.__name__, e)
    sys.exit(0)
