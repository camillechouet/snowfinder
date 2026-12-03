#!/usr/bin/env python3
"""
generate_comparatifs.py — SnowFinder
─────────────────────────────────────
Génère les pages de comparaison entre stations populaires, plus un snippet
HTML à coller dans index.html.

Utilisation :
    python3 _scripts/generate_comparatifs.py

Sorties :
    /comparatifs/{slug}.html         (une page par comparatif)
    /comparatifs/index.html          (page d'accueil des comparatifs)
    /_scripts/_index_snippet.html    (à copier-coller dans index.html)
"""

from __future__ import annotations
import json
import re
import urllib.parse
from datetime import date
from pathlib import Path

# ── Configuration ────────────────────────────────────────────────────────────

BASE_URL = "https://snowfinder.fr"
REPO_ROOT = Path(__file__).resolve().parent.parent
RECHERCHE_HTML = REPO_ROOT / "index.html"   # la recherche est la page d'arrivée
STATIONS_JS = REPO_ROOT / "stations-data.js"
COMPARATIFS_DIR = REPO_ROOT / "comparatifs"
SNIPPET_OUT = REPO_ROOT / "_scripts" / "_index_snippet.html"
CONTENUS_JSON = REPO_ROOT / "contenus.json"
HEBDO_JSON = REPO_ROOT / "duels_hebdo.json"

# Slug canonique partagé avec generate_sitemap.py
def fmt_eur(v):
    """60.7 -> '60,70' ; les prix entiers restent inchangés."""
    return f"{v:.2f}".replace(".", ",") if isinstance(v, float) and v % 1 else (int(v) if isinstance(v, float) else v)

def de_nom(n: str) -> str:
    """Contraction française : 'de Val Thorens', 'du Corbier', 'des Menuires', "d'Avoriaz", "de l'Alpe d'Huez"."""
    n = str(n or "")
    if re.match(r"^Les ", n, re.I): return "des " + n[4:]
    if re.match(r"^Le ", n, re.I): return "du " + n[3:]
    if re.match(r"^L['\u2019]", n, re.I): return "de l" + n[1] + n[2:]
    if re.match(r"^[AEIOUÀÂÉÈÊÎÔÛŒ]", n, re.I): return "d'" + n
    return "de " + n

def a_nom(n: str) -> str:
    """Contraction française : 'à Val Thorens', 'au Corbier', 'aux Menuires', "à l'Alpe d'Huez"."""
    n = str(n or "")
    if re.match(r"^Les ", n, re.I): return "aux " + n[4:]
    if re.match(r"^Le ", n, re.I): return "au " + n[3:]
    if re.match(r"^L['\u2019]", n, re.I): return "à l" + n[1] + n[2:]
    return "à " + n

def slugify(name: str) -> str:
    import unicodedata
    s = name.lower()
    s = "".join(c for c in unicodedata.normalize("NFD", s)
                if unicodedata.category(c) != "Mn")
    # Même règle que generate_stations.py et que le JavaScript du site : tout ce qui n'est
    # pas une lettre ou un chiffre devient un tiret (« Großarl » -> gro-arl, « A/B » -> a-b).
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-")

def photo_slug(name: str) -> str:
    """Convention des fichiers photos : minuscules, sans accents, sans tirets/espaces/apostrophes
    (« Saint-Martin-de-Belleville » -> « saintmartindebelleville »)."""
    import unicodedata
    ascii_only = unicodedata.normalize("NFKD", name).encode("ASCII", "ignore").decode("ASCII")
    return re.sub(r"[^a-z0-9]", "", ascii_only.lower())

def station_photo(name: str) -> str:
    """Chemin web (/img/xxx1.ext) de la photo n°1 d'une station si elle existe dans img/, sinon ''."""
    base = photo_slug(name) + "1"
    for ext in ("jpg", "jpeg", "png", "webp", "JPG", "JPEG", "PNG", "WEBP"):
        if (REPO_ROOT / "img" / f"{base}.{ext}").exists():
            return f"/img/{base}.{ext}"
    return ""

def img_src(v: str) -> str:
    """Nom de fichier (ex. 'tignes1') -> /img/tignes1.jpg ; chemin ou URL complète laissés tels quels."""
    return v if v.startswith(("/", "http")) else f"/img/{v}.jpg"


# ── URL officielles des stations (copiées de generate_stations.py) ───────────

OFFICIAL_URLS = {
    # SAVOIE / TARENTAISE
    "Val d'Isère":                  "https://www.valdisere.com",
    "Tignes":                       "https://www.tignes.net",
    "Les Arcs":                     "https://www.lesarcs.com",
    "La Plagne":                    "https://www.la-plagne.com",
    "Courchevel":                   "https://www.courchevel.com",
    "Méribel":                      "https://www.meribel.net",
    "Val Thorens":                  "https://www.valthorens.com",
    "Les Menuires":                 "https://www.lesmenuires.com",
    "Saint-Martin-de-Belleville":   "https://www.saintmartindebelleville.com",
    "La Tania":                     "https://www.latania.com",
    "Orelle":                       "https://www.orelle.net",
    "Sainte-Foy-Tarentaise":        "https://www.saintefoy.net",
    "La Rosière":                   "https://www.larosiere.net",
    "Champagny-en-Vanoise":         "https://www.champagny.com",
    "Peisey-Vallandry":             "https://www.peisey-vallandry.com",
    "Montchavin-Les Coches":        "https://www.montchavin-lescoches.com",
    "Pralognan-la-Vanoise":         "https://www.pralognan.com",
    "Brides-les-Bains":             "https://www.brides-les-bains.com",
    "Valmorel":                     "https://www.valmorel.com",
    "Arêches-Beaufort":             "https://www.areches-beaufort.com",
    "Beaufort-sur-Doron":           "https://www.areches-beaufort.com",
    "Hauteluce":                    "https://www.hauteluce.com",
    "Les Saisies":                  "https://www.lessaisies.com",
    "Peisey-Nancroix":              "https://www.peisey-nancroix.com",
    # SAVOIE / MAURIENNE
    "Valloire":                     "https://www.valloire.net",
    "Valmeinier":                   "https://www.valmeinier.com",
    "Val Cenis":                    "https://www.valcenis.com",
    "Aussois":                      "https://www.aussois.com",
    "Bonneval-sur-Arc":             "https://www.bonneval-sur-arc.com",
    "Bessans":                      "https://www.bessans.com",
    "Valfréjus":                    "https://www.valfreejus.fr",
    "La Norma":                     "https://www.la-norma.com",
    "Albiez-Montrond":              "https://www.albiez-montrond.com",
    "Saint-François-Longchamp":     "https://www.saintfrancois-longchamp.com",
    "Les Karellis":                 "https://www.leskarellis.com",
    "La Toussuire":                 "https://www.latoussuire.com",
    "Le Corbier":                   "https://www.le-corbier.com",
    "Saint-Sorlin-d'Arves":         "https://www.saint-sorlin-arves.com",
    "Saint-Jean-d'Arves":           "https://www.saint-jean-arves.com",
    "Saint-Colomban-des-Villards":  "https://www.saintcolombandesvillards.com",
    "Termignon":                    "https://www.termignon.fr",
    # SAVOIE / AVANT-PAYS & ANNECY
    "Savoie Grand Revard":          "https://www.grand-revard.com",
    "Le Revard":                    "https://www.lerevard.com",
    "La Féclaz":                    "https://www.la-feclaz.com",
    "Semnoz - Annecy":              "https://www.semnoz.fr",
    # HAUTE-SAVOIE / MONT-BLANC
    "Chamonix":                     "https://www.chamonix.com",
    "Megève":                       "https://www.megeve.com",
    "Saint-Gervais":                "https://www.saintgervais.com",
    "Les Houches":                  "https://www.leshouches.com",
    "Combloux":                     "https://www.combloux.com",
    "Les Contamines-Montjoie":      "https://www.lescontamines.com",
    "Praz-sur-Arly":                "https://www.praz-sur-arly.com",
    "Flumet":                       "https://www.flumet-montblanc.com",
    "Crest-Voland":                 "https://www.crest-voland-cohennoz.com",
    "Notre-Dame-de-Bellecombe":     "https://www.notre-dame-de-bellecombe.com",
    "La Giettaz":                   "https://www.la-giettaz.fr",
    "Montriond":                    "https://www.montriond.com",
    "Thollon-les-Mémises":          "https://www.thollon.com",
    # HAUTE-SAVOIE / PORTES DU SOLEIL
    "Avoriaz":                      "https://www.avoriaz.com",
    "Morzine":                      "https://www.morzine.com",
    "Les Gets":                     "https://www.lesgets.com",
    "Châtel":                       "https://www.chatel.com",
    "La Chapelle d'Abondance":      "https://www.lachapelle-abondance.com",
    "Abondance":                    "https://www.abondance.com",
    "Saint-Jean-d'Aulps":           "https://www.saint-jean-daulps.com",
    # HAUTE-SAVOIE / GRAND MASSIF
    "Flaine":                       "https://www.flaine.com",
    "Les Carroz":                   "https://www.lescarroz.com",
    "Samoëns":                      "https://www.samoens.com",
    "Morillon":                     "https://www.morillon.fr",
    "Praz-de-Lys Sommand":          "https://www.prazdelys-sommand.com",
    # HAUTE-SAVOIE / ARAVIS
    "La Clusaz":                    "https://www.laclusaz.com",
    "Le Grand-Bornand":             "https://www.legrandbornand.com",
    # ISÈRE
    "Chamrousse":                   "https://www.chamrousse.com",
    "Les 7 Laux":                   "https://www.les7laux.com",
    "Alpe d'Huez":                  "https://www.alpedhuez.com",
    "Les Deux Alpes":               "https://www.les2alpes.com",
    "Auris-en-Oisans":              "https://www.auris-en-oisans.com",
    "Alpe du Grand Serre":          "https://www.algrandserre.com",
    "Villard-de-Lans":              "https://www.villarddelans.com",
    "Corrençon-en-Vercors":         "https://www.correncon.com",
    "Autrans-Méaudre":              "https://www.autrans-meaudre.fr",
    "Lans-en-Vercors":              "https://www.lans-en-vercors.fr",
    # HAUTES-ALPES / BRIANÇONNAIS
    "Serre Chevalier":              "https://www.serre-chevalier.com",
    "Montgenèvre":                  "https://www.montgenevre.com",
    "La Grave - La Meije":          "https://www.lagrave-lameije.com",
    "Vallouise":                    "https://www.vallouise-pelvoux.fr",
    # HAUTES-ALPES / CHAMPSAUR-DÉVOLUY
    "Orcières-Merlette":            "https://www.orcieres.com",
    "Orcières 1850":                "https://www.orcieres.com",
    "Superdévoluy":                 "https://www.superdevoluy.com",
    "La Joue du Loup":              "https://www.joue-du-loup.com",
    # HAUTES-ALPES / EMBRUN & QUEYRAS
    "Vars":                         "https://www.vars.com",
    "Risoul":                       "https://www.risoul.com",
    "Les Orres":                    "https://www.lesorres.com",
    "Puy-Saint-Vincent":            "https://www.puy-saint-vincent.com",
    "Saint-Léger-les-Mélèzes":      "https://www.saintlegerlesmeleze.com",
    "Abriès-en-Queyras":            "https://www.abriesqueyras.com",
    "Arvieux-en-Queyras":           "https://www.arvieux.fr",
    "Molines-Saint-Véran":          "https://www.molines-en-queyras.com",
    "Aiguilles":                    "https://www.aiguilles-queyras.com",
    # ALPES-DE-HAUTE-PROVENCE
    "Pra-Loup":                     "https://www.praloup.com",
    "Val d'Allos":                  "https://www.valdeallos.com",
    "Chabanon":                     "https://www.chabanon-selonnet.com",
    "Sauze-Super-Sauze":            "https://www.sauze.com",
    "Mont Serein":                  "https://www.mont-serein.fr",
    # ALPES-MARITIMES
    "Isola 2000":                   "https://www.isola2000.com",
    "Auron":                        "https://www.auron.com",
    # PYRÉNÉES / HAUTES-PYRÉNÉES
    "Grand Tourmalet":              "https://www.grand-tourmalet.com",
    "La Mongie-Barèges (Tourmalet)":"https://www.grand-tourmalet.com",
    "Saint-Lary-Soulan":            "https://www.saintlary.com",
    "Saint-Lary-Village":           "https://www.saintlary.com",
    "Piau-Engaly":                  "https://www.piau-engaly.com",
    "Luz-Ardiden":                  "https://www.luz-ardiden.com",
    "Cauterets":                    "https://www.cauterets.com",
    "Gavarnie-Gèdre":               "https://www.gavarnie-gedre.com",
    "Val-Louron":                   "https://www.val-louron.com",
    "Peyragudes":                   "https://www.peyragudes.com",
    "Luchon-Superbagnères":         "https://www.luchon-superbagneres.com",
    "Peyresourde-Balestas":         "https://www.peyresourde-balestas.com",
    # PYRÉNÉES-ATLANTIQUES & ARIÈGE
    "Gourette":                     "https://www.gourette.com",
    "La Pierre-Saint-Martin":       "https://www.lapierresaintmartin.fr",
    "Ax-3-Domaines":                "https://www.ax-ski.com",
    "Les Monts d'Olmes":            "https://www.monts-olmes.com",
    # PYRÉNÉES-ORIENTALES
    "Font-Romeu-Pyrénées 2000":     "https://www.font-romeu.fr",
    "Les Angles":                   "https://www.lesangles.com",
    "Bolquère-Pyrénées 2000":       "https://www.bolquere.com",
    "Formiguères":                  "https://www.formigueres.com",
    "Cambre d'Aze":                 "https://www.cambred-aze.com",
    "Guzet":                        "https://www.guzet.com",
    # VOSGES
    "Gérardmer":                    "https://www.gerardmer-montagne.com",
    "La Bresse-Hohneck":            "https://www.labresse.net",
    "Le Markstein":                 "https://www.lemarkstein.fr",
    # JURA
    "Métabief Mont d'Or":           "https://www.metabief.com",
    "Les Rousses":                  "https://www.lesrousses.com",
    "Monts Jura":                   "https://www.montsjura.com",
    "Lamoura":                      "https://www.station-lamoura.com",
    "Mijoux-La Valserine":          "https://www.station-mijoux.com",
    "Lélex-Crozet":                 "https://www.lelex.com",
    # MASSIF CENTRAL
    "Le Lioran":                    "https://www.lelioran.com",
    "Super Besse":                  "https://www.superbesse.com",
    "Le Mont Dore":                 "https://www.sancy.com",
    "Chastreix-Sancy":              "https://www.chastreix-sancy.com",
    "Chalmazel":                    "https://www.chalmazel.fr",
    # CORSE
    "Ghisoni - Capanelle":          "https://www.ski-capanelle.com",
    # PYRÉNÉES ESPAGNOLES
    "Baqueira Beret":               "https://www.baqueira.es",
    "Formigal":                     "https://www.formigal-panticosa.com",
    "Panticosa":                    "https://www.formigal-panticosa.com",
    "Astún":                        "https://www.astun.com",
    "Candanchú":                    "https://www.candanchu.com",
    "Cerler":                       "https://www.cerler.com",
    "La Molina":                    "https://pirineu365.cat/es/lamolina/",
    "Masella":                      "https://www.masella.com",
    "Boí Taüll":                    "https://pirineu365.cat/es/boitaull/",
    "Port Ainé":                    "https://www.portaine.cat",
    "Espot":                        "https://www.espotesqui.cat",
    "Vallter 2000":                 "https://www.vallter.cat",
    "Vall de Núria":                "https://pirineu365.cat/valldenuria/",
    # ANDORRE
    "Pas de la Casa":               "https://www.grandvalira.com",
    "Grau Roig":                    "https://www.grandvalira.com",
    "Soldeu":                       "https://www.grandvalira.com",
    "El Tarter":                    "https://www.grandvalira.com",
    "Canillo":                      "https://www.grandvalira.com",
    "Encamp":                       "https://www.grandvalira.com",
    "Pal":                          "https://www.palarinsal.com",
    "Arinsal":                      "https://www.palarinsal.com",
    # SUISSE — VALAIS
    "Verbier":                      "https://www.verbier4vallees.ch",
    "Crans-Montana":                "https://www.crans-montana.ch",
    "Zermatt":                      "https://www.zermatt.ch",
    "Saas-Fee":                     "https://www.saas-fee.ch",
    "Aletsch Arena":                "https://www.aletscharena.ch",
    # SUISSE — VAUD ET FRIBOURG
    "Villars-sur-Ollon":            "https://www.villars-diablerets.ch",
    "Glacier 3000":                 "https://www.glacier3000.ch",
    # SUISSE — BERNE
    "Grindelwald":                  "https://www.jungfrau.ch",
    "Adelboden":                    "https://www.adelboden-lenk.ch",
    "Lenk":                         "https://www.adelboden-lenk.ch",
    "Meiringen-Hasliberg":          "https://www.meiringen-hasliberg.ch",
    "Saanenmöser – Schönried – Zweisimmen":"https://www.gstaad.ch",
    "Gstaad – Saanen – Rougemont":  "https://www.gstaad.ch",
    # SUISSE — GRISONS
    "Samnaun":                      "https://www.samnaun.ch",
    "Arosa":                        "https://arosalenzerheide.swiss",
    "Lenzerheide":                  "https://arosalenzerheide.swiss",
    "Laax":                         "https://www.flimslaax.com",
    "Flims":                        "https://www.flimslaax.com",
    "St. Moritz":                   "https://www.engadin.ch",
    "Davos":                        "https://www.davos.ch",
    "Klosters":                     "https://www.davos.ch",
    "Andermatt":                    "https://www.andermatt-sedrun.ch",
    "Sedrun":                       "https://www.andermatt-sedrun.ch",
    # SUISSE — CENTRE, EST ET TESSIN
    "Engelberg":                    "https://www.titlis.ch",
    "Flumserberg":                  "https://www.flumserberg.ch",
    # ALLEMAGNE
    "Garmisch-Partenkirchen":       "https://zugspitze.de",
    "Zugspitze":                    "https://zugspitze.de",
    "Oberstdorf – Fellhorn/Kanzelwand":"https://www.ok-bergbahnen.com",
    # ITALIE — AOSTE ET PIÉMONT / LIECHTENSTEIN
    "Breuil-Cervinia":              "https://www.cervinia.it",
    "Champoluc":                    "https://www.monterosaski.com",
    "Alagna Valsesia":              "https://www.monterosaski.com",
    "Pila":                         "https://www.pila.it",
    "Courmayeur":                   "https://www.courmayeur-montblanc.com",
    "Prato Nevoso":                 "https://www.mondoleski.it",
    "Bardonecchia":                 "https://www.bardonecchiaski.com",
    "Malbun":                       "https://www.bergbahnen.li",
    # ITALIE — LOMBARDIE
    "Livigno":                      "https://www.livigno.eu",
    "Ponte di Legno":               "https://www.pontedilegnotonale.com",
    "Passo del Tonale":             "https://www.pontedilegnotonale.com",
    "Bormio":                       "https://www.bormio.eu",
    # ITALIE — TRENTIN
    "Madonna di Campiglio":         "https://www.ski.it",
    "Pinzolo":                      "https://www.ski.it",
    # ITALIE — HAUT-ADIGE
    "Ortisei":                      "https://www.valgardena.it",
    "Corvara":                      "https://www.altabadia.org",
    "Brunico – Kronplatz":          "https://www.kronplatz.com",
    "Sesto – 3 Zinnen":             "https://www.dreizinnen.com",
    # ITALIE — VÉNÉTIE, FRIOUL, APENNINS
    "Cortina d'Ampezzo":            "https://www.dolomiti.org",
    "Arabba":                       "https://www.arabba.it",
    # AUTRICHE — TYROL
    "St. Anton am Arlberg":         "https://www.skiarlberg.at",
    "Ischgl":                       "https://www.ischgl.com",
    "Kitzbühel":                    "https://www.kitzski.at",
    "Sölden":                       "https://www.soelden.com",
    "Mayrhofen":                    "https://www.mayrhofner-bergbahnen.com",
}

