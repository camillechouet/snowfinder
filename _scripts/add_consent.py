#!/usr/bin/env python3
"""
add_consent.py — SnowFinder : remplace le code Google Analytics direct par /consent.js
(Analytics n'est chargé qu'après accord du visiteur). Idempotent, pages FR et en/.
Ajoute aussi le bouton « Modifier mon choix cookies » aux mentions légales.
Lancé par le workflow « Traduction anglaise » après les générateurs.
"""
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", ".github", "_scripts", "i18n", "node_modules", "img", "logos", "plan-des-pistes", ".well-known"}
TAG = '<script src="/consent.js"></script>'
SCRIPT_RE = re.compile(r'<script\b[^>]*>.*?</script>', re.S | re.I)


def is_ga(block: str) -> bool:
    if "cookieBanner" in block:
        return False
    if re.match(r'<script\b[^>]*googletagmanager\.com/gtag/js', block, re.I):
        return True
    return "G-S0C748Y0DX" in block and re.search(r'gtag\(\s*["\']config["\']', block) is not None


def transform(html: str, name: str) -> str:
    done = "/consent.js" in html

    def repl(m):
        nonlocal done
        if not is_ga(m.group(0)):
            return m.group(0)
        if done:
            return ""
        done = True
        return TAG

    out = SCRIPT_RE.sub(repl, html)
    if name == "mentions-legales.html" and "sfResetCookies" not in out:
        en = '<html lang="en"' in out
        label = "Change my cookie choice" if en else "Modifier mon choix cookies"
        btn = ('<p style="text-align:center;margin:24px 0"><button type="button" onclick="sfResetCookies()" '
               'style="padding:10px 18px;border-radius:20px;border:1px solid #3a7db8;background:#fff;color:#1a5a8a;'
               f'font-weight:700;cursor:pointer">{label}</button></p>\n')
        i = out.rfind("</body>")
        if i != -1:
            out = out[:i] + btn + out[i:]
    return out


def main() -> None:
    n = 0
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            if not name.endswith(".html"):
                continue
            p = Path(dirpath) / name
            s = p.read_text(encoding="utf-8")
            new = transform(s, name)
            if new != s:
                p.write_text(new, encoding="utf-8")
                n += 1
    print(f"✅ Consentement cookies : {n} page(s) mise(s) à jour")


if __name__ == "__main__":
    main()
