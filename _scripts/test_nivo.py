#!/usr/bin/env python3
"""Test temporaire : structure des « Données de Modèle de Simulation Nivologique » (Météo-France, data.gouv.fr)."""
import csv, gzip, io, json, time, urllib.request

UA = "Mozilla/5.0 (X11; Linux x86_64) SnowFinder-test/1.0"
API = "https://www.data.gouv.fr/api/1/datasets/donnees-de-modele-de-simulation-nivologique/"

def open_url(url, tries=3):
    err = None
    for _ in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=120)
        except Exception as e:
            err = e; time.sleep(3)
    raise err

d = json.load(open_url(API))
print("Licence :", d.get("license"), "| titre :", d.get("title"))
res = d.get("resources", [])
print(len(res), "ressources")
for r in res[:6]:
    print(" -", r.get("title"), r.get("format"), r.get("filesize"), r.get("url"))
print("Description :", (d.get("description") or "")[:1500].replace("\n", " "))

target = next((r for r in res if "2025" in (r.get("title") or "")), res[0])
print("\n>>> Téléchargement de", target["title"], target["url"], flush=True)
t0 = time.time()
raw = open_url(target["url"])
gz = gzip.GzipFile(fileobj=raw)
txt = io.TextIOWrapper(gz, encoding="utf-8", errors="replace")
head = [next(txt) for _ in range(6)]
print("En-tête + 5 lignes :")
for h in head:
    print("  ", h.strip()[:600])

# Profil : séparateur, colonnes, valeurs distinctes des colonnes « catégorielles », sur tout le fichier
sep = ";" if head[0].count(";") > head[0].count(",") else ","
cols = head[0].strip().split(sep)
print("\nSéparateur :", repr(sep), "| colonnes :", cols)
distinct = {c: set() for c in cols}
n = 0
rd = csv.reader(itertools_chain := (lambda: (yield from head[1:]))(), delimiter=sep) if False else None
import itertools
reader = csv.reader(itertools.chain(head[1:], txt), delimiter=sep)
mins, maxs = {}, {}
for row in reader:
    n += 1
    if len(row) != len(cols):
        continue
    for c, v in zip(cols, row):
        s = distinct[c]
        if len(s) < 60:
            s.add(v)
print("Lignes lues :", n, "en", round(time.time() - t0), "s")
for c in cols:
    s = distinct[c]
    print(f"  {c}: {'>=60 valeurs' if len(s) >= 60 else sorted(s)[:60]}")