def official_url(name: str) -> str:
    """Retourne l'URL officielle de la station, ou un Google search en fallback."""
    return OFFICIAL_URLS.get(
        name,
        f"https://www.google.com/search?q={name.replace(' ', '+').replace(chr(39), '+')}+station+ski+site+officiel"
    )




# ── Données des comparatifs ──────────────────────────────────────────────────
# Chaque comparatif définit :
#  - a, b           : noms exacts (doivent matcher IA_STATIONS)
#  - img_a, img_b   : noms des fichiers photos dans /img/ (minuscules, sans tiret)
#  - teaser         : 1-2 phrases qui plantent le décor
#  - winner         : dict {critère: nom_station_qui_gagne}
#  - verdict        : conseil final (≈4 lignes)
#  - faq            : 4 paires (question, réponse)

COMPARAISONS = [
    {
        "a": "Val Thorens",
        "b": "Les Menuires",
        "img_a": "valthorens1",
        "img_b": "lesmenuires1",
        "teaser": (
            "Deux portes d'entrée des 3 Vallées, deux ambiances radicalement différentes. "
            "Val Thorens vous offre la plus haute altitude d'Europe et une vie nocturne légendaire. "
            "Les Menuires joue la carte du budget malin et de l'esprit familial."
        ),
        "profils": [
            ("👨‍👩‍👧‍👦 Famille avec jeunes enfants", "Les Menuires",
             "Front de neige doux à La Croisette, label Espaces ludiques, garderies, et tarif d'hébergement 25-35% inférieur."),
            ("🎿 Skieurs confirmés en quête de grand domaine", "Val Thorens",
             "Altitude 2300-3230 m, neige fiable de novembre à mai, accès direct aux 600 km des 3 Vallées."),
            ("🎉 Fêtards et après-ski animé", "Val Thorens",
             "La Folie Douce historique, La Cabane, ambiance qui ne dort jamais. Les Menuires reste plus calme côté soirées."),
            ("💰 Budget serré", "Les Menuires",
             "Même forfait 3 Vallées, hébergement bien moins cher. Astuce : loger aux Menuires et faire 1 journée à Val Tho via la liaison."),
            ("🏘️ Authenticité de village", "Les Menuires",
             "Saint-Martin-de-Belleville (relié à ski) garde un charme de vieux village savoyard que Val Thorens, station d'altitude pure, n'a pas."),
        ],
        "verdict": (
            "Pas de gagnant universel : tout dépend de votre profil. "
            "<strong>Val Thorens</strong> est imbattable pour l'altitude, le grand ski et la fête. "
            "<strong>Les Menuires</strong> sont parfaites pour la famille, le budget et le charme du village. "
            "Astuce maligne : loger aux Menuires (moins cher) et profiter du domaine 3 Vallées commun."
        ),
        "faq": [
            ("Val Thorens ou Les Menuires : laquelle est la moins chère ?",
             "Les Menuires reste 25 à 35% moins chère que Val Thorens sur l'hébergement, avec un forfait 3 Vallées commun. En janvier hors vacances scolaires, on trouve des appartements à 350-450 € la semaine aux Menuires contre 600 € minimum à Val Thorens."),
            ("Peut-on skier dans tout le domaine des 3 Vallées depuis les deux stations ?",
             "Oui, avec un forfait 3 Vallées (600 km, 170 remontées), depuis Val Thorens comme depuis Les Menuires vous avez accès à Courchevel, Méribel, La Tania et toutes les stations du domaine. La liaison Menuires-Val Thorens prend une trentaine de minutes à ski."),
            ("Val Thorens est-elle vraiment la plus haute station d'Europe ?",
             "Oui, Val Thorens culmine à 2300 m avec un domaine montant jusqu'à 3230 m via la Cime Caron. C'est ce qui lui garantit un enneigement fiable de fin novembre à début mai."),
            ("Les Menuires sont-elles adaptées aux enfants débutants ?",
             "Très bien adaptées : label Espaces ludiques, grand front de neige doux côté La Croisette, plusieurs zones débutants et garderies. Val Thorens accueille aussi les familles mais l'altitude la rend moins évidente pour les tout-petits."),
        ],
    },
    {
        "a": "Avoriaz",
        "b": "Morzine",
        "img_a": "avoriaz1",
        "img_b": "morzine1",
        "teaser": (
            "Deux poids lourds des Portes du Soleil, deux philosophies opposées. "
            "Avoriaz, station piétonne à 1800 m, garantit la neige et le ski aux pieds. "
            "Morzine, village savoyard authentique à 1000 m, séduit par son charme toute l'année."
        ),
        "profils": [
            ("👨‍👩‍👧‍👦 Famille avec enfants en bas âge", "Avoriaz",
             "Station 100% piétonne — aucune voiture, hébergement skis aux pieds, traîneaux à cheval. Sécurité totale et logistique simplifiée."),
            ("🎿 Skieurs intermédiaires/confirmés", "Avoriaz",
             "Position centrale dans les Portes du Soleil (650 km), neige fiable à 1800 m, accès direct aux pistes mythiques (Hauts-Forts, Chavanette)."),
            ("🛹 Freestylers et riders", "Avoriaz",
             "Le Stash et Lil'Stash sont des références mondiales. Plusieurs zones freestyle au cœur du domaine."),
            ("🍷 Couples / non-skieurs / vie de village", "Morzine",
             "Vraie vie de village toute l'année : restaurants, cinéma, palais des sports, balades autour du lac de Montriond. Avoriaz est minérale et tournée 100% ski."),
            ("💰 Budget hébergement", "Morzine",
             "Hôtels et locations 20-30% moins chers qu'à Avoriaz pour un domaine skiable identique (le forfait Portes du Soleil est commun)."),
            ("🚗 Week-end depuis Genève", "Morzine",
             "1h depuis l'aéroport, accès rapide. Avoriaz demande de monter ensuite à la station via télécabine ou route fermée."),
        ],
        "verdict": (
            "<strong>Avoriaz</strong> est conçue pour les skieurs : piétonne, en altitude, ski aux pieds, snowpark de classe mondiale. "
            "<strong>Morzine</strong> est conçue pour les vacances : vraie vie de village, accessible, polyvalente. "
            "Bonne nouvelle : le domaine skiable est le même (650 km des Portes du Soleil), vous ne perdez rien à choisir l'une ou l'autre."
        ),
        "faq": [
            ("Morzine et Avoriaz partagent-elles le même domaine skiable ?",
             "Oui. Les deux donnent accès aux 650 km des Portes du Soleil, le domaine franco-suisse qui relie 12 stations dont Châtel, Les Gets, Champéry et Champoussin. Depuis Morzine, la télécabine du Pléney ou celle d'Avoriaz vous amènent au cœur du domaine en quelques minutes."),
            ("Avoriaz est-elle vraiment 100% piétonne ?",
             "Oui, totalement. Les voitures restent au parking en entrée de station, les déplacements se font à pied, en luge, en traîneau à chevaux ou en navette. C'est un atout majeur pour les familles avec enfants en bas âge."),
            ("Quelle station choisir si je ne suis pas skieur tous les jours ?",
             "Morzine sans hésiter. Le village vit toute l'année, propose de nombreux restaurants, des balades autour du lac de Montriond, un cinéma, un palais des sports avec patinoire et piscine. Avoriaz est moins agréable pour les non-skieurs."),
            ("Avoriaz est-elle adaptée aux débutants ?",
             "Oui, très bien. Grand espace débutants au cœur de la station et pistes vertes/bleues parfaitement adaptées. Les écoles ESF et internationale sont reconnues. Morzine fait aussi très bien le job côté débutants avec le Pléney."),
        ],
    },
    {
        "a": "Val d'Isère",
        "b": "Tignes",
        "img_a": "valdisere1",
        "img_b": "tignes1",
        "teaser": (
            "Le duo mythique de l'Espace Killy partage 300 km de pistes mais cultive deux identités farouches. "
            "Val d'Isère, village historique chic au cachet préservé. Tignes, station d'altitude moderne avec glacier."
        ),
        "profils": [
            ("✨ Voyageurs haut de gamme / gastronomes", "Val d'Isère",
             "Centre-village historique avec église baroque, palaces, tables étoilées (L'Atelier d'Edmond, La Table de l'Ours). Ambiance grand chic alpin."),
            ("🎿 Riders et amateurs de poudreuse", "Val d'Isère",
             "La Face de Bellevarde et les couloirs du Solaise sont des terrains de jeu mythiques. Plus de spots freeride engagés qu'à Tignes."),
            ("🏂 Freestylers et snowparkers", "Tignes",
             "Le snowpark de Tignes (Val Claret) est régulièrement classé parmi les meilleurs au monde — pros mondiaux y viennent s'entraîner."),
            ("☀️ Skieurs qui veulent skier longtemps", "Tignes",
             "Glacier de la Grande Motte ouvert d'octobre à mai. Val d'Isère ferme classiquement début mai."),
            ("💰 Budget plus accessible", "Tignes",
             "Tignes le Lac et Val Claret sont 15-25% moins chers que le centre de Val d'Isère pour un domaine commun (Espace Killy)."),
            ("👨‍👩‍👧‍👦 Famille avec jeunes enfants", "Val d'Isère",
             "Village plus à taille humaine, garderies de qualité, espaces débutants accessibles. Tignes est aussi familiale mais l'architecture moins chaleureuse."),
        ],
        "verdict": (
            "Aucune des deux ne gagne dans l'absolu : elles ciblent des profils différents. "
            "<strong>Val d'Isère</strong> est faite pour ceux qui veulent une expérience village haut de gamme, du freeride engagé et de la gastronomie. "
            "<strong>Tignes</strong> est faite pour ceux qui veulent skier longtemps, freestyler et payer moins cher."
        ),
        "faq": [
            ("Val d'Isère et Tignes partagent-elles le même forfait ?",
             "Oui, le forfait Espace Killy donne accès aux 300 km communs aux deux stations, incluant le glacier de la Grande Motte et le mythique Pisaillas."),
            ("Quelle station a le meilleur enneigement ?",
             "Les deux affichent un enneigement très fiable grâce à l'altitude (Val d'Isère 1850 m, Tignes 1550-2100 m). Tignes a l'avantage du glacier qui permet de skier d'octobre à mai."),
            ("Pour un freestyleur, laquelle choisir ?",
             "Tignes sans débat. Le snowpark de Tignes (Val Claret) est régulièrement classé parmi les meilleurs au monde, avec plusieurs lignes adaptées à tous les niveaux."),
            ("Tignes est-elle vraiment moins chic que Val d'Isère ?",
             "Architecturalement oui — Tignes a été construite dans les années 60-70. Val d'Isère a gardé son centre-village historique. Côté hôtellerie haut de gamme, les deux ont leurs palaces, mais Val d'Isère concentre plus de tables étoilées."),
        ],
    },
    {
        "a": "La Plagne",
        "b": "Les Arcs",
        "img_a": "laplagne1",
        "img_b": "lesarcs1",
        "teaser": (
            "Les deux mastodontes de Paradiski (425 km) sont reliés par le Vanoise Express, "
            "mais incarnent deux conceptions très différentes du ski."
        ),
        "profils": [
            ("👨‍👩‍👧‍👦 Famille avec jeunes enfants / débutants", "La Plagne",
             "L'archétype de la station familiale : domaine très progressif, hébergement ski aux pieds dans presque tous les villages, garderies omniprésentes."),
            ("🎿 Skieurs intermédiaires/confirmés cherchant du relief", "Les Arcs",
             "Pistes plus techniques, dénivelés marqués, descentes mythiques depuis l'Aiguille Rouge (3226 m → 1200 m à Villaroger)."),
            ("🏘️ Charme du village", "Les Arcs",
             "Arc 1950 est une vraie réussite architecturale : station piétonne récente en style village savoyard, sans voitures."),
            ("🛹 Freeride / hors-piste sérieux", "Les Arcs",
             "L'Aiguille Rouge offre du dénivelé impressionnant et des itinéraires engagés. La Plagne propose des hors-pistes plus accessibles."),
            ("🎪 Activités annexes / animation enfants", "La Plagne",
             "Piste de bobsleigh olympique, luge sur rail, animation jeunesse omniprésente. La Plagne est pensée pour les vacances complètes."),
            ("🏔️ Vue sur le Mont-Blanc", "Les Arcs",
             "Position et orientation permettent une vue spectaculaire sur le massif depuis les sommets — un argument photo non négligeable."),
        ],
        "verdict": (
            "<strong>La Plagne</strong> est le choix le plus sûr pour une famille avec enfants ou des skieurs débutants. "
            "<strong>Les Arcs</strong> conviennent mieux à des skieurs déjà autonomes qui cherchent du relief, du caractère architectural et un peu plus de gros ski. "
            "Le bonus : le forfait Paradiski permet d'explorer les deux via le Vanoise Express."
        ),
        "faq": [
            ("La Plagne et Les Arcs sont-elles reliées à ski ?",
             "Oui, via le Vanoise Express, télécabine impressionnante (1800 m de portée) qui relie les deux domaines en 4 minutes. L'ensemble forme Paradiski, 3e plus grand domaine skiable du monde avec 425 km de pistes."),
            ("Quelle station choisir pour une première semaine de ski ?",
             "La Plagne, sans hésiter. Plagne Centre ou Belle Plagne sont conçues pour les débutants : front de neige adapté, tapis roulants, écoles ESF nombreuses."),
            ("Arc 1950 vaut-elle le détour ?",
             "Oui, c'est une réussite architecturale rare : station piétonne récente conçue dans un style village savoyard contemporain, sans voitures dans les rues, avec une vraie âme."),
            ("Quel est le meilleur ski hors-piste, La Plagne ou Les Arcs ?",
             "Les Arcs prennent l'avantage avec l'Aiguille Rouge (3226 m) et ses descentes vers Villaroger ou Le Pré qui offrent un dénivelé impressionnant."),
        ],
    },
    {
        "a": "Alpe d'Huez",
        "b": "Les Deux Alpes",
        "img_a": "alpedhuez1",
        "img_b": "lesdeuxalpes1",
        "teaser": (
            "Les deux stars de l'Oisans, à 30 km à vol d'oiseau, s'opposent presque en tout. "
            "L'Alpe d'Huez mise sur le soleil et la famille. Les Deux Alpes sur le glacier et l'after-ski."
        ),
        "profils": [
            ("👨‍👩‍👧‍👦 Famille équilibrée", "Alpe d'Huez",
             "Label Famille Plus, grand domaine progressif, 300 jours de soleil par an, plus d'animations enfants. La station idéale pour une semaine sans stress."),
            ("☀️ Skieurs qui détestent le froid", "Alpe d'Huez",
             "L'ensoleillement record (record en France) rend les journées beaucoup plus agréables. Les Deux Alpes ont aussi des versants ensoleillés, notamment du côté de la Vallée Blanche, mais l'Alpe d'Huez reste la référence du soleil."),
            ("🏂 Freestylers", "Les Deux Alpes",
             "Le snowpark du secteur de Toura, à 2 600 m, est reconnu depuis des années par les freestylers de tous niveaux. Les pros y viennent."),
            ("🎉 Ambiance jeune / fêtard", "Les Deux Alpes",
             "Vie de soirée intense, public plus jeune, bars qui ferment tard. L'Alpe d'Huez est plus posée."),
            ("🏔️ Altitude et neige tardive", "Les Deux Alpes",
             "75 % du domaine au-dessus de 2 000 m, jusqu'à 3 600 m : une neige de qualité de décembre à mai, et même au printemps sur neige naturelle. L'Alpe d'Huez culmine à 3 330 m."),
            ("🏔️ Skieurs expérimentés cherchant LA descente", "Alpe d'Huez",
             "La Sarenne : 16 km depuis le Pic Blanc (3330 m), la plus longue piste noire d'Europe. Une expérience à vivre."),
        ],
        "verdict": (
            "<strong>L'Alpe d'Huez</strong> est l'option famille équilibrée : soleil garanti, domaine large, label Famille Plus. "
            "<strong>Les Deux Alpes</strong> attirent les freestyleurs, les amateurs de ski sur glacier et les fêtards. "
            "Les amateurs de grande altitude et de neige jusqu'au printemps trouveront leur compte aux Deux Alpes."
        ),
        "faq": [
            ("Peut-on skier entre l'Alpe d'Huez et Les Deux Alpes ?",
             "Une liaison à skis via le col du Lac Blanc existe mais n'est plus opérationnelle de façon fiable depuis plusieurs années. Concrètement, on choisit l'une ou l'autre. Une navette routière permet de passer de l'une à l'autre en 1h-1h30."),
            ("Quelle station a le meilleur snowpark ?",
             "Les Deux Alpes, c'est même l'une de ses signatures. Le snowpark du secteur de Toura (2 600 m), vaste et organisé par niveaux, est reconnu depuis des années par les freestylers."),
            ("La piste de la Sarenne est-elle vraiment la plus longue noire d'Europe ?",
             "Oui, 16 km depuis le Pic Blanc (3330 m) jusqu'à Sarenne, soit 2 000 m de dénivelé. Attention, malgré son label noire, la majorité du parcours est rouge — accessible à un bon skieur."),
            ("Jusqu'à quand peut-on skier aux Deux Alpes ?",
             "Le domaine s'étend de 1 300 à 3 600 m, avec 75 % des pistes au-dessus de 2 000 m : les conditions sont optimales de décembre à mai, et même au printemps sur neige naturelle. Vérifiez toujours les dates d'ouverture de la saison sur le site de la station."),
        ],
    },

    # ── COMPARATIFS AJOUTÉS (session précédente) ──────────────────────────

    {
        "a": "Super Besse",
        "b": "Le Lioran",
        "img_a": "superbesse1",
        "img_b": "lelioran1",
        "teaser": (
            "Le duel des deux poids lourds du Massif Central. Super Besse au cœur du Sancy, animée et familiale. "
            "Le Lioran face au Plomb du Cantal, plus grand domaine d'Auvergne et ambiance volcan brut."
        ),
        "profils": [
            ("👨‍👩‍👧‍👦 Famille avec enfants débutants", "Super Besse",
             "Front de neige large, plusieurs espaces ludiques, école ESF active, animations enfants au village (lac, luge, raquettes). Côté logistique, c'est plus simple."),
            ("🎿 Skieurs cherchant un vrai domaine en Massif Central", "Le Lioran",
             "60 km de pistes, le plus grand d'Auvergne. Domaine plus varié et plus vaste que Super Besse (43 km)."),
            ("🌋 Authenticité auvergnate / paysages volcaniques", "Le Lioran",
             "Vue spectaculaire sur le Plomb du Cantal et le Puy Mary, ambiance plus brute et préservée. Super Besse est plus station, Le Lioran plus montagne."),
            ("🚗 Week-end depuis Clermont / Lyon / Paris", "Super Besse",
             "Accès Clermont en 1h, Lyon en 3h, Paris en 5h. Le Lioran est 1h plus loin de Clermont (Sud Cantal)."),
            ("❄️ Enneigement le plus fiable", "Le Lioran",
             "Position plus élevée (1255-1850 m vs 1300-1850 m pour Besse) et exposition nord. Le Lioran tient en général un peu mieux la neige en milieu de saison."),
            ("🎉 Animation / vie de station le soir", "Super Besse",
             "Plus de bars, restaurants et animations en soirée. Le Lioran est très calme une fois les remontées fermées."),
        ],
        "verdict": (
            "<strong>Super Besse</strong> est le bon choix pour une famille en week-end ou pour ceux qui veulent une station vivante et bien équipée. "
            "<strong>Le Lioran</strong> séduira les skieurs autonomes qui cherchent un vrai domaine, des paysages volcaniques et une ambiance plus authentique. "
            "Pour un séjour découverte du Massif Central, l'idéal est de combiner les deux : 4 jours à Besse, 2 jours au Lioran."
        ),
        "faq": [
            ("Super Besse ou Le Lioran : quel est le plus grand domaine ?",
             "Le Lioran, avec 60 km de pistes, est le plus grand domaine skiable du Massif Central. Super Besse propose environ 43 km de pistes — un domaine respectable mais plus petit."),
            ("Quelle station est la plus accessible depuis Paris ou Lyon ?",
             "Super Besse est plus proche : environ 5h depuis Paris et 3h depuis Lyon. Le Lioran ajoute ~1h supplémentaire car situé plus au sud dans le Cantal."),
            ("L'enneigement est-il fiable au Lioran et à Super Besse ?",
             "Les deux stations bénéficient d'une bonne enneigement de mi-décembre à mi-mars en saison normale, avec un avantage léger au Lioran (altitude légèrement supérieure et exposition nord). Les deux disposent également de canons à neige pour sécuriser le bas du domaine."),
            ("Quelle station choisir pour des enfants qui apprennent à skier ?",
             "Super Besse a un léger avantage : front de neige plus large, plus d'espaces ludiques visibles, et une école ESF particulièrement active sur les cours enfants. Mais Le Lioran propose aussi de très bonnes structures débutants côté Font d'Alagnon."),
        ],
    },
    {
        "a": "Chamonix",
        "b": "Megève",
        "img_a": "chamonix1",
        "img_b": "megeve1",
        "teaser": (
            "Deux légendes de la Haute-Savoie au pied du Mont-Blanc, mais deux mondes opposés. "
            "Chamonix, capitale mondiale de l'alpinisme, brute et engagée. Megève, village chic et raffiné lancé par les Rothschild dans les années 20."
        ),
        "profils": [
            ("🏔️ Skieurs experts / freeriders", "Chamonix",
             "La Vallée Blanche, les Grands Montets, le Brévent : terrain de jeu mythique pour le ski engagé. Megève est ludique mais sans le même grand frisson."),
            ("✨ Voyageurs haut de gamme / luxe discret", "Megève",
             "Architecture village préservée, palaces (Les Fermes de Marie, Le Chalet du Mont d'Arbois), gastronomie étoilée. Chic à l'ancienne sans ostentation."),
            ("👨‍👩‍👧‍👦 Famille avec enfants", "Megève",
             "Domaine plus accessible, espaces débutants pléthoriques, ambiance posée. Chamonix est plus rude pour les jeunes enfants."),
            ("🍷 Gastronomie de haut niveau", "Megève",
             "Plusieurs étoilés Michelin (Flocons de Sel, La Table de l'Alpaga), tradition gastronomique forte. Chamonix a aussi de bonnes tables mais moins d'étoilés."),
            ("⛰️ Ambiance montagne authentique / aventure", "Chamonix",
             "Capitale mondiale de l'alpinisme, ambiance bigarrée, internationale, énergie unique. C'est de la vraie haute montagne."),
            ("🚗 Accès depuis Genève (1h)", "Chamonix",
             "1h depuis Genève en voiture, accès TGV via Saint-Gervais. Megève est aussi accessible mais demande un peu plus de route depuis l'aéroport."),
        ],
        "verdict": (
            "<strong>Chamonix</strong> est faite pour les skieurs qui veulent vivre la haute montagne et le ski engagé. "
            "<strong>Megève</strong> est faite pour ceux qui cherchent un séjour chic, gastronomique et reposant. "
            "Les deux sont d'excellentes destinations, mais elles attirent des publics différents — choisissez selon votre humeur de vacances."
        ),
        "faq": [
            ("Chamonix et Megève partagent-elles un forfait commun ?",
             "Le forfait Mont-Blanc Unlimited de Chamonix couvre tout son domaine (Brévent-Flégère, Grands Montets, Aiguille du Midi, Les Houches) plus quelques bonus comme Courmayeur. Megève fait partie du domaine Évasion Mont-Blanc (Megève, Saint-Gervais, Combloux, La Giettaz) : c'est un forfait distinct."),
            ("Quelle station est adaptée aux débutants ?",
             "Megève sans hésiter. Le domaine du Mont d'Arbois et de Rochebrune propose de nombreuses pistes bleues et vertes parfaitement adaptées. Chamonix a des espaces débutants à Brévent ou Planards, mais l'esprit général de la vallée est plutôt orienté ski engagé."),
            ("Peut-on faire la Vallée Blanche en famille ?",
             "Non, la Vallée Blanche est une descente glaciaire de 20 km au cœur d'un environnement de haute montagne, qui nécessite un guide et une expérience minimum en ski. C'est l'expérience emblématique de Chamonix mais réservée à un public confirmé."),
            ("Megève est-elle vraiment chère ?",
             "Sur le très haut de gamme (palaces, étoilés), oui — Megève est dans le club fermé des stations les plus chères de France. Mais on trouve aussi des hébergements abordables en location, et les forfaits sont moins chers qu'à Val d'Isère ou Courchevel."),
        ],
    },
    {
        "a": "Courchevel",
        "b": "Méribel",
        "img_a": "courchevel1",
        "img_b": "meribel1",
        "teaser": (
            "Les deux sœurs des 3 Vallées, distantes de quelques kilomètres et reliées à ski, "
            "incarnent deux visions différentes du luxe. Courchevel 1850, vitrine ultra-chic. Méribel, sa version plus chaleureuse."
        ),
        "profils": [
            ("💎 Luxe absolu / jet-set", "Courchevel",
             "Courchevel 1850 concentre la plus haute densité de palaces et étoilés Michelin des Alpes. Architecture, boutiques, restaurants : du très haut de gamme."),
            ("🏡 Famille aisée cherchant un chalet authentique", "Méribel",
             "Charte architecturale stricte en bois, chalets de standing dans un cadre plus chaleureux et naturel. Plus accessible que Courchevel 1850 sans sacrifier le standing."),
            ("🎿 Position centrale dans les 3 Vallées", "Méribel",
             "Méribel est littéralement au cœur des 3 Vallées : on accède partout en quelques télécabines (Val Thorens, Courchevel, La Tania). Idéal pour explorer le grand domaine."),
            ("🍷 Gastronomie étoilée Michelin", "Courchevel",
             "Plusieurs étoilés (Le 1947 chez Yannick Alléno, Le Chabichou, Le Sarkara). Méribel a quelques bonnes tables mais reste moins étoilée."),
            ("👨‍👩‍👧‍👦 Famille avec enfants", "Méribel",
             "Méribel-Mottaret et Méribel Centre offrent des fronts de neige doux, écoles ESF actives et un domaine progressif. Courchevel 1650 ou 1550 sont aussi très bien pour les familles, mais le 1850 est moins évident."),
            ("💼 Stations plus accessibles côté budget", "Méribel",
             "Méribel reste haut de gamme mais ses hébergements 4* et locations sont 20-40% moins chers qu'à Courchevel 1850."),
        ],
        "verdict": (
            "<strong>Courchevel</strong> est faite pour qui veut le luxe assumé, la gastronomie étoilée et le statut. "
            "<strong>Méribel</strong> est faite pour qui veut un séjour haut de gamme dans un cadre plus chaleureux et naturel, idéalement placé dans les 3 Vallées. "
            "Bonne nouvelle : les deux partagent le même domaine de 600 km, vous ne perdez rien à choisir l'une ou l'autre."
        ),
        "faq": [
            ("Courchevel et Méribel partagent-elles le même domaine ?",
             "Oui, les deux sont au cœur des 3 Vallées (600 km, 170 remontées). Avec un forfait 3 Vallées, vous accédez à l'ensemble du domaine incluant Val Thorens, Les Menuires, La Tania et Saint-Martin-de-Belleville."),
            ("Courchevel est-elle vraiment réservée aux riches ?",
             "Courchevel a 4 niveaux d'altitude (1300, 1550, 1650, 1850), et le 1850 est effectivement très haut de gamme. Mais Courchevel 1550 (Le Praz) ou 1300 (Saint-Bon) sont beaucoup plus accessibles, avec des locations à des prix raisonnables."),
            ("Quel est le meilleur point central pour explorer les 3 Vallées ?",
             "Méribel sans hésiter. Sa position géographique permet de rayonner facilement vers Val Thorens (30 min à ski) comme vers Courchevel (15 min), ce qui en fait la base idéale pour skier l'ensemble du domaine."),
            ("Méribel est-elle adaptée aux familles ?",
             "Très bien adaptée. Méribel-Mottaret et Méribel Centre disposent de fronts de neige doux, d'écoles ESF actives et de garderies. La station a une vraie culture famille, particulièrement à Méribel-Village ou aux Allues."),
        ],
    },
    {
        "a": "La Clusaz",
        "b": "Le Grand-Bornand",
        "img_a": "laclusaz1",
        "img_b": "legrandbornand1",
        "teaser": (
            "Les deux pépites des Aravis, à 10 km l'une de l'autre, jouent la carte du village savoyard authentique. "
            "La Clusaz, plus sportive et caractérielle. Le Grand-Bornand, ultra-familial et serein."
        ),
        "profils": [
            ("👨‍👩‍👧‍👦 Famille avec jeunes enfants", "Le Grand-Bornand",
             "Label Famille Plus, fronts de neige doux et nombreux, espaces ludiques omniprésents, ambiance ultra-tranquille. Référence française pour le ski en famille."),
            ("🎿 Skieurs intermédiaires/confirmés", "La Clusaz",
             "Domaine plus varié (132 km vs 90 km), pistes plus techniques, accès au massif de l'Aiguille et au Beauregard. Plus de relief et de challenge."),
            ("🏘️ Charme du village savoyard", "La Clusaz",
             "Village classé, architecture traditionnelle préservée, animation en cœur de station. Le Grand-Bornand est joli aussi mais plus dispersé."),
            ("🏂 Freestyle / freeride accessible", "La Clusaz",
             "Snowpark de référence (Les Confins), plus de spots hors-piste et zones freeride accessibles. Le Grand-Bornand est plus orienté piste tracée."),
            ("🚗 Week-end depuis Lyon / Genève", "Le Grand-Bornand",
             "Position plus accessible depuis Annecy, parking et logistique plus simples. La Clusaz est plus encaissée."),
            ("🌄 Calme et nature préservée", "Le Grand-Bornand",
             "Le village s'étire dans une grande vallée, ambiance pastorale, moins de monde sur les pistes en semaine."),
        ],
        "verdict": (
            "<strong>Le Grand-Bornand</strong> est probablement la meilleure station française pour skier en famille avec de jeunes enfants. "
            "<strong>La Clusaz</strong> conviendra mieux à des skieurs déjà autonomes qui cherchent un peu plus de relief et de caractère. "
            "Astuce : le forfait Aravis permet de skier sur les deux stations, ce qui peut être malin sur un séjour d'une semaine."
        ),
        "faq": [
            ("La Clusaz et Le Grand-Bornand sont-elles reliées à ski ?",
             "Non, les deux stations ne sont pas reliées directement à ski. Une navette gratuite relie les deux villages (15 min de route), ce qui permet de skier sur les deux avec le forfait commun Aravis."),
            ("Quelle station choisir avec de très jeunes enfants ?",
             "Le Grand-Bornand sans hésiter. Le front de neige du Chinaillon est large, doux et progressif. La station est labellisée Famille Plus et propose des espaces ludiques exceptionnels, des garderies de qualité et une ambiance ultra-calme."),
            ("La Clusaz a-t-elle un domaine adapté aux skieurs confirmés ?",
             "Oui, c'est même un de ses atouts dans les Aravis. Le domaine de l'Étale, du Massif de l'Aiguille et de Beauregard offre 132 km variés, avec des pistes techniques et des zones freeride accessibles depuis le sommet."),
            ("L'enneigement est-il fiable dans les Aravis ?",
             "C'est leur petit point faible : les Aravis sont à altitude modérée (1100-2600 m). Les saisons varient, et le bas du domaine peut souffrir en milieu de saison douce. Les deux stations disposent de canons à neige bien équipés pour sécuriser le retour station."),
        ],
    },

    # ── COMPARATIFS AJOUTÉS (session en cours) ─────────────────────────────

    {
        "a": "Val d'Isère",
        "b": "Serre Chevalier",
        "img_a": "valdisere1",
        "img_b": "serrechevalier1",
        "teaser": (
            "Deux grands domaines, mais deux façons radicalement différentes de vivre ses vacances au ski. "
            "Val d'Isère, la référence sportive et prestige de Tarentaise. Serre Chevalier, le grand domaine "
            "ensoleillé et décontracté des Alpes du Sud, entre potes ou en famille."
        ),
        "profils": [
            ("🎿 Skieurs confirmés cherchant du terrain engagé", "Val d'Isère",
             "La Face de Bellevarde (JO d'Albertville 1992) et les couloirs du Solaise sont des références mondiales. Hors-piste réputé parmi les plus complets d'Europe."),
            ("👯 Groupe de potes pour un séjour convivial et sans prise de tête", "Serre Chevalier",
             "Longue vallée de villages reliés, ambiance décontractée, ski en forêt de mélèzes ensoleillée et bars accessibles à toute heure sans l'étiquette premium."),
            ("💰 Budget serré ou raisonnable", "Serre Chevalier",
             "Forfait journée autour de 65 € contre 75 € à Val d'Isère (domaine relié Tignes), et un hébergement nettement plus abordable sur toute la vallée."),
            ("✨ Séjour prestige / gastronomie étoilée", "Val d'Isère",
             "Plusieurs palaces 5 étoiles et une table étoilée au Guide Michelin (Les Barmes de l'Ours). Ambiance internationale haut de gamme assumée."),
            ("☀️ Amateurs de grand soleil", "Serre Chevalier",
             "300 jours de soleil par an revendiqués grâce à son exposition sud, entre Écrins et frontière italienne — un vrai plus pour les journées à rallonge en terrasse."),
            ("🌲 Ski en forêt / hors-piste tranquille", "Serre Chevalier",
             "Deux tiers du domaine sont couverts de mélèzes, ce qui garde la neige fraîche plus longtemps et offre un cadre de ski nettement plus doux que la haute altitude minérale de Val d'Isère."),
        ],
        "verdict": (
            "<strong>Val d'Isère</strong> est le choix des skieurs qui veulent du terrain technique, de l'altitude "
            "garantie et une ambiance chic assumée, avec le budget qui va avec. "
            "<strong>Serre Chevalier</strong> est parfaite pour un séjour convivial entre amis ou en famille, plus "
            "abordable, ensoleillé et sans prise de tête — un grand domaine sans l'étiquette prestige."
        ),
        "faq": [
            ("Val d'Isère ou Serre Chevalier : laquelle est la moins chère ?",
             "Serre Chevalier, nettement. Le forfait journée adulte tourne autour de 65 € contre 75 € à Val d'Isère (domaine relié avec Tignes), et l'hébergement y est en moyenne bien plus abordable — Val d'Isère compte parmi les stations les plus chères de France."),
            ("Serre Chevalier est-elle réputée pour le hors-piste ?",
             "Oui, la station est bien connue pour son ski en forêt de mélèzes et ses zones d'altitude propices au freeride, notamment autour du Monêtier-les-Bains. Val d'Isère reste toutefois une référence encore plus engagée sur ce terrain, avec un domaine hors-piste parmi les plus vastes des Alpes."),
            ("Quelle station a la meilleure ambiance pour un groupe d'amis ?",
             "Serre Chevalier, pour son ambiance décontractée sur toute la vallée et son budget plus souple. Val d'Isère se prête aussi très bien à un séjour entre amis, mais avec une ambiance plus premium et des additions qui suivent."),
            ("Val d'Isère et Serre Chevalier ont-elles un domaine skiable comparable en taille ?",
             "Oui, dans le même ordre de grandeur : 300 km pour l'Espace Killy (Val d'Isère + Tignes) contre 250 km pour Serre Chevalier Vallée, qui relie Briançon, Chantemerle, Villeneuve et Le Monêtier."),
        ],
    },
    {
        "a": "Les Gets",
        "b": "Flaine",
        "img_a": "lesgets1",
        "img_b": "flaine1",
        "teaser": (
            "Deux stations de Haute-Savoie, deux univers totalement différents. Les Gets, village savoyard "
            "authentique et familial au cœur des Portes du Soleil. Flaine, station-œuvre d'art en béton brut "
            "signée Marcel Breuer, plus adaptée à un ski technique entre amis."
        ),
        "profils": [
            ("👨‍👩‍👧‍👦 Famille avec enfants", "Les Gets",
             "Village labellisé Famille Plus, chalets savoyards traditionnels, Musée de la Musique Mécanique et zones ludiques dédiées aux enfants."),
            ("👯 Groupe d'amis pour un ski technique et sans voiture", "Flaine",
             "Station piétonne skis aux pieds, secteurs plus exigeants (Combe de Gers), et une architecture qui donne le ton dès l'arrivée — le genre d'endroit qui marque un séjour entre potes."),
            ("🎿 Accès au plus grand domaine skiable", "Les Gets",
             "Porte d'entrée des Portes du Soleil, l'un des plus vastes domaines transfrontaliers d'Europe, contre un domaine plus resserré côté Grand Massif pour Flaine."),
            ("🖼️ Curiosité architecturale et artistique", "Flaine",
             "Sculptures monumentales de Picasso, Dubuffet et Vasarely disséminées dans la station, façades Bauhaus classées Patrimoine du XXe siècle. Une expérience unique en France."),
            ("🏘️ Charme du village savoyard", "Les Gets",
             "Chalets en bois, ambiance conviviale toute l'année, et une identité de vrai village plutôt que de station construite ex nihilo."),
            ("⛷️ Ski d'altitude fiable et technique", "Flaine",
             "Domaine culminant à 2 500 m, secteurs exigeants pour skieurs confirmés, praticité skis aux pieds au départ de chaque appartement."),
        ],
        "verdict": (
            "<strong>Les Gets</strong> est le choix évident pour une famille qui cherche un vrai village savoyard "
            "et l'accès à un domaine immense. <strong>Flaine</strong> conviendra davantage à un groupe d'amis en "
            "quête de ski technique, de praticité skis aux pieds et d'une expérience architecturale qu'on ne trouve "
            "nulle part ailleurs dans les Alpes."
        ),
        "faq": [
            ("Pourquoi Flaine a-t-elle une architecture si particulière ?",
             "Flaine a été conçue de toutes pièces à la fin des années 1960 par l'architecte Marcel Breuer, ancienne figure du Bauhaus, à l'initiative des mécènes Éric et Sylvie Boissonnas. Ses bâtiments en béton préfabriqué, aux façades en pointe de diamant, sont aujourd'hui reconnus comme patrimoine architectural du XXe siècle."),
            ("Y a-t-il vraiment des œuvres d'art à Flaine ?",
             "Oui, la station abrite plusieurs sculptures monumentales : une « Tête de femme » de Picasso, « Le Boqueteau des 7 arbres » de Jean Dubuffet et « Trois Hexagones » de Victor Vasarely, déposées par le Centre Pompidou. Une curiosité culturelle assez unique en station de ski."),
            ("Les Gets donnent-ils vraiment accès à un très grand domaine ?",
             "Oui, avec le forfait complet des Portes du Soleil, l'un des plus grands domaines skiables d'Europe reliant une douzaine de stations franco-suisses. En local, Les Gets partagent aussi un domaine propre d'environ 120 km avec Morzine."),
            ("Flaine est-elle adaptée aux familles malgré son ambiance différente ?",
             "Oui, c'est aussi une station pratique pour les familles grâce à son statut piétonnier et à son accès skis aux pieds. Mais l'ambiance générale, plus axée sur l'architecture et le ski technique, en fait une destination particulièrement appréciée des groupes d'amis et des skieurs confirmés."),
        ],
    },
]

