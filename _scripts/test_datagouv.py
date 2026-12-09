#!/usr/bin/env python3
"""Test temporaire : la réanalyse de neige Météo-France (S2M) est-elle publiée sur data.gouv.fr ?"""
import json, urllib.parse, urllib.request, time

UA = "Mozilla/5.0 (X11; Linux x86_64) SnowFinder-test/1.0"

def get(url, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=40) as r:
                return r.status, r.read()
        except Exception as e:
            err = e
            time.sleep(2)
    return None, str(err).encode()

for q in ["S2M", "neige", "SAFRAN", "Crocus", "enneigement", "réanalyse"]:
    for base in ["https://www.data.gouv.fr/api/1/datasets/?q=%s&page_size=8",
                 "https://www.data.gouv.fr/api/2/datasets/search/?q=%s&page_size=8"]:
        url = base % urllib.parse.quote(q)
        st, body = get(url)
        print(f"\n### {url} -> HTTP {st}, {len(body)} octets")
        try:
            d = json.loads(body)
            print("  clés:", list(d.keys())[:8], "| total:", d.get("total"))
            for ds in (d.get("data") or [])[:8]:
                org = (ds.get("organization") or {}).get("name", "?")
                print(f"  - {ds.get('title')} [{org}] {ds.get('page') or ds.get('slug')}")
        except Exception:
            print("  début de la réponse:", body[:300])
