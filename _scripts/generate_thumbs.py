#!/usr/bin/env python3
"""
SnowFinder — Miniatures légères des photos de stations (img/thumbs/)
====================================================================
Crée, pour chaque photo de station (img/<nom>.jpg), une miniature de même nom dans img/thumbs/ :
plus grand côté 760 px, qualité 70 → environ 50 à 100 Ko au lieu de 300 à 500 Ko.

Les cartes de la recherche, des favoris et du Tinder affichent la miniature (img/thumbs/<nom>.jpg) ;
la page de la station, le diaporama et la fenêtre de détail gardent la photo d'origine en grand.
Si une miniature n'existe pas encore (photo ajoutée tout à l'heure), la page affiche automatiquement
la photo d'origine : rien ne casse, c'est juste un peu plus lourd en attendant.

SÉCURITÉS
  · Une miniature n'est (re)faite que si la photo d'origine a changé (son poids est noté dans
    img/thumbs/_done.json) : relancer le script ne coûte rien.
  · Les miniatures dont la photo d'origine a disparu sont supprimées.
  · Ignorés : les fichiers hero*, chalet-*, plan-*, logo*, et les sous-dossiers (pins, autres…).
  · --dry-run : compte ce qui serait fait sans rien écrire.

Usage : python3 _scripts/generate_thumbs.py [--dry-run] [--max 760] [--quality 70]
"""
import os
import sys
import json
import argparse

from PIL import Image, ImageOps

Image.MAX_IMAGE_PIXELS = None
ROOT = os.environ.get("SF_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMG = os.path.join(ROOT, "img")
OUT = os.path.join(IMG, "thumbs")
DONE = os.path.join(OUT, "_done.json")
SKIP_PREFIX = ("hero", "chalet-", "plan-", "logo")


def sources():
    for f in sorted(os.listdir(IMG)):
        p = os.path.join(IMG, f)
        if not os.path.isfile(p) or not f.lower().endswith((".jpg", ".jpeg")):
            continue
        if f.lower().startswith(SKIP_PREFIX):
            continue
        yield f, p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--max", type=int, default=760)
    ap.add_argument("--quality", type=int, default=70)
    a = ap.parse_args()

    done = {}
    if os.path.exists(DONE):
        try:
            done = json.load(open(DONE, encoding="utf-8"))
        except Exception:  # noqa: BLE001
            done = {}
    if not a.dry_run:
        os.makedirs(OUT, exist_ok=True)

    made = skipped = errors = 0
    src_total = thumb_total = 0
    names = set()
    for f, p in sources():
        names.add(f)
        size = os.path.getsize(p)
        dest = os.path.join(OUT, f)
        if done.get(f) == size and os.path.exists(dest):
            skipped += 1
            continue
        try:
            with Image.open(p) as im:
                im.load()
                img = ImageOps.exif_transpose(im)
                if img.mode not in ("RGB", "L"):
                    img = img.convert("RGB")
                if max(img.size) > a.max:
                    img.thumbnail((a.max, a.max), Image.LANCZOS)
                if a.dry_run:
                    made += 1
                    continue
                img.save(dest, "JPEG", quality=a.quality, optimize=True, progressive=True, subsampling=2)
        except Exception as e:  # noqa: BLE001
            print(f"  ⚠️  {f} : {e}")
            errors += 1
            continue
        done[f] = size
        made += 1
        src_total += size
        thumb_total += os.path.getsize(dest)

    removed = 0
    if os.path.isdir(OUT):
        for f in sorted(os.listdir(OUT)):
            if f.startswith("_") or f in names:
                continue
            if f.lower().endswith((".jpg", ".jpeg")):
                if not a.dry_run:
                    os.remove(os.path.join(OUT, f))
                done.pop(f, None)
                removed += 1
    if not a.dry_run:
        done = {k: v for k, v in done.items() if k in names}
        json.dump(done, open(DONE, "w", encoding="utf-8"), ensure_ascii=False, indent=0, sort_keys=True)

    if a.dry_run:
        print(f"✅ Essai : {made} miniature(s) à créer, {skipped} déjà à jour, {removed} à supprimer")
    else:
        extra = f" ({src_total/1e6:.0f} Mo d'origine → {thumb_total/1e6:.1f} Mo de miniatures)" if made else ""
        print(f"✅ {made} miniature(s) créée(s){extra} · {skipped} déjà à jour · {removed} supprimée(s) · {errors} erreur(s)")


if __name__ == "__main__":
    sys.exit(main())