def load_stations() -> dict:
    """Charge les stations depuis stations-data.js, indexées par nom."""
    content = STATIONS_JS.read_text(encoding="utf-8")
    m = re.search(r"window\.SF_DATA\s*=\s*(\[.*\]);", content, re.DOTALL)
    if not m:
        raise SystemExit("❌ window.SF_DATA introuvable dans stations-data.js")
    arr = json.loads(m.group(1))
    return {s["name"]: s for s in arr}


# ── Template HTML d'une page de comparaison ──────────────────────────────────

PAGE_TEMPLATE = """<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{a} vs {b} : quelle station choisir ? — SnowFinder</title>
<meta name="description" content="{a} ou {b} ? Comparatif complet : enneigement, prix, ambiance, domaine skiable. Notre avis pour vous aider à choisir la station idéale.">
<link rel="canonical" href="{canonical}">
<meta property="og:title" content="{a} vs {b} : le comparatif complet">
<meta property="og:description" content="Quelle station choisir entre {a} et {b} ? Le guide SnowFinder.">
<meta property="og:image" content="{og_image}">
<meta property="og:type" content="article">

<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;700&family=DM+Serif+Display&display=swap" rel="stylesheet">

<style>
:root {{
  --bg:#faf6f0;
  --wood-dark:#8b5e3c;
  --wood:#a87547;
  --wood-light:#eddcbf;
  --wood-pale:#f7efe2;
  --text:#2a1f14;
  --text-mid:#5c4a35;
  --text-light:#8a7060;
  --border:#e8d8c4;
  --blue-dark:#1a5a8a;
  --blue:#5b9fd4;
  --shadow:0 1px 4px rgba(0,0,0,.08);
  --shadow-md:0 6px 20px rgba(0,0,0,.12);
  --radius:14px;
}}
* {{ box-sizing:border-box; }}
body {{
  margin:0; background:var(--bg); color:var(--text);
  font-family:'DM Sans',-apple-system,sans-serif; line-height:1.6;
}}
.nav {{
  background:#fff; border-bottom:1px solid var(--border); padding:14px 20px;
  display:flex; align-items:center; gap:18px; position:sticky; top:0; z-index:10;
}}
.nav a.brand {{ font-family:"DM Serif Display",serif; font-size:1.4rem; color:var(--text); text-decoration:none; }}
.nav .navlinks {{ display:flex; gap:18px; margin-left:auto; }}
.nav .navlinks a {{ color:var(--text-mid); text-decoration:none; font-size:.95rem; }}
.nav .navlinks a:hover {{ color:var(--wood-dark); }}

.page {{ max-width:1100px; margin:0 auto; padding:36px 24px 80px; }}
.crumbs {{ font-size:.85rem; color:var(--text-light); margin-bottom:14px; }}
.crumbs a {{ color:var(--text-light); text-decoration:none; }}
.crumbs a:hover {{ color:var(--wood-dark); }}

h1 {{
  font-family:"DM Serif Display",serif; font-size:2.4rem; line-height:1.15;
  margin:0 0 12px; color:var(--text);
}}
.subtitle {{ font-size:1.05rem; color:var(--text-mid); margin-bottom:32px; }}

@media (max-width:700px) {{
  h1 {{ font-size:1.7rem; }}
  .page {{ padding:24px 16px 60px; }}
}}

.teaser {{
  background:var(--wood-pale); border-left:4px solid var(--wood-dark);
  padding:18px 22px; border-radius:0 var(--radius) var(--radius) 0;
  margin:0 0 36px; font-size:1.02rem;
}}

h2 {{
  font-family:"DM Serif Display",serif; font-size:1.7rem;
  margin:48px 0 18px; color:var(--text); border-bottom:1px solid var(--border); padding-bottom:10px;
}}

.specs {{
  display:grid; grid-template-columns:1fr 1fr; gap:14px;
}}
.duel-bar {{ display:flex; align-items:center; gap:10px; max-width:1100px; margin:0 auto; padding:10px 16px 0; }}
.duel-bar a {{ display:inline-flex; align-items:center; gap:6px; text-decoration:none; font-weight:700; font-size:.88rem; color:var(--blue-dark); background:#fff; border:1.5px solid var(--wood-light); border-radius:20px; padding:7px 14px; box-shadow:var(--shadow); }}
.duel-bar a:active {{ background:var(--wood-pale); }}
.duel-bar .back {{ width:38px; height:38px; padding:0; justify-content:center; font-size:1.15rem; }}
.spec-col {{ display:flex; flex-direction:column; gap:10px; }}
.station-banner {{ position:relative; overflow:hidden; border-radius:var(--radius); box-shadow:var(--shadow); min-height:96px; display:flex; align-items:flex-end; background:#1a3a5c; }}
.station-banner .bg {{ position:absolute; inset:0; background-size:cover; background-position:center; }}
.station-banner .overlay {{ position:absolute; inset:0; background:linear-gradient(135deg,rgba(13,34,64,.82),rgba(26,58,92,.62)); }}
.station-banner .content {{ position:relative; z-index:1; display:flex; align-items:center; justify-content:space-between; width:100%; padding:16px 16px 18px; gap:10px; }}
.station-banner .name {{ font-family:"DM Serif Display",serif; font-style:italic; font-weight:700; font-size:1.1rem; color:#fff; text-shadow:0 1px 6px rgba(0,0,0,.5); }}
.station-banner .actions {{ display:flex; gap:8px; flex-shrink:0; }}
.station-banner .icon-btn {{ background:rgba(255,255,255,.2); backdrop-filter:blur(6px); border:1px solid rgba(255,255,255,.35); border-radius:20px; width:36px; height:36px; display:flex; align-items:center; justify-content:center; font-size:1.05rem; cursor:pointer; color:#fff; padding:0; }}
.station-banner .icon-btn.active {{ background:rgba(255,255,255,.92); color:#0d2240; }}
.station-banner .credit {{ position:absolute; right:10px; top:8px; z-index:1; font-size:.68rem; font-style:italic; color:#fff; background:rgba(0,0,0,.35); padding:2px 8px; border-radius:10px; }}
.station-fiche-link {{ font-size:.85rem; color:var(--wood-dark); text-decoration:underline; font-weight:600; }}
.sf-bottomnav{{position:fixed;bottom:0;left:0;right:0;height:60px;background:rgba(255,255,255,.98);backdrop-filter:blur(6px);border-top:2px solid var(--wood-light);display:flex;align-items:center;justify-content:space-around;z-index:550;box-shadow:0 -2px 16px rgba(0,0,0,.08)}}
.sf-bn-item{{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;height:60px;font-size:1.18rem;text-decoration:none;color:var(--text-mid);position:relative;gap:1px}}
.sf-bn-label{{font-size:.54rem;font-weight:700;letter-spacing:.01em;line-height:1;color:inherit;opacity:.9}}
.sf-bn-home{{flex:0 0 52px;margin-top:-16px}}
.sf-bn-home-circle{{width:44px;height:44px;border-radius:50%;background:linear-gradient(135deg,var(--blue-dark),#3a7db8);display:flex;align-items:center;justify-content:center;font-size:1.3rem;box-shadow:0 6px 18px rgba(26,90,138,.4);border:3px solid #fff}}
.sf-bn-home .sf-bn-label{{margin-top:2px}}
body{{padding-bottom:66px}}
.spec-card {{
  background:#fff; border:1px solid var(--border); border-radius:var(--radius);
  padding:22px; box-shadow:var(--shadow);
}}
.spec-card h3 {{ margin:0 0 14px; font-family:"DM Serif Display",serif; font-size:1.3rem; color:var(--wood-dark); }}
.spec-card .row {{ display:flex; justify-content:space-between; padding:8px 0; border-bottom:1px dotted var(--border); font-size:.95rem; }}
.spec-card .row:last-child {{ border-bottom:none; }}
.spec-card .row span:first-child {{ color:var(--text-light); }}
.spec-card .row span:last-child {{ font-weight:600; color:var(--text); }}
@media (max-width:700px) {{ .specs {{ grid-template-columns:1fr; }} }}

.profil-grid {{
  display:grid; grid-template-columns:1fr; gap:12px;
}}
.profil-card {{
  background:#fff; border:1px solid var(--border); border-radius:var(--radius);
  padding:18px 22px; box-shadow:var(--shadow);
  border-left:4px solid var(--wood-dark);
}}
.profil-head {{
  display:flex; align-items:center; justify-content:space-between; gap:14px;
  margin-bottom:6px; flex-wrap:wrap;
}}
.profil-label {{
  font-weight:700; color:var(--text); font-size:1rem;
}}
.profil-pick {{
  background:var(--wood-pale); color:var(--wood-dark);
  padding:5px 12px; border-radius:14px; font-weight:700;
  font-size:.88rem; white-space:nowrap;
}}
.profil-pick::before {{ content:"→ "; opacity:.6; }}
.profil-reason {{
  color:var(--text-mid); font-size:.93rem; margin:0; line-height:1.55;
}}

.verdict {{
  background:linear-gradient(135deg,#fff 0%,var(--wood-pale) 100%);
  border:2px solid var(--wood-light); border-radius:var(--radius);
  padding:28px 30px; box-shadow:var(--shadow-md); font-size:1.05rem; margin:30px 0;
}}
.verdict h2 {{ margin-top:0; border:none; padding-bottom:0; color:var(--wood-dark); }}

.faq-item {{
  background:#fff; border:1px solid var(--border); border-radius:var(--radius);
  margin-bottom:12px; padding:18px 22px; box-shadow:var(--shadow);
}}
.faq-item h3 {{ margin:0 0 8px; font-size:1.05rem; color:var(--text); }}
.faq-item p {{ margin:0; color:var(--text-mid); }}

.book-cta {{
  background:#fff; border:1px solid var(--border); border-radius:var(--radius);
  padding:24px; box-shadow:var(--shadow-md); margin:40px 0 0;
}}
.book-cta h2 {{ margin-top:0; border:none; padding-bottom:0; text-align:center; }}
.book-cta p {{ text-align:center; color:var(--text-mid); margin:0 0 22px; }}
.book-grid {{ display:grid; grid-template-columns:1fr 1fr; gap:20px; }}
.book-station h3 {{
  margin:0 0 12px; color:var(--wood-dark); font-family:"DM Serif Display",serif;
  font-size:1.25rem; text-align:center;
}}
.book-stack {{
  border-radius:14px; overflow:hidden;
  box-shadow:0 6px 20px rgba(13,34,64,.14); margin-bottom:10px;
}}
.book-card {{
  display:block; text-decoration:none; overflow:hidden;
  position:relative; transition:transform .15s;
}}
.book-card + .book-card {{ border-top:2px solid white; }}
.book-card .img-wrap {{ position:relative; overflow:hidden; height:120px; }}
.book-card img {{
  width:100%; height:100%; object-fit:cover; display:block;
  transition:transform .5s ease;
}}
.book-card:hover img {{ transform:scale(1.05); }}
.book-card .overlay {{
  position:absolute; inset:0; display:flex; align-items:center;
  padding:0 18px; gap:12px;
}}
.book-card .icon {{
  font-size:1.7rem; filter:drop-shadow(0 2px 6px rgba(0,0,0,.5));
}}
.book-card .text {{ flex:1; }}
.book-card .title {{
  color:white; font-weight:800; font-size:.95rem;
  text-shadow:0 1px 5px rgba(0,0,0,.6);
}}
.book-card .sub {{
  color:rgba(255,255,255,.82); font-size:.72rem; margin-top:2px;
}}
.book-card .btn-pill {{
  background:white; color:#003d96; font-size:.78rem; font-weight:800;
  padding:7px 14px; border-radius:20px; white-space:nowrap;
  box-shadow:0 3px 10px rgba(0,0,0,.25);
}}
.book-card.expedia .btn-pill {{ background:#ffcc00; color:#1a2060; }}
.book-card.booking .overlay {{
  background:linear-gradient(to right,rgba(0,35,110,.78) 0%,rgba(0,35,110,.38) 55%,transparent 100%);
}}
.book-card.expedia .overlay {{
  background:linear-gradient(to right,rgba(140,95,0,.8) 0%,rgba(140,95,0,.38) 55%,transparent 100%);
}}
.book-disclaimer {{
  text-align:center; font-size:.62rem; color:var(--text-light); margin-top:6px;
}}
.detail-link {{
  display:block; text-align:center; margin-top:10px; font-size:.88rem;
  color:var(--blue-dark); text-decoration:none; font-weight:600;
}}
.detail-link:hover {{ text-decoration:underline; }}
.officiel-link {{
  display:block; text-align:center; margin-top:12px; padding:9px 14px;
  background:var(--wood-pale); color:var(--wood-dark); border-radius:10px;
  font-size:.88rem; font-weight:700; text-decoration:none;
  border:1px solid var(--wood-light);
  transition:background .15s;
}}
.officiel-link:hover {{ background:var(--wood-light); }}
@media (max-width:700px) {{ .book-grid {{ grid-template-columns:1fr; }} }}

footer {{
  text-align:center; padding:30px 20px; color:var(--text-light); font-size:.85rem;
  border-top:1px solid var(--border); margin-top:40px;
}}
footer a {{ color:var(--text-light); }}
</style>

<script type="application/ld+json">
{json_ld}
</script>
</head>
<body>

<nav class="nav">
  <a href="/" class="brand">SnowFinder</a>
  <div class="navlinks">
    <a href="/recherche.html">Stations</a>
    <a href="/comparatifs/tous-les-comparatifs.html">Comparatifs</a>
    <a href="/tinder.html">Découvrir</a>
  </div>
</nav>

<div class="duel-bar">
  <a href="/comparatifs/tous-les-comparatifs.html" class="back" aria-label="Page précédente" title="Page précédente" onclick="if(document.referrer.indexOf(location.host)>-1&&history.length>1){{history.back();return false;}}">←</a>
  <a href="/comparatifs/tous-les-comparatifs.html">⚔️ Tous les duels de stations</a>
</div>

<main class="page">

<div class="crumbs">
  <a href="/">Accueil</a> · <a href="/comparatifs/tous-les-comparatifs.html">Comparatifs</a> · {a} vs {b}
</div>

<h1>{a} vs {b} : quelle station choisir ?</h1>
<div class="subtitle">Comparatif complet : domaine, enneigement, ambiance, budget. Notre verdict pour vous aider à trancher.</div>

<div class="teaser">{teaser}</div>

<h2>📊 Les chiffres face à face</h2>
<div class="specs">
  <div class="spec-col">
    {banner_a}
    <a href="/stations/{slug_a}.html" class="station-fiche-link">→ Voir la fiche complète</a>
    <div class="spec-card">
      <h3>{a}</h3>
      {spec_a}
    </div>
  </div>
  <div class="spec-col">
    {banner_b}
    <a href="/stations/{slug_b}.html" class="station-fiche-link">→ Voir la fiche complète</a>
    <div class="spec-card">
      <h3>{b}</h3>
      {spec_b}
    </div>
  </div>
</div>

<h2>👤 Pour quel profil quelle station ?</h2>
<div class="profil-grid">
{profil_rows}
</div>

<div class="verdict">
  <h2>💡 Notre verdict</h2>
  <p>{verdict}</p>
</div>

<h2>❓ Questions fréquentes</h2>
{faq_html}

<div class="book-cta">
  <h2>🏨 Réserver votre séjour</h2>
  <p>Comparez les hébergements sur Booking et Expedia, ou découvrez la fiche détaillée de chaque station.</p>
  <div class="book-grid">
    <div>
      <h3>{a}</h3>
      <div class="book-stack">
        <a href="{booking_a}" target="_blank" rel="noopener sponsored" class="book-card booking">
          <div class="img-wrap">
            <img src="/img/chalet-booking.jpg" alt="Réserver sur Booking" onerror="this.src='https://images.unsplash.com/photo-1502784444187-359ac186c5bb?w=600&q=80'">
            <div class="overlay">
              <span class="icon">🏨</span>
              <div class="text">
                <div class="title">Réserver sur Booking.com</div>
                <div class="sub">Hôtels · Chalets · Appartements</div>
              </div>
              <div class="btn-pill">Voir les offres →</div>
            </div>
          </div>
        </a>
        <a href="{expedia_a}" target="_blank" rel="noopener sponsored" class="book-card expedia">
          <div class="img-wrap">
            <img src="/img/chalet-expedia.jpg" alt="Réserver sur Expedia" onerror="this.src='https://images.unsplash.com/photo-1520250497591-112f2f40a3f4?w=600&q=80'">
            <div class="overlay">
              <span class="icon">✈️</span>
              <div class="text">
                <div class="title">Vol + Hôtel sur Expedia</div>
                <div class="sub">Packs ski · Économisez jusqu'à 30%</div>
              </div>
              <div class="btn-pill">Réserver →</div>
            </div>
          </div>
        </a>
      </div>
      <a href="{officiel_a}" target="_blank" rel="noopener" class="officiel-link">🎿 Site officiel {a_de}</a>
      <a href="/stations/{slug_a}.html" class="detail-link">→ Fiche complète {a_de}</a>
    </div>
    <div>
      <h3>{b}</h3>
      <div class="book-stack">
        <a href="{booking_b}" target="_blank" rel="noopener sponsored" class="book-card booking">
          <div class="img-wrap">
            <img src="/img/chalet-booking.jpg" alt="Réserver sur Booking" onerror="this.src='https://images.unsplash.com/photo-1502784444187-359ac186c5bb?w=600&q=80'">
            <div class="overlay">
              <span class="icon">🏨</span>
              <div class="text">
                <div class="title">Réserver sur Booking.com</div>
                <div class="sub">Hôtels · Chalets · Appartements</div>
              </div>
              <div class="btn-pill">Voir les offres →</div>
            </div>
          </div>
        </a>
        <a href="{expedia_b}" target="_blank" rel="noopener sponsored" class="book-card expedia">
          <div class="img-wrap">
            <img src="/img/chalet-expedia.jpg" alt="Réserver sur Expedia" onerror="this.src='https://images.unsplash.com/photo-1520250497591-112f2f40a3f4?w=600&q=80'">
            <div class="overlay">
              <span class="icon">✈️</span>
              <div class="text">
                <div class="title">Vol + Hôtel sur Expedia</div>
                <div class="sub">Packs ski · Économisez jusqu'à 30%</div>
              </div>
              <div class="btn-pill">Réserver →</div>
            </div>
          </div>
        </a>
      </div>
      <a href="{officiel_b}" target="_blank" rel="noopener" class="officiel-link">🎿 Site officiel {b_de}</a>
      <a href="/stations/{slug_b}.html" class="detail-link">→ Fiche complète {b_de}</a>
    </div>
  </div>
  <div class="book-disclaimer">Liens affiliés — prix identiques, aucune commission prélevée sur vous</div>
</div>

<div style="text-align:center;margin:36px 0 0">
  <a href="/comparatifs/tous-les-comparatifs.html" style="display:inline-block;color:var(--wood-dark);font-weight:700;text-decoration:underline;font-size:.95rem">← Tous les duels de stations</a>
</div>

</main>

<footer>
  © 2026 SnowFinder &nbsp;·&nbsp; <a href="/mentions-legales.html">Mentions légales</a> &nbsp;·&nbsp; <a href="/">Accueil</a>
</footer>

<nav class="sf-bottomnav">
  <a href="/recherche.html" class="sf-bn-item" title="Trouver ma station">🔍<span class="sf-bn-label">Recherche</span></a>
  <a href="/enneigement.html" class="sf-bn-item" title="Météo & enneigement">❄️<span class="sf-bn-label">Météo</span></a>
  <a href="/index.html" class="sf-bn-item sf-bn-home" title="Accueil"><span class="sf-bn-home-circle">🏡</span><span class="sf-bn-label">Chalet</span></a>
  <a href="/tinder.html" class="sf-bn-item" title="Tinder du ski">💕<span class="sf-bn-label">Tinder</span></a>
  <a href="/hebergement.html" class="sf-bn-item" title="Hébergement">🛏️<span class="sf-bn-label">Héberg.</span></a>
</nav>

<script>
function getFavs(){{try{{return JSON.parse(localStorage.getItem('sf_favorites')||'[]');}}catch(e){{return [];}}}}
function isFav(id){{return getFavs().indexOf(id)!==-1;}}
function toggleFav(id,btn){{
  var favs=getFavs();
  if(favs.indexOf(id)!==-1){{favs=favs.filter(function(x){{return x!==id;}});}}
  else{{favs.push(id);if(navigator.vibrate)navigator.vibrate(40);}}
  try{{localStorage.setItem('sf_favorites',JSON.stringify(favs));}}catch(e){{}}
  var el=document.getElementById('sfFavCount'); if(el) el.textContent=favs.length;
  if(btn){{btn.classList.toggle('active',isFav(id));btn.textContent=isFav(id)?'⭐':'☆';}}
}}
function getCompareList(){{try{{return JSON.parse(localStorage.getItem('sf_compare')||'[]');}}catch(e){{return [];}}}}
function isInCompare(id){{return getCompareList().indexOf(id)!==-1;}}
function toggleCompare(id,btn){{
  var c=getCompareList();var idx=c.indexOf(id);
  if(idx>=0){{c.splice(idx,1);}}
  else{{ if(c.length>=3){{alert("Vous pouvez comparer 3 stations maximum. Retirez-en une avant d'en ajouter une nouvelle.");return;}} c.push(id);}}
  try{{localStorage.setItem('sf_compare',JSON.stringify(c));}}catch(e){{}}
  var el=document.getElementById('sfCompareCount'); if(el) el.textContent=c.length;
  if(btn)btn.classList.toggle('active',isInCompare(id));
}}
document.querySelectorAll('[data-fav-id]').forEach(function(btn){{
  if(isFav(parseInt(btn.getAttribute('data-fav-id'),10))){{btn.classList.add('active');btn.textContent='⭐';}}
}});
document.querySelectorAll('[data-compare-id]').forEach(function(btn){{
  if(isInCompare(parseInt(btn.getAttribute('data-compare-id'),10)))btn.classList.add('active');
}});
</script>

</body>
</html>
"""


