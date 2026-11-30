#!/usr/bin/env python3
"""
add_pcnav.py — SnowFinder : branche le menu PC (sf-nav-pc.js) sur toutes les pages qui ont la barre du bas.

Ajoute (une seule fois, sans doublon) la ligne <script src="/sf-nav-pc.js" defer></script> juste avant </body>
sur toute page HTML du site (FR et en/) qui contient la barre du bas <nav class="sf-bottomnav">.
Sur smartphone, tablette et dans l'appli, le fichier ne fait rien : seul un écran de PC avec souris
(largeur ≥ 1024 px) voit les liens passer dans la barre du haut.

Lancé automatiquement par le workflow « Traduction anglaise » (chaque nuit et à chaque nouvelle page) :
une page générée plus tard reçoit donc le menu PC toute seule (en attendant, elle garde la barre du bas, sans rien casser).
"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TAG = '<script src="/sf-nav-pc.js" defer></script>'
SKIP_DIRS = {".git", ".github", "_scripts", "i18n", "node_modules", "img", "logos", "plan-des-pistes", ".well-known"}


def patch(p: Path) -> bool:
    try:
        s = p.read_text(encoding="utf-8")
    except Exception:
        return False
    if "/sf-nav-pc.js" in s or 'class="sf-bottomnav"' not in s:
        return False
    for marker in ("</body>", "</html>"):
        i = s.rfind(marker)
        if i != -1:
            p.write_text(s[:i] + TAG + "\n" + s[i:], encoding="utf-8")
            return True
    p.write_text(s.rstrip("\n") + "\n" + TAG + "\n", encoding="utf-8")
    return True


def main() -> None:
    n = 0
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in sorted(filenames):
            if name.endswith(".html") and patch(Path(dirpath) / name):
                n += 1
    print(f"✅ Menu PC : {n} page(s) mise(s) à jour")


if __name__ == "__main__":
    main()
