#!/usr/bin/env python3
"""
nav_actus.py — SnowFinder : nouveau menu du bas (la recherche devient la page d'arrivée).

Dans la barre du bas de chaque page (FR et en/) :
  - l'onglet « Recherche » (🔍, 1re place) passe au milieu, à la place du chalet : il ouvre la page d'arrivée (index.html) ;
  - l'ancien onglet du milieu (🏡 Chalet) passe à la 1re place sous le nom « Actus » (📰) et ouvre actus-bons-plans.html.
Les 3 autres onglets (Météo, Tinder, Hébergement) ne bougent pas. L'onglet actif suit son lien.

Idempotent : une barre qui contient déjà actus-bons-plans.html n'est pas retouchée.
Le workflow « Traduction anglaise » le lance après les générateurs (comme add_pcnav.py) ;
sans lui, une page régénérée garderait l'ancienne barre jusqu'au passage suivant, sans rien casser.

Utilisation : python3 _scripts/nav_actus.py [--check]
"""
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", ".github", "_scripts", "i18n", "node_modules", "img", "logos", "plan-des-pistes", ".well-known"}
NAV_RE = re.compile(r'(<nav class="sf-bottomnav">)(.*?)(</nav>)', re.S)
ITEM_RE = re.compile(r'<a\b[^>]*>.*?</a>', re.S)
HREF_RE = re.compile(r'href="([^"]*)"')
CLASS_RE = re.compile(r'class="([^"]*)"')
TITLE_RE = re.compile(r'title="([^"]*)"')
LABEL_RE = re.compile(r'<span class="sf-bn-label">(.*?)</span>', re.S)
EMOJI_FR = {"title": "Actus &amp; bons plans", "label": "Actus"}
EMOJI_EN = {"title": "News &amp; deals", "label": "News"}
SEARCH_TITLE_FR, SEARCH_TITLE_EN = "Trouver ma station", "Find my resort"


def _base(href: str) -> str:
    return href.split("#")[0].split("?")[0].rsplit("/", 1)[-1]


def _swap_base(href: str, old: str, new: str) -> str:
    i = href.rfind(old)
    return href[:i] + new + href[i + len(old):]


def transform_nav(inner: str, is_en: bool):
    """Renvoie le nouvel intérieur de <nav>, ou None si rien à faire / structure inattendue."""
    if "actus-bons-plans.html" in inner:
        return None
    items = ITEM_RE.findall(inner)
    if len(items) != 5:
        return None
    bases = [_base(HREF_RE.search(it).group(1)) if HREF_RE.search(it) else "" for it in items]
    if "recherche.html" not in bases or "index.html" not in bases:
        return None
    a_old = items[bases.index("recherche.html")]   # Recherche
    h_old = items[bases.index("index.html")]       # Chalet / Accueil
    others = [it for it, b in zip(items, bases) if b not in ("recherche.html", "index.html")]
    if len(others) != 3:
        return None

    # --- Recherche → onglet central (🏡 devient 🔍), lien vers la page d'arrivée -----------------
    a_new = a_old
    href = HREF_RE.search(a_new).group(1)
    a_new = a_new.replace(f'href="{href}"', f'href="{_swap_base(href, "recherche.html", "index.html")}"', 1)
    m = CLASS_RE.search(a_new)
    if "sf-bn-home" not in m.group(1):
        a_new = a_new.replace(m.group(0), f'class="{m.group(1)} sf-bn-home"', 1)
    # <a ...>🔍<span label>…  →  <a ...><span class="sf-bn-home-circle">🔍</span><span label>…
    a_new = re.sub(r'(<a\b[^>]*>)\s*🔍', r'\1<span class="sf-bn-home-circle">🔍</span>', a_new, count=1)

    # --- Chalet → 1re place « Actus » (📰) ------------------------------------------------------
    h_new = h_old
    href = HREF_RE.search(h_new).group(1)
    h_new = h_new.replace(f'href="{href}"', f'href="{_swap_base(href, "index.html", "actus-bons-plans.html")}"', 1)
    m = CLASS_RE.search(h_new)
    cls = " ".join(c for c in m.group(1).split() if c != "sf-bn-home")
    h_new = h_new.replace(m.group(0), f'class="{cls}"', 1)
    h_new = re.sub(r'<span class="sf-bn-home-circle">.*?</span>', "📰", h_new, count=1, flags=re.S)
    txt = EMOJI_EN if is_en else EMOJI_FR
    t = TITLE_RE.search(h_new)
    if t:
        h_new = h_new.replace(t.group(0), f'title="{txt["title"]}"', 1)
    lab = LABEL_RE.search(h_new)
    if lab:
        h_new = h_new.replace(lab.group(0), f'<span class="sf-bn-label">{txt["label"]}</span>', 1)

    # ordre : Actus, Météo, Recherche (centre), Tinder, Hébergement  (others = météo, tinder, héberg.)
    new_items = [h_new, others[0], a_new, others[1], others[2]]
    seps = re.split(r'<a\b[^>]*>.*?</a>', inner, flags=re.S)  # espaces/retours entre les liens
    out = seps[0]
    for k, it in enumerate(new_items):
        out += it + seps[k + 1]
    return out


def transform_page(html: str, is_en: bool):
    changed = False

    def repl(m):
        nonlocal changed
        new = transform_nav(m.group(2), is_en)
        if new is None:
            return m.group(0)
        changed = True
        return m.group(1) + new + m.group(3)

    out = NAV_RE.sub(repl, html)
    return out if changed else None


def main() -> None:
    check = "--check" in sys.argv
    n = skipped = 0
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in sorted(filenames):
            if not name.endswith(".html"):
                continue
            p = Path(dirpath) / name
            try:
                s = p.read_text(encoding="utf-8")
            except Exception:
                continue
            if 'class="sf-bottomnav"' not in s:
                continue
            is_en = p.relative_to(ROOT).parts[0] == "en"
            new = transform_page(s, is_en)
            if new is None:
                if "actus-bons-plans.html" not in s:
                    skipped += 1
                    print(f"⚠️  {p.relative_to(ROOT)} : barre non reconnue, laissée intacte")
                continue
            n += 1
            if not check:
                p.write_text(new, encoding="utf-8")
    print(f"✅ Menu du bas : {n} page(s) {'à modifier' if check else 'mise(s) à jour'}"
          + (f" · {skipped} non reconnue(s)" if skipped else ""))


if __name__ == "__main__":
    main()