# ── Construction des URL d'affiliation (format identique au site) ────────────

def booking_url(station_name: str, slug: str) -> str:
    """Wraps Booking.com URL in CJ deep link for affiliate tracking (same format as index.html)."""
    ss = urllib.parse.quote_plus(station_name + " ski france")
    target = (f"https://www.booking.com/searchresults.fr.html"
              f"?ss={ss}&nflt=review_score%3D80")
    encoded = urllib.parse.quote(target, safe="")
    return (f"https://www.tkqlhce.com/click-101709262-15734710"
            f"?sid=comparatif-{slug}&url={encoded}")

def expedia_url(station_name: str, slug: str) -> str:
    """Wraps Expedia URL in CJ deep link for affiliate tracking (same format as index.html)."""
    city = station_name.replace("'", "").replace(" ", "%20")
    target = (f"https://www.expedia.fr/go/hotel/search/Destination/"
              f"?CityName={city}&City={city}&SortBy=distance&NumRoom=1&NumAdult1=1")
    encoded = urllib.parse.quote(target, safe="")
    return (f"https://www.jdoqocy.com/click-101709262-13904689"
            f"?sid=comparatif-{slug}&url={encoded}")


# ── Bannière de station (photo réelle, sinon « Photo d'illustration ») ───────

# Les 20 « photos de secours » choisies par l'équipe (identiques à FALLBACK_PHOTOS de recherche.html).
# Même règle que le site : photo n° (id de la station % 20).
RESCUE_PHOTOS = [
    "https://images.unsplash.com/photo-1454496522488-7a8e488e8606?w=800&q=80",
    "https://images.unsplash.com/photo-1483921020237-2ff51e8e4b22?w=800&q=80",
    "https://images.unsplash.com/photo-1465220183275-1faa863377e3?w=800&q=80",
    "https://images.unsplash.com/photo-1612450639537-d44bc045efc7?w=800&q=80",
    "https://images.unsplash.com/photo-1623057896740-99f8c2f090fc?w=800&q=80",
    "https://images.unsplash.com/photo-1614089916276-eb5be76854bd?w=800&q=80",
    "https://images.unsplash.com/photo-1485516195719-e9edaa29d2ba?w=800&q=80",
    "https://images.unsplash.com/photo-1654273102584-e48884efa8c5?w=800&q=80",
    "https://images.unsplash.com/photo-1629730441758-e9b5cb99550d?w=800&q=80",
    "https://images.unsplash.com/photo-1651135527891-da5b354b9f83?w=800&q=80",
    "https://images.unsplash.com/photo-1629730441874-8f1d1445bd2c?w=800&q=80",
    "https://images.unsplash.com/photo-1570396041540-e2bb67aa96c2?w=800&q=80",
    "https://images.unsplash.com/photo-1588932716990-60d57f5382dd?w=800&q=80",
    "https://images.unsplash.com/photo-1649280376955-8acd8deaa053?w=800&q=80",
    "https://images.unsplash.com/photo-1528659862616-22886eb53642?w=800&q=80",
    "https://images.unsplash.com/photo-1507534192483-69914c0692d7?w=800&q=80",
    "https://images.unsplash.com/photo-1547019122-0428a4d59174?w=800&q=80",
    "https://images.unsplash.com/photo-1613420365631-c588e7cac611?w=800&q=80",
    "https://images.unsplash.com/photo-1664436341001-b02974ae7524?w=800&q=80",
    "https://images.unsplash.com/photo-1562826542-449090f38c70?w=800&q=80",
]

