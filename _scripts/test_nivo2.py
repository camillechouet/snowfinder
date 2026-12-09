#!/usr/bin/env python3
"""Test temporaire : la simulation nivologique Météo-France colle-t-elle aux relevés réels ? (Val Thorens, Tignes…)"""
import gzip, statistics, time, urllib.request, json

UA = "Mozilla/5.0 (X11; Linux x86_64) SnowFinder-test/1.0"
BASE = "https://meteofrance.s3.sbg.io.cloud.ovh.net/data/REF_CC/NIVO/donnees_nivologiques_%d.csv.gz"
MASSIFS = {b"6", b"10"}            # 6 = Haute-Tarentaise ?, 10 = Vanoise ?  (à confirmer par les relevés)
ALTS = [b"1500", b"1800", b"2100", b"2400", b"2700", b"3000", b"3300", b"3600"]

def opener(url, tries=4):
    err = None
    for _ in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=180)
        except Exception as e:
            err = e; time.sleep(4)
    raise err

def read_year(y):
    """Renvoie {(massif, alt, date): neigetot} pour le terrain plat (exposition -1, pente 0)."""
    out = {}
    with gzip.GzipFile(fileobj=opener(BASE % y)) as f:
        f.readline()
        for line in f:
            p = line.rstrip(b"\r\n").split(b";")
            if len(p) < 8 or p[3] != b"-1" or p[4] != b"0" or p[0] not in MASSIFS or p[2] not in ALTS:
                continue
            out[(p[0].decode(), int(p[2]), p[1].decode())] = float(p[5])
    return out

def window(d, md_from, md_to):
    return {k: v for k, v in d.items() if md_from <= k[2][4:] <= md_to}

t0 = time.time()
cur = read_year(2026)
dates = sorted({k[2] for k in cur})
print("2026 : dates de", dates[0], "à", dates[-1], "| lignes filtrées :", len(cur), flush=True)
print("\n=== Simulation 2026, neige au sol (valeur brute du fichier) ===")
for m in ["10", "6"]:
    for a in [1800, 2100, 2400, 3000, 3300]:
        ser = [(dt[4:], cur.get((m, a, dt))) for dt in dates if "1125" <= dt[4:] <= "1231"]
        print(f"massif {m} alt {a}: ", ser[-12:])

stats = {}   # (massif, alt, fenêtre) -> liste des moyennes annuelles
for y in range(1991, 2026):
    try:
        d = read_year(y)
    except Exception as e:
        print("✗", y, e); continue
    for tag, a, b in [("dec", "1205", "1211"), ("fev", "0210", "0220")]:
        w = window(d, a, b)
        acc = {}
        for (m, alt, dt), v in w.items():
            acc.setdefault((m, alt), []).append(v)
        for k, vals in acc.items():
            stats.setdefault((k[0], k[1], tag), []).append(statistics.mean(vals))
    print("année", y, "ok", round(time.time() - t0), "s", flush=True)

print("\n=== Climatologie 1991-2025, terrain plat (valeur brute × 100 pour avoir des cm si le fichier est en mètres) ===")
for (m, alt, tag), v in sorted(stats.items()):
    if alt in (1800, 2100, 2400, 3000, 3300):
        q = statistics.quantiles(v, n=4) if len(v) >= 4 else [None] * 3
        print(f"massif {m} alt {alt} {tag}: moy {statistics.mean(v):.3f} méd {statistics.median(v):.3f} q1 {q[0]:.3f} q3 {q[2]:.3f} (n={len(v)})")
