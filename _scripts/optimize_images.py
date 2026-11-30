#!/usr/bin/env python3
"""
SnowFinder — Allègement des photos lourdes (img/*.jpg)
=====================================================
Redimensionne (si trop grande) et recompresse les photos trop lourdes, SANS changer leur nom ni leur
format : aucune page, aucun lien, aucun référencement n'est modifié. Seul le poids du fichier baisse.

Pourquoi : des photos de 3 à 5 Mo (hero*.jpg, chalet-*.jpg…) ralentissent l'accueil et les ~1 500 pages
qui affichent les bannières Booking / Expedia, surtout sur smartphone en 4G.

Règles (taille maximale du plus grand côté, qualité JPEG) :
  hero*.jpg   → 1920 px, qualité 76   (fonds plein écran de l'accueil)
  chalet-*    → 1000 px, qualité 78   (bannières d'offres, affichées en petit)
  plan-*      →  2400 px, qualité 82  (plans de pistes : il faut garder la lisibilité)
  le reste    → 2000 px, qualité 78   (photos de stations : fiches, lightbox, épingles Pinterest)
Une photo n'est touchée que si elle pèse plus de --min-kb (défaut 200 Ko) ou dépasse la taille maximale,
et le résultat n'est gardé que s'il est au moins 15 % plus léger (sinon la photo reste telle quelle).

SÉCURITÉS
  · Chaque photo n'est traitée qu'UNE fois : son poids après traitement est noté dans img/optimized.json
    (relancer le script ne la recompresse pas une seconde fois).
  · Sont ignorés : img/pins/ et img/pins-en/ (épingles Pinterest, régénérées automatiquement) et les PNG.
  · Les métadonnées (GPS, appareil…) sont retirées ; l'orientation est appliquée avant.
  · --dry-run : liste ce qui serait fait et le gain estimé, sans rien écrire.
Les originaux restent dans l'historique GitHub (retour en arrière toujours possible).

Usage : python3 _scripts/optimize_images.py [--dry-run] [--min-kb 200] [--names a.jpg,b.jpg]
"""
import os
import sys
import json
import argparse

from PIL import Image, ImageOps

Image.MAX_IMAGE_PIXELS = None
ROOT = os.environ.get("SF_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMG = os.path.join(ROOT, "img")
DONE = os.path.join(IMG, "optimized.json")
SKIP_DIRS = {"pins", "pins-en"}
MIN_GAIN = 0.85          # on garde le résultat seulement s'il pèse ≤ 85 % de l'original


def rule(name):
    n = name.lower()
    if n.startswith("hero"):
        return 1920, 76
    if n.startswith("chalet-"):
        return 1000, 78
    if n.startswith("plan-"):
        return 2400, 82
    return 2000, 78


def candidates(only):
    for dp, dn, fn in os.walk(IMG):
        dn[:] = [d for d in dn if d not in SKIP_DIRS]
        for f in sorted(fn):
            if not f.lower().endswith((".jpg", ".jpeg")):
                continue
            if only and f not in only:
                continue
            yield os.path.join(dp, f)


def process(path, min_kb, done, dry):
    """Renvoie (ancien_poids, nouveau_poids, action) ; action = 'ok' | 'deja' | 'petit' | 'gain-faible' | 'erreur'."""
    rel = os.path.relpath(path, IMG).replace(os.sep, "/")
    old = os.path.getsize(path)
    if done.get(rel) == old:
        return old, old, "deja"
    maxedge, q = rule(os.path.basename(path))
    try:
        with Image.open(path) as im:
            im.load()
            w, h = im.size
            if old <= min_kb * 1000 and max(w, h) <= maxedge:
                return old, old, "petit"
            img = ImageOps.exif_transpose(im)
            if img.mode not in ("RGB", "L"):
                img = img.convert("RGB")
            if max(img.size) > maxedge:
                img.thumbnail((maxedge, maxedge), Image.LANCZOS)
            tmp = path + ".tmp"
            img.save(tmp, "JPEG", quality=q, optimize=True, progressive=True, subsampling=2)
    except Exception as e:  # noqa: BLE001
        print(f"  ⚠️  {rel} : {e}")
        return old, old, "erreur"
    new = os.path.getsize(tmp)
    resized = (w, h) != img.size and max(w, h) > maxedge
    if new > old * MIN_GAIN and not resized:
        os.remove(tmp)
        done[rel] = old                    # inutile de retenter
        return old, old, "gain-faible"
    if new >= old:                         # sécurité : jamais plus lourd
        os.remove(tmp)
        done[rel] = old
        return old, old, "gain-faible"
    if dry:
        os.remove(tmp)
    else:
        os.replace(tmp, path)
        done[rel] = new
    return old, new, "ok"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--min-kb", type=int, default=200)
    ap.add_argument("--names", default="")
    a = ap.parse_args()
    only = {x.strip() for x in a.names.split(",") if x.strip()}

    done = {}
    if os.path.exists(DONE):
        try:
            done = json.load(open(DONE, encoding="utf-8"))
        except Exception:  # noqa: BLE001
            done = {}

    n_ok = tot_old = tot_new = 0
    biggest = []
    stats = {"deja": 0, "petit": 0, "gain-faible": 0, "erreur": 0}
    for p in candidates(only):
        old, new, act = process(p, a.min_kb, done, a.dry_run)
        if act == "ok":
            n_ok += 1
            tot_old += old
            tot_new += new
            biggest.append((old - new, os.path.relpath(p, IMG), old, new))
        else:
            stats[act] += 1
    for gain, rel, old, new in sorted(biggest, reverse=True)[:15]:
        print(f"  {rel:45s} {old/1e6:5.2f} Mo → {new/1e6:5.2f} Mo")
    if not a.dry_run:
        json.dump(done, open(DONE, "w", encoding="utf-8"), ensure_ascii=False, indent=0, sort_keys=True)
    mode = "à alléger" if a.dry_run else "allégée(s)"
    print(f"✅ {n_ok} photo(s) {mode} : {tot_old/1e6:.1f} Mo → {tot_new/1e6:.1f} Mo "
          f"(−{(tot_old - tot_new)/1e6:.1f} Mo) · ignorées : {stats['petit']} légères, {stats['deja']} déjà faites, "
          f"{stats['gain-faible']} gain trop faible, {stats['erreur']} erreur(s)")


if __name__ == "__main__":
    sys.exit(main())