def has_photo(img_name: str) -> bool:
    """Vrai si le fichier image existe dans le dépôt (img/xxx.jpg) ou si c'est une URL."""
    if not img_name:
        return False
    if img_name.startswith("http"):
        return True
    rel = img_name.lstrip("/") if img_name.startswith("/") else f"img/{img_name}.jpg"
    return (REPO_ROOT / rel).exists()

def render_banner(name: str, station: dict, img_name: str) -> str:
    sid = station["id"]
    credit = '<span class="credit">Photo d\'illustration</span>'   # toujours : vraie photo ou photo de secours
    if has_photo(img_name):
        bg = img_src(img_name)
    else:
        bg = RESCUE_PHOTOS[sid % len(RESCUE_PHOTOS)]
    return (f'<div class="station-banner">\n'
            f'      <div class="bg" style="background-image:url({bg})"></div>\n'
            f'      <div class="overlay"></div>{credit}\n'
            f'      <div class="content">\n'
            f'        <span class="name">{name}</span>\n'
            f'        <div class="actions">\n'
            f'          <button class="icon-btn" data-fav-id="{sid}" onclick="toggleFav({sid},this)" title="Ajouter aux favoris">☆</button>\n'
            f'          <button class="icon-btn" data-compare-id="{sid}" onclick="toggleCompare({sid},this)" title="Ajouter au comparateur">⚖️</button>\n'
            f'        </div>\n'
            f'      </div>\n'
            f'    </div>')


