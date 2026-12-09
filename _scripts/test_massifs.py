#!/usr/bin/env python3
"""Test temporaire : contours officiels des massifs Météo-France (geojson data.gouv) + rattachement des stations françaises."""
import json, re, time, urllib.request, math

UA = "Mozilla/5.0 (X11; Linux x86_64) SnowFinder-test/1.0"
def fetch(url, tries=3):
    err = None
    for _ in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=90).read()
        except Exception as e:
            err = e; time.sleep(3)
    raise err

cands = []
for slug in ["archive-des-bulletins-avalanches", "bulletin-destimation-du-risque-davalanche"]:
    d = json.loads(fetch(f"https://www.data.gouv.fr/api/1/datasets/{slug}/"))
    print(f"\n## {slug} : licence {d.get('license')}")
    for r in d.get("resources", []):
        print("  -", r.get("title"), "|", r.get("format"), "|", r.get("filesize"), "|", r.get("url"))
        if "geojson" in (r.get("format") or "").lower() or (r.get("url") or "").lower().endswith("geojson"):
            cands.append(r["url"])
print("\ngeojson candidats :", cands)

feats = None
for u in cands:
    try:
        g = json.loads(fetch(u))
        fs = g.get("features", [])
        print("\n>>>", u, "->", len(fs), "features ; type", g.get("type"), "; crs", g.get("crs"))
        for f in fs[:3]:
            print("   props:", json.dumps(f.get("properties"), ensure_ascii=False)[:300], "| géométrie:", f["geometry"]["type"])
        if fs and feats is None:
            feats = fs
            print("   toutes les propriétés :", sorted({k for f in fs for k in f["properties"]}))
            print("   liste :", [(f["properties"].get("numero") or f["properties"].get("num") or f["properties"].get("code"), f["properties"].get("nom") or f["properties"].get("name") or f["properties"].get("massif")) for f in fs])
    except Exception as e:
        print("✗", u, e)

if feats is None:
    raise SystemExit("aucun geojson utilisable")

def rings(geom):
    if geom["type"] == "Polygon":
        return [geom["coordinates"]]
    return geom["coordinates"]

def inside(pt, poly):
    x, y = pt
    c = False
    for ring in poly[:1]:
        n = len(ring)
        for i in range(n):
            x1, y1 = ring[i][:2]; x2, y2 = ring[(i + 1) % n][:2]
            if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1 + 1e-18) + x1:
                c = not c
    return c

def dist_km(pt, poly):
    best = 1e9
    x, y = pt
    kx = 111.32 * math.cos(math.radians(y)); ky = 110.57
    for ring in poly[:1]:
        for i in range(len(ring) - 1):
            ax, ay = ring[i][:2]; bx, by = ring[i + 1][:2]
            dx, dy = (bx - ax) * kx, (by - ay) * ky
            t = 0 if dx == dy == 0 else max(0, min(1, (((x - ax) * kx) * dx + ((y - ay) * ky) * dy) / (dx * dx + dy * dy)))
            px, py = ax * kx + t * dx, ay * ky + t * dy
            best = min(best, math.hypot(x * kx - px, y * ky - py))
    return best

src = open("stations-data.js", encoding="utf-8").read()
D = json.loads(re.search(r"window\.SF_DATA\s*=\s*(\[.*\]);", src, re.DOTALL).group(1))
idx = open("index.html", encoding="utf-8").read()
C = json.loads(re.search(r"const COORDS = (\{[^;]+?\});", idx, re.DOTALL).group(1))
ps = feats[0]["properties"]
kn = next((k for k in ps if re.search(r"nom|name|libelle|massif", k, re.I)), None)
kc = next((k for k in ps if re.search(r"^(num|numero|code|id|cle)", k, re.I)), None)
print("\nclé nom :", kn, "| clé numéro :", kc)
print("\n=== Rattachement des stations françaises (pays vide) ===")
ok = amb = none = 0
for s in D:
    if s.get("pays"):
        continue
    c = C.get(s["name"])
    if not c:
        print("  ?? pas de coordonnées :", s["name"]); none += 1; continue
    pt = (c[1], c[0])
    hit = None
    for f in feats:
        for poly in rings(f["geometry"]):
            if inside(pt, poly):
                hit = f; break
        if hit: break
    if hit:
        dmin = min(dist_km(pt, poly) for poly in rings(hit["geometry"]))
        flag = "" if dmin >= 1.5 else "  ⚠ proche de la limite (%.1f km)" % dmin
        amb += bool(flag); ok += 1
        print(f"  {s['name']} ({s['massif']}, {s.get('region')}) -> {hit['properties'].get(kc)} {hit['properties'].get(kn)}{flag}")
    else:
        near = min(((min(dist_km(pt, poly) for poly in rings(f['geometry'])), f) for f in feats), key=lambda t: t[0])
        print(f"  {s['name']} ({s['massif']}, {s.get('region')}) -> AUCUN massif ; le plus proche : {near[1]['properties'].get(kn)} à {near[0]:.1f} km")
        none += 1
print(f"\ndans un massif : {ok} (dont {amb} près d'une limite) | sans massif : {none}")