# ── Éléments communs aux pages de contenu (duels, articles, listes) ──────────
SF_BOTTOMNAV_CSS = (
    ".sf-bottomnav{position:fixed;bottom:0;left:0;right:0;height:60px;background:rgba(255,255,255,.98);backdrop-filter:blur(6px);border-top:2px solid #eddcbf;display:flex;align-items:center;justify-content:space-around;z-index:550;box-shadow:0 -2px 16px rgba(0,0,0,.08)}\n"
    ".sf-bn-item{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;height:60px;font-size:1.18rem;text-decoration:none;color:#5c4a35;position:relative;gap:1px}\n"
    ".sf-bn-label{font-size:.54rem;font-weight:700;letter-spacing:.01em;line-height:1;color:inherit;opacity:.9}\n"
    ".sf-bn-home{flex:0 0 52px;margin-top:-16px}\n"
    ".sf-bn-home-circle{width:44px;height:44px;border-radius:50%;background:linear-gradient(135deg,#1a5a8a,#3a7db8);display:flex;align-items:center;justify-content:center;font-size:1.3rem;box-shadow:0 6px 18px rgba(26,90,138,.4);border:3px solid #fff}\n"
    ".sf-bn-home .sf-bn-label{margin-top:2px}\n"
    "body{padding-bottom:66px}\n"
)
SF_BOTTOMNAV_HTML = """<nav class="sf-bottomnav">
  <a href="/recherche.html" class="sf-bn-item" title="Trouver ma station">🔍<span class="sf-bn-label">Recherche</span></a>
  <a href="/enneigement.html" class="sf-bn-item" title="Météo & enneigement">❄️<span class="sf-bn-label">Météo</span></a>
  <a href="/index.html" class="sf-bn-item sf-bn-home" title="Accueil"><span class="sf-bn-home-circle">🏡</span><span class="sf-bn-label">Chalet</span></a>
  <a href="/tinder.html" class="sf-bn-item" title="Tinder du ski">💕<span class="sf-bn-label">Tinder</span></a>
  <a href="/hebergement.html" class="sf-bn-item" title="Hébergement">🛏️<span class="sf-bn-label">Héberg.</span></a>
</nav>
"""
# Barre « ← précédent + lien vers la liste », placée sous le bandeau
SF_BAR_CSS = (
    ".duel-bar{display:flex;align-items:center;gap:10px;max-width:%MAXW%;margin:0 auto;padding:10px 16px 0}\n"
    ".duel-bar a{display:inline-flex;align-items:center;justify-content:center;gap:6px;text-decoration:none!important;font-weight:700;font-size:.88rem;color:#1a5a8a;background:#fff;border:1.5px solid #eddcbf;border-radius:20px;padding:7px 14px;box-shadow:0 1px 4px rgba(0,0,0,.08)}\n"
    ".duel-bar a:active{background:#f7efe2}\n"
    ".duel-bar .back{width:38px;height:38px;padding:0;font-size:1.15rem}\n"
)

def sf_bar_html(back_href: str, list_label: str = "", list_href: str = "") -> str:
    """Barre sous le bandeau : flèche ← (page précédente, sinon back_href) + lien facultatif vers la liste."""
    lien = f'  <a href="{list_href or back_href}">{list_label}</a>\n' if list_label else ""
    return (f'<div class="duel-bar">\n'
            f'  <a href="{back_href}" class="back" aria-label="Page précédente" title="Page précédente" '
            f'onclick="if(document.referrer.indexOf(location.host)>-1&&history.length>1){{history.back();return false;}}">←</a>\n'
            f'{lien}</div>\n')


# ── Rendu d'une page ─────────────────────────────────────────────────────────

def render_spec(station: dict) -> str:
    p = station["pistes"]
    return "\n    ".join([
        f'<div class="row"><span>Altitude</span><span>{station["alt_min"]} – {station["alt_max"]} m</span></div>',
        f'<div class="row"><span>Domaine skiable</span><span>{station["km"]} km</span></div>',
        f'<div class="row"><span>Remontées</span><span>{station["remontees"]}</span></div>',
        f'<div class="row"><span>Pistes (V/B/R/N)</span><span>{p["v"]}/{p["b"]}/{p["r"]}/{p["n"]}{" (en %)" if p.get("pct") else ""}</span></div>',
        f'<div class="row"><span>Forfait journée</span><span>{fmt_eur(station["forfait"])} €</span></div>',
        f'<div class="row"><span>Note SnowFinder</span><span>{station["score"]} / 5</span></div>',
        f'<div class="row"><span>Région</span><span>{station["region"]}</span></div>',
    ])


def render_profils(profils_list: list) -> str:
    """Renders the persona-based recommendation cards."""
    return "\n".join(
        f'<div class="profil-card">'
        f'<div class="profil-head"><div class="profil-label">{label}</div>'
        f'<div class="profil-pick">{pick}</div></div>'
        f'<p class="profil-reason">{reason}</p>'
        f'</div>'
        for label, pick, reason in profils_list
    )


def render_faq(faq_list: list) -> tuple[str, list]:
    """Retourne (html, json_ld_entries)."""
    html = "\n".join(
        f'<div class="faq-item"><h3>{q}</h3><p>{a}</p></div>'
        for q, a in faq_list
    )
    json_entries = [
        {"@type": "Question", "name": q,
         "acceptedAnswer": {"@type": "Answer", "text": a}}
        for q, a in faq_list
    ]
    return html, json_entries


# ── Bandeau du site (identique à index.html) ─────────────────────────────────
# Remplace l'ancienne petite nav des duels et de la page tous-les-comparatifs
# par le bandeau complet du site (logo, "L'app est dispo !", ⚖️, ⭐, menu ☰).
SF_TOPBAR = r'''<!-- ══ TOP BAR APP — identique à index.html (se cache au scroll vers le bas) ══ -->
<style>
body{padding-top:64px!important}
.sf-topbar{position:fixed;top:0;left:0;right:0;height:64px;background:rgba(255,255,255,.96);backdrop-filter:blur(6px);border-bottom:2px solid #eddcbf;display:grid;grid-template-columns:auto 1fr auto;align-items:center;padding:0 6px;z-index:600;transition:transform .28s ease;overflow:visible;gap:8px;font-family:'DM Sans',sans-serif;box-sizing:border-box}
.sf-topbar *{box-sizing:border-box}
.sf-topbar.sf-hide{transform:translateY(-100%);}
.sf-topbar-logo{display:flex;align-items:center;gap:4px;text-decoration:none;flex-shrink:0;justify-self:start;min-width:0;}
.sf-topbar-logo img{width:60px;height:60px;border-radius:12px;object-fit:contain;flex-shrink:0}
.sf-topbar-wordtext{display:flex;flex-direction:column;justify-content:center;line-height:1.05;min-width:0;overflow:hidden}
.sf-topbar-title{font-family:"DM Serif Display",serif;font-size:.95rem;font-weight:700;white-space:nowrap}
.sf-topbar-title .sf-dark{color:#1a5a8a}
.sf-topbar-title .sf-light{color:#3a7db8}
.sf-topbar-slogan{font-size:.5rem;letter-spacing:.03em;color:#1a5a8a;opacity:.7;white-space:nowrap;text-transform:uppercase;margin-top:1px}@media(min-width:1024px){.sf-topbar-slogan{font-size:.68rem!important;font-weight:700!important;opacity:1!important;letter-spacing:.06em!important}}@media(max-width:600px){.sf-topbar-slogan{display:none!important}}
.sf-topbar-app{display:flex;align-items:center;gap:4px;background:linear-gradient(135deg,#e8f3fb,#eaf4ff);border:1px solid #3a7db8;border-radius:14px;padding:4px 9px;font-size:.64rem;font-weight:700;color:#1a5a8a;text-decoration:none;white-space:nowrap;box-shadow:0 2px 8px rgba(58,125,184,.18);justify-self:end;}
.sf-topbar-right{display:flex;align-items:center;justify-self:end;flex-shrink:0;}
.sf-topbar-fav{display:flex;align-items:center;gap:4px;text-decoration:none;color:#1a5a8a;font-weight:700;font-size:.85rem;flex-shrink:0;padding:5px 9px;border-radius:16px}
.sf-topbar-fav:active{background:#f7efe2}
.sf-topbar-menu{display:flex;align-items:center;justify-content:center;width:32px;height:32px;border-radius:10px;border:1.5px solid #eddcbf;background:#fff;font-size:1rem;line-height:1;color:#1a5a8a;cursor:pointer;flex-shrink:0;padding:0;margin-left:2px}
.sf-topbar-menu:active{background:#f7efe2}
@media(max-width:480px){.sf-topbar{padding:0 4px;gap:4px}.sf-topbar-logo img{width:52px;height:52px}.sf-topbar-app{font-size:.58rem;padding:4px 7px}}
/* Menu rapide + notifications */
.sf-sheet-overlay{display:none;position:fixed;inset:0;background:rgba(0,0,0,.45);z-index:9000;backdrop-filter:blur(4px)}
.sf-sheet-overlay.open{display:block}
.sf-sheet{position:fixed;left:0;right:0;bottom:0;z-index:9001;background:#f5f1ec;border-radius:20px 20px 0 0;padding:10px 0 max(20px,env(safe-area-inset-bottom));box-shadow:0 -8px 40px rgba(0,0,0,.2);transform:translateY(100%);transition:transform .32s cubic-bezier(.32,.72,0,1);max-width:480px;margin:0 auto;font-family:'DM Sans',sans-serif;box-sizing:border-box}
.sf-sheet.open{transform:translateY(0)}
.sf-sheet-handle{width:40px;height:4px;background:#ddd;border-radius:3px;margin:0 auto 10px}
.sf-sheet-title{text-align:center;font-family:"DM Serif Display",serif;font-size:1.05rem;color:#1a5a8a;margin-bottom:6px;padding:0 20px}
.sf-menu-item{display:flex;align-items:center;gap:12px;width:100%;padding:15px 24px;background:none;border:none;border-top:1px solid #f7efe2;font-size:.95rem;font-weight:600;color:#2a1f14;text-decoration:none;cursor:pointer;text-align:left;font-family:"DM Sans",sans-serif;box-sizing:border-box}
.sf-menu-item:active{background:#f7efe2}
.sf-menu-item .em{font-size:1.15rem;flex-shrink:0}
</style>
<div class="sf-topbar" id="sfTopbar">
  <a href="/index.html" class="sf-topbar-logo">
    <img src="/logo.png" alt="SnowFinder">
    <span class="sf-topbar-wordtext">
      <span class="sf-topbar-title"><span class="sf-dark">Snow</span><span class="sf-light">Finder</span></span>
      <span class="sf-topbar-slogan">Comparez • Trouvez • Skiez</span>
    </span>
  </a>
  <a href="https://play.google.com/store/apps/details?id=fr.snowfinder.twa" class="sf-topbar-app" style="position:relative;left:12px">📲 L'app est dispo !</a>
  <div class="sf-topbar-right">
    <a href="/comparateur.html" class="sf-topbar-fav" style="margin-right:2px;position:relative;left:10px">⚖️ <span id="sfCompareCount">0</span></a>
    <a href="/favoris.html" class="sf-topbar-fav">⭐ <span id="sfFavCount">0</span></a>
    <button type="button" class="sf-topbar-menu" id="sfMenuBtn" onclick="openSfMenu()" aria-label="Menu">☰</button>
  </div>
</div>

<div class="sf-sheet-overlay" id="sfMenuOverlay" onclick="closeSfMenu()"></div>
<div class="sf-sheet" id="sfMenuSheet">
  <div class="sf-sheet-handle"></div>
  <div class="sf-sheet-title">Menu</div>
  <a class="sf-menu-item" href="/index.html"><span class="em">🏠</span><span>Accueil</span></a>
  <a class="sf-menu-item" href="/comparatifs/tous-les-comparatifs.html"><span class="em">⚔️</span><span>Tous les duels de stations</span></a>
  <a class="sf-menu-item" href="/articles/toutes-les-actus.html"><span class="em">📰</span><span>Toutes nos actus</span></a>
  <button type="button" class="sf-menu-item" onclick="closeSfMenu();openContact()"><span class="em">📧</span><span>Nous contacter</span></button>
  <button type="button" class="sf-menu-item" onclick="closeSfMenu();openSfNotif()"><span class="em">🔔</span><span>Notifications</span></button>
  <a class="sf-menu-item" href="/mentions-legales.html"><span class="em">⚖️</span><span>Mentions légales</span></a>
</div>

<div class="sf-sheet-overlay" id="sfNotifOverlay2" onclick="closeSfNotif()"></div>
<div class="sf-sheet" id="sfNotifSheet2" style="text-align:center">
  <div class="sf-sheet-handle"></div>
  <div style="padding:8px 24px 4px">
    <div style="font-size:2.3rem;margin-bottom:8px">🔔</div>
    <div style="font-family:'DM Serif Display',serif;font-size:1.25rem;color:#1a3f6e;margin-bottom:8px;line-height:1.2">Alertes poudreuse & bons plans ?</div>
    <p style="font-size:.88rem;color:#5c4a35;line-height:1.6;margin-bottom:16px">Reçois une alerte quand ça tombe fort, ou les bons plans forfaits. <strong>Gratuit, discret, 1 à 2 fois/semaine max.</strong></p>
  </div>
  <div style="padding:0 20px;display:flex;flex-direction:column;gap:10px">
    <button type="button" onclick="acceptSfNotif()" style="background:linear-gradient(135deg,#1a5a8a,#3a7db8);color:white;border:none;border-radius:30px;padding:15px;font-size:.95rem;font-weight:700;cursor:pointer;font-family:'DM Sans',sans-serif;box-shadow:0 4px 16px rgba(26,90,138,.3)">⛷️ Oui, je veux être alerté !</button>
    <button type="button" onclick="closeSfNotif()" style="background:transparent;color:#8a7060;border:none;padding:8px;font-size:.85rem;cursor:pointer;font-family:'DM Sans',sans-serif">Non merci</button>
  </div>
</div>

<script>
function openSfMenu(){document.getElementById('sfMenuOverlay').classList.add('open');document.getElementById('sfMenuSheet').classList.add('open');document.body.style.overflow='hidden';}
function closeSfMenu(){document.getElementById('sfMenuOverlay').classList.remove('open');document.getElementById('sfMenuSheet').classList.remove('open');document.body.style.overflow='';}
// « Nous contacter » : ouvre la modale de contact de l'accueil
if (typeof openContact !== 'function') {
  window.openContact = function(){ window.location.href = '/index.html#contact'; };
}
function openSfNotif(){
  if(typeof Notification!=='undefined' && Notification.permission==='granted'){ alert('Les notifications sont déjà activées ✅'); return; }
  if(typeof Notification!=='undefined' && Notification.permission==='denied'){ alert("Les notifications sont bloquées dans les réglages de ton navigateur."); return; }
  document.getElementById('sfNotifOverlay2').classList.add('open');
  document.getElementById('sfNotifSheet2').classList.add('open');
  document.body.style.overflow='hidden';
}
function closeSfNotif(){
  document.getElementById('sfNotifOverlay2').classList.remove('open');
  document.getElementById('sfNotifSheet2').classList.remove('open');
  document.body.style.overflow='';
}
function acceptSfNotif(){
  closeSfNotif();
  function ask(){
    window.OneSignalDeferred = window.OneSignalDeferred || [];
    window.OneSignalDeferred.push(async function(OneSignal){ try{ await OneSignal.Notifications.requestPermission(); }catch(e){} });
  }
  if(window.OneSignal || document.querySelector('script[src*="OneSignalSDK"]')){ ask(); return; }
  var s=document.createElement('script');
  s.src='https://cdn.onesignal.com/sdks/web/v16/OneSignalSDK.page.js'; s.defer=true;
  document.head.appendChild(s);
  window.OneSignalDeferred = window.OneSignalDeferred || [];
  window.OneSignalDeferred.push(async function(OneSignal){
    await OneSignal.init({appId:"df4757f7-ed59-4973-8a3d-782547295c9c",safari_web_id:"web.onesignal.auto.5c6acdd7-2576-4d7e-9cb0-efba7bf8602e",serviceWorkerPath:"sw.js",notifyButton:{enable:false},welcomeNotification:{disable:true}});
    try{ await OneSignal.Notifications.requestPermission(); }catch(e){}
  });
}
// Masquer la barre au scroll vers le bas + compteurs favoris / comparateur
(function(){
  var bar = document.getElementById("sfTopbar");
  var lastY = window.scrollY, ticking = false;
  window.addEventListener("scroll", function(){
    if(ticking) return;
    ticking = true;
    requestAnimationFrame(function(){
      var y = window.scrollY;
      if(y > lastY && y > 60) bar.classList.add("sf-hide");
      else bar.classList.remove("sf-hide");
      lastY = y; ticking = false;
    });
  }, {passive:true});
  function updateFavCount(){
    var favs = [];
    try { favs = JSON.parse(localStorage.getItem("sf_favorites")||"[]"); } catch(e){}
    var el = document.getElementById("sfFavCount"); if(el) el.textContent = favs.length;
  }
  function updateCompareCount(){
    var c = [];
    try { c = JSON.parse(localStorage.getItem("sf_compare")||"[]"); } catch(e){}
    var el = document.getElementById("sfCompareCount"); if(el) el.textContent = c.length;
  }
  updateFavCount(); updateCompareCount();
  window.addEventListener("storage", updateFavCount);
  window.addEventListener("storage", updateCompareCount);
  window.addEventListener("focus", updateFavCount);
  window.addEventListener("focus", updateCompareCount);
})();
</script>
<!-- ══ FIN TOP BAR ══ -->
'''


_SF_GA = '<!-- Google tag (gtag.js) -->\n<script async src="https://www.googletagmanager.com/gtag/js?id=G-S0C748Y0DX"></script>\n<script>try{if(localStorage.getItem("sf_cookie_consent")==="refused")window["ga-disable-G-S0C748Y0DX"]=true;}catch(e){}window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}gtag("js",new Date());gtag("config","G-S0C748Y0DX");</script>\n'


def add_ga(page_html):
    """Ajoute le tag Google Analytics s'il est absent."""
    if 'googletagmanager.com/gtag' not in page_html:
        page_html = page_html.replace('</head>', _SF_GA + '</head>', 1)
    return page_html


def add_topbar(html: str) -> str:
    """Remplace la <nav class="nav">…</nav> par le bandeau complet du site."""
    html = add_ga(html)
    html = re.sub(r'<nav class="nav">.*?</nav>\s*', SF_TOPBAR + "\n", html, count=1, flags=re.S)
    return html


def build_page(comp: dict, stations_db: dict) -> tuple[str, str]:
    a, b = comp["a"], comp["b"]
    if a not in stations_db or b not in stations_db:
        raise ValueError(f"Station manquante dans IA_STATIONS : {a} ou {b}")
    sa, sb = stations_db[a], stations_db[b]
    slug_a, slug_b = slugify(a), slugify(b)
    page_slug = f"{slug_a}-vs-{slug_b}"
    canonical = f"{BASE_URL}/comparatifs/{page_slug}.html"

    # Date de publication stable : celle du duel (duels_hebdo.json), sinon celle déjà
    # écrite dans la page existante, sinon aujourd'hui (première génération seulement).
    pub_date = comp.get("date")
    existing = COMPARATIFS_DIR / f"{page_slug}.html"
    if not pub_date and existing.exists():
        m = re.search(r'"datePublished":\s*"(\d{4}-\d{2}-\d{2})"', existing.read_text(encoding="utf-8"))
        pub_date = m.group(1) if m else None
    pub_date = pub_date or date.today().isoformat()

    comp = dict(comp)
    comp["img_a"] = station_photo(a) or comp["img_a"]
    comp["img_b"] = station_photo(b) or comp["img_b"]
    faq_html, faq_entries = render_faq(comp["faq"])
    json_ld = json.dumps({
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "FAQPage", "mainEntity": faq_entries},
            {"@type": "Article",
             "headline": f"{a} vs {b} : quelle station choisir ?",
             "image": (f"{BASE_URL}{img_src(comp['img_a'])}" if has_photo(comp["img_a"]) and not comp["img_a"].startswith("http") else f"{BASE_URL}/logo.png"),
             "datePublished": pub_date,
             "author": {"@type": "Organization", "name": "SnowFinder"}}
        ]
    }, ensure_ascii=False, indent=2)

    html = PAGE_TEMPLATE.format(
        a=a, b=b, a_de=de_nom(a), b_de=de_nom(b),
        canonical=canonical,
        BASE_URL=BASE_URL,
        og_image=(f"{BASE_URL}{img_src(comp['img_a'])}" if has_photo(comp["img_a"]) and not comp["img_a"].startswith("http") else f"{BASE_URL}/logo.png"),
        banner_a=render_banner(a, sa, comp["img_a"]), banner_b=render_banner(b, sb, comp["img_b"]),
        slug_a=slug_a, slug_b=slug_b,
        teaser=comp["teaser"],
        spec_a=render_spec(sa), spec_b=render_spec(sb),
        profil_rows=render_profils(comp["profils"]),
        officiel_a=official_url(a), officiel_b=official_url(b),
        verdict=comp["verdict"],
        faq_html=faq_html,
        booking_a=booking_url(a, slug_a), booking_b=booking_url(b, slug_b),
        expedia_a=expedia_url(a, slug_a), expedia_b=expedia_url(b, slug_b),
        json_ld=json_ld,
    )
    return page_slug, add_topbar(html)


# ── Page d'index des comparatifs ─────────────────────────────────────────────

def build_index(comparaisons_meta: list) -> str:
    cards = "\n".join(
        f'''<a href="/comparatifs/{slug}.html" class="comp-card">
              <div class="comp-imgs">
                <img src="{img_src(c["img_a"])}" alt="{c["a"]}" loading="lazy"
                     onerror="this.onerror=null;this.src='https://images.unsplash.com/photo-1454496522488-7a8e488e8606?w=600&q=80'">
                <img src="{img_src(c["img_b"])}" alt="{c["b"]}" loading="lazy"
                     onerror="this.onerror=null;this.src='https://images.unsplash.com/photo-1483921020237-2ff51e8e4b22?w=600&q=80'">
              </div>
              <div class="comp-body">
                <div class="comp-title">{c["a"]} <span class="vs">vs</span> {c["b"]}</div>
                <div class="comp-sub">Notre comparatif détaillé</div>
              </div>
            </a>'''
        for slug, c in comparaisons_meta
    )

    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Comparatifs de stations de ski — SnowFinder</title>
<meta name="description" content="Hésitation entre deux stations de ski ? Découvrez nos comparatifs détaillés pour choisir la station qui vous correspond.">
<link rel="canonical" href="{BASE_URL}/comparatifs/tous-les-comparatifs.html">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;700&family=DM+Serif+Display&display=swap" rel="stylesheet">
<style>
:root {{ --bg:#faf6f0; --wood-dark:#8b5e3c; --wood-light:#eddcbf; --wood-pale:#f7efe2;
        --text:#2a1f14; --text-mid:#5c4a35; --text-light:#8a7060; --border:#e8d8c4;
        --shadow:0 1px 4px rgba(0,0,0,.08); --shadow-md:0 6px 20px rgba(0,0,0,.12); --radius:14px; }}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:var(--bg); color:var(--text); font-family:'DM Sans',sans-serif; }}
.nav {{ background:#fff; border-bottom:1px solid var(--border); padding:14px 20px;
       display:flex; align-items:center; gap:18px; }}
.nav a.brand {{ font-family:"DM Serif Display",serif; font-size:1.4rem; color:var(--text); text-decoration:none; }}
.nav .navlinks {{ display:flex; gap:18px; margin-left:auto; }}
.nav .navlinks a {{ color:var(--text-mid); text-decoration:none; font-size:.95rem; }}
.page {{ max-width:1100px; margin:0 auto; padding:20px 24px 80px; }}
h1 {{ font-family:"DM Serif Display",serif; font-size:2.2rem; line-height:1.15; margin:0 0 10px; }}
.count {{ display:inline-block; background:var(--wood-pale); color:var(--wood-dark); border:1px solid var(--wood-light); border-radius:14px; padding:4px 12px; font-weight:700; font-size:.9rem; margin-bottom:14px; }}
.duel-bar {{ display:flex; align-items:center; gap:10px; max-width:1100px; margin:0 auto; padding:10px 16px 0; }}
.duel-bar a {{ display:inline-flex; align-items:center; justify-content:center; width:38px; height:38px; text-decoration:none; font-weight:700; font-size:1.15rem; color:#1a5a8a; background:#fff; border:1.5px solid var(--wood-light); border-radius:20px; box-shadow:var(--shadow); }}
@media (max-width:700px) {{ h1 {{ font-size:1.7rem; }} .page {{ padding:16px 16px 70px; }} }}
.lead {{ font-size:1.05rem; color:var(--text-mid); margin-bottom:32px; }}
.grid {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(260px,1fr)); gap:14px; }}
.comp-card {{ background:#fff; border:1px solid var(--border); border-radius:var(--radius);
            overflow:hidden; box-shadow:var(--shadow); text-decoration:none; color:inherit;
            transition:transform .15s, box-shadow .15s; display:block; }}
.comp-card:hover {{ transform:translateY(-3px); box-shadow:var(--shadow-md); }}
.comp-imgs {{ display:grid; grid-template-columns:1fr 1fr; height:84px; overflow:hidden; }}
.comp-imgs img {{ width:100%; height:100%; object-fit:cover; display:block; }}
.comp-body {{ padding:12px 16px; position:relative; z-index:1; background:#fff; }}
.comp-title {{ font-family:"DM Serif Display",serif; font-size:1.1rem; }}
.comp-title .vs {{ color:var(--wood-dark); font-style:italic; font-size:.9rem; padding:0 4px; }}
.comp-sub {{ font-size:.85rem; color:var(--text-light); margin-top:4px; }}
</style>
</head>
<body>
<nav class="nav">
  <a href="/" class="brand">SnowFinder</a>
  <div class="navlinks">
    <a href="/recherche.html">Stations</a>
    <a href="/comparatifs/tous-les-comparatifs.html">Comparatifs</a>
    <a href="/tinder.html">Découvrir</a>
  </div>
</nav>
<div class="duel-bar">
  <a href="/index.html" aria-label="Page précédente" title="Page précédente" onclick="if(document.referrer.indexOf(location.host)>-1&&history.length>1){{history.back();return false;}}">←</a>
</div>
<main class="page">
  <h1>Comparatifs : quelle station pour quel profil ?</h1>
  <div class="count">⚔️ {len(comparaisons_meta)} duels de stations</div>
  <p class="lead">Hésitation entre deux stations ? Nos comparatifs vous aident à trancher selon votre profil : famille, sportif, fêtard, budget, débutant…</p>
  <div class="grid">
{cards}
  </div>
</main>
<script src="/partenaires-bandeau.js"></script>
</body>
</html>
"""


_build_index_sans_bandeau = build_index


def build_index(comparaisons_meta: list) -> str:
    return add_topbar(_build_index_sans_bandeau(comparaisons_meta))


# ── Snippet à insérer dans index.html ────────────────────────────────────────

def build_snippet(comparaisons_meta: list) -> str:
    """
    Génère un snippet compact pour l'index.html.
    On limite à 4 cartes (les plus populaires) + lien "Voir tous les comparatifs".
    """
    featured = comparaisons_meta[:4]
    total = len(comparaisons_meta)

    cards = "\n".join(
        f'''  <a href="/comparatifs/{slug}.html" class="comparatif-card">
    <div class="comparatif-imgs">
      <img src="{img_src(c["img_a"])}" alt="{c["a"]}" loading="lazy"
           onerror="this.onerror=null;this.src=\'https://images.unsplash.com/photo-1454496522488-7a8e488e8606?w=600&q=80\'">
      <img src="{img_src(c["img_b"])}" alt="{c["b"]}" loading="lazy"
           onerror="this.onerror=null;this.src=\'https://images.unsplash.com/photo-1483921020237-2ff51e8e4b22?w=600&q=80\'">
    </div>
    <div class="comparatif-body">
      <div class="comparatif-title">{c["a"]} <span class="vs">vs</span> {c["b"]}</div>
    </div>
  </a>'''
        for slug, c in featured
    )

    return f"""<!-- ═════════════════════════════════════════════════════════════════════
     Section "Comparatifs" — version compacte pour index.html
     ═════════════════════════════════════════════════════════════════════ -->

<style>
.comparatif-section {{ max-width:1100px; margin:48px auto; padding:0 20px; }}
.comparatif-section h2 {{
  font-family:"DM Serif Display",serif; font-size:1.7rem;
  margin:0 0 4px; color:var(--text,#2a1f14);
}}
.comparatif-section .comparatif-lead {{
  color:var(--text-light,#8a7060); margin-bottom:20px; font-size:.95rem;
}}
.comparatif-grid {{
  display:grid; grid-template-columns:repeat(auto-fill,minmax(220px,1fr)); gap:14px;
}}
.comparatif-card {{
  background:#fff; border:1px solid var(--border,#e8d8c4); border-radius:12px;
  overflow:hidden; box-shadow:0 1px 4px rgba(0,0,0,.08); text-decoration:none;
  color:inherit; transition:transform .15s, box-shadow .15s; display:flex; flex-direction:column;
}}
.comparatif-card:hover {{ transform:translateY(-3px); box-shadow:0 6px 20px rgba(0,0,0,.12); }}
.comparatif-imgs {{
  display:grid; grid-template-columns:1fr 1fr;
  height:100px; min-height:100px; max-height:100px;
  overflow:hidden; background:#eddcbf; flex-shrink:0;
}}
.comparatif-imgs img {{
  width:100%; height:100px; object-fit:cover; display:block; background:#eddcbf;
}}
.comparatif-body {{ padding:11px 14px; background:#fff; }}
.comparatif-title {{ font-family:"DM Serif Display",serif; font-size:1rem; color:#2a1f14; line-height:1.25; }}
.comparatif-title .vs {{ color:#8b5e3c; font-style:italic; font-size:.8rem; padding:0 3px; }}
.comparatif-section .all-link {{
  display:inline-block; margin-top:18px; color:#8b5e3c;
  font-weight:600; text-decoration:none; font-size:.95rem;
}}
.comparatif-section .all-link:hover {{ text-decoration:underline; }}
</style>

<section class="comparatif-section">
  <h2>Comparatifs : quelle station pour quel profil ?</h2>
  <p class="comparatif-lead">Nos guides détaillés pour vous aider à trancher selon votre profil de skieur.</p>
  <div class="comparatif-grid">
{cards}
  </div>
  <a href="/comparatifs/tous-les-comparatifs.html" class="all-link">Voir nos {total} comparatifs →</a>
</section>

<!-- ═════════════════════════════════════════════════════════════════════
     Fin de la section "Comparatifs"
     ═════════════════════════════════════════════════════════════════════ -->
"""


def load_hebdo() -> list:
    """Duels rédigés automatiquement (duels_hebdo.json), validés par pull request."""
    if not HEBDO_JSON.exists():
        return []
    try:
        return json.loads(HEBDO_JSON.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise SystemExit(f"❌ duels_hebdo.json illisible : {e.msg} (ligne {e.lineno})")


def merge_manifest(meta: list) -> list:
    """
    Aligne la liste des duels sur contenus.json :
      - même ordre que le manifeste (le plus récent en tête),
      - inclut les duels « manuels » (pages déjà présentes dans /comparatifs/ mais
        absentes de COMPARAISONS), pour qu'ils ne disparaissent pas de la liste,
      - les duels générés absents du manifeste sont ajoutés à la fin.
    Sans contenus.json, la liste reste celle de COMPARAISONS.
    """
    if not CONTENUS_JSON.exists():
        return meta
    try:
        data = json.loads(CONTENUS_JSON.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        print(f"⚠️  contenus.json illisible ({e.msg}) : liste = COMPARAISONS seule")
        return meta
    generated = dict(meta)
    ordered, seen = [], set()
    for d in data.get("duels", []):
        slug = f"{slugify(d['a'])}-vs-{slugify(d['b'])}"
        if slug in seen:
            continue
        if slug in generated:
            ordered.append((slug, generated[slug]))
        elif (COMPARATIFS_DIR / f"{slug}.html").exists():
            ordered.append((slug, {"a": d["a"], "b": d["b"],
                                   "img_a": d["img"], "img_b": d.get("img_b", d["img"])}))
        else:
            print(f"⚠️  duel du manifeste sans page, ignoré : {slug}")
            continue
        seen.add(slug)
    ordered += [(slug, comp) for slug, comp in meta if slug not in seen]
    return ordered


def fix_manual_affiliates() -> None:
    """Duels faits à la main : remplace un lien Booking direct par le lien d'affiliation CJ
    (idempotent : un lien déjà CJ n'est pas touché)."""
    if not CONTENUS_JSON.exists():
        return
    try:
        data = json.loads(CONTENUS_JSON.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return
    pat = re.compile(r'href="(https://www\.booking\.com/searchresults[^"]*?[?&]ss=([^&"]+)[^"]*)"')
    for d in data.get("duels", []):
        if not d.get("manuel"):
            continue
        slug = f"{slugify(d['a'])}-vs-{slugify(d['b'])}"
        f = COMPARATIFS_DIR / f"{slug}.html"
        if not f.exists():
            continue
        html = f.read_text(encoding="utf-8")
        def repl(m):
            name = urllib.parse.unquote_plus(m.group(2))
            name = re.sub(r"\s+(france|ski france)$", "", name, flags=re.I).strip()
            nm = next((n for n in (d["a"], d["b"]) if slugify(n) == slugify(name)), name)
            return f'href="{booking_url(nm, slugify(nm))}"'
        new = pat.sub(repl, html)
        if new != html:
            f.write_text(new, encoding="utf-8")
            print(f"  🔗 {slug} : lien Booking passé en affiliation CJ")


def check_affiliates() -> None:
    """Contrôle : chaque duel doit avoir des liens CJ pour Booking et Expedia."""
    bad = []
    for f in sorted(COMPARATIFS_DIR.glob("*-vs-*.html")):
        h = f.read_text(encoding="utf-8")
        if "tkqlhce.com" not in h or "jdoqocy.com" not in h or re.search(r'href="https://www\.booking\.com', h):
            bad.append(f.name)
    print("✓ Liens d'affiliation CJ présents sur tous les duels" if not bad
          else "⚠️  Liens CJ manquants : " + ", ".join(bad))


# ── Main ─────────────────────────────────────────────────────────────────────

def main() -> None:
    print(f"📍 Racine : {REPO_ROOT}")
    stations_db = load_stations()
    print(f"✓ {len(stations_db)} stations chargées depuis stations-data.js")

    COMPARATIFS_DIR.mkdir(exist_ok=True)
    print(f"✓ Dossier : {COMPARATIFS_DIR.relative_to(REPO_ROOT)}")

    meta = []
    all_comps = COMPARAISONS + load_hebdo()
    for comp in all_comps:
        slug, html = build_page(comp, stations_db)
        out = COMPARATIFS_DIR / f"{slug}.html"
        out.write_text(html, encoding="utf-8")
        print(f"  → {out.relative_to(REPO_ROOT)}")
        meta.append((slug, comp))

    meta = merge_manifest(meta)
    fix_manual_affiliates()
    check_affiliates()
    print(f"✓ {len(meta)} duels dans la liste (dont {len(meta) - len(all_comps)} manuels)")

    # Index des comparatifs
    (COMPARATIFS_DIR / "tous-les-comparatifs.html").write_text(build_index(meta), encoding="utf-8")
    print(f"  → comparatifs/tous-les-comparatifs.html")

    # Snippet pour index.html
    SNIPPET_OUT.parent.mkdir(exist_ok=True)
    SNIPPET_OUT.write_text(build_snippet(meta), encoding="utf-8")
    print(f"  → {SNIPPET_OUT.relative_to(REPO_ROOT)}")

    print()
    print(f"🎉 {len(all_comps)} comparatifs générés.")
    print()
    print("📸 Photos requises dans /img/ :")
    photos_needed = set()
    for c in all_comps:
        photos_needed.add(f"{c['img_a']}.jpg")
        photos_needed.add(f"{c['img_b']}.jpg")
    for p in sorted(photos_needed):
        print(f"   - {p}")


if __name__ == "__main__":
    main()
