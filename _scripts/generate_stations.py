#!/usr/bin/env python3
"""
SnowFinder — Générateur de pages statiques par station
=======================================================
Modifiez la fonction render_page() pour changer le design
de toutes les pages stations d'un coup.

Déclenchement automatique via GitHub Actions quand index.html (recherche) ou stations-data.js change.
Ou manuellement : python3 _scripts/generate_stations.py
"""
import re, json, unicodedata, os, sys, hashlib, math

# ── Stations partenaires officielles ──
# Ajoutez ici le nom exact (tel que dans recherche.html) de chaque station
# qui a accepté le partenariat SnowFinder. Le badge "Partenaire officiel"
# s'affiche alors automatiquement sur sa fiche, sur sa vignette dans
# recherche.html, et dans les stations du moment / articles / duels qui la
# concernent (voir badge_html() plus bas).
# Nombre minimum de stations partenaires pour afficher « Stations partenaires » (pastille, bandeau, page, lien du badge).
MIN_PARTENAIRES_AFFICHES = 3

PARTNER_STATIONS = set([
    "Le Lioran",
    # "Valmorel",
    "Morillon",
])

def badge_html(station_name, size="hero"):
    """Retourne le HTML du badge partenaire si la station est partenaire, sinon ''.
    size: 'hero' (grand format, pages stations / station du moment / articles / duels)
          ou 'mini' (icône seule, vignettes de cartes)."""
    if station_name not in PARTNER_STATIONS:
        return ''
    if size == "mini":
        return '<img class="partner-badge-mini" src="/img/badge-partenaire-mini.svg" alt="Partenaire officiel SnowFinder" width="28" height="28" loading="lazy">'
    img = '<img src="/img/badge-partenaire-pastille.svg" alt="Partenaire officiel SnowFinder" width="64" height="94" loading="lazy">'
    # Lien vers la page Partenaires seulement quand elle est assez fournie (jamais vers la grille tarifaire, réservée aux stations)
    if len(PARTNER_STATIONS) >= MIN_PARTENAIRES_AFFICHES:
        return '<a class="partner-badge-hero" href="/partenaires.html" title="Partenaire officiel SnowFinder">' + img + '</a>'
    return '<span class="partner-badge-hero" title="Partenaire officiel SnowFinder">' + img + '</span>'

def slugify(name):
    name = unicodedata.normalize('NFD', name)
    name = ''.join(c for c in name if unicodedata.category(c) != 'Mn')
    name = name.lower()
    name = re.sub(r'[^a-z0-9]+', '-', name)
    return name.strip('-')

def _search_norm(text):
    """Minuscules + suppression des accents, pour un attribut data-search
    filtrable côté client (même logique que deacc() dans recherche.html)."""
    text = unicodedata.normalize('NFD', text or '')
    text = ''.join(c for c in text if unicodedata.category(c) != 'Mn')
    return text.lower()

BOOKING_CJ = 'https://www.tkqlhce.com/click-101709262-15734710'  # Booking.com via CJ

# ── PHOTOS PLACEHOLDER UNSPLASH (libres de droits) ──
# Utilisées UNIQUEMENT pour les stations sans photo locale uploadée dans img/.
# Les photos locales (valthorens1.jpg, etc.) restent prioritaires.
# Sélection déterministe par hash MD5 du nom de station :
# chaque station sans photo aura toujours le même placeholder, mais l'ensemble
# est réparti uniformément sur les 9 URLs ci-dessous.
PLACEHOLDER_URLS_ALPES_PYRENEES = [
    "https://images.unsplash.com/photo-1483921020237-2ff51e8e4b22",  # Lauterbrunnen, Suisse - forêt + montagnes
    "https://images.unsplash.com/photo-1551698618-1dfe5d97d256",     # Autriche - skieur en piste
    "https://images.unsplash.com/photo-1528659862616-22886eb53642",  # Dragobrat, Ukraine - téléphérique hiver
    "https://images.unsplash.com/photo-1551524559-8af4e6624178",     # Snowboardeur - veste marron
    "https://images.unsplash.com/photo-1482867996988-29ec3a0f1aac",  # Kastelruth, Italie - téléphérique champ enneigé
    "https://images.unsplash.com/photo-1731445289819-ed2efbdb9d83",  # Vail, USA - montagne enneigée ciel rose
    "https://images.unsplash.com/photo-1551036359-aaa8fdf6314b",     # Méribel, France - montagnes heure dorée
    "https://images.unsplash.com/photo-1588932716589-909fd383d64a",  # Hauteluce, France - montagne ciel bleu
    "https://images.unsplash.com/photo-1579525006336-c8919e3dc770",  # La Clusaz, France - station de ski
]

PLACEHOLDER_URLS_AUTRES_MASSIFS = [
    "https://images.unsplash.com/photo-1641886378875-b05544457b6a",  # Lélex, France (Jura) - skieur sur pente enneigée
    "https://images.unsplash.com/photo-1672588337559-d2ce3ad82682",  # Lettonie - paysage enneigé, arbres, ciel bleu
    "https://images.unsplash.com/photo-1612099452850-ed8efe7d58ff",  # Arbres enneigés en pleine journée
    "https://images.unsplash.com/photo-1517035993793-ab229c7faf72",  # Jura - pins enneigés, vue aérienne
    "https://images.unsplash.com/photo-1714036983985-6f6906043ba6",  # Corse - montagne enneigée près d'une forêt
    "https://images.unsplash.com/photo-1644281264389-ba63575e4c1c",  # Roumanie - montagne enneigée, forêt en arrière-plan
    "https://images.unsplash.com/photo-1490008446666-6c0841b7c060",  # Photo aérienne de pins enneigés
    "https://images.unsplash.com/photo-1701614753266-9ad5ba4f86ad",  # Tchéquie - paysage enneigé, arbres, soleil
    "https://images.unsplash.com/photo-1490701838674-320383cf293a",  # Roumanie - pins enneigés sur la montagne
    "https://images.unsplash.com/photo-1622139673657-13ba4a23918a",  # Serbie - champ enneigé et arbres
    "https://images.unsplash.com/photo-1748075048085-ed1910c3a8cc",  # Forêt-Noire, Allemagne - paysage enneigé, ciel nuageux
]

# Massifs considérés comme "Alpes/Pyrénées" (valeurs exactes du champ 'massif' dans DATA/DOMAINES)
MASSIFS_ALPES_PYRENEES = {"Alpes du Nord", "Alpes du Sud", "Pyrénées"}

def pick_placeholder(name, massif=None, w=1200):
    """Sélection déterministe d'une URL placeholder Unsplash via hash MD5 du nom.
    Chaque station/domaine sans photo locale aura toujours le même placeholder.
    Le pool utilisé dépend du massif : Alpes/Pyrénées piochent dans les 9 photos
    d'origine, tous les autres massifs (Jura, Vosges, Massif Central, Corse...)
    piochent dans le pool de 11 photos dédié."""
    pool = PLACEHOLDER_URLS_ALPES_PYRENEES if massif in MASSIFS_ALPES_PYRENEES else PLACEHOLDER_URLS_AUTRES_MASSIFS
    idx = int(hashlib.md5(name.encode('utf-8')).hexdigest(), 16) % len(pool)
    return f"{pool[idx]}?w={w}&q=80"

NIV = {"debutant":"Débutant","intermediaire":"Intermédiaire","avance":"Avancé","expert":"Expert"}
AMB = {"luxe":"Luxe","festif":"Festif","famille":"Famille","nature":"Nature","village":"Village","avance":"Technique","soleil":"Ensoleillé"}
EQ  = {"snowpark":"Snowpark","garderie":"Garderie","restaurants":"Restaurants","telesiege":"Télésiège"}

# ══════════════════════════════════════════════════════════════════
# GRANDS DOMAINES SKIABLES RELIÉS — un domaine = plusieurs stations
# connectées par les remontées mécaniques, sous un forfait commun.
# Chiffres vérifiés (sites officiels, recoupés) — saison 2025-2026.
# 'stations' utilise les noms EXACTS du champ "name" dans DATA.
# 'km_propre' donne, quand connu, le kilométrage propre à CHAQUE
# station membre (par opposition à s['km'] qui peut encore, tant que
# les fiches n'ont pas été auditées une à une, contenir le chiffre du
# domaine entier — c'est précisément ce que ce dictionnaire corrige).
# ══════════════════════════════════════════════════════════════════
# Stations dont le chiffre "km de pistes" correspond à un domaine partagé avec
# une ou plusieurs autres stations déjà fichées sur le site. On conserve le chiffre
# officiel du domaine (c'est ce à quoi le forfait donne réellement accès), mais on
# l'explicite au visiteur pour qu'il ne croie pas à des domaines qui s'additionnent.
DOMAINE_PARTAGE = {
    "Val Thorens": "Val Thorens \u2013 Orelle",
    "Orelle": "Val Thorens \u2013 Orelle",
    "La Mongie": "Grand Tourmalet (Bar\u00e8ges \u2013 La Mongie)",
    "Bar\u00e8ges": "Grand Tourmalet (Bar\u00e8ges \u2013 La Mongie)",
    "Courchevel": "Vall\u00e9e de Courchevel (Courchevel \u2013 La Tania)",
    "La Tania": "Vall\u00e9e de Courchevel (Courchevel \u2013 La Tania)",
    "Morzine": "Morzine \u2013 Les Gets",
    "Les Gets": "Morzine \u2013 Les Gets",
    "Alpe d'Huez": "Alpe d'Huez Grand Domaine",
    "Auris-en-Oisans": "Alpe d'Huez Grand Domaine",
    "Les Menuires": "Les Menuires \u2013 Saint-Martin-de-Belleville",
    "Saint-Martin-de-Belleville": "Les Menuires \u2013 Saint-Martin-de-Belleville",
    "La Clusaz": "La Clusaz \u2013 Manigod",
    "Manigod": "La Clusaz \u2013 Manigod",
    "Ch\u00e2tel": "Espace Libert\u00e9 (Ch\u00e2tel \u2013 La Chapelle d'Abondance \u2013 Torgon \u2013 Morgins)",
    "La Chapelle d'Abondance": "Espace Libert\u00e9 (Ch\u00e2tel \u2013 La Chapelle d'Abondance \u2013 Torgon \u2013 Morgins)",
    "Vars": "For\u00eat Blanche (Vars \u2013 Risoul)",
    "Risoul": "For\u00eat Blanche (Vars \u2013 Risoul)",
    "Superd\u00e9voluy": "D\u00e9voluy (Superd\u00e9voluy \u2013 La Joue du Loup)",
    "La Joue du Loup": "D\u00e9voluy (Superd\u00e9voluy \u2013 La Joue du Loup)",
    "La Rosi\u00e8re": "Espace San Bernardo (La Rosi\u00e8re \u2013 La Thuile)",
    "La Thuile": "Espace San Bernardo (La Rosi\u00e8re \u2013 La Thuile)",
    "Les Houches": "Les Houches \u2013 Saint-Gervais",
    "Saint-Gervais": "Les Houches \u2013 Saint-Gervais",
    "Les Contamines-Montjoie": "Les Contamines \u2013 Hauteluce",
    "Hauteluce": "Les Saisies \u2013 Hauteluce",
    "Les Saisies": "Les Saisies \u2013 Hauteluce",
    "Les Carroz": "Grand Massif Villages (Les Carroz \u2013 Morillon \u2013 Samo\u00ebns \u2013 Sixt)",
    "Samo\u00ebns": "Grand Massif Villages (Les Carroz \u2013 Morillon \u2013 Samo\u00ebns \u2013 Sixt)",
    "Morillon": "Grand Massif Villages (Les Carroz \u2013 Morillon \u2013 Samo\u00ebns \u2013 Sixt)",
    "Sixt-Fer-\u00e0-Cheval": "Grand Massif Villages (Les Carroz \u2013 Morillon \u2013 Samo\u00ebns \u2013 Sixt)",
    "Les Arcs": "Les Arcs \u2013 Peisey-Vallandry",
    "Peisey-Vallandry": "Les Arcs \u2013 Peisey-Vallandry",
    "La Plagne": "Domaine de La Plagne",
    "Montchavin-Les Coches": "Domaine de La Plagne",
    "Champagny-en-Vanoise": "Domaine de La Plagne",
    "La Toussuire": "Les Sybelles",
    "Le Corbier": "Les Sybelles",
    "Saint-Sorlin-d'Arves": "Les Sybelles",
    "Saint-Jean-d'Arves": "Les Sybelles",
    "Les Botti\u00e8res": "Les Sybelles",
    "Saint-Colomban-des-Villards": "Les Sybelles",
    "Combloux": "Portes du Mont-Blanc (Combloux \u2013 Meg\u00e8ve Jaillet \u2013 La Giettaz \u2013 Cordon)",
    "La Giettaz": "Portes du Mont-Blanc (Combloux \u2013 Meg\u00e8ve Jaillet \u2013 La Giettaz \u2013 Cordon)",
    "Montriond": "Avoriaz \u2013 Montriond",
    "Avoriaz": "Avoriaz \u2013 Montriond",
    "Flumet": "Val d'Arly (Flumet \u2013 Notre-Dame-de-Bellecombe \u2013 Praz-sur-Arly \u2013 Crest-Voland)",
    "Notre-Dame-de-Bellecombe": "Val d'Arly (Flumet \u2013 Notre-Dame-de-Bellecombe \u2013 Praz-sur-Arly \u2013 Crest-Voland)",
    "Praz-sur-Arly": "Val d'Arly (Flumet \u2013 Notre-Dame-de-Bellecombe \u2013 Praz-sur-Arly \u2013 Crest-Voland)",
    "Crest-Voland": "Val d'Arly (Flumet \u2013 Notre-Dame-de-Bellecombe \u2013 Praz-sur-Arly \u2013 Crest-Voland)",
    "Pra-Loup": "Espace Lumi\u00e8re (Pra-Loup \u2013 Val d'Allos)",
    "Val d'Allos": "Espace Lumi\u00e8re (Pra-Loup \u2013 Val d'Allos)",
    "Villard-de-Lans": "Villard-de-Lans \u2013 Corren\u00e7on-en-Vercors",
    "Corren\u00e7on-en-Vercors": "Villard-de-Lans \u2013 Corren\u00e7on-en-Vercors",
    "Pas de la Casa": "Grandvalira",
    "Grau Roig": "Grandvalira",
    "Soldeu": "Grandvalira",
    "El Tarter": "Grandvalira",
    "Canillo": "Grandvalira",
    "Encamp": "Grandvalira",
    "Pal": "Pal Arinsal",
    "Arinsal": "Pal Arinsal",
    "Verbier": "Les 4 Vallées",
    "Nendaz": "Les 4 Vallées",
    "Veysonnaz": "Les 4 Vallées",
    "Thyon": "Les 4 Vallées",
    "La Tzoumaz": "Les 4 Vallées",
    "Villars-sur-Ollon": "Villars – Gryon – Les Diablerets",
    "Gryon": "Villars – Gryon – Les Diablerets",
    "Les Diablerets": "Villars – Gryon – Les Diablerets",
    "Grindelwald": "Grindelwald – Wengen",
    "Wengen": "Grindelwald – Wengen",
    "Adelboden": "Adelboden – Lenk",
    "Lenk": "Adelboden – Lenk",
    "Arosa": "Arosa Lenzerheide",
    "Lenzerheide": "Arosa Lenzerheide",
    "Laax": "Flims Laax Falera",
    "Flims": "Flims Laax Falera",
    "Falera": "Flims Laax Falera",
    "Davos": "Parsenn (Davos – Klosters)",
    "Klosters": "Parsenn (Davos – Klosters)",
    "Andermatt": "Andermatt – Sedrun",
    "Sedrun": "Andermatt – Sedrun",
    "Zermatt": "Matterhorn Ski Paradise (Zermatt – Cervinia)",
    "Breuil-Cervinia": "Matterhorn Ski Paradise (Zermatt – Cervinia)",
    "Valtournenche": "Matterhorn Ski Paradise (Zermatt – Cervinia)",
    "Champoluc": "Monterosa Ski",
    "Gressoney-La-Trinité": "Monterosa Ski",
    "Alagna Valsesia": "Monterosa Ski",
    "Prato Nevoso": "Mondolè Ski",
    "Artesina": "Mondolè Ski",
    "Frabosa Soprana": "Mondolè Ski",
    "Ponte di Legno": "Pontedilegno-Tonale",
    "Passo del Tonale": "Pontedilegno-Tonale",
    "Madonna di Campiglio": "Skiarea Campiglio",
    "Pinzolo": "Skiarea Campiglio",
    "Folgarida": "Skiarea Campiglio",
    "Marilleva": "Skiarea Campiglio",
    "Canazei": "Val di Fassa (Belvedere – Col Rodella – Ciampac – Buffaure)",
    "Campitello di Fassa": "Val di Fassa (Belvedere – Col Rodella – Ciampac – Buffaure)",
    "Pozza di Fassa": "Val di Fassa (Belvedere – Col Rodella – Ciampac – Buffaure)",
    "Ortisei": "Val Gardena",
    "Santa Cristina": "Val Gardena",
    "Selva di Val Gardena": "Val Gardena",
    "Corvara": "Alta Badia",
    "La Villa": "Alta Badia",
    "San Cassiano": "Alta Badia",
    "Brunico – Kronplatz": "Kronplatz",
    "San Vigilio di Marebbe": "Kronplatz",
    "Valdaora – Kronplatz": "Kronplatz",
    "Obereggen": "Latemar",
    "Pampeago": "Latemar",
    "Predazzo": "Latemar",
    "St. Anton am Arlberg": "Ski Arlberg",
    "St. Christoph": "Ski Arlberg",
    "Stuben": "Ski Arlberg",
    "Lech": "Ski Arlberg",
    "Zürs": "Ski Arlberg",
    "Warth-Schröcken": "Ski Arlberg",
    "Söll": "SkiWelt Wilder Kaiser – Brixental",
    "Ellmau": "SkiWelt Wilder Kaiser – Brixental",
    "Scheffau": "SkiWelt Wilder Kaiser – Brixental",
    "Going": "SkiWelt Wilder Kaiser – Brixental",
    "Brixen im Thale": "SkiWelt Wilder Kaiser – Brixental",
    "Westendorf": "SkiWelt Wilder Kaiser – Brixental",
    "Hopfgarten": "SkiWelt Wilder Kaiser – Brixental",
    "Ischgl": "Silvretta Arena (Ischgl – Samnaun)",
    "Samnaun": "Silvretta Arena (Ischgl – Samnaun)",
    "Kitzbühel": "KitzSki (Kitzbühel – Kirchberg)",
    "Kirchberg in Tirol": "KitzSki (Kitzbühel – Kirchberg)",
    "Serfaus": "Serfaus-Fiss-Ladis",
    "Fiss": "Serfaus-Fiss-Ladis",
    "Ladis": "Serfaus-Fiss-Ladis",
    "Zell am Ziller": "Zillertal Arena",
    "Gerlos": "Zillertal Arena",
    "Königsleiten": "Zillertal Arena",
    "Hochkrimml": "Zillertal Arena",
    "Mayrhofen": "Mayrhofen (Penken – Ahorn)",
    "Finkenberg": "Mayrhofen (Penken – Ahorn)",
    "Alpbach": "Ski Juwel Alpbachtal Wildschönau",
    "Wildschönau": "Ski Juwel Alpbachtal Wildschönau",
    "Kaltenbach": "Hochzillertal – Hochfügen",
    "Hochfügen": "Hochzillertal – Hochfügen",
    "Waidring": "Steinplatte – Winklmoosalm",
    "Reit im Winkl – Winklmoosalm": "Steinplatte – Winklmoosalm",
    "Schladming": "Schladming 4-Berge-Skischaukel",
    "Haus im Ennstal": "Schladming 4-Berge-Skischaukel",
    "Pichl – Reiteralm": "Schladming 4-Berge-Skischaukel",
    "Schruns": "Silvretta Montafon",
    "St. Gallenkirch": "Silvretta Montafon",
    "Gaschurn": "Silvretta Montafon",
    "Damüls": "Damüls – Mellau",
    "Mellau": "Damüls – Mellau",
    "Saalbach": "Skicircus Saalbach Hinterglemm Leogang Fieberbrunn",
    "Hinterglemm": "Skicircus Saalbach Hinterglemm Leogang Fieberbrunn",
    "Leogang": "Skicircus Saalbach Hinterglemm Leogang Fieberbrunn",
    "Fieberbrunn": "Skicircus Saalbach Hinterglemm Leogang Fieberbrunn",
    "Flachau": "Snow Space Salzburg",
    "Wagrain": "Snow Space Salzburg",
    "St. Johann-Alpendorf": "Snow Space Salzburg",
    "Maria Alm": "Hochkönig",
    "Dienten": "Hochkönig",
    "Mühlbach am Hochkönig": "Hochkönig",
    "Bad Gastein": "Schlossalm – Stubnerkogel (Bad Gastein – Bad Hofgastein)",
    "Bad Hofgastein": "Schlossalm – Stubnerkogel (Bad Gastein – Bad Hofgastein)",
    "Dorfgastein": "Dorfgastein – Großarl",
    "Großarl": "Dorfgastein – Großarl",
}

DOMAINES = {
    "portes-du-soleil": {
        "name": "Les Portes du Soleil", "massif": "Alpes du Nord",
        "pays": ["France", "Suisse"],
        "stations": ["Avoriaz","Morzine","Montriond","Les Gets","Saint-Jean-d'Aulps","Abondance","La Chapelle d'Abondance","Châtel"],
        "km_propre": {"Avoriaz":75,"Morzine":50,"Les Gets":120,
                       "Montriond":15,"Saint-Jean-d'Aulps":40,"Abondance":25},
        "remontees_propre": {"Avoriaz":34},
        "alt_max_propre": {"Avoriaz":2200},
        "km_total": 600, "remontees_total": 208, "forfait_domaine": 73,
        "alt_min": 930, "alt_max": 2466,
        "pistes": {"v":80,"b":173,"r":103,"n":44},
        "short": "Portes du Soleil",
        "desc": "Douze stations, deux pays, un seul forfait : les Portes du Soleil sont nées en 1964 d'une poignée de maires français et suisses qui ont eu l'idée un peu folle de relier leurs villages par-dessus la frontière. Le résultat tient de l'aire de jeu géante — on part d'Avoriaz le matin, on déjeune en Suisse, on rentre par Châtel le soir sans jamais déchausser. Le domaine est plus rural que ses voisins savoyards : beaucoup de pistes en forêt, des villages qui ont gardé leur clocher et leurs fermes, et le fameux Mur suisse à Chavanette pour ceux qui aiment se faire peur. Attention, tout n'est pas relié à 100 % skis aux pieds : quelques navettes complètent le maillage.",
    },
    "3-vallees": {
        "name": "Les 3 Vallées", "massif": "Alpes du Nord", "pays": ["France"],
        "stations": ["Courchevel","La Tania","Méribel","Brides-les-Bains","Saint-Martin-de-Belleville","Les Menuires","Val Thorens","Orelle"],
        "km_propre": {"Val Thorens":150,"Les Menuires":160,"Méribel":150,"Courchevel":150,"Saint-Martin-de-Belleville":40,"La Tania":25,"Orelle":35},
        "km_total": 600, "remontees_total": 156, "forfait_domaine": 84.2,
        "alt_min": 1100, "alt_max": 3230,
        "pistes": {"v":55,"b":178,"r":113,"n":54},
        "short": "Les 3 Vallées",
        "desc": "Le plus grand domaine skiable du monde, et ce n'est pas un slogan : 600 km de pistes qui s'enchaînent sans jamais reprendre la voiture, de Courchevel à Val Thorens en passant par Méribel et Les Menuires. Trois vallées à l'origine — Saint-Bon, Allues, Belleville — auxquelles s'est greffée Orelle côté Maurienne. C'est le royaume du ski d'altitude : Val Thorens culmine à 2300 m au village, la Cime Caron dépasse 3200 m, et la neige tient de novembre à mai. Chaque station a sa personnalité tranchée, du luxe assumé de Courchevel 1850 à l'esprit familial des Menuires. Prévoir plusieurs jours : personne ne fait le tour du domaine en une journée.",
    },
    "espace-killy": {
        "name": "Tignes – Val d'Isère", "massif": "Alpes du Nord", "pays": ["France"],
        "stations": ["Val d'Isère","Tignes"],
        "km_propre": {"Val d'Isère":150,"Tignes":150},
        "km_total": 300, "remontees_total": 71, "forfait_domaine": 78,
        "alt_min": 1550, "alt_max": 3456,
        "pistes": {"v":23,"b":67,"r":41,"n":29},
        "short": "Tignes – Val d'Isère",
        "desc": "Tignes et Val d'Isère, réunies depuis 1965 par le col de Fresse, forment un domaine skiable de 300 km, l'un des plus grands et des plus élevés des Alpes. C'est le domaine des puristes : altitude élevée du bas jusqu'en haut, glacier de la Grande Motte skiable jusqu'à 3456 m, enneigement quasi garanti d'octobre à mai. Les deux stations se complètent plus qu'elles ne se ressemblent : Val d'Isère a le charme d'un vrai village savoyard et une réputation de station chic, Tignes assume son architecture des années 60 et son ambiance sportive. Le hors-piste y est parmi les plus réputés d'Europe.",
    },
    "paradiski": {
        "name": "Paradiski", "massif": "Alpes du Nord", "pays": ["France"],
        "stations": ["La Plagne","Les Arcs","Peisey-Vallandry","Montchavin-Les Coches","Champagny-en-Vanoise"],
        "km_propre": {"La Plagne":225,"Les Arcs":200,"Peisey-Vallandry":200,"Montchavin-Les Coches":225,"Champagny-en-Vanoise":225},
        "remontees_propre": {"La Plagne":77,"Les Arcs":53,"Peisey-Vallandry":53,"Montchavin-Les Coches":77,"Champagny-en-Vanoise":77},
        "km_note": "Paradiski réunit deux domaines reliés par le Vanoise Express : <b>La Plagne</b> (225 km, avec Montchavin-Les Coches et Champagny-en-Vanoise) et <b>Les Arcs / Peisey-Vallandry</b> (200 km), soit <b>425 km</b> au total.",
        "km_total": 425, "remontees_total": 130, "forfait_domaine": 78,
        "alt_min": 1200, "alt_max": 3250,
        "pistes": {"v":19,"b":133,"r":77,"n":37},
        "short": "Paradiski",
        "desc": "La Plagne et Les Arcs se regardaient depuis toujours de part et d'autre de la vallée sans pouvoir se rejoindre. En 2003, le Vanoise Express a réglé le problème : deux cabines de 200 places qui traversent 1,8 km de vide en quatre minutes, l'un des plus grands téléphériques du monde. D'un coup, 425 km de pistes reliées. Les deux stations gardent des identités très différentes — La Plagne éclatée en dix villages de 1250 à 2100 m, Les Arcs alignées sur un versant en balcon face au Mont-Blanc. Peisey-Vallandry, au pied du téléphérique, est le trait d'union discret et boisé entre les deux.",
    },
    "grand-massif": {
        "name": "Le Grand Massif", "massif": "Alpes du Nord", "pays": ["France"],
        "stations": ["Flaine","Les Carroz","Morillon","Samoëns","Sixt-Fer-à-Cheval"],
        "km_propre": {"Flaine":140,"Samoëns":40,"Les Carroz":45,"Morillon":35,"Sixt-Fer-à-Cheval":15},
        "km_total": 265, "remontees_total": 62, "forfait_domaine": 63,
        "alt_min": 700, "alt_max": 2500,
        "pistes": {"v":24,"b":67,"r":46,"n":14},
        "short": "Grand Massif",
        "desc": "Cinq villages du Faucigny reliés autour du plateau des Grandes Platières, à deux pas de Genève. Flaine, station-manifeste construite dans les années 60 par les architectes Marcel Breuer et Éric Boissonnas avec ses immeubles en béton brut et ses sculptures de Picasso et Dubuffet en pleine montagne — on aime ou on déteste, mais c'est unique. En contrebas, Samoëns, Morillon, Les Carroz et Sixt ont gardé leurs chalets et leurs clochers. Le domaine offre l'une des plus longues pistes des Alpes, les Cascades : 14 km de descente depuis les Grandes Platières jusqu'à Sixt, avec vue sur le cirque du Fer-à-Cheval.",
    },
    "sybelles": {
        "name": "Les Sybelles", "massif": "Alpes du Nord", "pays": ["France"],
        "stations": ["La Toussuire","Le Corbier","Saint-Sorlin-d'Arves","Saint-Jean-d'Arves","Les Bottières","Saint-Colomban-des-Villards"],
        "km_propre": {"Le Corbier": 90, "Saint-Jean-d'Arves": 90, "Saint-Sorlin-d'Arves": 90, "La Toussuire": 55, "Les Bottières": 55, "Saint-Colomban-des-Villards": 45},
        "km_total": 310, "remontees_total": 61, "forfait_domaine": 60.5,
        "alt_min": 1100, "alt_max": 2620,
        "unifie": True,
        "pistes": {"v":55,"b":120,"r":78,"n":31},
        "short": "Les Sybelles",
        "desc": "Six stations de Maurienne qui ont fusionné leurs domaines en 2003 autour du sommet de l'Ouillon, créant d'un coup l'un des plus grands domaines de France. La Toussuire, Le Corbier, Saint-Sorlin-d'Arves, Saint-Jean-d'Arves, Les Bottières et Saint-Colomban partagent le même forfait et les mêmes pistes — impossible de dire où commence l'une et où finit l'autre. C'est un domaine très ensoleillé, dominé par la silhouette des Aiguilles d'Arves, avec une majorité de pistes bleues et rouges qui en font un terrain idéal pour progresser en famille. Les tarifs restent nettement plus doux que dans les grandes stations de Tarentaise.",
    },
    "espace-diamant": {
        "name": "Espace Diamant", "massif": "Alpes du Nord", "pays": ["France"],
        "stations": ["Les Saisies","Crest-Voland","Notre-Dame-de-Bellecombe","Flumet","Praz-sur-Arly","Hauteluce"],
        "km_propre": {"Les Saisies": 77, "Crest-Voland": 34, "Notre-Dame-de-Bellecombe": 90, "Flumet": 90, "Praz-sur-Arly": 90},
        "km_total": 200, "remontees_total": 81, "forfait_domaine": 52,
        "alt_min": 910, "alt_max": 2069,
        "unifie": True,
        "pistes": {"v":40,"b":92,"r":60,"n":16},
        "short": "Espace Diamant",
        "desc": "Le plus jeune des grands domaines français, né en 2005 de l'alliance entre le Beaufortain et le Val d'Arly. Les Saisies, Crest-Voland, Notre-Dame-de-Bellecombe, Flumet, Praz-sur-Arly et Hauteluce partagent 192 km de pistes entre 910 et 2069 m. C'est un domaine d'altitude modeste mais réputé pour son enneigement : Les Saisies captent les perturbations venues de l'ouest et affichent régulièrement des cumuls parmi les meilleurs des Alpes du Nord. L'ambiance est résolument village et famille, loin des stations-usines, avec de larges pistes en forêt d'épicéas et une vue permanente sur le Mont-Blanc.",
    },
    "evasion-mont-blanc": {
        "name": "Évasion Mont-Blanc", "massif": "Alpes du Nord", "pays": ["France"],
        "stations": ["Megève","Saint-Gervais","Combloux","La Giettaz","Les Contamines-Montjoie"],
        "km_propre": {"Megève":230,"Saint-Gervais":45,"Les Contamines-Montjoie":120,"Combloux":60,"La Giettaz":20},
        "km_total": 445, "remontees_total": 107, "forfait_domaine": 65,
        "alt_min": 850, "alt_max": 2353,
        "pistes": {"v":39,"b":87,"r":76,"n":28},
        "short": "Évasion Mont-Blanc",
        "desc": "Megève, Saint-Gervais, Combloux, La Giettaz et Les Contamines-Montjoie, réunies au pied du toit de l'Europe. Megève, inventée dans les années 20 par la baronne de Rothschild qui voulait un Saint-Moritz français, reste la station de l'élégance à la française : village médiéval, calèches, tables étoilées. Le ski y est plutôt doux, sur de longues pistes en forêt à l'exposition généreuse. Attention à une subtilité : sur les 445 km annoncés par le forfait, 263 km seulement sont réellement reliés par remontées — Les Contamines et Cordon nécessitent un transfert. Le panorama sur le Mont-Blanc, lui, est constant.",
    },
    "espace-san-bernardo": {
        "name": "Espace San Bernardo", "massif": "Alpes du Nord",
        "pays": ["France", "Italie"],
        "stations": ["La Rosière"],
        "km_propre": {"La Rosière": 65},
        "km_total": 154, "remontees_total": 38, "forfait_domaine": 59,
        "alt_min": 1190, "alt_max": 2800,
        "pistes": {"v":8,"b":25,"r":35,"n":15},
        "unifie": True,
        "short": "Espace San Bernardo",
        "desc": "La Rosière côté français, La Thuile côté italien, reliées par le col du Petit-Saint-Bernard — le même que franchissait Hannibal avec ses éléphants, dit la légende. C'est le seul domaine international des Alpes du Nord, et l'un des rares endroits où l'on peut déjeuner d'une assiette de pâtes en Vallée d'Aoste avant de rentrer skier en Savoie l'après-midi. La Rosière, à 1 850 m, est exposée plein sud, face au massif du Mont-Blanc, avec un ensoleillement généreux tout au long de la journée ; La Thuile est plus ombragée et plus raide, avec la fameuse piste Franco Berthod qui accueille la Coupe du monde féminine. Vent au col : la liaison ferme parfois.",
    },
    "galibier-thabor": {
        "name": "Galibier-Thabor", "massif": "Alpes du Nord", "pays": ["France"],
        "stations": ["Valloire","Valmeinier"],
        "km_propre": {},
        "km_total": 160, "remontees_total": 29, "forfait_domaine": 54.9,
        "alt_min": 1430, "alt_max": 2750,
        "unifie": True,
        "pistes": {"v":26,"b":60,"r":54,"n":18},
        "short": "Galibier-Thabor",
        "desc": "Valloire et Valmeinier, deux villages de Maurienne blottis sous le col du Galibier, partagent 160 km de pistes réparties sur cinq versants depuis 2007. Valloire a gardé son âme de village-rue avec son église baroque du XVIIe et son ambiance authentique ; Valmeinier, plus récente, s'étage entre un vieux village à 1500 m et une station à 1800 m. Le domaine grimpe jusqu'à 2750 m et 70 % des pistes sont au-dessus de 2000 m, ce qui assure un enneigement solide de décembre à avril. C'est aussi le terrain de jeu des cyclistes l'été, avec le Galibier et le Télégraphe à portée de guidon.",
    },
    "alpe-dhuez-grand-domaine": {
        "name": "Alpe d'Huez Grand Domaine Ski", "massif": "Alpes du Nord", "pays": ["France"],
        "stations": ["Alpe d'Huez","Auris-en-Oisans"],
        "km_propre": {"Alpe d'Huez":140,"Auris-en-Oisans":45},
        "autres_secteurs": "Oz-en-Oisans, Vaujany et Villard-Reculas",
        "km_total": 250, "remontees_total": 67, "forfait_domaine": 68,
        "alt_min": 1130, "alt_max": 3330,
        "pistes": {"v":16,"b":68,"r":82,"n":22},
        "short": "Alpe d'Huez",
        "desc": "L'Alpe d'Huez se surnomme l'Île au Soleil, et elle ne ment pas : 300 jours d'ensoleillement par an sur un plateau exposé plein sud, à 1860 m. Le domaine grimpe jusqu'au Pic Blanc à 3330 m, d'où part la Sarenne — 16 km de descente, la plus longue piste noire d'Europe, qui rejoint le fond de la vallée dans un décor de gorges sauvages. Autour de la station-mère gravitent Auris, Oz, Vaujany et Villard-Reculas, villages plus tranquilles et souvent moins chers, tous reliés. Les 21 virages de la montée mythique du Tour de France sont juste en dessous.",
    },
    "serre-chevalier-vallee": {
        "name": "Serre Chevalier Vallée", "massif": "Alpes du Sud", "pays": ["France"],
        "stations": ["Serre Chevalier"],
        "km_propre": {},
        "km_total": 250, "remontees_total": 58, "forfait_domaine": 68,
        "alt_min": 1200, "alt_max": 2830,
        "unifie": True,
        "short": "Serre Chevalier",
        "desc": "Quatre villages étirés sur 13 km entre Briançon et Le Monêtier-les-Bains, formant le plus grand domaine des Alpes du Sud. Serre Chevalier joue une carte rare : le climat sec et ensoleillé du Sud combiné à une altitude sérieuse — 2830 m au pic de l'Yret — et à des pistes largement tracées en forêt de mélèzes, ce qui sauve les journées de mauvaise visibilité. Briançon, ville la plus haute de France et fortifications Vauban classées à l'UNESCO, ajoute une dimension patrimoniale rare en station. Le Monêtier, à l'autre bout, a ses bains d'eau chaude naturelle pour finir la journée.",
    },
    "voie-lactee": {
        "name": "La Voie Lactée (Via Lattea)", "massif": "Alpes du Sud",
        "pays": ["France", "Italie"],
        "stations": ["Montgenèvre"],
        "km_propre": {"Montgenèvre": 95},
        "km_total": 400, "remontees_total": 70, "forfait_domaine": 66,
        "alt_min": 1380, "alt_max": 2823,
        "unifie": True,
        "short": "La Voie Lactée",
        "desc": "Montgenèvre est la seule station française de la Via Lattea, immense domaine transfrontalier qui s'étend côté italien jusqu'à Sestrières, Sauze d'Oulx et Sansicario — 400 km de pistes au total. Fondée en 1907, Montgenèvre est l'une des toutes premières stations de ski de France, installée sur un col à 1860 m qui garantit un enneigement précoce. L'ambiance est franchement méridionale, avec le soleil du Briançonnais et la proximité de l'Italie qui se sent partout, du menu des refuges à l'accent des remontées. Les 95 km propres à Montgenèvre suffisent largement pour une semaine ; le reste est du bonus.",
    },
    "foret-blanche": {
        "name": "La Forêt Blanche", "massif": "Alpes du Sud", "pays": ["France"],
        "stations": ["Vars","Risoul"],
        "km_propre": {},
        "km_total": 185, "remontees_total": 36, "forfait_domaine": 58,
        "alt_min": 1650, "alt_max": 2750,
        "unifie": True,
        "pistes": {"v":26,"b":66,"r":52,"n":16},
        "short": "La Forêt Blanche",
        "desc": "Vars et Risoul se partagent 185 km de pistes de part et d'autre du col de Valbelle, dans un décor de forêts de mélèzes clairsemées typiques des Alpes du Sud. C'est le deuxième domaine de la région, et l'un des plus hauts : 83 % des pistes sont au-dessus de 2000 m, ce qui compense la latitude méridionale et assure une neige de qualité. Vars est réputée pour son Kilomètre Lancé, piste de vitesse où sont tombés plusieurs records du monde à plus de 250 km/h. Risoul, station piétonne des années 70, cultive un esprit plus familial et intime. Le soleil, lui, est partout : plus de 300 jours par an.",
    },
    "grand-tourmalet": {
        "name": "Grand Tourmalet – Pic du Midi", "massif": "Pyrénées", "pays": ["France"],
        "stations": ["La Mongie","Barèges"],
        "km_propre": {},
        "km_total": 100, "remontees_total": 28, "forfait_domaine": 55,
        "alt_min": 1250, "alt_max": 2500,
        "short": "Grand Tourmalet",
        "desc": "Le plus grand domaine des Pyrénées françaises, réparti sur les deux versants du col du Tourmalet — Barèges d'un côté, La Mongie de l'autre. Barèges est un village thermal historique dont les eaux soignaient déjà les soldats de Louis XIV ; La Mongie, construite dans les années 60, offre un accès direct aux pistes et au Pic du Midi. Ce dernier est l'attraction unique du domaine : téléphérique jusqu'à 2877 m, observatoire astronomique centenaire, et une descente hors-piste de 1700 m de dénivelé pour skieurs aguerris. Le Tourmalet est aussi le col le plus emprunté de l'histoire du Tour de France.",
    },
    "grand-domaine-valmorel": {
        "name": "Le Grand Domaine", "massif": "Alpes du Nord", "pays": ["France"],
        "stations": ["Valmorel","Saint-François-Longchamp"],
        "km_propre": {"Valmorel": 95, "Saint-François-Longchamp": 70},
        "km_total": 165, "remontees_total": 47, "forfait_domaine": 60,
        "alt_min": 1200, "alt_max": 2550,
        "unifie": True,
        "short": "Le Grand Domaine",
        "pistes": {"v":20,"b":40,"r":32,"n":9},
        "desc": "Valmorel et Saint-François-Longchamp se rejoignent par le col de la Madeleine, formant 165 km de pistes entre Tarentaise et Maurienne. Valmorel est un cas à part dans les Alpes : construite en 1976, elle a délibérément refusé le béton pour un village entièrement piéton en bois et lauzes, avec des façades peintes et une rue centrale commerçante — un pari architectural qui a plutôt bien vieilli. Saint-François-Longchamp, côté Maurienne, est plus ensoleillée et plus discrète. Le domaine est particulièrement adapté aux familles et aux skieurs intermédiaires, avec une majorité de pistes bleues et un excellent rapport qualité-prix.",
    },
    "le-devoluy": {
        "name": "Le Dévoluy", "massif": "Alpes du Sud", "pays": ["France"],
        "stations": ["Superdévoluy","La Joue du Loup"],
        "km_propre": {},
        "km_total": 100, "remontees_total": 22, "forfait_domaine": 46,
        "alt_min": 1500, "alt_max": 2500,
        "unifie": True,
        "pistes": {"v":8,"b":28,"r":12,"n":5},
        "short": "Le Dévoluy",
        "desc": "Superdévoluy et La Joue du Loup partagent 100 km de pistes dans le massif du Dévoluy, entre Vercors et Alpes du Sud — un cirque calcaire sauvage et minéral qui ne ressemble à rien d'autre dans les Alpes. Le domaine culmine à 2500 m et bénéficie d'un enneigement souvent supérieur à ce que sa latitude laisserait imaginer, grâce aux perturbations qui viennent buter contre les falaises. Superdévoluy assume son architecture de béton des années 60 ; La Joue du Loup, construite vingt ans plus tard en bois et pierre, est nettement plus séduisante. Les tarifs restent parmi les plus doux des Alpes pour un domaine de cette taille.",
    },
    "espace-lumiere": {
        "name": "Espace Lumière", "massif": "Alpes du Sud", "pays": ["France"],
        "stations": ["Pra-Loup","Val d'Allos"],
        "km_propre": {},
        "unifie": True,
        "km_total": 180, "remontees_total": 37, "forfait_domaine": 51,
        "alt_min": 1500, "alt_max": 2600,
        "pistes": {"v":26,"b":80,"r":56,"n":12},
        "short": "Espace Lumière",
        "desc": "Pra-Loup et Val d'Allos La Foux sont reliées depuis 1972 au-dessus de la vallée de l'Ubaye, formant l'un des plus vastes domaines des Alpes du Sud avec 180 km de pistes. Pra-Loup a été fondée par Honoré Bonnet, entraîneur de l'équipe de France championne aux JO de 1968, qui voulait un terrain d'entraînement au soleil : le résultat est un domaine varié, largement boisé de mélèzes, avec un dénivelé confortable. Val d'Allos, de l'autre côté du col de l'Encombrette, ouvre sur le Parc national du Mercantour. Le climat est celui du Sud : sec, lumineux, et généreux en journées bleues.",
    },
    "grand-sancy": {
        "name": "Le Grand Sancy", "massif": "Massif Central", "pays": ["France"],
        "stations": ["Super Besse","Le Mont Dore"],
        "km_propre": {"Super Besse": 43, "Le Mont Dore": 41},
        "km_total": 84, "remontees_total": 35, "forfait_domaine": 43.5,
        "alt_min": 1050, "alt_max": 1850,
        "pistes": {"v":13,"b":22,"r":16,"n":4},
        "short": "Le Grand Sancy",
        "desc": "Super-Besse et Le Mont-Dore encadrent le puy de Sancy, point culminant du Massif central à 1885 m — un ancien volcan dont la silhouette domine toute l'Auvergne. Les deux stations totalisent 84 km de pistes et sont théoriquement reliées par les crêtes, mais attention : cette liaison n'est ouverte que lorsque l'enneigement le permet, ce qui est loin d'être systématique. Le Mont-Dore est une ville thermale du XIXe au charme désuet, avec son établissement thermal néo-byzantin ; Super-Besse, plus haute et plus moderne, est mieux enneigée. C'est le plus grand domaine du Massif central, et de loin le plus dépaysant volcanologiquement parlant.",
        "conditionnel": True,
    },
    "alp-2500": {
        "name": "Alp 2500 (La Molina – Masella)", "massif": "Pyrénées", "pays": ["Espagne"],
        "stations": ["La Molina","Masella"],
        "km_propre": {"La Molina": 71, "Masella": 74},
        "km_total": 145, "remontees_total": 33, "forfait_domaine": 60,
        "alt_min": 1600, "alt_max": 2537,
        "pistes": {"v":29,"b":55,"r":54,"n":16},
        "short": "Alp 2500",
        "desc": "La Molina et Masella se partagent la Tosa d'Alp, en Cerdagne catalane, et forment ensemble Alp 2500, 145 km de pistes entre 1600 et 2537 m. La Molina est la doyenne des stations espagnoles — son premier téléski commercial date de 1943 — et possède même sa gare sur la ligne de Puigcerdà, à deux heures de Barcelone. Masella, sur le versant nord, déroule la plupart de ses pistes entre les pins à crochets et propose le plus grand domaine de ski nocturne des Pyrénées. Le sommet de la Tosa fait la jonction entre les deux stations, skis aux pieds.",
    },
    "grandvalira": {
        "name": "Grandvalira", "massif": "Pyrénées", "pays": ["Andorre"],
        "stations": ["Pas de la Casa", "Grau Roig", "Soldeu", "El Tarter", "Canillo", "Encamp"],
        "km_propre": {},
        "km_total": 215, "remontees_total": 74, "forfait_domaine": 69,
        "alt_min": 1710, "alt_max": 2640,
        "unifie": True,
        "pistes": {"v": 23, "b": 53, "r": 46, "n": 20},
        "short": "Grandvalira",
        "desc": "Grandvalira est le plus grand domaine skiable des Pyrénées : 215 km de pistes entre 1710 et 2640 m, qui relient d'est en ouest Pas de la Casa, à la frontière française, Grau Roig, Soldeu et El Tarter, tandis que Canillo et Encamp y accèdent par télécabine depuis la vallée. Le domaine a accueilli les finales de la Coupe du monde de ski alpin en 2019 sur la piste de l'Avet, à Soldeu. Chaque secteur a sa personnalité, du Pas de la Casa festif et technique à El Tarter plus familial, et l'Andorre y ajoute ses atouts : hébergements nombreux et boutiques détaxées.",
    },
    "pal-arinsal": {
        "name": "Pal Arinsal", "massif": "Pyrénées", "pays": ["Andorre"],
        "stations": ["Pal", "Arinsal"],
        "km_propre": {},
        "km_total": 63, "remontees_total": 27, "forfait_domaine": 52,
        "alt_min": 1550, "alt_max": 2560,
        "unifie": True,
        "pistes": {"v": 7, "b": 19, "r": 17, "n": 4},
        "short": "Pal Arinsal",
        "desc": "Pal et Arinsal, dans la paroisse de La Massana, forment un domaine de 63 km relié par un téléphérique. Pal, boisé, est le terrain idéal des familles et des débutants, avec ses pistes en forêt et la zone de La Caubella. Arinsal, au-dessus de la limite des arbres, concentre les pentes les plus raides jusqu'au Pic de Cubil, à 2560 m. Les deux villages sont accessibles par télécabine depuis le fond de vallée.",
    },
    "4-vallees": {
        "name": "Les 4 Vallées", "massif": "Alpes du Nord", "pays": ["Suisse"],
        "stations": ["Verbier", "Nendaz", "Veysonnaz", "Thyon", "La Tzoumaz"],
        "km_propre": {},
        "km_total": 412, "remontees_total": 68, "forfait_domaine": 102,
        "alt_min": 1350, "alt_max": 3330,
        "unifie": True,
        "pistes": {"v": 0, "b": 26, "r": 49, "n": 25, "pct": 1},
        "short": "4 Vallées",
        "desc": "Les 4 Vallées forment le plus grand domaine skiable entièrement suisse : 412 km de pistes reliant Verbier, La Tzoumaz, Nendaz, Veysonnaz et Thyon, entre 1350 et 3330 m. Le Mont-Fort, point culminant, ouvre des descentes de près de 2000 m de dénivelé et des pentes hors-piste qui ont fait la réputation mondiale de Verbier. Chaque station a son caractère, du Verbier chic et festif aux villages plus calmes de La Tzoumaz et Veysonnaz. La répartition des pistes est donnée en pourcentage des kilomètres par difficulté.",
    },
    "villars-gryon-diablerets": {
        "name": "Villars – Gryon – Les Diablerets", "massif": "Alpes du Nord", "pays": ["Suisse"],
        "stations": ["Villars-sur-Ollon", "Gryon", "Les Diablerets"],
        "km_propre": {},
        "km_total": 87, "remontees_total": 30, "forfait_domaine": 82,
        "alt_min": 1224, "alt_max": 2120,
        "unifie": True,
        "pistes": {"v": 0, "b": 76, "r": 21, "n": 3, "pct": 1},
        "short": "Villars-Gryon-Diablerets",
        "desc": "Villars, Gryon et Les Diablerets forment le principal domaine des Alpes vaudoises, entre 1224 et 2120 m. Villars et Gryon partagent le secteur de Bretaye, que l'on rejoint en train à crémaillère depuis Villars, tandis que Les Diablerets s'ouvrent sur le massif du même nom, à deux pas du col du Pillon et de Glacier 3000. Le domaine, majoritairement bleu, convient particulièrement aux familles et aux skieurs de niveau moyen. La répartition des pistes est donnée en pourcentage des kilomètres par difficulté.",
    },
    "grindelwald-wengen": {
        "name": "Grindelwald – Wengen", "massif": "Alpes du Nord", "pays": ["Suisse"],
        "stations": ["Grindelwald", "Wengen"],
        "km_propre": {},
        "km_total": 102, "remontees_total": 23, "forfait_domaine": 90,
        "alt_min": 944, "alt_max": 2400,
        "unifie": True,
        "pistes": {"v": 0, "b": 33, "r": 54, "n": 13, "pct": 1},
        "short": "Grindelwald-Wengen",
        "desc": "Grindelwald et Wengen se partagent le domaine de la Kleine Scheidegg et du Männlichen, 101 km de pistes au pied de l'Eiger, du Mönch et de la Jungfrau. Grindelwald y accède par l'Eiger Express, Wengen, village sans voitures, par le train à crémaillère. C'est sur ce domaine que se court chaque janvier la descente de Coupe du monde du Lauberhorn. La répartition des pistes est donnée en pourcentage des kilomètres par difficulté.",
    },
    "adelboden-lenk": {
        "name": "Adelboden – Lenk", "massif": "Alpes du Nord", "pays": ["Suisse"],
        "stations": ["Adelboden", "Lenk"],
        "km_propre": {},
        "km_total": 86, "remontees_total": 22, "forfait_domaine": 76,
        "alt_min": 1068, "alt_max": 2200,
        "unifie": True,
        "pistes": {"v": 0, "b": 53, "r": 40, "n": 7, "pct": 1},
        "short": "Adelboden-Lenk",
        "desc": "Adelboden et Lenk sont reliés par le col du Hahnenmoos et forment un domaine de 86 km dans l'Oberland bernois. Adelboden accueille chaque année le slalom géant de Coupe du monde du Chuenisbärgli. Le domaine, majoritairement bleu, se prête bien aux familles. Le prix de la journée étant dynamique, celui indiqué est une estimation. La répartition des pistes est donnée en pourcentage des kilomètres par difficulté.",
    },
    "arosa-lenzerheide": {
        "name": "Arosa Lenzerheide", "massif": "Alpes du Nord", "pays": ["Suisse"],
        "stations": ["Arosa", "Lenzerheide"],
        "km_propre": {},
        "km_total": 225, "remontees_total": 43, "forfait_domaine": 97,
        "alt_min": 1229, "alt_max": 2865,
        "unifie": True,
        "pistes": {"v": 0, "b": 49, "r": 39, "n": 12, "pct": 1},
        "short": "Arosa Lenzerheide",
        "desc": "Arosa et Lenzerheide sont reliées depuis 2014 par un téléphérique au-dessus de l'Urdental, formant l'un des plus grands domaines de Suisse : 225 km de pistes entre 1229 et 2865 m. Arosa, au fond du Schanfigg, et Lenzerheide, sur son plateau lacustre, offrent deux ambiances complémentaires. La répartition des pistes est donnée en pourcentage des kilomètres par difficulté.",
    },
    "flims-laax-falera": {
        "name": "Flims Laax Falera", "massif": "Alpes du Nord", "pays": ["Suisse"],
        "stations": ["Laax", "Flims", "Falera"],
        "km_propre": {},
        "km_total": 176, "remontees_total": 29, "forfait_domaine": 92,
        "alt_min": 1100, "alt_max": 3018,
        "unifie": True,
        "pistes": {"v": 0, "b": 48, "r": 43, "n": 9, "pct": 1},
        "short": "Flims Laax Falera",
        "desc": "Flims, Laax et Falera partagent un domaine de 176 km en Surselva, qui monte jusqu'au glacier du Vorab à 3018 m. Laax est une référence mondiale du freestyle. Le prix de la journée étant dynamique, celui indiqué est une estimation. La répartition des pistes est donnée en pourcentage des kilomètres par difficulté.",
    },
    "parsenn-davos-klosters": {
        "name": "Parsenn (Davos – Klosters)", "massif": "Alpes du Nord", "pays": ["Suisse"],
        "stations": ["Davos", "Klosters"],
        "km_propre": {},
        "km_total": 95.5, "remontees_total": 18, "forfait_domaine": 95,
        "alt_min": 810, "alt_max": 2844,
        "unifie": True,
        "pistes": {"v": 0, "b": 18, "r": 63, "n": 19, "pct": 1},
        "short": "Parsenn",
        "desc": "La Parsenn relie Davos et Klosters et offre des descentes parmi les plus longues de Suisse, jusqu'à 2000 m de dénivelé vers les vallées. C'est le plus grand des domaines de la région, qui en compte plusieurs autres non reliés. La répartition des pistes est donnée en pourcentage des kilomètres par difficulté.",
    },
    "andermatt-sedrun": {
        "name": "Andermatt – Sedrun", "massif": "Alpes du Nord", "pays": ["Suisse"],
        "stations": ["Andermatt", "Sedrun"],
        "km_propre": {},
        "km_total": 70, "remontees_total": 13, "forfait_domaine": 100,
        "alt_min": 1444, "alt_max": 2600,
        "unifie": True,
        "pistes": {"v": 0, "b": 26, "r": 57, "n": 17, "pct": 1},
        "short": "Andermatt-Sedrun",
        "desc": "Andermatt, dans le canton d'Uri, et Sedrun, dans les Grisons, sont reliées par le col de l'Oberalp. Le Gemsstock, juste au-dessus d'Andermatt et réputé pour le hors-piste, forme un domaine séparé, avec sa propre fiche. La répartition des pistes est donnée en pourcentage des kilomètres par difficulté.",
    },
    "matterhorn-ski-paradise": {
        "name": "Matterhorn Ski Paradise (Zermatt – Cervinia)", "massif": "Alpes du Nord", "pays": ["Suisse", "Italie"],
        "stations": ["Zermatt", "Breuil-Cervinia", "Valtournenche"],
        "km_propre": {},
        "km_total": 322, "remontees_total": 51, "forfait_domaine": 133,
        "alt_min": 1524, "alt_max": 3899,
        "unifie": True,
        "pistes": {"v": 0, "b": 23, "r": 68, "n": 9, "pct": 1},
        "short": "Matterhorn Ski Paradise",
        "desc": "Le Matterhorn Ski Paradise relie Zermatt, en Suisse, à Breuil-Cervinia et Valtournenche, en Italie, par le glacier du Plateau Rosa. Ses 322 km de pistes montent jusqu'à 3899 m au Petit Cervin, et le glacier permet de skier toute l'année. La répartition des pistes est donnée en pourcentage des kilomètres par difficulté.",
    },
    "monterosa-ski": {
        "name": "Monterosa Ski", "massif": "Alpes du Nord", "pays": ["Italie"],
        "stations": ["Champoluc", "Gressoney-La-Trinité", "Alagna Valsesia"],
        "km_propre": {},
        "km_total": 132, "remontees_total": 21, "forfait_domaine": 71,
        "alt_min": 1212, "alt_max": 3275,
        "unifie": True,
        "pistes": {"v": 0, "b": 22, "r": 67, "n": 11, "pct": 1},
        "short": "Monterosa Ski",
        "desc": "Monterosa Ski relie trois vallées au pied du Mont Rose : le Val d'Ayas (Champoluc), la vallée du Lys (Gressoney) et la Valsesia (Alagna). Ses 132 km de pistes, jusqu'à 3275 m, sont surtout rouges, et le domaine est l'une des références européennes du freeride. La répartition des pistes est donnée en pourcentage des kilomètres par difficulté.",
    },
    "mondole-ski": {
        "name": "Mondolè Ski", "massif": "Alpes du Sud", "pays": ["Italie"],
        "stations": ["Prato Nevoso", "Artesina", "Frabosa Soprana"],
        "km_propre": {},
        "km_total": 105.3, "remontees_total": 24, "forfait_domaine": 60,
        "alt_min": 807, "alt_max": 2085,
        "unifie": True,
        "pistes": {"v": 0, "b": 41, "r": 48, "n": 11, "pct": 1},
        "short": "Mondolè Ski",
        "desc": "Mondolè Ski relie Prato Nevoso, Artesina et Frabosa Soprana dans les Alpes ligures, au sud de Cuneo. Ses 105 km de pistes sont à moins de deux heures de la Riviera ligure et de Nice. La répartition des pistes est donnée en pourcentage des kilomètres par difficulté.",
    },
    "pontedilegno-tonale": {
        "name": "Pontedilegno-Tonale", "massif": "Alpes du Nord", "pays": ["Italie"],
        "stations": ["Ponte di Legno", "Passo del Tonale"],
        "km_propre": {},
        "km_total": 100, "remontees_total": 29, "forfait_domaine": 66,
        "alt_min": 1121, "alt_max": 3000,
        "unifie": True,
        "pistes": {"v": 0, "b": 24, "r": 60, "n": 16, "pct": 1},
        "short": "Pontedilegno-Tonale",
        "desc": "Le domaine Pontedilegno-Tonale relie le village lombard de Ponte di Legno au col du Tonale, dans le Trentin, et monte jusqu'au glacier du Presena à 3000 m. Ses 100 km de pistes, surtout rouges, bénéficient d'un enneigement fiable grâce à l'altitude. La répartition des pistes est donnée en pourcentage des kilomètres par difficulté.",
    },
    "skiarea-campiglio": {
        "name": "Skiarea Campiglio", "massif": "Alpes du Nord", "pays": ["Italie"],
        "stations": ["Madonna di Campiglio", "Pinzolo", "Folgarida", "Marilleva"],
        "km_propre": {},
        "km_total": 155, "remontees_total": 58, "forfait_domaine": 89,
        "alt_min": 852, "alt_max": 2504,
        "unifie": True,
        "pistes": {"v": 0, "b": 32, "r": 46, "n": 22, "pct": 1},
        "short": "Skiarea Campiglio",
        "desc": "La Skiarea Campiglio relie Madonna di Campiglio, Pinzolo, Folgarida et Marilleva au cœur des Dolomites de Brenta : 155 km de pistes, le plus grand domaine du Trentin. Madonna di Campiglio y accueille chaque hiver le slalom nocturne de Coupe du monde de la 3Tre. La répartition des pistes est donnée en pourcentage des kilomètres par difficulté.",
    },
    "val-di-fassa": {
        "name": "Val di Fassa (Belvedere – Col Rodella – Ciampac – Buffaure)", "massif": "Alpes du Nord", "pays": ["Italie"],
        "stations": ["Canazei", "Campitello di Fassa", "Pozza di Fassa"],
        "km_propre": {},
        "km_total": 55.2, "remontees_total": 35, "forfait_domaine": 79,
        "alt_min": 1320, "alt_max": 2485,
        "unifie": True,
        "pistes": {"v": 0, "b": 13, "r": 74, "n": 13, "pct": 1},
        "short": "Val di Fassa",
        "desc": "Canazei, Campitello et Pozza di Fassa partagent les secteurs du Belvedere, du Col Rodella, du Ciampac et du Buffaure, au pied de la Marmolada et du Sassolungo. Canazei et Campitello donnent accès au Sella Ronda, circuit à skis autour du massif du Sella, avec le forfait Dolomiti Superski. La répartition des pistes est donnée en pourcentage des kilomètres par difficulté.",
    },
    "val-gardena": {
        "name": "Val Gardena", "massif": "Alpes du Nord", "pays": ["Italie"],
        "stations": ["Ortisei", "Santa Cristina", "Selva di Val Gardena"],
        "km_propre": {},
        "km_total": 181, "remontees_total": 78, "forfait_domaine": 83,
        "alt_min": 1236, "alt_max": 2518,
        "unifie": True,
        "pistes": {"v": 0, "b": 29, "r": 60, "n": 11, "pct": 1},
        "short": "Val Gardena",
        "desc": "Le Val Gardena relie Ortisei, Santa Cristina et Selva sur 181 km de pistes, au pied du Sassolungo et du Sella. La Saslong y accueille chaque décembre la descente de Coupe du monde, et le Sella Ronda part de Selva. Le prix de la journée n'étant pas publié par la source, celui indiqué est une estimation. La répartition des pistes est donnée en pourcentage des kilomètres par difficulté.",
    },
    "alta-badia": {
        "name": "Alta Badia", "massif": "Alpes du Nord", "pays": ["Italie"],
        "stations": ["Corvara", "La Villa", "San Cassiano"],
        "km_propre": {},
        "km_total": 130, "remontees_total": 53, "forfait_domaine": 83,
        "alt_min": 1324, "alt_max": 2778,
        "unifie": True,
        "pistes": {"v": 0, "b": 57, "r": 36, "n": 7, "pct": 1},
        "short": "Alta Badia",
        "desc": "Alta Badia relie Corvara, La Villa et San Cassiano dans une vallée ladine réputée pour sa gastronomie. Ses 130 km, surtout faciles, comprennent aussi la Gran Risa, théâtre du slalom géant de Coupe du monde, et un accès au Sella Ronda. La répartition des pistes est donnée en pourcentage des kilomètres par difficulté.",
    },
    "kronplatz": {
        "name": "Kronplatz", "massif": "Alpes du Nord", "pays": ["Italie"],
        "stations": ["Brunico – Kronplatz", "San Vigilio di Marebbe", "Valdaora – Kronplatz"],
        "km_propre": {},
        "km_total": 125, "remontees_total": 32, "forfait_domaine": 83,
        "alt_min": 973, "alt_max": 2275,
        "unifie": True,
        "pistes": {"v": 0, "b": 48, "r": 29, "n": 23, "pct": 1},
        "short": "Kronplatz",
        "desc": "Le Kronplatz est une montagne au sommet arrondi desservie de tous côtés depuis Brunico, San Vigilio et Valdaora. Ses 125 km mêlent pistes faciles et noires parmi les plus raides des Dolomites. La répartition des pistes est donnée en pourcentage des kilomètres par difficulté.",
    },
    "latemar": {
        "name": "Latemar", "massif": "Alpes du Nord", "pays": ["Italie"],
        "stations": ["Obereggen", "Pampeago", "Predazzo"],
        "km_propre": {},
        "km_total": 49, "remontees_total": 18, "forfait_domaine": 74,
        "alt_min": 1018, "alt_max": 2388,
        "unifie": True,
        "pistes": {"v": 0, "b": 19, "r": 67, "n": 14, "pct": 1},
        "short": "Latemar",
        "desc": "Le Latemar relie Obereggen, dans le Haut-Adige, à Pampeago et Predazzo, dans le Trentin, au pied des tours du Latemar. Le domaine est réputé pour la qualité de son damage. La répartition des pistes est donnée en pourcentage des kilomètres par difficulté.",
    },
    "ski-arlberg": {
        "name": "Ski Arlberg", "massif": "Alpes du Nord", "pays": ["Autriche"],
        "stations": ["St. Anton am Arlberg", "St. Christoph", "Stuben", "Lech", "Zürs", "Warth-Schröcken"],
        "km_propre": {},
        "km_total": 301, "remontees_total": 85, "forfait_domaine": 85,
        "alt_min": 1304, "alt_max": 2811,
        "unifie": True,
        "pistes": {"v": 0, "b": 43, "r": 40, "n": 17, "pct": 1},
        "short": "Ski Arlberg",
        "desc": "Ski Arlberg relie St. Anton, St. Christoph, Stuben, Lech, Zürs et Warth-Schröcken : 300 km de pistes, le plus grand domaine relié d'Autriche, à cheval sur le Tyrol et le Vorarlberg. Berceau du ski alpin moderne, il est aussi réputé pour son immense terrain hors-piste. La répartition des pistes est donnée en pourcentage des kilomètres par difficulté.",
    },
    "skiwelt": {
        "name": "SkiWelt Wilder Kaiser – Brixental", "massif": "Alpes du Nord", "pays": ["Autriche"],
        "stations": ["Söll", "Ellmau", "Scheffau", "Going", "Brixen im Thale", "Westendorf", "Hopfgarten"],
        "km_propre": {},
        "km_total": 275, "remontees_total": 81, "forfait_domaine": 79.5,
        "alt_min": 620, "alt_max": 1869,
        "unifie": True,
        "pistes": {"v": 0, "b": 42, "r": 44, "n": 14, "pct": 1},
        "short": "SkiWelt",
        "desc": "La SkiWelt relie neuf villages entre le massif du Wilder Kaiser et le Brixental : 275 km de pistes, parmi les plus grands domaines d'Autriche, avec le plus vaste espace de ski nocturne du pays. La répartition des pistes est donnée en pourcentage des kilomètres par difficulté.",
    },
    "silvretta-arena": {
        "name": "Silvretta Arena (Ischgl – Samnaun)", "massif": "Alpes du Nord", "pays": ["Autriche", "Suisse"],
        "stations": ["Ischgl", "Samnaun"],
        "km_propre": {},
        "km_total": 239, "remontees_total": 45, "forfait_domaine": 83,
        "alt_min": 1360, "alt_max": 2872,
        "unifie": True,
        "pistes": {"v": 0, "b": 20, "r": 59, "n": 21, "pct": 1},
        "short": "Silvretta Arena",
        "desc": "La Silvretta Arena relie Ischgl, en Autriche, au village suisse de Samnaun : 239 km de pistes, enneigés de novembre à mai. La répartition des pistes est donnée en pourcentage des kilomètres par difficulté.",
    },
    "kitzski": {
        "name": "KitzSki (Kitzbühel – Kirchberg)", "massif": "Alpes du Nord", "pays": ["Autriche"],
        "stations": ["Kitzbühel", "Kirchberg in Tirol"],
        "km_propre": {},
        "km_total": 188, "remontees_total": 58, "forfait_domaine": 83,
        "alt_min": 800, "alt_max": 2000,
        "unifie": True,
        "pistes": {"v": 0, "b": 54, "r": 35, "n": 11, "pct": 1},
        "short": "KitzSki",
        "desc": "KitzSki relie Kitzbühel et Kirchberg sur 188 km de pistes, avec le Hahnenkamm et sa mythique Streif. La répartition des pistes est donnée en pourcentage des kilomètres par difficulté.",
    },
    "serfaus-fiss-ladis": {
        "name": "Serfaus-Fiss-Ladis", "massif": "Alpes du Nord", "pays": ["Autriche"],
        "stations": ["Serfaus", "Fiss", "Ladis"],
        "km_propre": {},
        "km_total": 186, "remontees_total": 38, "forfait_domaine": 78,
        "alt_min": 1200, "alt_max": 2828,
        "unifie": True,
        "pistes": {"v": 0, "b": 25, "r": 60, "n": 15, "pct": 1},
        "short": "Serfaus-Fiss-Ladis",
        "desc": "Serfaus, Fiss et Ladis partagent un domaine de 186 km sur un plateau ensoleillé, référence européenne pour les familles. La répartition des pistes est donnée en pourcentage des kilomètres par difficulté.",
    },
    "zillertal-arena": {
        "name": "Zillertal Arena", "massif": "Alpes du Nord", "pays": ["Autriche"],
        "stations": ["Zell am Ziller", "Gerlos", "Königsleiten", "Hochkrimml"],
        "km_propre": {},
        "km_total": 150, "remontees_total": 52, "forfait_domaine": 82,
        "alt_min": 580, "alt_max": 2500,
        "unifie": True,
        "pistes": {"v": 0, "b": 33, "r": 59, "n": 8, "pct": 1},
        "short": "Zillertal Arena",
        "desc": "La Zillertal Arena relie Zell am Ziller et Gerlos, au Tyrol, à Königsleiten et Hochkrimml, dans le Land de Salzbourg : 150 km de pistes, le plus grand domaine du Zillertal. La répartition des pistes est donnée en pourcentage des kilomètres par difficulté.",
    },
    "mayrhofen": {
        "name": "Mayrhofen (Penken – Ahorn)", "massif": "Alpes du Nord", "pays": ["Autriche"],
        "stations": ["Mayrhofen", "Finkenberg"],
        "km_propre": {},
        "km_total": 142, "remontees_total": 61, "forfait_domaine": 82,
        "alt_min": 630, "alt_max": 2500,
        "unifie": True,
        "pistes": {"v": 0, "b": 31, "r": 46, "n": 23, "pct": 1},
        "short": "Mayrhofen",
        "desc": "Le domaine de Mayrhofen réunit le Penken, l'Ahorn, le Rastkogel et l'Eggalm, relié à Finkenberg : 142 km de pistes, dont l'Harakiri, la piste damée la plus raide d'Autriche. La répartition des pistes est donnée en pourcentage des kilomètres par difficulté.",
    },
    "ski-juwel": {
        "name": "Ski Juwel Alpbachtal Wildschönau", "massif": "Alpes du Nord", "pays": ["Autriche"],
        "stations": ["Alpbach", "Wildschönau"],
        "km_propre": {},
        "km_total": 97.7, "remontees_total": 45, "forfait_domaine": 71.5,
        "alt_min": 830, "alt_max": 2030,
        "unifie": True,
        "pistes": {"v": 0, "b": 33, "r": 54, "n": 13, "pct": 1},
        "short": "Ski Juwel",
        "desc": "Ski Juwel relie Alpbach et la Wildschönau sur 98 km de pistes, entre villages de chalets et panoramas sur les Alpes de Kitzbühel. La répartition des pistes est donnée en pourcentage des kilomètres par difficulté.",
    },
    "hochzillertal-hochfuegen": {
        "name": "Hochzillertal – Hochfügen", "massif": "Alpes du Nord", "pays": ["Autriche"],
        "stations": ["Kaltenbach", "Hochfügen"],
        "km_propre": {},
        "km_total": 89.1, "remontees_total": 38, "forfait_domaine": 83,
        "alt_min": 600, "alt_max": 2378,
        "unifie": True,
        "pistes": {"v": 0, "b": 43, "r": 42, "n": 15, "pct": 1},
        "short": "Hochzillertal",
        "desc": "Le domaine Hochzillertal-Hochfügen relie Kaltenbach à la station d'altitude de Hochfügen, sur 89 km appréciés des amateurs de hors-piste. La répartition des pistes est donnée en pourcentage des kilomètres par difficulté.",
    },
    "steinplatte-winklmoosalm": {
        "name": "Steinplatte – Winklmoosalm", "massif": "Alpes du Nord", "pays": ["Autriche", "Allemagne"],
        "stations": ["Waidring", "Reit im Winkl – Winklmoosalm"],
        "km_propre": {},
        "km_total": 42, "remontees_total": 14, "forfait_domaine": 66,
        "alt_min": 740, "alt_max": 1860,
        "unifie": True,
        "pistes": {"v": 0, "b": 48, "r": 48, "n": 4, "pct": 1},
        "short": "Steinplatte",
        "desc": "Le domaine de la Steinplatte et de la Winklmoosalm relie Waidring, au Tyrol, à Reit im Winkl, en Bavière, sur 42 km de pistes. La répartition des pistes est donnée en pourcentage des kilomètres par difficulté.",
    },
    "skicircus": {
        "name": "Skicircus Saalbach Hinterglemm Leogang Fieberbrunn", "massif": "Alpes du Nord", "pays": ["Autriche"],
        "stations": ["Saalbach", "Hinterglemm", "Leogang", "Fieberbrunn"],
        "km_propre": {},
        "km_total": 270, "remontees_total": 69, "forfait_domaine": 82,
        "alt_min": 830, "alt_max": 2096,
        "unifie": True,
        "pistes": {"v": 0, "b": 52, "r": 41, "n": 7, "pct": 1},
        "short": "Skicircus",
        "desc": "Le Skicircus relie Saalbach, Hinterglemm et Leogang, dans le Land de Salzbourg, à Fieberbrunn, au Tyrol : 270 km de pistes, l'un des plus grands domaines d'Autriche, réputé pour son ambiance après-ski. La répartition des pistes est donnée en pourcentage des kilomètres par difficulté.",
    },
    "snow-space-salzburg": {
        "name": "Snow Space Salzburg", "massif": "Alpes du Nord", "pays": ["Autriche"],
        "stations": ["Flachau", "Wagrain", "St. Johann-Alpendorf"],
        "km_propre": {},
        "km_total": 123.2, "remontees_total": 43, "forfait_domaine": 81,
        "alt_min": 740, "alt_max": 1980,
        "unifie": True,
        "pistes": {"v": 0, "b": 28, "r": 69, "n": 3, "pct": 1},
        "short": "Snow Space Salzburg",
        "desc": "Snow Space Salzburg relie Flachau, Wagrain et St. Johann-Alpendorf sur 120 km de pistes, surtout rouges, au cœur du réseau Ski amadé. La répartition des pistes est donnée en pourcentage des kilomètres par difficulté.",
    },
    "hochkoenig": {
        "name": "Hochkönig", "massif": "Alpes du Nord", "pays": ["Autriche"],
        "stations": ["Maria Alm", "Dienten", "Mühlbach am Hochkönig"],
        "km_propre": {},
        "km_total": 120, "remontees_total": 34, "forfait_domaine": 81,
        "alt_min": 800, "alt_max": 1900,
        "unifie": True,
        "pistes": {"v": 0, "b": 43, "r": 35, "n": 22, "pct": 1},
        "short": "Hochkönig",
        "desc": "Le domaine du Hochkönig relie Maria Alm, Dienten et Mühlbach sur 120 km de pistes, au pied du massif du Hochkönig. Le circuit de la Königstour permet d'en faire le tour dans la journée. La répartition des pistes est donnée en pourcentage des kilomètres par difficulté.",
    },
    "gastein": {
        "name": "Schlossalm – Stubnerkogel (Bad Gastein – Bad Hofgastein)", "massif": "Alpes du Nord", "pays": ["Autriche"],
        "stations": ["Bad Gastein", "Bad Hofgastein"],
        "km_propre": {},
        "km_total": 82.7, "remontees_total": 17, "forfait_domaine": 81.5,
        "alt_min": 860, "alt_max": 2300,
        "unifie": True,
        "pistes": {"v": 0, "b": 37, "r": 60, "n": 3, "pct": 1},
        "short": "Schlossalm – Stubnerkogel",
        "desc": "Les domaines de la Schlossalm, de l'Angertal et du Stubnerkogel relient Bad Hofgastein à Bad Gastein sur 83 km de pistes, dans la vallée thermale de Gastein. La répartition des pistes est donnée en pourcentage des kilomètres par difficulté.",
    },
    "dorfgastein-grossarl": {
        "name": "Dorfgastein – Großarl", "massif": "Alpes du Nord", "pays": ["Autriche"],
        "stations": ["Dorfgastein", "Großarl"],
        "km_propre": {},
        "km_total": 67.5, "remontees_total": 16, "forfait_domaine": 81.5,
        "alt_min": 849, "alt_max": 2033,
        "unifie": True,
        "pistes": {"v": 0, "b": 46, "r": 52, "n": 2, "pct": 1},
        "short": "Dorfgastein – Großarl",
        "desc": "Le domaine de Dorfgastein et Großarl relie les deux vallées par le Kreuzkogel, sur 67 km de pistes surtout bleues et rouges. La répartition des pistes est donnée en pourcentage des kilomètres par difficulté.",
    },
    "silvretta-montafon": {
        "name": "Silvretta Montafon", "massif": "Alpes du Nord", "pays": ["Autriche"],
        "stations": ["Schruns", "St. Gallenkirch", "Gaschurn"],
        "km_propre": {},
        "km_total": 141.6, "remontees_total": 35, "forfait_domaine": 77,
        "alt_min": 700, "alt_max": 2430,
        "unifie": True,
        "pistes": {"v": 0, "b": 42, "r": 36, "n": 22, "pct": 1},
        "short": "Silvretta Montafon",
        "desc": "Silvretta Montafon relie Schruns, St. Gallenkirch et Gaschurn sur 142 km de pistes, le plus grand domaine du Vorarlberg, réputé pour son hors-piste. La répartition des pistes est donnée en pourcentage des kilomètres par difficulté.",
    },
    "damuels-mellau": {
        "name": "Damüls – Mellau", "massif": "Alpes du Nord", "pays": ["Autriche"],
        "stations": ["Damüls", "Mellau"],
        "km_propre": {},
        "km_total": 75.8, "remontees_total": 21, "forfait_domaine": 75.5,
        "alt_min": 710, "alt_max": 2050,
        "unifie": True,
        "pistes": {"v": 0, "b": 39, "r": 58, "n": 3, "pct": 1},
        "short": "Damüls – Mellau",
        "desc": "Le domaine de Damüls et Mellau, le plus grand du Bregenzerwald, relie les deux villages sur 76 km de pistes, dans une région réputée pour ses chutes de neige abondantes. La répartition des pistes est donnée en pourcentage des kilomètres par difficulté.",
    },
    "schladming-4-berge": {
        "name": "Schladming 4-Berge-Skischaukel", "massif": "Alpes du Nord", "pays": ["Autriche"],
        "stations": ["Schladming", "Haus im Ennstal", "Pichl – Reiteralm"],
        "km_propre": {},
        "km_total": 123, "remontees_total": 47, "forfait_domaine": 81.5,
        "alt_min": 728, "alt_max": 2015,
        "unifie": True,
        "pistes": {"v": 0, "b": 38, "r": 55, "n": 7, "pct": 1},
        "short": "4-Berge-Skischaukel",
        "desc": "La 4-Berge-Skischaukel relie la Reiteralm, la Hochwurzen, la Planai et le Hauser Kaibling sur 123 km de pistes, le plus grand domaine de Styrie, au cœur du réseau Ski amadé. La répartition des pistes est donnée en pourcentage des kilomètres par difficulté.",
    },
}

def get_domaine(station_name):
    """Retourne (slug, dict) du domaine skiable relié auquel appartient
    une station, ou (None, None) si elle est indépendante."""
    for slug, d in DOMAINES.items():
        if station_name in d["stations"]:
            return slug, d
    return None, None

def get_alt_village(domaine, station_name):
    """Altitude du village (pas du domaine) pour une station membre,
    si elle est connue précisément ; sinon None."""
    return domaine.get('alt_village', {}).get(station_name)

def is_sans_pistes(s):
    """Station sans pistes au départ du village (0 km, 0 piste dans stations-data.js),
    qui sert de porte d'entrée vers un grand domaine (ex. Brides-les-Bains -> 3 Vallées).
    Sa fiche affiche alors l'accès au domaine au lieu de chiffres à zéro."""
    return not s.get('km') and not sum((s.get('pistes') or {}).values())

# Altitudes de village connues, par station (complète les stat-box).
_ALT_VILLAGE = {
    "Avoriaz":1800,"Morzine":1000,"Les Gets":1172,"Châtel":1200,
    "Montriond":1049,"Saint-Jean-d'Aulps":820,"Abondance":930,"La Chapelle d'Abondance":1010,
    "Samoëns":720,"Morillon":700,"Les Carroz":1140,"Flaine":1600,"Sixt-Fer-à-Cheval":770,
    "Megève":1113,"Saint-Gervais":850,"Les Contamines-Montjoie":1164,"Combloux":1000,"La Giettaz":1123,
    "Val Thorens":2300,"Les Menuires":1800,"Saint-Martin-de-Belleville":1450,
    "Méribel":1450,"La Tania":1350,"Courchevel":1850,"Brides-les-Bains":600,"Orelle":900,
    "Val d'Isère":1850,"Tignes":2100,
    "La Plagne":1970,"Peisey-Vallandry":1600,"Les Arcs":1800,"Montchavin-Les Coches":1450,"Champagny-en-Vanoise":1250,
    "La Toussuire":1750,"Le Corbier":1550,"Saint-Sorlin-d'Arves":1600,
    "Saint-Jean-d'Arves":1200,"Les Bottières":1450,"Saint-Colomban-des-Villards":1100,
    "Les Saisies":1650,"Crest-Voland":1230,"Notre-Dame-de-Bellecombe":1150,
    "Flumet":1000,"Praz-sur-Arly":1036,"Hauteluce":1150,
    "La Rosière":1850,"Valloire":1430,"Valmeinier":1500,
    "Alpe d'Huez":1860,"Auris-en-Oisans":1600,
    "Serre Chevalier":1350,"Montgenèvre":1860,
    "Vars":1850,"Risoul":1850,
    "La Mongie":1800,"Barèges":1250,"Peyragudes":1600,"Saint-Lary-Soulan":1680,
    "Superdévoluy":1500,"La Joue du Loup":1450,
    "Super Besse":1350,"Le Mont Dore":1050,
    "Saint-François-Longchamp":1450,"Valmorel":1400,
    "La Molina":1700,"Masella":1600,
    "Pas de la Casa":2100,"Grau Roig":2100,"Soldeu":1800,"El Tarter":1710,"Canillo":1530,"Encamp":1300,"Pal":1780,"Arinsal":1550,
    "Verbier":1500,"Nendaz":1350,"Veysonnaz":1400,"Thyon":2000,"La Tzoumaz":1535,
    "Villars-sur-Ollon":1300,"Gryon":1130,"Les Diablerets":1150,
    "Grindelwald":1034,"Wengen":1274,"Adelboden":1353,"Lenk":1068,
    "Arosa":1775,"Lenzerheide":1470,"Laax":1020,"Flims":1080,"Falera":1220,"Davos":1560,"Klosters":1191,"Andermatt":1444,"Sedrun":1450,
    "Breuil-Cervinia":2050,"Valtournenche":1524,"Champoluc":1568,"Gressoney-La-Trinité":1637,"Alagna Valsesia":1191,"Prato Nevoso":1500,"Artesina":1320,"Frabosa Soprana":891,
    "Ponte di Legno":1258,"Passo del Tonale":1883,
    "Madonna di Campiglio":1522,"Pinzolo":770,"Folgarida":1300,"Marilleva":1400,"Canazei":1465,"Campitello di Fassa":1448,"Pozza di Fassa":1320,
    "Ortisei":1236,"Santa Cristina":1428,"Selva di Val Gardena":1563,"Corvara":1568,"La Villa":1433,"San Cassiano":1537,"Brunico – Kronplatz":838,"San Vigilio di Marebbe":1201,"Valdaora – Kronplatz":1083,"Obereggen":1550,"Pampeago":1760,"Predazzo":1018,
    "St. Anton am Arlberg":1304,"St. Christoph":1800,"Stuben":1407,"Lech":1450,"Zürs":1717,"Warth-Schröcken":1495,"Söll":703,"Ellmau":804,"Scheffau":752,"Going":773,"Brixen im Thale":794,"Westendorf":784,"Hopfgarten":622,"Ischgl":1377,"Kitzbühel":762,"Kirchberg in Tirol":837,"Serfaus":1427,"Fiss":1438,"Ladis":1190,"Zell am Ziller":580,"Gerlos":1245,"Königsleiten":1600,"Hochkrimml":1650,"Mayrhofen":630,"Finkenberg":840,"Alpbach":975,"Wildschönau":870,"Kaltenbach":560,"Hochfügen":1480,"Waidring":778,"Schladming":745,"Haus im Ennstal":750,"Pichl – Reiteralm":850,"Schruns":690,"St. Gallenkirch":878,"Gaschurn":979,"Damüls":1431,"Mellau":688,"Saalbach":1003,"Hinterglemm":1060,"Leogang":800,"Fieberbrunn":790,"Flachau":925,"Wagrain":838,"St. Johann-Alpendorf":800,"Maria Alm":802,"Dienten":1071,"Mühlbach am Hochkönig":853,"Bad Gastein":1002,"Bad Hofgastein":860,"Dorfgastein":830,"Großarl":924,
}
for _d in DOMAINES.values():
    _d['alt_village'] = {n: _ALT_VILLAGE[n] for n in _d['stations'] if n in _ALT_VILLAGE}

# ══════════════════════════════════════════════════════════════════
# ENRICHISSEMENT ÉDITORIAL — anecdotes & orientation des villages
# ══════════════════════════════════════════════════════════════════
# Rempli progressivement, massif par massif, à partir de recherches
# vérifiées (recoupées sur au moins deux sources indépendantes :
# site officiel de la station, presse, encyclopédies spécialisées).
# Ne JAMAIS inventer un fait ici — une station sans entrée confirmée
# n'affiche simplement pas l'onglet enrichi (fallback gracieux).
#
# STATION_ANECDOTES[nom] = ["fait vérifié 1", "fait vérifié 2", ...]
#
# STATION_ORIENTATION[nom] = {
#   'expo': "Nord" | "Nord-Est" | "Est" | "Sud-Est" | "Sud" | "Sud-Ouest" | "Ouest" | "Nord-Ouest",
#   'expo_deg': 0-359 (0=Nord, 90=Est, 180=Sud, 270=Ouest — pour l'aiguille de la boussole),
#   'village_txt': description courte de l'ensoleillement du village,
#   'village_impact': impact concret sur l'ambiance / la vie du village,
#   'pistes_impact': impact concret sur la qualité et la tenue de la neige,
# }
STATION_ANECDOTES = {
    "Ghisoni - Capanelle": [
        "La station a été créée en 1974 à l'initiative du docteur Maymard et du maire de Ghisoni, M. Vignaroli, avec l'ouverture des premiers téléskis dès 1975. Son nom vient des « Capanelle », d'anciennes bergeries qui servaient déjà de refuge sur le sentier de grande randonnée GR20.",
        "C'est l'une des deux stations de ski encore en activité de Corse, installée au pied du Monte Renoso (2 352 m), 3ᵉ plus haut sommet de l'île.",
    ],
    "Val d'Ese": [
        "Depuis le sommet du téléski de Tarmini, le plus haut de la station, on aperçoit la mer et le golfe d'Ajaccio par temps clair — un panorama rare pour une station de ski.",
        "Les premières remontées mécaniques ont été installées en 1976, sur le plateau d'Ese, entre les vallées du Prunelli et du Taravo.",
    ],
    "Haut Asco": [
        "Inaugurée en 1964, la station a été détruite par d'importantes intempéries le 27 septembre 1992 et est restée fermée pendant plus de 20 ans, avant de rouvrir en 2015 après 2,5 millions d'euros de travaux.",
        "C'est la seule station de ski de Corse équipée de canons à neige, et elle sert aussi de point de départ pour l'ascension du Monte Cinto (2 706 m), le plus haut sommet de l'île, ainsi que d'étape sur le GR20.",
    ],
    "Métabief Mont d'Or": [
        "Les habitants de Métabief sont surnommés les « Chats-Gris ». Ce que l'on appelle « la station de Métabief » regroupe en réalité six communes (Métabief, Jougne, Les Hôpitaux-Neufs, Les Hôpitaux-Vieux, Longevilles-Mont-d'Or et Rochejean).",
        "Le village est situé à seulement 7 km de la frontière suisse ; son secteur de ski « Piquemiette » touche même directement cette frontière, au pied des falaises du Mont d'Or.",
    ],
    "Les Rousses": [
        "Son domaine alpin « Jura sur Léman » est en partie transfrontalier avec la Suisse — on peut littéralement skier avec un ski de chaque côté de la frontière — et offre depuis le sommet de la Dôle une vue sur la chaîne des Alpes et le Mont-Blanc.",
        "La station rassemble quatre villages (Les Rousses, Prémanon, Lamoura, Bois-d'Amont) et est un haut lieu historique du ski nordique français, qui accueille chaque année la Transjurassienne, l'une des plus grandes courses populaires de ski de fond d'Europe.",
    ],
    "Mijoux-La Valserine": [
        "Monts Jura est né en 1999 de la fusion de plusieurs sites autour des villages de Mijoux et Lélex (La Faucille, Lélex-Crozet, et le site nordique de la Vattay), rejoints par Menthières en 2006.",
    ],
    "Lélex-Crozet": [
        "Le tout premier téléski du secteur a été installé dès 1936 par Gabriel Julliard, mais la station de Lélex n'a été officiellement créée qu'en 1955, avec sa première télébenne construite après cinq années de travaux.",
        "Elle offre l'un des plus grands dénivelés du massif jurassien : 780 m entre Lélex (900 m) et le sommet du Monthoisey (1 680 m).",
    ],
    "Lamoura": [
        "Le lac de Lamoura (1 152 m) est le plus haut lac naturel du massif du Jura, vestige de l'ancienne vallée glaciaire.",
        "C'est le village de départ historique de la Transjurassienne, l'une des plus grandes courses populaires de ski de fond d'Europe, qui la relie à Mouthe dans le Doubs.",
    ],
    "Les Fourgs": [
        "Surnommé le « Toit du Doubs », le village culmine à 1 100 m d'altitude en moyenne, sur le plateau le plus élevé du département, à la frontière de la commune suisse de Sainte-Croix.",
        "Le village est resté à l'écart du réseau routier principal : depuis plus d'un siècle, plusieurs projets de route transversale (1909, 1922, 1935, 1996, 2005) n'ont jamais abouti, ce qui explique ses liens historiquement étroits avec la Suisse voisine.",
    ],
    "Menthières": [
        "La station a été créée en 1987 par un syndicat intercommunal réunissant les communes de Bellegarde-sur-Valserine, Lancrans, Confort et Chézery-Forens ; elle a rejoint le regroupement Monts Jura en 2006 et en est aujourd'hui le plus petit secteur alpin.",
    ],
    "La Source du Doubs-Mouthe": [
        "La station est installée à Mouthe, le village qui détient le record officiel de la température la plus basse jamais enregistrée en France métropolitaine : -36,7°C, le 13 janvier 1968.",
        "Elle se trouve à seulement 200 m de la source du Doubs, l'un des points de départ symboliques de ce fleuve.",
    ],
    "Les Plans d'Hotonnes": [
        "Le stade de biathlon du plateau de Retord, entièrement rénové et rendu accessible aux malvoyants grâce à des cibles sonores, a accueilli un stage d'entraînement de l'équipe de France de biathlon en 2020.",
        "Le plateau a vu grandir des biathlètes médaillés olympiques comme Sandrine Bailly et Simon Desthieux.",
    ],
    "Gérardmer": [
        "Son surnom, « La Perle des Vosges », lui a été donné par Abel Hugo — le frère aîné de Victor Hugo — dans son ouvrage La France pittoresque (1833-1835), où il célèbre la beauté du lac dans un poème.",
        "La ville a accueilli le tout premier office de tourisme de France, le « Comité des Promenades », créé en 1875.",
    ],
    "La Bresse-Hohneck": [
        "C'est l'une des rares stations de France à proposer des aurores et des nocturnes : il est possible de skier de 6 h à 22 h sur des pistes éclairées.",
    ],
    "Le Ballon d'Alsace": [
        "Le col du Ballon d'Alsace fut le tout premier col de montagne franchi dans l'histoire du Tour de France, le 11 juillet 1905 — cinq ans avant les premiers grands cols pyrénéens et alpins. Le coureur René Pottier en fut le premier à passer au sommet ; une stèle érigée à sa mémoire s'y trouve toujours.",
    ],
    "La Planche des Belles Filles": [
        "Alors qu'aucune étape du Tour de France n'y était jamais passée avant 2012, la station est devenue en une décennie l'une des arrivées de montagne les plus emblématiques de la course, avec six passages entre 2012 et 2022 — parmi les lieux les plus visités du Tour sur cette période, aux côtés de Paris et Pau.",
        "En 2022, son sommet a aussi accueilli l'arrivée de la toute première édition moderne du Tour de France Femmes.",
        "Son nom viendrait d'une légende locale de jeunes filles réfugiées au sommet de la montagne ; le site fut aussi un maquis de la Résistance pendant la Seconde Guerre mondiale.",
    ],
    "Le Lac Blanc": [
        "Fait surprenant : c'est Charles Diebold, qui avait fondé la première école de ski du Lac Blanc en 1925, qui partit ensuite créer la station expérimentale de Val d'Isère en 1932-33 — où il baptisa ses cours « cours vosgiens » en clin d'œil à ses origines alsaciennes.",
    ],
    "Le Grand Valtin": [
        "C'est, selon Wikipédia et de nombreuses sources touristiques, la plus petite station de ski d'Europe : seulement 2 pistes (1 verte, 1 bleue) et 2 téléskis, nichée dans une clairière entourée de sapins.",
    ],
    "La Mongie": [
        "La Mongie a accueilli trois arrivées d'étape du Tour de France sur ses pentes : en 1970 (victoire de Bernard Thévenet), 2002 (Lance Armstrong) et 2004 (Ivan Basso).",
        "Avec 100 km de pistes partagés avec Barèges, c'est le plus grand domaine skiable des Pyrénées françaises.",
    ],
    "Saint-Lary-Soulan": [
        "La station a été lancée par le maire du village, Vincent Mir, avec la construction d'un téléphérique en 1957 menant au Pla d'Adet.",
        "Sa fille, Isabelle Mir, née à Saint-Lary-Soulan, est considérée comme la plus grande descendeuse de l'histoire du ski français, avec deux médailles d'argent (JO 1968 de Grenoble, Mondiaux 1970 de Val Gardena) et deux Globes de cristal de la descente.",
        "Avec 100 km de pistes, c'est la première station des Pyrénées françaises en fréquentation.",
    ],
    "Cauterets": [
        "Ville thermale déjà réputée depuis le Moyen Âge, elle a accueilli au XIXe siècle nombre de célébrités venues « prendre les eaux » : Chateaubriand, George Sand, Sarah Bernhardt... et Victor Hugo, qui y séjourna lors de son voyage aux Pyrénées de 1843.",
        "En 1858, c'est à Cauterets que Bernadette Soubirous — la future sainte de Lourdes — vint faire une cure pour soigner son asthme, entre deux de ses apparitions.",
    ],
    "Luchon-Superbagnères": [
        "C'est l'une des toutes premières stations de ski des Pyrénées : elle est née autour d'un train à crémaillère mis en service en 1912, qui reliait Bagnères-de-Luchon au plateau jusqu'à sa fermeture en 1966.",
        "En 1937, le plateau s'est équipé du tout premier téléski des Pyrénées, l'un des plus modernes au monde à l'époque.",
        "En hommage à cette histoire, la nouvelle télécabine mise en service en 2023 a été baptisée « Crémaillère Express ».",
    ],
    "Font-Romeu-Pyrénées 2000": [
        "Le Centre national d'entraînement en altitude, créé ici en 1966-1967 sur impulsion du général de Gaulle, avait pour but de préparer les athlètes français aux Jeux Olympiques de Mexico (1968), eux-mêmes disputés en altitude.",
        "Depuis sa création, plus de 270 médaillés olympiques, dont 104 champions, sont venus s'y préparer.",
    ],
    "Ax-3-Domaines": [
        "Le nom d'Ax vient du latin « Aquae » (les eaux) : la ville compte plus de 60 sources thermales naturelles, connues depuis l'époque romaine, dont certaines jaillissent jusqu'à 77°C.",
        "Créée en décembre 1955, la station accueille régulièrement des arrivées d'étape du Tour de France depuis 2001.",
    ],
    "Gavarnie-Gèdre": [
        "Le cirque de Gavarnie, au cœur duquel se love la station, est inscrit au patrimoine mondial de l'UNESCO depuis 1997 (au sein du site Pyrénées – Mont Perdu) — skier dans un site classé UNESCO est une rareté.",
        "Victor Hugo, qui découvrit le site en août 1843, le décrivit comme « le Colosseum de la nature » ; sa cascade, haute d'environ 422 mètres, compte parmi les plus hautes d'Europe.",
    ],
    "Peyragudes": [
        "L'altiport de la station a servi de décor pour la scène d'ouverture du James Bond « Demain ne meurt jamais » (1997), avec Pierce Brosnan — un camp afghan y avait été reconstitué. En hommage, il a été rebaptisé « Altiport 007 » en 2017, la même année qu'une piste bleue de 2,8 km a été baptisée « 007 ».",
        "Née de la fusion des stations de Peyresourde (Hautes-Pyrénées) et des Agudes (Haute-Garonne), elle est aussi une habituée du Tour de France : en 2012, lors de la première arrivée d'étape dans la station, Thomas Voeckler y a conquis son maillot à pois de meilleur grimpeur.",
    ],
    "Luz-Ardiden": [
        "L'arrivée d'étape du Tour de France, inaugurée en 1985, est devenue légendaire en 2003 : Lance Armstrong y chuta après avoir accroché le sac d'un spectateur, mais remonta aussitôt sur son vélo pour remporter l'étape et conforter sa 5e victoire dans le Tour.",
        "D'autres grands noms du cyclisme y ont marqué l'histoire : Pedro Delgado, vainqueur de la toute première arrivée en 1985, ou Greg LeMond, qui y assura en 1990 son 3e et dernier Tour de France.",
    ],
    "Gourette": [
        "C'est ici qu'a eu lieu, en novembre 1903, l'une des toutes premières descentes à ski des Pyrénées : Henri Sallenave y chaussa des skis reçus de la Manufacture de Saint-Étienne, sur le plateau alors habité seulement par des cabanes de bergers.",
    ],
    "Piau-Engaly": [
        "C'est la plus haute station de ski des Pyrénées françaises, avec un sommet de domaine à 2 600 m d'altitude — devant ses voisines Saint-Lary-Soulan et le Grand Tourmalet.",
        "Née en 1971 de la vision de l'architecte Jean-Marc Roques, qui voulait une station intégrée au paysage, elle est entièrement piétonne en son cœur et reliée à l'Espagne par le tunnel d'Aragnouet-Bielsa, l'un des rares passages routiers transpyrénéens en altitude.",
    ],
    "Les Angles": [
        "Dans les années 1960, ce village de 250 habitants, vidé par l'exode rural, a été sauvé par une idée du maire Paul Samson, surnommé « le fou du Capcir » : construire une station de ski dont les pistes arriveraient au pied du clocher. Il alla jusqu'à mettre la forêt communale en caution pour obtenir les financements.",
        "Le premier télésiège ouvre en janvier 1964 ; faute de place dans l'unique hôtel, les premiers touristes dormaient dans les granges des habitants.",
    ],
    "Hautacam": [
        "Cette arrivée d'étape du Tour de France, inaugurée en 1994, est restée dans l'histoire pour la spectaculaire victoire de Bjarne Riis en 1996, qui y mit fin au règne du quintuple vainqueur Miguel Indurain — Riis reconnaîtra en 2007 s'être dopé à l'EPO durant cette période.",
        "Le record de l'ascension établi par Riis en 1996 (34 min 40) a résisté plus de 25 ans : Tadej Pogačar n'en est passé qu'à 28 secondes en 2022.",
    ],
    "La Pierre-Saint-Martin": [
        "Le massif qui porte la station abrite l'un des plus vastes réseaux spéléologiques du monde : le gouffre de la Pierre Saint-Martin, considéré comme le gouffre le plus profond du monde dans les années 1950-1960 (-1 166 m dès 1954, puis -1 321 m dix ans plus tard).",
        "Il renferme la salle de la Verna, la plus vaste salle souterraine du monde accessible au public, avec 250 m de diamètre et 190 m de haut.",
    ],
    "Artouste": [
        "Le petit train d'Artouste, aujourd'hui touristique, a d'abord été construit dans les années 1920 pour acheminer les 2 000 ouvriers et les matériaux du chantier du barrage du lac d'Artouste, l'un des plus grands barrages des Pyrénées, mis en service en 1929. Il n'est devenu une attraction touristique qu'en 1932.",
        "Culminant à près de 2 000 m, c'est le deuxième plus haut train de France, derrière le tramway du Mont-Blanc.",
    ],
    "Puigmal": [
        "Cette petite station a connu une histoire mouvementée : mise en liquidation judiciaire en 2014 après plusieurs saisons d'enneigement insuffisant, elle a fermé ses pistes avant de rouvrir en 2019 sous une forme diversifiée.",
    ],
    "Saint-Lary-Village": [
        "La station a été lancée par le maire du village, Vincent Mir, avec la construction d'un téléphérique en 1957 menant au Pla d'Adet.",
        "Sa fille, Isabelle Mir, née à Saint-Lary-Soulan, est considérée comme la plus grande descendeuse de l'histoire du ski français, avec deux médailles d'argent (JO 1968 de Grenoble, Mondiaux 1970 de Val Gardena) et deux Globes de cristal de la descente.",
    ],
    "Barèges": [
        "Le col du Tourmalet (2 115 m), au cœur du domaine, est le col le plus franchi de toute l'histoire du Tour de France : plus de 80 passages depuis sa première ascension en 1910 par Octave Lapize, à qui une statue rend hommage au sommet.",
        "Barèges est l'une des plus anciennes stations thermales de France, fréquentée dès le XVIe siècle ; ses eaux soignaient déjà les soldats blessés envoyés par Louis XIV au XVIIe siècle.",
    ],
    "Peyresourde-Balestas": [
        "L'altiport voisin a servi de décor pour la scène d'ouverture du James Bond « Demain ne meurt jamais » (1997), avec Pierce Brosnan. En hommage, il a été rebaptisé « Altiport 007 » en 2017, la même année qu'une piste bleue de 2,8 km a été baptisée « 007 ».",
    ],
    "Le Mourtis": [
        "Née en 1965 dans une ancienne zone d'estive pastorale face au massif du Cagire, c'est l'une des quatre stations de ski de la Haute-Garonne.",
        "Depuis le sommet du domaine, la vue porte jusqu'au Pic Aneto (3 408 m), point culminant de l'ensemble des Pyrénées, situé côté espagnol.",
    ],
    "Cambre d'Aze": [
        "La station est accessible par deux villages distincts, Eyne et Saint-Pierre-dels-Forcats, qui se partagent un même domaine skiable.",
    ],
    "Les Monts d'Olmes": [
        "C'est ici que Perrine Laffont, championne olympique de ski de bosses (or à Pyeongchang en 2018, bronze à Milan-Cortina en 2026) et six fois championne du monde, a appris à skier. Son père y est moniteur, et elle reste licenciée du club local, le Boss Club des Monts d'Olmes, où elle revient régulièrement.",
    ],
    "Bolquère-Pyrénées 2000": [
        "La gare de Bolquère-Eyne, à 1 592 m d'altitude, est la plus haute gare exploitée par la SNCF en France. Ouverte en 1910, elle est desservie par le Train Jaune, la ligne électrifiée la plus haute d'Europe, classée au patrimoine mondial de l'UNESCO en 2002.",
    ],
    "Formiguères": [
        "Ancienne capitale historique du Capcir, le village fut la résidence d'été des rois de Majorque aux XIIe-XIIIe siècles, appréciée pour la fraîcheur de son climat. Son église romane a été consacrée en 873.",
        "Au-dessus du village, le site de la Peyra Escrita conserve des gravures rupestres étudiées par les archéologues, dont certaines remontent au Néolithique.",
    ],
    "Serre Chevalier": [
        "Avec 250 km de pistes, c'est l'un des plus grands domaines skiables d'Europe. Il relie trois villages (Chantemerle, Villeneuve, Le Monêtier-les-Bains) à la ville de Briançon, dont les fortifications Vauban sont classées au patrimoine mondial de l'UNESCO.",
        "La piste Vauban, ouverte en 1989, permet de skier — même de nuit — directement au-dessus des remparts de Briançon illuminés, une configuration unique dans les Alpes.",
        "Le champion briançonnais Luc Alphand, plusieurs fois vainqueur en Coupe du monde de descente et de Super-G, a donné son nom à l'une des pistes emblématiques du domaine.",
    ],
    "Isola 2000": [
        "Née de toutes pièces en 1971 sur un site qui n'était auparavant qu'un pâturage de bergeries, à l'initiative d'investisseurs britanniques (Bernard Sunley Investment Trust). Son architecte-urbaniste, Gérald Hanning, avait été collaborateur de Le Corbusier.",
        "Grâce à sa proximité avec la Côte d'Azur, la station bénéficie d'un ensoleillement exceptionnel ; elle a même été la station la plus enneigée de France lors des hivers 2010-2011 et 2014-2015.",
    ],
    "Montgenèvre": [
        "C'est la plus ancienne station de ski de France : elle est née en 1907 avec la première compétition internationale de ski organisée dans le pays, à l'initiative du Club alpin français, du Touring Club de France et de l'armée.",
        "Le col de Montgenèvre est un passage historique emprunté depuis l'Antiquité — Jules César y passa lors de ses campagnes en Gaule, et Napoléon Bonaparte le traversa en 1800 pour rejoindre l'Italie.",
        "Dans les années 1930-1940, la station était un rendez-vous de la jet-set parisienne, fréquentée par Jean Cocteau, Jean Gabin, Colette ou encore Mistinguett.",
    ],
    "Vars": [
        "La piste de Chabrières, avec ses 98 % de pente à son sommet, détient le record du monde de vitesse à ski : 255,5 km/h, établi par le Français Simon Billy le 22 mars 2023 — ce qui en fait, avec la piste de Verbier en Suisse, l'une des deux seules pistes homologuées au monde pour dépasser les 200 km/h.",
        "Le record était resté en famille : le père de Simon, Philippe Billy, avait déjà été recordman du monde sur cette même piste en 1997, à 243,9 km/h — 26 ans avant son fils.",
    ],
    "Risoul": [
        "Depuis le sommet du domaine (l'Homme de Pierre, 2 361 m), la vue porte sur la place forte de Mont-Dauphin, construite par Vauban à partir de 1693 et classée au patrimoine mondial de l'UNESCO depuis 2008 au titre des fortifications Vauban.",
    ],
    "Pra-Loup": [
        "C'est ici, le 13 juillet 1975, que Bernard Thévenet a mis fin au règne d'Eddy Merckx — surnommé « le Cannibale » — sur le Tour de France, en le lâchant dans la dernière ascension pour s'emparer du maillot jaune. Cette étape reste l'une des plus légendaires de l'histoire du Tour.",
        "Créée en 1962, la station forme avec La Foux d'Allos le domaine de l'Espace Lumière (180 km de pistes).",
    ],
    "Val d'Allos": [
        "Le village voisin de Colmars-les-Alpes, dans la même vallée, est une cité fortifiée dont les remparts datent du Moyen Âge (1382) et furent renforcés sous la supervision de Vauban à la fin du XVIIe siècle — l'un des sites du réseau des places fortes Vauban.",
    ],
    "Saint-Véran": [
        "À 2 042 m d'altitude, c'est la plus haute commune habitée d'Europe occidentale (avec mairie, école et église), classée parmi les Plus Beaux Villages de France. Sa devise : « le pays où les coqs picorent les étoiles ».",
        "Le village compte 24 cadrans solaires, dont beaucoup réalisés au XIXe siècle par le célèbre cadranier piémontais Zarbula, et abrite à 2 930 m l'un des plus hauts observatoires astronomiques d'Europe — un astéroïde, 48159 Saint-Véran, porte même le nom du village.",
    ],
    "Molines-Saint-Véran": [
        "Le domaine est relié au village de Saint-Véran qui, à 2 042 m d'altitude, est la plus haute commune habitée d'Europe occidentale, classée parmi les Plus Beaux Villages de France.",
    ],
    "Molines-en-Queyras": [
        "Le domaine partagé avec Saint-Véran est le plus grand espace de ski alpin du Queyras ; Saint-Véran, à 2 042 m, est la plus haute commune habitée d'Europe occidentale.",
    ],
    "La Grave - La Meije": [
        "Surnommée « la Mecque du freeride », La Grave n'est pas une station comme les autres : hormis une unique piste bleue sur le glacier de la Girose, le domaine (créé en 1976) n'a ni pistes balisées, ni damage, ni sécurisation — uniquement des itinéraires de haute montagne, avec 2 150 m de dénivelé entre le col des Ruillans (3 200 m) et le village.",
        "Le téléphérique fait gagner une journée entière de marche : sans lui, rejoindre le col des Ruillans depuis le village représente 1 900 m de dénivelé à pied.",
    ],
    "Turini-Camp d'Argent": [
        "La petite station est perchée au col de Turini (1 600 m), l'un des lieux les plus mythiques du sport automobile mondial : c'est ici que se disputait la légendaire « Nuit du Turini » du Rallye Monte-Carlo, spéciale nocturne dans la neige et le verglas qui a forgé la légende de pilotes comme Paddy Hopkirk (vainqueur sur Mini en 1964), Sébastien Loeb et Sébastien Ogier.",
    ],
    "Orcières-Merlette": [
        "Le 8 juillet 1971, l'Espagnol Luis Ocaña y a réalisé l'un des plus grands exploits de l'histoire du Tour de France : 60 km d'échappée en solitaire pour reléguer Eddy Merckx à 8 min 42 s — le seul jour où le « Cannibale » fut réellement humilié en montagne. Merckx dira après sa victoire finale : « J'ai perdu le Tour à Orcières ».",
        "Station pionnière à plusieurs titres : premier jardin des neiges de France (1967) et premier télémix de France (2003).",
    ],
    "Orcières 1850": [
        "Le 8 juillet 1971, l'Espagnol Luis Ocaña y a réalisé l'un des plus grands exploits de l'histoire du Tour de France : 60 km d'échappée en solitaire pour reléguer Eddy Merckx à 8 min 42 s au sommet de la montée d'Orcières-Merlette.",
        "Station pionnière : premier jardin des neiges de France (1967) et premier télémix de France (2003).",
    ],
    "Superdévoluy": [
        "C'est la première station de ski du massif du Dévoluy, née en 1966, aujourd'hui reliée à sa voisine La Joue du Loup par un domaine skiable commun.",
    ],
    "La Joue du Loup": [
        "La station est reliée à Superdévoluy — la première station du massif du Dévoluy, née en 1966 — avec laquelle elle partage un domaine skiable commun.",
    ],
    "Auron": [
        "En janvier 1935, la station a accueilli la première compétition de ski en France retransmise à la radio ; deux ans plus tard, le 30 janvier 1937, elle inaugurait son téléphérique, le troisième construit en France, avant de recevoir les Championnats de France de ski dès 1938.",
        "Avec 135 km de pistes, c'est la plus grande station des Alpes-Maritimes — à seulement 1h30 de la Promenade des Anglais de Nice.",
    ],
    "Valberg": [
        "Créée en 1936, c'est la plus ancienne station des Alpes-Maritimes : le 14 mars 1936, elle inaugurait la première remontée mécanique du département, le « tire-luge » du Cloutas — des luges en bois individuelles tirées par un câble, sur lesquelles les skieurs s'accroupissaient.",
        "Son nom, officialisé en 1935, vient de l'expression locale « lou valloun des bergians » : le vallon des bergers.",
    ],
    "Beuil-les-Launes": [
        "Beuil est l'un des berceaux du ski dans les Alpes-Maritimes : son tremplin des Launes a accueilli une Coupe de France de saut à ski en 1995, puis une Coupe d'Europe réunissant 9 nations en 1996.",
    ],
    "Gréolières-les-Neiges": [
        "C'est l'une des stations de ski les plus proches de la mer en France : située sur le versant nord du massif du Cheiron, elle n'est qu'à 21 km à vol d'oiseau de la Méditerranée — par temps clair, on skie avec vue sur la mer.",
    ],
    "La Colmiane": [
        "La station abrite la plus grande tyrolienne de France (et l'une des plus grandes d'Europe), inaugurée fin 2015 : 2 663 mètres de long en deux sections, près de 300 m de dénivelé, à survoler jusqu'à 120-130 km/h.",
    ],
    "Les Orres": [
        "Ouverte en novembre 1970 sur les plans de l'architecte parisien Jean-Michel Legrand, la station — conçue sans voiture et intégrée au paysage — est classée au patrimoine architectural du XXe siècle.",
        "Sa « Bulle », un énorme ballon de football abritant l'ESF et un restaurant, était orange à l'origine : c'est elle qui a donné son logo à la station. Après un incendie, elle a été reconstruite... en blanc.",
        "Le 9 juillet 1973, la station a accueilli une arrivée d'étape du Tour de France, remportée par l'Espagnol Luis Ocaña, vainqueur final de cette édition.",
    ],
    "Puy-Saint-Vincent": [
        "Surnommée « la protégée des vents », c'est la seule commune perchée au-dessus du fond de la vallée de la Vallouise, sur un plateau abrité des vents dominants, face à la Barre des Écrins (4 102 m) et au Pelvoux.",
        "Le site avait été repéré dès les années 1930 pour y créer une station... mais c'est finalement Serre Chevalier qui fut choisi, le village étant jugé trop difficile d'accès. La station n'a vu le jour qu'en 1968.",
    ],
    "Sauze-Super-Sauze": [
        "C'est l'une des plus anciennes stations de ski de France : fondée en 1934 par Honoré Couttolenc, agriculteur visionnaire qui installa un premier remonte-pente sur ses terres, dans une ancienne ferme familiale.",
        "C'est la station de Carole Merle, originaire du Sauze et considérée comme l'une des plus grandes skieuses alpines françaises de l'histoire, qui a fait ses gammes sur la piste du Brec, face au front de neige du Super-Sauze.",
    ],
    "Montclar-les-2-Vallées": [
        "La station est née d'un pari collectif unique : dans les années 1960, les habitants ont investi leurs propres économies par actionnariat pour créer la station et sauver le village de la désertification. Elle a été inaugurée le 24 janvier 1971... sous une tempête de neige.",
        "L'eau de Montclar, captée à 1 650 m d'altitude, est la plus haute source d'eau minérale de France — et c'est elle qui coule au robinet dans toute la station.",
        "Son domaine s'étend sur deux versants et deux vallées, la Blanche et l'Ubaye — d'où son nom.",
    ],
    "Mont Serein": [
        "Oui, on skie en Provence ! Le ski sur le Mont Ventoux remonte aux années 1920 : l'écrivain, peintre et alpiniste Pierre de Champeville y organisa des démonstrations dès 1925, et les premières remontées mécaniques sont apparues sur les flancs du « Géant de Provence » dès les années 1930 — ce qui en fait l'une des plus anciennes stations de France.",
        "Son nom n'est pas un hasard : contrairement au sommet du Ventoux, balayé par les vents, le versant du Mont Serein est abrité du Mistral.",
    ],
    "Ceillac-en-Queyras": [
        "La station est née d'un élan de solidarité étonnant : après les inondations dévastatrices de juin 1957, le magazine Elle finança en grande partie les deux premiers fils-neige du village et des paires de skis distribuées aux enfants. La station-village a démarré ainsi, en 1958.",
        "Le village abrite deux églises classées aux monuments historiques : Sainte-Cécile (XIVe siècle) et Saint-Sébastien (XVIe siècle), avec son clocher à six cloches et ses fresques.",
    ],
    "Crévoux": [
        "C'est l'une des plus anciennes stations des Alpes du Sud : premier téléski en 1936, puis inauguration officielle le 25 avril 1937 par l'épouse de Léo Lagrange, figure du Front populaire — un pur produit de l'époque des premiers congés payés et du tourisme social naissant.",
        "La commune abrite aussi le deuxième plus grand domaine nordique des Hautes-Alpes, à La Chalp.",
    ],
    "Abriès-en-Queyras": [
        "Abriès fut la première commune rurale de France à être électrifiée, au tournant du XXe siècle — un monument face à l'église commémore l'événement.",
        "Le tourisme y est né avec les alpinistes anglais : le premier grand hôtel du Queyras y a été construit dès 1897, bien avant l'arrivée du ski.",
    ],
    "Vallouise": [
        "Le nom du village est un hommage royal : la vallée, appelée « Vallis Puta » (« vallée mauvaise ») à l'époque des persécutions contre les Vaudois qui s'y étaient réfugiés, fut rebaptisée « Vallis Loysia » — Vallouise — en l'honneur de Louis XI, qui fit cesser les massacres à la fin du XVe siècle.",
        "C'est l'une des portes du massif des Écrins et un haut lieu historique de l'alpinisme : depuis la vallée, on accède à la Barre des Écrins (4 102 m), gravie pour la première fois par l'Anglais Edward Whymper en 1864.",
    ],
    "Sainte-Anne-la-Condamine": [
        "Détail insolite : de 1964 à 2013, la Marine nationale a exploité à La Condamine un « Centre de Réoxygénation des Sous-Mariniers » — les équipages de sous-marins venaient y reprendre l'air (et skier à Sainte-Anne) après leurs longues missions en plongée.",
        "Le village est surplombé depuis près de 150 ans par les spectaculaires fortifications de Tournoux, accrochées à la falaise, joyau du patrimoine militaire de l'Ubaye.",
    ],
    "Réallon": [
        "La station est en balcon direct au-dessus du lac de Serre-Ponçon, l'un des plus grands lacs artificiels d'Europe : depuis les pistes, la vue plonge sur le lac — un panorama rare pour une station de ski.",
        "C'est l'une des plus jeunes stations des Alpes du Sud : elle n'a été inaugurée qu'en décembre 1985, aux portes du Parc national des Écrins.",
    ],
    "Chaillol": [
        "Exposée plein sud, avec des pistes ensoleillées jusque tard dans la journée, c'est la « station soleil » du Champsaur, blottie au pied du Vieux Chaillol (3 163 m), dans le Parc national des Écrins.",
    ],
    "Saint-Léger-les-Mélèzes": [
        "La station a été créée en 1966 par le maire du village, Jean Ariey, et son conseil municipal, avec un objectif : enrayer l'exode rural. Pari réussi — c'est l'une des stations les plus proches de Marseille (environ 1h30 d'autoroute).",
        "Le village doit son nom à sa forêt de mélèzes et abrite dans une ancienne ferme un écomusée étonnant, le « Refuge des animaux » : plus de 300 mammifères, oiseaux et reptiles naturalisés, et une belle collection d'insectes locaux.",
    ],
    "Ancelle": [
        "C'est la doyenne du Champsaur : née au milieu des années 1950 (premier téléski des Taillas en 1956), c'est la première station de ski de la vallée, vite adoptée par les Marseillais et les Gapençais.",
        "Le village est bien plus ancien que ses pistes : sa première mention écrite remonte à l'an 739, dans le testament d'Abbon, un aristocrate gallo-romain.",
    ],
    "Chabanon": [
        "La station propose du ski nocturne sur environ 3 km de pistes éclairées — l'occasion de skier sous un ciel étoilé réputé parmi les plus purs de France, dans la vallée de la Blanche.",
    ],
    "Roubion-Les Buisses": [
        "La station des Buisses, créée en 1975, est la dernière-née des Alpes-Maritimes. Elle dépend du spectaculaire village perché de Roubion, accroché à sa falaise depuis des siècles : fondé vers 800 av. J.-C. par les Celto-Ligures, il conserve ses remparts du XIIe siècle.",
        "En 2014, un trésor gaulois vieux de 2 300 ans a été découvert sur la commune, en plein Mercantour.",
    ],
    "Arvieux-en-Queyras": [
        "Le hameau de La Chalp abrite depuis 1920 la coopérative « L'Alpin chez lui – Les Jouets du Queyras », fondée par un pasteur pour lutter contre l'exode hivernal : les fameux jouets en bois peints à la main y sont toujours fabriqués, plus d'un siècle plus tard.",
        "La vallée d'Arvieux mène au col d'Izoard (2 360 m) et à sa Casse Déserte, l'un des cols les plus mythiques du Tour de France, sur la Route des Grandes Alpes inaugurée en 1934.",
    ],
    "Aiguilles": [
        "Surnommé « le village des Américains » : après les incendies qui le dévastèrent (1746, 1829), de nombreux habitants partirent faire fortune aux Amériques... et revinrent construire les belles villas bourgeoises à ferronneries qui font encore le charme du village.",
        "À ne pas manquer : la « Maison Eiffel », curieuse maison métallique attribuée aux ateliers de Gustave Eiffel, en plein cœur du bourg. On chuchote qu'elle serait brûlante l'été et glaciale l'hiver.",
    ],
    "Dormillouse-Freissinières": [
        "Dormillouse est le seul hameau habité à l'année au cœur du Parc national des Écrins — et probablement le village le plus isolé de France : aucune route n'y mène, on y accède uniquement à pied (environ 45 min l'été, bien plus en raquettes l'hiver), sans réseau électrique.",
        "Ancien refuge des Vaudois, le hameau a accueilli en 1825, dans le temple dit « maison de Félix Neff », la première école normale protestante de France.",
    ],
    "Larche": [
        "Dernier village avant le col de Larche (1 991 m) et la frontière italienne, Larche a été entièrement détruit par les combats de la fin de la Seconde Guerre mondiale — le village est resté occupé jusqu'au printemps 1945 — puis intégralement reconstruit par ses habitants.",
        "C'est aujourd'hui l'un des plus grands sites nordiques des Alpes-de-Haute-Provence, avec environ 40 km de pistes de ski de fond entre 1 700 et 2 000 m, aux portes du Parc national du Mercantour.",
    ],
    "L'Audibergue": [
        "Avec sa voisine Gréolières, c'est l'une des deux stations de ski les plus proches du littoral azuréen : à moins d'une heure de Cannes et de Grasse, on y skie en véritable balcon sur la Côte d'Azur, avec vue sur les îles de Lérins, l'Estérel et toute la Méditerranée.",
        "La station est reliée à sa jumelle La Moulière par une piste de crête d'où l'on embrasse d'un côté les sommets enneigés du Mercantour, de l'autre le lac de Saint-Cassien et le littoral.",
    ],
    "La Roche-de-Rame": [
        "Le village possède un joyau rare : un lac naturel d'origine glaciaire en plein cœur du village, alimenté par des sources souterraines, où l'on se baigne l'été dans une eau qui peut atteindre 24 °C.",
        "La légende locale voulait que ce soit un « lac sans fond » : en 1990, à la demande de la mairie, des plongeurs de l'armée ont exploré le fond... et démenti le mythe (25 m de profondeur, tout de même).",
    ],
    "Les Deux Alpes": [
        "La station possède le plus grand glacier skiable d'Europe : le glacier du Mont-de-Lans, environ 100 hectares entre 2 900 et 3 600 m.",
        "Du haut du glacier (3 600 m) au village de Mont-de-Lans (1 300 m), on peut enchaîner environ 2 300 m de dénivelé skis aux pieds sans reprendre une seule remontée — l'un des plus longs dénivelés sur piste au monde.",
        "Le nom ne désigne pas deux montagnes : les « deux Alpes », ce sont les deux alpages d'altitude des villages de Mont-de-Lans et de Vénosc, sur le plateau desquels la station s'est construite.",
    ],
    "La Plagne": [
        "La Plagne abrite la seule piste de bobsleigh, luge et skeleton de France : construite pour les JO d'Albertville 1992 (1 500 m, 19 virages), ouverte au grand public en fin de journée... et de nouveau olympique pour les Jeux des Alpes françaises 2030.",
        "L'histoire du bob y est plus ancienne qu'on ne le croit : dans les années 1950, les mineurs de la mine de plomb argentifère dévalaient déjà les routes gelées en bobsleigh. La piste olympique a été construite à l'endroit exact où ils s'élançaient, 50 ans plus tôt.",
        "Créée en 1961 pour sauver une vallée frappée par le déclin des mines et l'exode rural, La Plagne est devenue l'un des plus grands domaines du monde (Paradiski).",
    ],
    "Les Arcs": [
        "La station est née de la rencontre entre Robert Blanc, guide de haute montagne et berger de Tarentaise, et Roger Godino, polytechnicien, qui découvrit le site en 1961 et décida d'y bâtir une station.",
        "C'est l'œuvre majeure de Charlotte Perriand, la légendaire designer qui collabora avec Le Corbusier : de 1967 à la fin des années 1980, elle dirigea l'architecture des Arcs (avec les conseils de Jean Prouvé), imaginant les fameux immeubles étagés épousant la pente. Un patrimoine aujourd'hui mondialement reconnu.",
    ],
    "Flaine": [
        "Surnommée « le Bauhaus des Alpes », la station a été dessinée par Marcel Breuer, maître du Bauhaus et l'un des plus grands architectes du XXe siècle. Labellisée Patrimoine du XXe siècle en 2003, elle fut conçue sans voiture, sur un site entièrement vierge.",
        "Flaine est un musée à ciel ouvert : une « Tête de femme » monumentale de Picasso trône sur le Forum, aux côtés du « Boqueteau des 7 arbres » de Dubuffet et des « Trois Hexagones » de Vasarely, posés sur le toit de la galerie marchande.",
    ],
    "La Clusaz": [
        "C'est une véritable pépinière de champions : Candide Thovex, légende mondiale du freestyle, y a grandi sur les pentes de Balme (une piste porte désormais son nom), aux côtés d'Edgar Grospiron (or olympique en bosses en 1992), Régine Cavagnoud (championne du monde de super-G 2001) ou Vincent Vittoz.",
        "La Clusaz est aussi le berceau du reblochon fermier : certaines fermes de production se visitent... skis aux pieds.",
    ],
    "Le Grand-Bornand": [
        "Hôte de l'unique manche française de la LaVita IBU Coupe du monde de Biathlon, Le Grand-Bornand, fort de l'organisation réussie de sept éditions depuis 2013, se prépare à accueillir à nouveau cet événement mondial du 07 au 13 décembre 2026 mais également en 2028. L'occasion de voir briller les talents de l'équipe de France à domicile, dans l'enceinte du stade international Sylvie Becaert. Ces deux temps forts internationaux interviennent au Grand-Bornand alors même que la ville se prépare à accueillir les Jeux Olympiques et Paralympiques d'hiver de 2030.",
        "Le reblochon de Savoie, bien plus qu'un fromage… Avec une quarantaine de fermes en activité toute l'année et 2060 vaches, Le Grand-Bornand s'impose comme la première commune agropastorale de Haute-Savoie. Le Grand-Bornand est le berceau du reblochon fermier.",
    ],
    "Les Saisies": [
        "Le 1er août 1944, le col des Saisies fut le théâtre de l'un des plus importants parachutages d'armes de la Résistance française : en plein jour, des dizaines de bombardiers B17 américains larguèrent près de 900 containers pour armer le maquis du Beaufortain du capitaine Bulle. Un monument commémore l'opération.",
        "Le plateau a accueilli les épreuves de ski de fond et de biathlon des JO d'Albertville 1992 — et c'est le fief de la famille Piccard : Franck Piccard, enfant du pays, est devenu en 1988 à Calgary le tout premier champion olympique de super-G de l'histoire.",
    ],
    "La Rosière": [
        "On y skie entre deux pays : le domaine transfrontalier Espace San Bernardo relie La Rosière à La Thuile, en Italie, via le col du Petit-Saint-Bernard. La liaison à ski fonctionne depuis 1984, alors que la route du col est fermée tout l'hiver.",
        "Le col du Petit-Saint-Bernard (2 188 m) est chargé d'histoire : un cercle de pierres de l'âge du fer y est encore visible, une voie romaine le traversait... et selon la légende, Hannibal et ses éléphants y seraient passés en 218 av. J.-C. pour marcher sur Rome.",
    ],
    "Valloire": [
        "C'est la capitale française de la sculpture éphémère : chaque janvier depuis les années 1980, des artistes du monde entier s'affrontent lors des concours internationaux de sculptures sur glace puis sur neige — une tradition importée du Québec. L'été, place au concours de sculptures... sur paille et foin.",
        "Le village est le camp de base du mythique col du Galibier (2 642 m), l'un des géants du Tour de France, qu'on atteint après avoir franchi le col du Télégraphe.",
    ],
    "Saint-Gervais": [
        "Le Tramway du Mont-Blanc, taillé à la pioche dans la pente entre 1905 et 1913, est le train le plus haut de France : il grimpe jusqu'au Nid d'Aigle (2 400 m), au pied du glacier de Bionnassay. L'ambition initiale des bâtisseurs ? Atteindre... le sommet du Mont Blanc. La Première Guerre mondiale y mit fin.",
        "Peu le savent : le sommet du Mont Blanc (4 806 m) se trouve en partie sur le territoire de la commune de Saint-Gervais, qui en est la voie d'accès la plus directe — tout en étant aussi une cité thermale réputée.",
    ],
    "Les Houches": [
        "La station abrite la mythique « Verte des Houches », alias piste du Kandahar : tracée pour les Championnats du monde 1937 (les premiers organisés en France), c'est l'une des deux seules pistes françaises historiques de descente masculine de Coupe du monde, avec la Face de Bellevarde. Une noire de 870 m de dénivelé que les meilleurs avalent en deux minutes.",
        "Son nom de « Verte » ne dit rien de sa difficulté : il vient des sapins qui la bordent et donnent à sa glace des reflets verts. « Kandahar », lui, vient de la compétition Arlberg-Kandahar, baptisée en l'honneur d'un général britannique comte de... Kandahar, en Afghanistan.",
    ],
    "Chamrousse": [
        "C'est ici, aux JO de Grenoble 1968, que Jean-Claude Killy est entré dans la légende : triplé en or (descente, géant, slalom) sur les pistes de Casserousse et du Recoin — un exploit qu'aucun skieur masculin n'a réédité aux JO depuis. La descente s'était jouée à 8 centièmes devant son ami Guy Périllat.",
        "Détail d'époque : dès décembre 1967, des milliers de militaires furent envoyés damer les pistes olympiques... à pied.",
    ],
    "Arêches-Beaufort": [
        "Chaque mois de mars depuis 1986, la station accueille la Pierra Menta, la plus mythique course de ski-alpinisme au monde : quatre jours d'ascensions par équipes de deux sur les pentes du Grand-Mont, portée par tout un village et des centaines de bénévoles.",
        "La course tire son nom de la Pierra Menta, spectaculaire dent rocheuse de 150 m qui domine le Beaufortain. La légende raconte que le géant Gargantua, traversant le massif, aurait laissé tomber ce bloc en chemin.",
        "On est aussi ici au pays du beaufort, le « prince des gruyères » : les fermes mettent leur lait en commun deux fois par jour pour le fabriquer à la coopérative.",
    ],
    "Beaufort-sur-Doron": [
        "Beaufort est la capitale du fromage éponyme, le fameux « prince des gruyères » AOP, fabriqué à la coopérative laitière du village avec le lait des vaches tarines et abondances des alpages.",
        "Le territoire, surnommé « le petit Tyrol » pour ses chalets d'alpage, abrite quatre barrages hydroélectriques dont le spectaculaire lac de Roselend, et le hameau classé de Boudin, étagé sur près de 200 m de dénivelé.",
    ],
    "Bonneval-sur-Arc": [
        "C'est le seul village de Savoie classé parmi les « Plus Beaux Villages de France » : chalets de pierre aux toits de lauze, aucun fil électrique ni antenne visible — tout le village est inscrit au patrimoine national.",
        "Perché à 1 800 m au bout de la Haute-Maurienne, il se niche au pied du col de l'Iseran (2 764 m), le plus haut col routier des Alpes. Son hameau de l'Écot, figé dans le temps à 2 000 m, a servi de décor aux films « Belle et Sébastien ».",
    ],
    "Villard-de-Lans": [
        "Berceau de la luge en France, Villard-de-Lans a accueilli les épreuves de luge des JO de Grenoble 1968 sur la piste de la Balmette : 18 courbes, l'unique piste de luge de France à l'époque, considérée par les experts comme la plus belle du monde.",
        "Le Vercors est un haut lieu de la Résistance : le hameau de Valchevrière, camp de maquisards incendié par les nazis en juillet 1944, a été volontairement laissé en l'état, pierres noircies par le feu — seule la chapelle fut épargnée.",
        "La commune a même donné son nom à une vache : la « villarde », race locale à la robe froment, presque disparue après-guerre puis sauvée par des éleveurs passionnés.",
    ],
    "Autrans-Méaudre": [
        "Autrans est le berceau du ski de fond français : le village a accueilli les épreuves nordiques des JO de Grenoble 1968 (fond, biathlon, combiné, saut sur le tremplin du Claret), et la tradition du saut à ski y remonte à 1911 — les tremplins olympiques sont toujours en activité.",
        "Héritière des JO, la Foulée Blanche est née ici, et le domaine nordique dépasse aujourd'hui les 200 km de pistes — l'un des plus grands d'Europe.",
    ],
    "Samoëns": [
        "Le village est la terre des « Frahans », les maîtres tailleurs de pierre du Giffre : réunis en confrérie dès 1659, ils furent appelés sur les plus grands chantiers d'Europe — les fortifications de Vauban, les canaux de Napoléon, jusqu'en Pologne et en Louisiane. Ils parlaient même leur propre langage secret, le mourmé.",
        "Le jardin botanique alpin de la Jaÿsinia, créé en 1906, est un cadeau : Marie-Louise Cognacq-Jaÿ, née à Samoëns et fondatrice de La Samaritaine à Paris, l'offrit à son village natal — sur le coteau même où, enfant, elle gardait ses chèvres. On y trouve plus de 2 000 espèces des montagnes des cinq continents.",
    ],
    "Sixt-Fer-à-Cheval": [
        "Le village, classé parmi les « Plus Beaux Villages de France », a 80 % de son territoire en réserve naturelle — la plus vaste de Haute-Savoie (Sixt-Passy, 10 000 ha), royaume des bouquetins, aigles royaux et gypaètes barbus.",
        "Au bout de la route, au lieu-dit « Le Bout du Monde », s'ouvre le cirque du Fer-à-Cheval : le plus grand cirque montagneux des Alpes, dont les falaises laissent jaillir des dizaines de cascades à la fonte des neiges. Non loin, celle du Rouget, 90 m de chute, est surnommée « la Reine des Alpes ».",
        "La station est reliée au Grand Massif par la piste des Cascades, une bleue de 14 km.",
    ],
    "Brides-les-Bains": [
        "Curiosité : c'est une station thermale à 580 m d'altitude... qui donne accès au plus grand domaine skiable du monde. Choisie comme village olympique des JO d'Albertville 1992, elle a obtenu à cette occasion la télécabine de l'Olympe, qui la relie en une vingtaine de minutes à Méribel et aux 3 Vallées.",
        "Ses sources thermales, connues dès l'époque romaine et exploitées depuis le début du XIXe siècle, ont fait de Brides la station leader en France pour le traitement du surpoids — au point que ses restaurants et hôtels peuvent afficher un « label diététique » unique en France.",
    ],
    "Pralognan-la-Vanoise": [
        "Environ 70 % du territoire de la commune est classé en cœur du Parc national de la Vanoise — le tout premier parc national français, créé en 1963. Bouquetins, chamois et aigles royaux y sont chez eux.",
        "En 1992, le village a accueilli les épreuves de curling des JO d'Albertville (alors sport de démonstration) dans une patinoire construite pour l'occasion, devenue depuis un centre de loisirs où l'on peut toujours s'essayer au curling.",
        "Berceau de l'alpinisme en Savoie, le village est dominé par la Grande Casse (3 855 m), point culminant de la Savoie.",
    ],
    "Val Cenis": [
        "Le col du Mont-Cenis, juste au-dessus, est l'un des plus vieux passages des Alpes : Charlemagne, les pèlerins de la Via Francigena et les armées l'ont emprunté pendant des siècles. C'est Napoléon qui, au début du XIXe siècle, fit transformer l'antique chemin muletier en véritable route carrossable — celle qu'on emprunte encore.",
        "Le magnifique lac turquoise du plateau est artificiel : le barrage construit entre 1962 et 1968 a englouti sous ses eaux le lac naturel, l'hospice séculaire et ses chalets d'alpage. La combe, italienne jusqu'en 1947, n'est redevenue française qu'avec le traité de Paris.",
    ],
    "Bessans": [
        "L'emblème du village est... un diable. En 1857, un chantre facétieux en froid avec le curé sculpta un diable emportant un curé sous le bras et le déposa sous la fenêtre du prêtre. La statuette fit des allers-retours entre les deux fenêtres, jusqu'à ce qu'un touriste de passage la remarque et l'achète. Le commerce était né : les diables de Bessans se sculptent encore aujourd'hui.",
        "Le plateau de Bessans, à 1 750 m, est l'un des grands temples du ski nordique français : plus de 120 km de pistes tracées et un stade de biathlon où s'entraînent les équipes nationales.",
    ],
    "Aussois": [
        "Le village est gardé par la Barrière de l'Esseillon : cinq forts monumentaux bâtis au début du XIXe siècle par le royaume de Piémont-Sardaigne pour... se protéger de la France. Ils portent les prénoms de la famille royale (Victor-Emmanuel, Marie-Christine, Charles-Félix...) et n'ont jamais connu le feu.",
        "Anecdote savoureuse : quand la Savoie devint française en 1860, la France s'engagea à détruire les forts. Elle commença par le fort Charles-Félix... puis s'arrêta là, et occupa militairement les autres pendant des décennies.",
        "Non loin se dresse le monolithe de Sardières, aiguille rocheuse de 93 m surgissant en pleine forêt. C'est à son pied que fut inauguré, le 26 juin 1965, le Parc national de la Vanoise.",
    ],
    "Abondance": [
        "Abondance est probablement la seule commune de France à avoir donné son nom à la fois à une vallée, à un fromage AOP et à une race de vache. Rien que ça.",
        "Le fromage est né à l'abbaye : dès le Moyen Âge, les chanoines défrichèrent la vallée et élaborèrent les secrets de sa fabrication. En 1381, ils en expédièrent quinze quintaux au conclave d'Avignon chargé d'élire un pape.",
        "L'abbaye du XIIe siècle fut, en 1875, le tout premier édifice savoyard classé Monument historique. Son cloître gothique abrite un exceptionnel cycle de peintures murales du XVe siècle — une véritable bande dessinée médiévale.",
    ],
    "Le Revard": [
        "Le Revard est considéré comme l'une des toutes premières stations de ski de France : dès l'hiver 1908-1909, le chemin de fer à crémaillère inauguré en 1892 se mit à monter les skieurs depuis Aix-les-Bains, alors qu'il ne circulait jusque-là que l'été.",
        "La station s'équipa très tôt d'une patinoire, d'une piste de bobsleigh, de tremplins de saut... et, faute de remontées mécaniques dans les années 1930, de deux autochenilles qui tractaient les skieurs. En 1935, la Fédération française de ski y créa le premier centre de formation des moniteurs.",
    ],
    "La Féclaz": [
        "Avec Le Revard et Saint-François-de-Sales, La Féclaz forme le domaine Savoie Grand Revard : environ 150 km de pistes tracées, l'espace nordique le plus fréquenté de France.",
        "Ses immenses forêts d'épicéas et ses plateaux enneigés, en plein Parc naturel régional du Massif des Bauges, lui valent le surnom de « Petit Canada » savoyard.",
    ],
    "Savoie Grand Revard": [
        "Le domaine regroupe trois stations-villages du massif des Bauges — La Féclaz, Le Revard et Saint-François-de-Sales — pour former, avec environ 150 km de pistes, l'espace nordique le plus fréquenté de France.",
        "Surnommé le « Petit Canada » savoyard pour ses vastes forêts d'épicéas, le plateau offre en prime des panoramas plongeants sur le lac du Bourget.",
    ],
    "Les Contamines-Montjoie": [
        "Les deux tiers du territoire de la commune sont classés en réserve naturelle : créée en 1979, celle des Contamines-Montjoie est la plus haute réserve naturelle de France et le seul espace protégé de ce type sur le massif du Mont-Blanc, s'étageant du village (1 100 m) à l'aiguille de Tré-la-Tête (3 892 m).",
        "Au fond de la vallée, le sanctuaire baroque de Notre-Dame de la Gorge marque la fin de la route et le départ des sentiers : c'est un passage entre France et Italie depuis l'Antiquité — une voie romaine y est encore visible, aujourd'hui empruntée par le Tour du Mont-Blanc.",
    ],
    "Valmorel": [
        "Née en 1976 sur les plans de l'architecte Michel Bezançon, Valmorel a inauguré un genre nouveau : la « station de 4e génération », conçue comme un village savoyard traditionnel — bois, pierre, toits de lauze, fresques en trompe-l'œil et rue du Bourg entièrement piétonne. Son succès a lancé la mode de l'architecture néo-régionale en montagne.",
        "Le projet est né de l'association de deux communes voulant enrayer le dépeuplement de la vallée. La station est aujourd'hui reliée à Saint-François-Longchamp, Doucy et Celliers au sein du Grand Domaine.",
    ],
    "Orelle": [
        "C'est la seule des 3 Vallées à ne pas être... dans les 3 Vallées : perchée en Maurienne, Orelle est la porte d'entrée « par l'arrière » du plus grand domaine skiable du monde, reliée à Val Thorens par-dessus la crête.",
        "Depuis le village, deux télécabines parmi les plus rapides de France hissent skieurs et piétons jusqu'à la Cime Caron (3 200 m) en une vingtaine de minutes, pour un panorama à 360° sur plus de mille sommets — du Mont Blanc aux Alpes du Sud.",
        "Le dénivelé entre Orelle et la Pointe du Bouchet, point culminant des 3 Vallées, dépasse 1 400 m.",
    ],
    "Peisey-Vallandry": [
        "C'est ici que part le Vanoise Express, l'un des plus gros téléphériques du monde : deux cabines à deux étages de 200 personnes chacune, qui franchissent la vallée du Ponturin presque à plat, sans aucun pylône intermédiaire, à 380 m au-dessus du sol et à 45 km/h. Traversée : moins de 4 minutes.",
        "Inauguré fin 2003, c'est lui qui a donné naissance à Paradiski en reliant Les Arcs à La Plagne — plus de 400 km de pistes d'un coup.",
    ],
    "Peisey-Nancroix": [
        "La commune abrite la gare motrice du Vanoise Express, l'un des plus gros téléphériques du monde : ses cabines à deux étages emportent 200 personnes et traversent la vallée du Ponturin sans le moindre pylône intermédiaire.",
        "L'ouvrage a été conçu pour franchir la vallée sans la dénaturer — c'est lui qui, depuis 2003, relie Les Arcs à La Plagne pour former le domaine Paradiski.",
    ],
    "La Tania": [
        "C'est la dernière-née des 3 Vallées : sortie de terre en pleine forêt à la fin des années 1980, elle fut inaugurée en 1990-91 puis servit de village olympique annexe pendant les JO d'Albertville 1992, accueillant athlètes et journalistes.",
        "Son architecture est signée Jacques Labro — le même architecte qu'Avoriaz. Son nom vient du hameau de la Tagna, qui signifierait « la tanière de l'ours » en patois savoyard.",
    ],
    "Sainte-Foy-Tarentaise": [
        "Discrète voisine de Val d'Isère, Tignes et Les Arcs, Sainte-Foy est une station confidentielle née seulement en 1990 — et un paradis reconnu du freeride, avec de vastes espaces non damés et des itinéraires mythiques comme la descente sur Le Monal.",
        "Le hameau du Monal, perché à 1 874 m et classé pour son intérêt patrimonial et paysager, est l'un des plus beaux exemples de « montagnettes » de Tarentaise : des chalets de pierre et de bois des XVIIIe et XIXe siècles blottis autour d'une chapelle, face au glacier du Mont Pourri.",
    ],
    "Champagny-en-Vanoise": [
        "Le village abrite une tour de glace artificielle, l'un des rares équipements du genre en France, qui accueille des compétitions internationales de cascade de glace — et où les débutants peuvent s'initier à l'escalade sur glace.",
        "Son église baroque Saint-Sigismond, reconstruite en 1683, cache derrière une façade très sobre un intérieur éclatant d'or et d'angelots sculptés — un pur trésor de l'art baroque savoyard.",
        "À quelques kilomètres, le vallon de Champagny-le-Haut, ancienne vallée glaciaire fermée par la Grande Casse, est classé site naturel depuis 1992 et sert de porte d'entrée au Parc national de la Vanoise.",
    ],
    "Saint-Sorlin-d'Arves": [
        "Le village est blotti au pied du col de la Croix de Fer, l'un des cols mythiques du Tour de France, face aux trois Aiguilles d'Arves — silhouette dentelée emblématique de la Maurienne — et au glacier de l'Étendard.",
        "Sa coopérative fromagère de la vallée des Arves se visite : on y suit toutes les étapes de fabrication du beaufort et on descend dans les caves d'affinage.",
        "Le domaine des Sybelles, dont Saint-Sorlin est l'une des portes d'entrée, est né en 2003 de la liaison de six stations-villages.",
    ],
    "Le Corbier": [
        "Sortie de terre en un temps record — premiers travaux en 1966, inauguration en décembre 1967 —, c'est une « station intégrée » de troisième génération, 100 % piétonne et skis aux pieds, avec une galerie commerciale couverte reliant le haut et le bas de la station.",
        "Ses bâtiments portent des noms qui trahissent l'époque de la conquête spatiale : Ariane, Spoutnik, Soyouz, Baïkonour, Cosmos, Pégase...",
        "Le projet est né d'une urgence : le village de Villarembert se vidait, l'école n'avait plus que sept élèves et le préfet proposait sa fusion avec la commune voisine.",
    ],
    "La Toussuire": [
        "Perchée sur un vaste plateau d'alpage plein soleil à environ 1 750 m, La Toussuire est une habituée du Tour de France : la montée depuis Saint-Jean-de-Maurienne fait 18 km pour près de 1 100 m de dénivelé, et l'arrivée y a couronné plusieurs grands noms du peloton.",
        "Elle est l'une des six stations-villages reliées au sein du domaine des Sybelles, né en 2003.",
    ],
    "Saint-François-Longchamp": [
        "La station est posée sur la route du col de la Madeleine (1 993 m), l'un des géants du Tour de France. Détail méconnu : la première route de pierre fut construite vers 1938 par des réfugiés de la guerre d'Espagne, et le goudronnage ne fut achevé qu'en 1969, pour le premier passage du Tour.",
        "Le col relie deux vallées et deux stations : Valmorel côté Tarentaise, Saint-François-Longchamp côté Maurienne — désormais reliées à ski au sein du Grand Domaine.",
        "C'est près d'ici, en août 1921, que fut tué le dernier ours des Alpes françaises. Sa dépouille naturalisée est aujourd'hui exposée au muséum d'histoire naturelle de Grenoble.",
    ],
    "Valfréjus": [
        "C'est ici qu'est né le skwal en 1992 : une planche unique sur laquelle on se tient face à la pente, les deux pieds l'un devant l'autre, inventée par Patrick « Thias » Balmain, moniteur de Modane, et Manuel Jammes.",
        "La station a aussi vu naître le speed-riding, spectaculaire mélange de ski et de parapente — elle revendique la seule école de speed-riding au monde.",
        "Créée en 1983 sur le hameau du Charmaix, c'est l'une des plus jeunes stations de France. Son nom vient de la Pointe du Fréjus, sommet frontalier culminant à 2 936 m.",
    ],
    "La Norma": [
        "Ouverte en 1971 au-dessus de Modane, La Norma est une station entièrement piétonne : on y circule à pied ou à ski, jamais en voiture.",
        "Elle fait partie de l'Espace Haute Maurienne Vanoise, un forfait commun partagé avec Aussois, Val Cenis, Valfréjus et Bonneval-sur-Arc.",
    ],
    "Valmeinier": [
        "Le village a failli disparaître : à la fin des années 1970, il ne comptait plus que quelques dizaines d'habitants permanents. La création de la station a inversé la tendance — c'est aujourd'hui l'une des plus récentes de Maurienne.",
        "Autrefois, certains paysans de la vallée partaient l'hiver exercer un métier inattendu : ramoneurs, travaillant par deux, surtout dans la région parisienne et en Bretagne.",
        "Avec Valloire, Valmeinier forme le domaine Galibier-Thabor, environ 160 km de pistes.",
    ],
    "Les Karellis": [
        "Voici une station née d'une utopie : créée au milieu des années 1970 par Pierre Lainé, figure du tourisme social, elle fut conçue non pour le profit mais pour le partage — pas de spéculation immobilière, pas de voitures, des séjours tout compris en villages de vacances.",
        "Le modèle est resté unique en France : les terrains appartiennent à la commune de Montricher-Albanne, et les commerces et restaurants sont gérés en coopérative.",
    ],
    "Les Carroz": [
        "La station a été créée dès 1936, et son premier téléski, inauguré en 1939, était alors le plus long d'Europe : 1 600 m de long, douze minutes de montée.",
        "Avant le ski, la vallée vivait de l'horlogerie : de nombreux ouvriers horlogers travaillaient en sous-traitance pour les fabriques de la région de l'Arve.",
        "Perchée sur un plateau ensoleillé face au Mont Blanc, c'est l'une des portes historiques du Grand Massif (265 km de pistes avec Flaine, Samoëns, Morillon et Sixt).",
    ],
    "Morillon": [
        "Village-station de la vallée du Giffre, Morillon fait partie du Grand Massif, l'un des plus vastes domaines reliés de France (environ 265 km de pistes avec Flaine, Les Carroz, Samoëns et Sixt-Fer-à-Cheval).",
        "L'été, le lac aménagé de Morillon, avec sa plage surveillée en pleine montagne, est l'un des points de rendez-vous les plus prisés de la vallée.",
    ],
    "Praz-de-Lys Sommand": [
        "La station est double : deux plateaux d'alpage à 1 500 m, Praz de Lys côté Taninges et Sommand côté Mieussy, reliés l'hiver par les pistes et l'été par le col de la Ramaz.",
        "Ce col est un habitué du Tour de France, qui l'a franchi à plusieurs reprises. Théâtre en 2003 d'une échappée mémorable de Richard Virenque, il offre au sommet un panorama plein cadre sur le massif du Mont-Blanc.",
        "Le domaine nordique du plateau, avec ses dizaines de kilomètres de pistes tracées, compte parmi les plus beaux de Haute-Savoie.",
    ],
    "Saint-Jean-d'Aulps": [
        "Le village s'est construit autour de l'abbaye d'Aulps, fondée à la fin du XIe siècle et devenue l'un des plus importants monastères de la Savoie médiévale.",
        "Son destin est rocambolesque : vendue comme bien national après 1792, l'abbatiale fut pillée et démolie par les villageois en 1823 pour servir de carrière de pierres — les matériaux reconstruisirent l'église du village et empierrèrent les routes. Classée Monument historique en 1902, elle abrite aujourd'hui un centre d'interprétation unique en France sur la vie quotidienne des moines de montagne.",
    ],
    "Thollon-les-Mémises": [
        "Le village est millénaire : son nom est attesté avant l'an mil. Ce n'est qu'en 1995 qu'il a pris le nom de « Thollon-les-Mémises », en référence à sa station de ski.",
        "Les rochers des Mémises constituent le tout dernier relief préalpin du territoire français en allant vers le nord — d'où le panorama plongeant sur le lac Léman et la Suisse depuis les pistes.",
    ],
    "Montriond": [
        "Le lac de Montriond, étendue turquoise cernée de falaises et de forêts, est le plus grand lac du massif du Chablais. Au fond de la vallée, la cascade d'Ardent, site classé, se contemple depuis une passerelle en bois suspendue au-dessus du vide.",
        "Dans les falaises voisines subsistent les galeries d'anciennes ardoisières, exploitées jusque dans les années 1950 — l'ardoise a longtemps couvert les toits de toute la vallée.",
        "Juste au-dessus, le hameau des Lindarets est célèbre pour ses chèvres, qui déambulent librement entre les chalets tout l'été.",
    ],
    "La Chapelle d'Abondance": [
        "Le village possède certaines des fermes traditionnelles les plus spectaculaires de France : d'immenses bâtisses à galeries de bois sculptées, coiffées de hautes cheminées pyramidales en planches sous lesquelles on fumait et affinait les fromages.",
        "Son église Saint-Maurice arbore un clocher à triple bulbe, signature du baroque savoyard d'influence austro-italienne.",
        "La station est l'une des portes d'entrée des Portes du Soleil, le plus grand domaine transfrontalier au monde, qui relie une douzaine de stations françaises et suisses.",
    ],
    "Bernex": [
        "Le village vit sous le regard de la Dent d'Oche (2 222 m), sommet emblématique du Chablais dont la silhouette domine tout le paysage. Depuis le haut des pistes, la vue embrasse le lac Léman d'un côté et le Mont Blanc de l'autre.",
        "On y déguste le berthoud, plat emblématique du Chablais : du fromage d'Abondance fondu au four avec un trait de vin blanc et une pointe d'ail.",
    ],
    "Bellevaux-Hirmentaz": [
        "Le lac de Vallon, joyau de la vallée du Brevon, est né d'une catastrophe : un gigantesque glissement de terrain en 1943 barra la vallée et engloutit une partie du hameau, créant le lac que l'on voit aujourd'hui.",
        "La commune abrite aussi les vestiges de la chartreuse de Vallon, monastère fondé au XIIe siècle, et un jardin alpin consacré à la flore locale.",
    ],
    "Notre-Dame-de-Bellecombe": [
        "Le premier remonte-pente du village, un « télétraîneau » mis en service à Noël 1937, existe toujours : exposé devant la mairie, il a été remis en état par une poignée de passionnés et glisse encore l'hiver.",
        "Le village abrite aussi la Maison des Contes de Fées, musée insolite peuplé de saynètes animées et de personnages mis en scène par des jeux de lumière.",
        "La station fait partie de l'Espace Diamant, qui relie à ski six stations-villages du Val d'Arly et du Beaufortain (environ 192 km de pistes).",
    ],
    "Crest-Voland": [
        "Longtemps simple hameau de Saint-Nicolas-la-Chapelle, difficile d'accès de l'autre côté des gorges de l'Arly, Crest-Voland possède sa propre église depuis 1585 et n'est devenu paroisse autonome qu'au XVIIe siècle.",
        "Son territoire correspond à une ancienne zone d'essartage : on y semait autrefois les grains sur brûlis, une pratique ancestrale de défrichement.",
    ],
    "Flumet": [
        "Perché au-dessus des gorges de l'Arly, Flumet a longtemps été un bourg de passage stratégique entre la Savoie et le Faucigny, avec ses hautes maisons accrochées au bord du vide.",
        "Le village fait partie du domaine du Val d'Arly, relié à Notre-Dame-de-Bellecombe et Praz-sur-Arly, lui-même intégré à l'Espace Diamant (environ 192 km de pistes).",
    ],
    "Praz-sur-Arly": [
        "Voisine immédiate de la très chic Megève, Praz-sur-Arly a gardé son visage de village de montagne — et son domaine relie Flumet et Notre-Dame-de-Bellecombe au sein du Val d'Arly.",
        "La plaine du village est un haut lieu du vol libre : ses vastes espaces dégagés face au massif du Mont-Blanc en font l'un des sites de parapente et de montgolfière les plus prisés des Alpes du Nord.",
    ],
    "Combloux": [
        "C'est Victor Hugo qui lui a offert son surnom : « la perle des Alpes dans son écrin de glaciers ». Le village fait face au Mont Blanc, avec un panorama à 360° sur les Aravis et les aiguilles de Warens.",
        "Son église Saint-Nicolas possède l'un des plus beaux clochers à bulbe de Savoie : 45 mètres de haut, double bulbe, galeries octogonales et flèche métallique faite de milliers de plaquettes d'acier. Classé Monument historique depuis 1971.",
        "Le village abrite le premier plan d'eau biotope de France ouvert à la baignade : plus de 10 000 plantes aquatiques y régénèrent l'eau, sans le moindre produit chimique.",
    ],
    "La Giettaz": [
        "Petit village-station niché au pied du col des Aravis, La Giettaz relie son domaine à Megève et Combloux au sein des Portes du Mont-Blanc.",
        "Son église Saint-Pierre-aux-Liens, joyau du baroque savoyard, abrite un retable spectaculaire — le village est aussi une étape du Sentier du Baroque du Val d'Arly.",
    ],
    "Hauteluce": [
        "Le village est une étape des « Chemins du Baroque » : son église Saint-Jacques d'Assyrie, classée Monument historique, aligne clocher à bulbe, trompe-l'œil en façade, retable à baldaquin et chaire en noyer.",
        "Au centre du village se dresse un tilleul spectaculaire planté à la Révolution — il a donc plus de deux siècles.",
        "Hauteluce a la particularité d'ouvrir sur deux domaines skiables distincts : Les Saisies et l'Espace Diamant d'un côté, le col du Joly et Les Contamines de l'autre.",
    ],
    "Les 7 Laux": [
        "La station est née de la volonté d'un syndicat de sept communes voulant développer leur montagne : il fallut près de quinze ans entre le projet initial (1962) et les premiers lits touristiques (1977).",
        "Elle est répartie sur trois sites et deux versants — Prapoutel et Pipay côté Grésivaudan, Le Pleynet côté Haut-Bréda — ce qui en fait le plus grand domaine skiable de la chaîne de Belledonne.",
        "Prapoutel et Le Pleynet ont chacune accueilli une arrivée d'étape du Tour de France, en 1980 et 1981.",
    ],
    "Col de Porte": [
        "Le col abrite l'un des observatoires de la neige les plus précieux au monde : le Centre d'études de la neige de Météo-France y mesure le manteau neigeux sans interruption depuis l'hiver 1960-61, livrant l'une des plus longues séries nivologiques existantes.",
        "Ces données sont devenues un témoin du changement climatique : en soixante ans, l'épaisseur moyenne de neige y a diminué d'environ 40 cm et la température hivernale a gagné environ 1 °C.",
        "Le site est si précieux qu'il est protégé par un grillage — pour éviter que les skieurs de la station voisine ne viennent piétiner la neige à étudier.",
    ],
    "Saint-Pierre-de-Chartreuse": [
        "Le massif de la Chartreuse est l'un des berceaux du ski français : dès 1907, des skieurs dévalaient les prairies du Sappey, et en 1927 le massif comptait déjà trois stations — dont Saint-Pierre-de-Chartreuse, équipée d'une piste de bobsleigh à Perquelin.",
        "Le village est surtout connu pour le monastère de la Grande Chartreuse, maison mère de l'ordre fondé en 1084, dont les moines gardent le secret de la fameuse liqueur verte.",
    ],
    "Semnoz - Annecy": [
        "Surnommée « le balcon des Alpes », la station domine Annecy à seulement vingt minutes de la ville — et depuis le crêt de Châtillon (1 699 m), le panorama embrasse le Mont Blanc, les Aravis, le Jura... et trois des grands lacs de Savoie : Annecy, Le Bourget et une partie du Léman.",
        "Le tourisme y est ancien : le premier hôtel-restaurant du Semnoz accueillait déjà les curieux en 1872, bien avant que les premières pistes ne soient aménagées à la fin des années 1960.",
        "Fait rare pour une station de ski : on peut y monter en bus urbain depuis Annecy, skis sur le dos.",
    ],
    "Corrençon-en-Vercors": [
        "Dernier village avant les Hauts Plateaux, Corrençon a des airs de bout du monde : c'est la porte d'entrée de la réserve naturelle des Hauts Plateaux du Vercors, la plus grande réserve naturelle terrestre de France métropolitaine.",
        "Curiosité estivale : le village abrite un golf 18 trous en pleine montagne, taillé entre clairières et forêt d'épicéas, souvent cité parmi les plus beaux parcours de montagne d'Europe.",
    ],
    "Les Aillons-Margeriaz": [
        "La station a la particularité d'être double, sur deux versants différents et deux montagnes distinctes : Aillons-Margériaz 1000 sur le mont Pelat et Aillons-Margériaz 1400 sur le mont Margériaz, séparés par une douzaine de kilomètres. Nées séparément (1964 puis 1980), les deux stations ont fusionné en 1990.",
        "Le domaine se trouve au cœur du Parc naturel régional du Massif des Bauges, labellisé Géoparc mondial UNESCO pour la richesse de son patrimoine géologique — le mont Margériaz est notamment célèbre pour ses lapiaz et son réseau de gouffres.",
    ],
    "Auris-en-Oisans": [
        "Le village est surnommé le « Nid d'aigle » : il est perché sur une vallée suspendue creusée par le glacier de la Romanche. Jusqu'en 1895, on n'y accédait que par un sentier vertigineux, « la cheminée d'Auris ».",
        "La station est bordée par la forêt de Piégut, réputée être la plus haute forêt d'épicéas d'Europe.",
        "Le nom d'Auris viendrait tout simplement de « à l'abri » — et la station, créée en 1970, revendique environ 300 jours de soleil par an, face à la Meije et aux Écrins.",
    ],
    "Alpe du Grand Serre": [
        "C'est l'une des plus anciennes stations du Dauphiné : le premier téléski, celui du Petit Mollard, fut construit dès 1937, accompagné d'un hôtel de 60 chambres. On skiait déjà sur ces pentes bien avant, depuis la fin du XIXe siècle.",
        "La station se trouve sur la commune au nom peu engageant de La Morte — un nom qui vient de la géologie : le vallon est une « vallée morte », abandonnée par ses eaux après la fonte des glaciers.",
        "Ici, pas de grand ensemble urbain : la station est éparpillée en hameaux (la Blache, le Couvent, le Désert...) entre lesquels les exploitations agricoles reprennent leurs droits l'été.",
    ],
    "Lans-en-Vercors": [
        "Lans a inventé un modèle : le « stade de neige », une station de proximité sans hébergement, pensée pour les skieurs à la journée avec des équipements volontairement légers pour ne pas dénaturer le site. Le concept y a pris ce nom officiel en 1975.",
        "Les téléskis y ont été délibérément préférés aux télésièges, par souci de rationalité — pour maintenir des tarifs accessibles.",
    ],
    "Gresse-en-Vercors": [
        "Le village-station est dominé par le Grand Veymont (2 341 m), point culminant du massif du Vercors, dont l'immense muraille rocheuse ferme l'horizon.",
        "Il se trouve aux portes de la réserve naturelle des Hauts Plateaux du Vercors, plus vaste réserve naturelle terrestre de France métropolitaine — territoire des bouquetins réintroduits et des grands espaces sans route.",
    ],
    "Col de Rousset": [
        "Le col est le point de départ de la Grande Traversée du Vercors, qui rejoint Villard-de-Lans à ski de fond l'hiver, à VTT ou à cheval l'été, en franchissant les hauts plateaux.",
        "À quelques kilomètres se trouve le stade de biathlon Raphaël Poirée, du nom du quadruple champion du monde, qui a grandi dans la région.",
        "Le col marque une frontière climatique nette : d'un côté le Vercors humide et boisé, de l'autre le Diois et ses paysages déjà méditerranéens.",
    ],
    "Font d'Urle": [
        "Surnommé « la petite Laponie », ce plateau d'alpage aux allures de toundra est l'un des meilleurs spots de snowkite de France : les crêtes balayées par le vent offrent une aérologie remarquable pour se faire tracter par une voile.",
        "Hors saison, le plateau dévoile un spectaculaire paysage karstique — lapiaz sculptés par l'érosion et scialets, ces gouffres verticaux typiques du Vercors — et l'on y croise des mouflons sur les crêtes.",
    ],
    "Lus-la-Jarjatte": [
        "Le vallon de la Jarjatte est un site inscrit : une station-village minuscule blottie au fond d'un cirque, entourée par les plus hauts sommets de la Drôme.",
        "Le hameau se trouve tout près des sources du Buëch, à la charnière entre le Vercors à l'ouest et le Dévoluy à l'est.",
    ],
    "Montchavin-Les Coches": [
        "Montchavin est né d'un pari : plutôt que de bâtir une station neuve en altitude, le maire choisit en 1972 de faire renaître un vieux hameau déserté et à moitié en ruines. Le village a gardé ses chalets de bois et de pierre, sa chapelle et même une ferme en activité.",
        "Les Coches, sa station jumelle, n'a vu le jour qu'en 1980, 200 mètres plus haut.",
        "Le site est aujourd'hui au centre névralgique de Paradiski : c'est de là que part le Vanoise Express vers Les Arcs — un emplacement idéal, sachant qu'il faut environ quatre heures pour traverser le domaine d'un bout à l'autre.",
    ],
    "Saint-Jean-d'Arves": [
        "Village traditionnel étiré en hameaux face aux trois Aiguilles d'Arves, Saint-Jean est l'une des six stations réunies en 2003 pour former les Sybelles, l'un des plus grands domaines reliés de France.",
        "Toutes les remontées des Sybelles convergent vers l'Ouillon (2 431 m), réputé être la plus haute montagne à herbe d'Europe — d'où les vastes pentes dégagées et sans obstacle du domaine.",
    ],
    "Saint-Colomban-des-Villards": [
        "Blotti dans la vallée des Villards, au confluent du Glandon et sur la route du col du même nom, le village a longtemps vécu à l'écart — on y parlait encore le patois local des Colognons.",
        "Son raccordement au domaine des Sybelles en décembre 2003 a fait passer d'un coup ce petit village d'une poignée de téléskis à l'un des plus grands domaines skiables reliés de France.",
    ],
    "Les Bottières": [
        "Petite station-village posée sur un balcon ensoleillé au-dessus de Saint-Jean-de-Maurienne, Les Bottières est l'une des six stations réunies en 2003 pour créer le domaine des Sybelles.",
        "Cette fusion fut l'œuvre d'un homme, l'exploitant Gaston Maulin, qui porta pendant des années le projet de relier ces villages-stations épars en un seul grand domaine.",
    ],
    "Bramans": [
        "Le village est bâti sur une antique voie romaine qui franchissait le Petit Mont-Cenis et le col Clapier — un passage par lequel, selon une hypothèse tenace, Hannibal et ses éléphants auraient traversé les Alpes.",
        "Ses vieilles rues sont bordées de maisons à voûtes couvertes de lauzes, architecture typique de la Haute-Maurienne.",
        "Depuis 2017, Bramans fait partie de la commune nouvelle de Val-Cenis, qui est devenue par sa superficie la deuxième plus grande commune de France métropolitaine, derrière Arles.",
    ],
    "Termignon": [
        "Le village est l'une des portes du Parc national de la Vanoise, où agriculture de montagne et tourisme cohabitent encore : c'est de là que partent les accès au Plan du Lac, l'un des plus beaux belvédères du parc sur les glaciers de la Vanoise.",
        "Depuis 2017, Termignon est le siège de la commune nouvelle de Val-Cenis, née de la fusion de cinq villages — choisi non pas parce qu'il était le plus peuplé, mais parce qu'il était le plus central.",
    ],
    "Albiez-Montrond": [
        "La station est double : deux villages de montagne, Albiez-le-Vieux et Albiez-le-Jeune, se partagent le balcon au-dessus de la vallée de l'Arvan.",
        "Le territoire de la commune s'étage de 738 m à plus de 3 300 m d'altitude — un dénivelé de plus de 2 500 m, rare pour une commune de quelques centaines d'habitants.",
    ],
    "Col de Marcieu": [
        "Petite station perchée sur le plateau des Petites Roches, au pied des grandes falaises calcaires de Chartreuse, elle a fait de sa taille un atout : on se gare et on est déjà au pied des pistes, sans un mètre de marche.",
        "Confrontée à un enneigement capricieux, elle s'est réinventée en « espace ludique » : luge, snow-tubing et snake-gliss — ce train de petites luges assemblées où c'est la première qui pilote et les dernières qui prennent le plus de sensations.",
    ],
    "Col d'Ornon": [
        "Le col (1 360 m) relie le Bourg-d'Oisans à la Matheysine et se trouve dans l'aire d'adhésion du Parc national des Écrins, entre les massifs du Taillefer et des Grandes Rousses.",
        "Bien moins célèbre que ses voisins de l'Oisans, il a pourtant été emprunté par le Tour de France — notamment lors de la mythique étape de 2013 qui gravissait deux fois l'Alpe d'Huez.",
    ],
    "Chamonix": [
        "C'est ici que sont nés les Jeux Olympiques d'hiver : du 25 janvier au 5 février 1924, Chamonix a accueilli la « Semaine Internationale des Sports d'Hiver », rétroactivement reconnue comme les premiers JO d'hiver de l'histoire — 258 athlètes de 16 nations, au pied du mont Blanc. Détail savoureux : le ski alpin n'y figurait même pas.",
        "Berceau mondial de l'alpinisme depuis la première ascension du mont Blanc (4 806 m) en 1786, la vallée a vu défiler tous les pionniers de la montagne, de Roger Frison-Roche à Gaston Rébuffat.",
    ],
    "Val d'Isère": [
        "Le Club des Sports de Val d'Isère, fondé en 1935 par l'Alsacien Charles Diebold, est le club de ski le plus titré au monde : Henri Oreiller (premier champion olympique de ski français, en 1948), les sœurs Goitschel, Jean-Claude Killy, Clément Noël... 21 médailles d'or olympiques et mondiales au total.",
        "Jean-Claude Killy, arrivé au village à 3 ans, a réalisé ici son triplé olympique légendaire de 1968 — le domaine relié avec Tignes a longtemps porté son nom, l'« Espace Killy ». En 1992, les épreuves masculines des JO d'Albertville se sont disputées sur la mythique face de Bellevarde.",
        "La station est desservie par la plus haute route des Alpes, celle du col de l'Iseran (2 764 m), inaugurée en 1937.",
    ],
    "Tignes": [
        "L'histoire de Tignes commence par un drame : en 1952, le vieux village savoyard a été dynamité puis englouti sous les eaux du barrage du Chevril — alors le plus haut d'Europe — malgré la résistance acharnée de ses 387 habitants, évacués par les CRS. Quand le niveau du lac baisse, les vestiges remontent parfois à la surface.",
        "Renée de ses cendres sur les hauteurs, Tignes est devenue l'une des plus grandes stations des Alpes, avec le glacier de la Grande Motte (3 456 m) qui permet même de skier en été.",
        "En 1992, la station a accueilli les épreuves de ski artistique des JO d'Albertville, ainsi que les Jeux Paralympiques d'hiver.",
    ],
    "Courchevel": [
        "Née le 3 mai 1946 sur le plateau vierge des Tovets, Courchevel est la première station française créée ex nihilo, entièrement pensée « skis aux pieds » — à l'origine un projet à vocation sociale du département de la Savoie, devenu... la station la plus huppée du monde, avec ses palaces et la plus forte concentration d'étoiles Michelin de toutes les stations de ski.",
        "Son altiport, inauguré en 1961 en plein milieu des pistes, est légendaire : sa piste courte et inclinée en fait l'un des aéroports les plus spectaculaires du monde. À l'époque, les clients venaient prendre leur avion... à skis.",
        "Courchevel est l'une des portes des 3 Vallées, le plus grand domaine skiable du monde avec 600 km de pistes.",
    ],
    "Val Thorens": [
        "À 2 300 m, c'est la plus haute station d'Europe — un site jugé si extrême que personne n'en voulait à l'époque du Plan Neige. Ouverte à Noël 1971 avec 3 téléskis, ses pylônes furent coulés à l'hélicoptère, une première.",
        "Station de tous les records : premier Funitel au monde (1990), et élue « meilleure station de ski du monde » aux World Ski Awards pour la dixième fois. Ici, la neige tient de novembre à mai.",
    ],
    "Les Menuires": [
        "La station doit son nom aux anciennes mines de charbon exploitées autrefois par les habitants de la vallée des Belleville.",
        "En 1992, Les Menuires ont été site olympique des JO d'Albertville : le slalom messieurs s'y est disputé.",
    ],
    "Saint-Martin-de-Belleville": [
        "Ce village savoyard authentique des 3 Vallées abrite une légende gastronomique : La Bouitte (« petite maison » en patois), née en 1976 dans un champ de pommes de terre acheté par René Meilleur, autodidacte complet. Avec son fils Maxime, ancien biathlète de l'équipe de France juniors, il a décroché 3 étoiles Michelin en 2015 — sans jamais avoir suivi d'école de cuisine.",
    ],
    "Méribel": [
        "Méribel doit son existence à un Écossais : le colonel Peter Lindsay, qui, cherchant en 1938 une alternative aux stations autrichiennes annexées par l'Allemagne, tomba amoureux de la vallée des Allues, guidé par le champion Émile Allais. Il imposa une charte architecturale stricte — bois, pierre, toits de lauze — toujours en vigueur aujourd'hui.",
        "La designer Charlotte Perriand, collaboratrice de Le Corbusier, a signé la décoration du premier chalet-hôtel de la station ; ne pouvant la payer, Lindsay lui offrit un terrain où elle bâtit son propre chalet.",
        "En 1992, Méribel a été l'un des grands sites des JO d'Albertville : toutes les épreuves féminines de ski alpin et 46 matchs de hockey sur glace s'y sont disputés.",
    ],
    "Avoriaz": [
        "Avoriaz est le rêve fou de Jean Vuarnet, enfant de Morzine devenu champion olympique de descente en 1960 (et inventeur de la position de l'œuf) : à 27 ans, il abandonne sa carrière pour bâtir une station 100 % sans voiture sur un plateau vierge à 1 800 m. Ouverte en 1966, on s'y déplace toujours à ski, à pied ou en traîneau.",
        "Son architecture organique avant-gardiste, signée Jacques Labro (Prix de Rome à 26 ans), épouse les courbes de la montagne — l'hôtel des Dromonts, immense pomme de pin de bois, en est l'emblème. L'ensemble est labellisé « Architecture contemporaine remarquable ».",
        "La station a longtemps accueilli le mythique Festival du film fantastique d'Avoriaz (1973-1993), qui a révélé de nombreux réalisateurs au public français.",
    ],
    "Morzine": [
        "Village pionnier : dès 1934, les Morzinois, empruntant eux-mêmes les fonds nécessaires, construisent le téléphérique du Pléney — le deuxième téléphérique pour skieurs de France après Chamonix. À l'époque, beaucoup le prenaient... juste pour la vue sur les Alpes.",
        "Longtemps avant le ski, la richesse de Morzine venait de ses ardoisières : les toits d'ardoise des chalets du village en témoignent encore.",
        "Morzine est au cœur des Portes du Soleil, immense domaine franco-suisse de 12 stations et 650 km de pistes, entre lac Léman, Dents du Midi et mont Blanc.",
    ],
    "Les Gets": [
        "Le village abrite un musée unique en France : le Musée de la Musique Mécanique, installé dans un ancien presbytère, avec plus de 900 instruments — boîtes à musique, orgues de Barbarie, limonaires, automates et pianos mécaniques.",
        "L'été, Les Gets est un haut lieu mondial du VTT : la station a accueilli à plusieurs reprises les Championnats du monde de mountain bike et des étapes du Tour de France.",
    ],
    "Châtel": [
        "Blottie à la frontière suisse, Châtel a une longue histoire de... contrebande : pendant des siècles, sel, tabac, café et fromages passaient clandestinement la frontière par les sentiers de montagne. La Vieille Douane du village, transformée en centre d'interprétation, raconte le jeu du chat et de la souris entre douaniers et contrebandiers.",
        "Le village n'a pas renié ses racines paysannes : une quarantaine de familles d'agriculteurs et plus de 800 vaches de race Abondance y produisent toujours le fameux fromage d'Abondance, AOC depuis 1990.",
    ],
    "Megève": [
        "Megève est née d'un caprice de baronne : lassée de croiser des Allemands à Saint-Moritz après la Première Guerre mondiale, Noémie de Rothschild envoya son moniteur de ski chercher un site français pour créer un « Saint-Moritz à la française ». Coup de foudre pour Megève : palace dès 1921, golf en 1923... L'aristocratie européenne suivit, le roi Albert Ier de Belgique parmi les premiers visiteurs.",
        "Dans les années 1960-70, la station était le rendez-vous de la jet-set — Jean Cocteau la surnommait « le 21e arrondissement de Paris ».",
    ],
    "Alpe d'Huez": [
        "Ses 21 virages sont le monument le plus mythique du Tour de France : gravis pour la première fois le 10 juillet 1952 (victoire de Fausto Coppi), ils sont devenus l'arrivée au sommet la plus empruntée de l'histoire de l'épreuve. Chaque lacet porte le nom d'un vainqueur, et le virage n°7 — le « virage des Hollandais » — est l'un des lieux de fête les plus fous du sport mondial.",
        "Détail méconnu : les numéros des 21 virages étaient à l'origine de simples bornes... destinées à guider les chasse-neige.",
    ],
    "Le Lioran": [
        "Le Lioran possède sa propre gare SNCF, sur la ligne Figeac–Arvant, avec un téléski partant directement du parvis de la gare — une configuration unique en France, permettant de venir skier en train.",
        "La station est implantée au pied du Plomb du Cantal (1 855 m), point culminant des monts du Cantal et l'un des plus grands stratovolcans d'Europe.",
        "Avec 60 km de pistes, c'est le plus grand domaine skiable du Massif Central.",
    ],
    "Super Besse": [
        "Créée en 1961 à l'initiative de Germain Gauthier, champion de ski de fond auvergnat, sur les pentes du Puy de Sancy (1 885 m), le plus haut sommet du Massif Central.",
        "Le Tour de France cycliste y a fait étape à deux reprises, en 2008 et 2011.",
    ],
    "Le Mont Dore": [
        "L'une des toutes premières stations de sports d'hiver françaises : son téléphérique, inauguré le 17 janvier 1937, fut le tout premier du Massif Central.",
        "Le funiculaire du Capucin, construit en 1898, est le premier funiculaire électrique de France ; il est aujourd'hui inscrit au titre des Monuments historiques.",
        "La Dordogne prend sa source au Mont-Dore, à la confluence de la Dore et de la Dogne.",
    ],
    "Chastreix-Sancy": [
        "La plus petite station du massif du Sancy, créée en 1961, au cœur de la Réserve naturelle nationale de Chastreix-Sancy — réputée pour son ski hors-piste plus « sauvage » que ses voisines.",
    ],
    "Chalmazel": [
        "Unique station de ski alpin du département de la Loire, sous Pierre-sur-Haute (1 631 m), point culminant des monts du Forez.",
        "L'ancienne télécabine de Pierre-sur-Haute, inaugurée en 1967 par Antoine Pinay, a connu une seconde vie après son démontage : une partie de ses cabines a été revendue à la station iranienne de Pooladkaf, dans les monts Zagros, où elles circulent toujours depuis 2009.",
    ],
    "La Loge des Gardes": [
        "Unique station de ski alpin du département de l'Allier, sur les Pierres du Jour (1 164 m), point culminant des monts de la Madeleine, en pleine forêt domaniale de l'Assise.",
    ],
    "Laguiole": [
        "Plus grande station de ski de l'Aveyron, organisée sur deux secteurs (La Source et Le Bouyssou), reliée au domaine nordique de l'Espace Aubrac.",
    ],
    "La Croix de Bauzon": [
        "Unique station de ski alpin en exploitation du département de l'Ardèche, sur les pentes du massif du Tanargue, avec un premier téléski installé dès 1937.",
    ],
    "Le Bleymard-Mont Lozère": [
        "Unique station de ski alpin du département de la Lozère, au pied du Pic de Finiels (1 702 m), point culminant du Mont Lozère, dans le Parc national des Cévennes.",
    ],
    "Les Estables-Mézenc": [
        "Les Estables est le plus haut village d'Auvergne (environ 1 350 m), au pied du Mont Mézenc (1 753 m), 3ᵉ sommet du Massif Central, connu pour son vent local caractéristique, la « burle ».",
    ],
    "Brameloup": [
        "Station de l'Aubrac (ski alpin arrêté depuis novembre 2026), sous le Suc de Born (1 388 m) — avec Laguiole, l'un des deux berceaux historiques du ski aveyronnais depuis les années 1970.",
    ],
    "Alti Aigoual": [
        "Unique station de sports d'hiver du département du Gard, sur les pentes du Mont Aigoual (1 567 m), point culminant du Gard. Le sommet abritait le dernier observatoire météorologique de montagne habité de France, automatisé fin décembre 2023.",
    ],
    "Prabouré": [
        "Petite station familiale des monts du Forez, la plus proche de Saint-Étienne, où le ski se pratique depuis 1954.",
    ],
    "Le Guéry": [
        "Site essentiellement nordique au col de Guéry ; le lac de Guéry, à environ 1 244 m, est le plus haut lac d'Auvergne, d'origine à la fois glaciaire et volcanique.",
    ],
    "La Chaise-Dieu": [
        "Ce n'est pas un domaine de ski alpin mais un site de ski de fond, connu pour son abbaye Saint-Robert (XIᵉ siècle) et son festival de musique classique créé en 1966 par le pianiste Georges Cziffra.",
    ],
}

STATION_ORIENTATION = {
    "Ghisoni - Capanelle": {
        "expo": "Est", "expo_deg": 90,
        "village_txt": "La station est un domaine skiable de petite taille sans village indépendant : la zone d'accueil (parkings, location, restauration) se trouve directement au pied des pistes, sur le flanc est du Monte Renoso.",
        "village_impact": "Le soleil arrive tôt le matin sur la zone d'accueil mais décline plus vite en début d'après-midi qu'une exposition sud — prévoir une petite laine pour l'après-midi.",
        "pistes_impact": "Exposition est confirmée par deux sources indépendantes : les pistes gardent une neige plutôt correcte le matin, avant qu'elle ne se ramollisse en cours de journée.",
    },
    "Super Besse": {
        "expo": "Sud-Est", "expo_deg": 135,
        "village_txt": "Le village et le bas des pistes sont au même endroit, sur le versant sud-est du Puy de Sancy — même exposition pour skier et pour se promener en station.",
        "village_impact": "Ambiance ensoleillée et chaleureuse, terrasses agréables même en plein hiver dès la matinée.",
        "pistes_impact": "L'exposition sud-est apporte un bel ensoleillement mais fait fondre la neige de surface plus vite qu'un versant nord — les meilleures conditions sont souvent le matin.",
    },
    "Le Mont Dore": {
        "expo": "Nord / Nord-Est", "expo_deg": 25,
        "village_txt": "Attention, ici village et pistes ne sont pas au même endroit : Le Mont-Dore est une ville thermale ancienne installée en fond de vallée (vallée de la Dordogne), tandis que le domaine skiable est sur le versant nord/nord-est du Puy de Sancy, plus haut. L'ensoleillement précis du centre-ville n'est pas documenté avec certitude — seule l'exposition des pistes est confirmée.",
        "village_impact": "Ville nichée en fond de vallée, entourée de reliefs — un cadre thermal préservé mais qui limite naturellement le soleil direct par rapport à une station d'altitude.",
        "pistes_impact": "Le versant nord/nord-est conserve mieux la neige : Le Mont-Dore est régulièrement cité parmi les stations les plus enneigées de France.",
    },
    "Chastreix-Sancy": {
        "expo": "Ouest", "expo_deg": 270,
        "village_txt": "Le village-station est directement au pied des pistes, sur le versant ouest du Sancy — même exposition pour le village et pour skier.",
        "village_impact": "Le soleil accompagne la station plutôt en fin de journée qu'au petit matin.",
        "pistes_impact": "Exposition ouest confirmée par la commune et l'office de tourisme du Sancy.",
    },
    "Chalmazel": {
        "expo": "Est", "expo_deg": 90,
        "village_txt": "Le domaine est situé sur le versant est de Pierre-sur-Haute, le village-station étant au pied des pistes.",
        "village_impact": "Soleil du matin agréable, ombre qui s'installe plus tôt en fin d'après-midi.",
        "pistes_impact": "Exposition est confirmée par plusieurs sources — bonnes conditions de neige le matin.",
    },
    "La Croix de Bauzon": {
        "expo": "Nord", "expo_deg": 0,
        "village_txt": "La station est sur l'ubac (versant nord) du massif du Tanargue, zone d'accueil et pistes confondues.",
        "village_impact": "Ambiance plus fraîche et ombragée qu'un versant sud, avec parfois un vent sensible sur les crêtes.",
        "pistes_impact": "L'exposition nord permet à la neige de mieux se conserver dans la journée.",
    },
    "Le Bleymard-Mont Lozère": {
        "expo": "Nord", "expo_deg": 0,
        "village_txt": "Depuis le chalet d'accueil, le domaine alpin (7 pistes) s'étend au nord, tandis que le secteur nordique se déploie au sud — deux ambiances bien différentes selon le côté.",
        "village_impact": "Le chalet d'accueil profite d'un site ouvert ; le secteur alpin, orienté nord, est plus frais.",
        "pistes_impact": "L'exposition nord du domaine alpin favorise une meilleure tenue de la neige que le secteur nordique, plus au sud.",
    },
    "Cambre d'Aze": {
        "expo": "Nord", "expo_deg": 0,
        "village_txt": "La station est accessible par deux villages distincts, Eyne et Saint-Pierre-dels-Forcats, qui se partagent le domaine skiable orienté plein nord.",
        "village_impact": "Le climat y est réputé un peu plus frais que dans les stations voisines de Cerdagne, même si l'écart reste souvent limité au quotidien.",
        "pistes_impact": "L'exposition nord est la marque de fabrique de la station : la neige y gèle plus vite qu'ailleurs, ce qui rend les pistes plus techniques — un vrai plus pour les bons skieurs, moins pour les débutants.",
    },
}



EXPO_SUN_ICON = {
    "Nord": "🌥", "Nord-Est": "🌤", "Est": "☀️", "Sud-Est": "☀️",
    "Sud": "☀️", "Sud-Ouest": "☀️", "Ouest": "🌤", "Nord-Ouest": "🌥",
}

def render_anecdote_html(name):
    """Bloc 'Le saviez-vous ?' inséré dans l'onglet Infos, sous la description.
    Retourne une chaîne vide si aucune anecdote vérifiée n'existe pour cette station."""
    items = STATION_ANECDOTES.get(name)
    if not items:
        return ''
    texts = ''.join(f'<div class="ab-text">{t}</div>' for t in items)
    return f'''
          <div class="anecdote-box">
            <div class="ab-icon">💡</div>
            <div>
              <div class="ab-label">Le saviez-vous ?</div>
              {texts}
            </div>
          </div>'''

def render_expo_html(s):
    """Contenu complet de l'onglet 'Exposition' : orientation du village,
    boussole visuelle, impact sur l'ambiance et sur la neige.
    Retourne une chaîne vide si aucune donnée vérifiée n'existe — dans ce cas
    l'onglet entier (bouton + contenu) est omis de la page (voir render_page)."""
    name = s['name']
    o = STATION_ORIENTATION.get(name)
    if not o:
        return ''
    deg = o.get('expo_deg', 180)
    sun_icon = EXPO_SUN_ICON.get(o.get('expo', 'Sud'), '☀️')
    return f'''
        <div class="section">
          <div class="section-title">Orientation du village</div>
          <div class="compass-card">
            <div class="compass-wheel">
              <div class="cw-label cw-n">N</div>
              <div class="cw-label cw-s">S</div>
              <div class="cw-label cw-e">E</div>
              <div class="cw-label cw-w">O</div>
              <div class="cw-needle" style="height:38px;transform:translate(-50%,-100%) rotate({deg}deg)"></div>
              <div class="cw-sun">{sun_icon}</div>
            </div>
            <div class="compass-info">
              <div class="compass-expo-sub">Exposition</div>
              <div class="compass-expo">{o.get('expo','')}</div>
              <p style="font-size:.85rem;line-height:1.65;color:var(--text-mid);margin-top:8px">{o.get('village_txt','')}</p>
            </div>
          </div>
        </div>
        <div class="section" style="margin-bottom:0">
          <div class="section-title">Ce que ça change concrètement</div>
          <div class="expo-impact-grid">
            <div class="expo-impact-card">
              <div class="eic-icon">🏘️</div>
              <div class="eic-title">Ambiance au village</div>
              <div class="eic-text">{o.get('village_impact','')}</div>
            </div>
            <div class="expo-impact-card">
              <div class="eic-icon">❄️</div>
              <div class="eic-title">Qualité de la neige</div>
              <div class="eic-text">{o.get('pistes_impact','')}</div>
            </div>
          </div>
        </div>'''

# Charger les données depuis index.html (page de recherche)
script_dir = os.path.dirname(os.path.abspath(__file__))
root_dir = os.path.dirname(script_dir)
recherche_path = os.path.join(root_dir, 'index.html')   # la recherche est la page d'arrivée (index.html)

with open(recherche_path, 'r', encoding='utf-8') as f:
    content = f.read()

# Données des stations : fichier unique stations-data.js (à la racine du site)
with open(os.path.join(root_dir, 'stations-data.js'), 'r', encoding='utf-8') as _f:
    _data_js = _f.read()
m = re.search(r'window\.SF_DATA\s*=\s*(\[.*\]);', _data_js, re.DOTALL)
if not m:
    print("ERREUR: window.SF_DATA non trouvé dans stations-data.js")
    sys.exit(1)

def to_photo_slug(name):
    """Slug pour les noms de fichiers photos : tout en minuscules,
    sans accents, sans tirets, sans espaces, sans apostrophes.
    Convention : 'Val Thorens' -> 'valthorens', 'Saint-Lary-Soulan' -> 'saintlarysoulan',
    'Alpe d'Huez' -> 'alpedhuez', 'Chamonix' -> 'chamonix'."""
    import unicodedata
    nfkd = unicodedata.normalize('NFKD', name)
    ascii_only = nfkd.encode('ASCII', 'ignore').decode('ASCII')
    return re.sub(r'[^a-z0-9]', '', ascii_only.lower())

def get_station_photos(name):
    """Détecte toutes les photos uploadées pour une station.
    Pattern : {photo_slug}1.jpg, {photo_slug}2.jpg, ... (jusqu'au premier trou, max 20).
    Slug photo = lowercase, no accents, no separators (e.g. valthorens1.jpg).
    Supporte .jpg, .jpeg, .png, .webp.
    Retourne une liste de chemins relatifs ('../img/...') ou liste vide."""
    pslug = to_photo_slug(name)
    photos = []
    for i in range(1, 21):
        found = None
        for ext in ('jpg', 'jpeg', 'png', 'webp', 'JPG', 'JPEG', 'PNG', 'WEBP'):
            p = os.path.join(root_dir, 'img', f'{pslug}{i}.{ext}')
            if os.path.exists(p):
                found = f'../img/{pslug}{i}.{ext}'
                break
        if not found:
            break  # stop au premier trou
        photos.append(found)
    return photos

def get_domaine_photos(slug):
    """Détecte toutes les photos uploadées pour un domaine skiable relié.
    Pattern : {slug-sans-tirets}1.jpg, {slug-sans-tirets}2.jpg, ... (jusqu'au premier trou, max 20).
    Ex : slug 'portes-du-soleil' -> fichiers portesdusoleil1.jpg, portesdusoleil2.jpg...
         slug '3-vallees' -> fichiers 3vallees1.jpg, 3vallees2.jpg...
    Même logique que get_station_photos, juste basée sur la clé du dict DOMAINES.
    Supporte .jpg, .jpeg, .png, .webp. Retourne une liste de chemins relatifs ('../img/...') ou liste vide."""
    dslug = slug.replace('-', '')
    photos = []
    for i in range(1, 21):
        found = None
        for ext in ('jpg', 'jpeg', 'png', 'webp', 'JPG', 'JPEG', 'PNG', 'WEBP'):
            p = os.path.join(root_dir, 'img', f'{dslug}{i}.{ext}')
            if os.path.exists(p):
                found = f'../img/{dslug}{i}.{ext}'
                break
        if not found:
            break  # stop au premier trou
        photos.append(found)
    return photos

def get_domaine_photos_smart(slug, d):
    """Photos d'un domaine skiable relié, avec cascade de fiabilité :
    1. Photos dédiées au domaine (portesdusoleil1.jpg, portesdusoleil2.jpg...)
    2. Sinon, recomposition automatique à partir des photos déjà uploadées pour les
       stations membres (1 photo par station qui en a, dans l'ordre du dict DOMAINES) —
       évite de dupliquer un upload déjà fait côté station.
    3. Sinon, 1 photo de secours Unsplash déterministe (jamais de hero vide).
    Retourne (liste_de_photos, source) où source vaut 'own', 'borrowed' ou 'placeholder'."""
    own = get_domaine_photos(slug)
    if own:
        return own, 'own'
    borrowed = []
    for station_name in d['stations']:
        sp = get_station_photos(station_name)
        if sp:
            borrowed.append(sp[0])
        if len(borrowed) >= 12:  # assez pour un carrousel, pas la peine d'aller plus loin
            break
    if borrowed:
        return borrowed, 'borrowed'
    return [pick_placeholder(d['name'], massif=d.get('massif'), w=1400)], 'placeholder'

# ─────────────────────────────────────────────────────────────────────────────
# PLANS DES PISTES — dossier plan-des-pistes/ (à la racine du site)
#   plan-{slug-station}.webp   ex. plan-vars.webp       (plan propre à une station)
#   plan-{slug-domaine}.webp   ex. plan-foretblanche.webp (plan d'un grand domaine,
#                              appliqué à toutes les stations du domaine)
# Priorité : plan propre à la station > plan du domaine. Sans plan : aucun onglet.
# ─────────────────────────────────────────────────────────────────────────────
PLAN_EXTS = ('webp', 'jpg', 'jpeg', 'png')

def _find_plan(key):
    for ext in PLAN_EXTS:
        if os.path.exists(os.path.join(root_dir, 'plan-des-pistes', f'plan-{key}.{ext}')):
            return f'../plan-des-pistes/plan-{key}.{ext}'
    return None

def _liste_fr(noms):
    noms = list(noms)
    return noms[0] if len(noms) == 1 else ', '.join(noms[:-1]) + ' et ' + noms[-1]

# Nom officiel à afficher dans la légende du plan (si différent du nom de la fiche)
PLAN_CREDIT_NOM = {"Les Rousses": "Station des Rousses",
                   "Les Menuires": "Tourisme des Menuires et Saint-Martin-de-Belleville",
                   "Saint-Martin-de-Belleville": "Tourisme des Menuires et Saint-Martin-de-Belleville",
                   "Saint-Jean-d'Aulps": "Vallée d'Aulps Tourisme",
                   "Montriond": "Vallée d'Aulps Tourisme / Avoriaz",
                   "La Rosière": "Office de tourisme de La Rosière",
                   "Le Grand-Bornand": "Le Grand-Bornand Tourisme",
                   "Le Champ du Feu": "Mont Champ du Feu",
                   "Ascou-Pailhères": "Station d'Ascou-Pailhères",
                   "Sainte-Foy-Tarentaise": "Sainte-Foy Tourisme",
                   "Le Bleymard-Mont Lozère": "Station Le Bleymard – Les Monts Lozère",
                   "Avoriaz": "Avoriaz Domaine de montagne (plan transmis par Vallée d'Aulps Tourisme)"}

def get_plan_pistes(station_name):
    """Retourne (chemin_relatif, crédit) du plan des pistes d'une station, ou (None, None)."""
    own = _find_plan(to_photo_slug(station_name))
    if own:
        return own, PLAN_CREDIT_NOM.get(station_name, station_name)
    dslug, d = get_domaine(station_name)
    if d:
        dp = _find_plan(dslug.replace('-', ''))
        if dp:
            return dp, _liste_fr(d['stations'])
    return None, None

def get_plan_domaine(dslug, d):
    p = _find_plan(dslug.replace('-', ''))
    return (p, _liste_fr(d['stations'])) if p else (None, None)

def render_plan_figure(src, alt, credit):
    return f"""<figure class="plan-fig">
  <button type="button" class="plan-open" onclick="openPlan('{src}','{alt}')" aria-label="Agrandir le plan des pistes">
    <img src="{src}" alt="{alt}" loading="lazy">
    <span class="plan-hint">🔍 Touchez pour agrandir et zoomer</span>
  </button>
  <figcaption class="plan-credit">Plan des pistes © {credit} — reproduit avec l'autorisation de la station.</figcaption>
</figure>"""

PLAN_CSS = """
    .plan-fig{margin:0}
    .plan-open{position:relative;display:block;width:100%;padding:0;border:1px solid var(--border,#e3e3e3);border-radius:12px;overflow:hidden;background:#eaf3fb;cursor:zoom-in}
    .plan-open img{display:block;width:100%;height:auto}
    .plan-hint{position:absolute;right:8px;bottom:8px;background:rgba(20,40,70,.82);color:#fff;font-size:.72rem;font-weight:700;padding:6px 11px;border-radius:20px}
    .plan-credit{margin-top:8px;font-size:.72rem;color:#7a7a7a;font-style:italic;line-height:1.4}
    .plan-viewer{position:fixed;inset:0;z-index:10000;background:rgba(8,16,28,.96);display:none;flex-direction:column}
    .plan-viewer.open{display:flex}
    .plan-viewer-bar{display:flex;align-items:center;gap:8px;padding:10px 12px;color:#fff;flex:0 0 auto}
    .plan-viewer-title{flex:1;font-size:.85rem;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
    .plan-viewer-bar button{width:40px;height:40px;border:none;border-radius:10px;background:rgba(255,255,255,.16);color:#fff;font-size:1.15rem;cursor:pointer}
    .plan-viewer-stage{position:relative;flex:1;overflow:hidden;touch-action:none;cursor:grab}
    .plan-viewer-stage img{position:absolute;left:0;top:0;max-width:none;transform-origin:0 0;user-select:none;-webkit-user-drag:none;will-change:transform}
"""

PLAN_VIEWER_HTML = """
<div class="plan-viewer" id="planViewer" aria-hidden="true">
  <div class="plan-viewer-bar">
    <span class="plan-viewer-title" id="planViewerTitle"></span>
    <button type="button" onclick="planZoom(1.5)" aria-label="Zoom avant">＋</button>
    <button type="button" onclick="planZoom(1/1.5)" aria-label="Zoom arrière">－</button>
    <button type="button" onclick="planFit()" aria-label="Plan entier">⤢</button>
    <button type="button" onclick="closePlan()" aria-label="Fermer">✕</button>
  </div>
  <div class="plan-viewer-stage" id="planStage"><img id="planImg" alt="" draggable="false"></div>
</div>
<script>
(function(){
  var v=document.getElementById('planViewer'), st=document.getElementById('planStage'), im=document.getElementById('planImg');
  if(!v||!st||!im) return;
  var s=1,tx=0,ty=0,minS=0.1,maxS=8,ptrs={},pinch=null,lastTap=0,lastX=0,lastY=0;
  function clamp(){
    var sw=st.clientWidth, sh=st.clientHeight, w=im.naturalWidth*s, h=im.naturalHeight*s;
    tx = w<=sw ? (sw-w)/2 : Math.min(0,Math.max(sw-w,tx));
    ty = h<=sh ? (sh-h)/2 : Math.min(0,Math.max(sh-h,ty));
  }
  function apply(){ clamp(); im.style.transform='translate('+tx+'px,'+ty+'px) scale('+s+')'; }
  function fit(){
    var sw=st.clientWidth, sh=st.clientHeight, iw=im.naturalWidth||1, ih=im.naturalHeight||1;
    minS=Math.min(sw/iw,sh/ih); s=minS; maxS=Math.max(minS*8,3); tx=0; ty=0; apply();
  }
  function zoomAt(f,cx,cy){
    var ns=Math.min(maxS,Math.max(minS,s*f)); if(ns===s) return;
    tx=cx-(cx-tx)*(ns/s); ty=cy-(cy-ty)*(ns/s); s=ns; apply();
  }
  function center(){ var r=st.getBoundingClientRect(); return [r.width/2,r.height/2]; }
  window.openPlan=function(src,title){
    document.getElementById('planViewerTitle').textContent=title||'';
    v.classList.add('open'); v.setAttribute('aria-hidden','false'); document.body.style.overflow='hidden';
    im.onload=fit; im.src=src; if(im.complete&&im.naturalWidth) fit();
  };
  window.closePlan=function(){ v.classList.remove('open'); v.setAttribute('aria-hidden','true'); document.body.style.overflow=''; };
  window.planZoom=function(f){ var c=center(); zoomAt(f,c[0],c[1]); };
  window.planFit=fit;
  function dist(a,b){ return Math.hypot(a.x-b.x,a.y-b.y); }
  st.addEventListener('pointerdown',function(e){
    st.setPointerCapture(e.pointerId); ptrs[e.pointerId]={x:e.clientX,y:e.clientY};
    var ids=Object.keys(ptrs);
    if(ids.length===2){ pinch={d:dist(ptrs[ids[0]],ptrs[ids[1]])}; }
    else { lastX=e.clientX; lastY=e.clientY;
      var now=Date.now(); if(now-lastTap<300){ var r=st.getBoundingClientRect(); if(s<=minS*1.05) zoomAt(3,e.clientX-r.left,e.clientY-r.top); else fit(); lastTap=0; } else lastTap=now; }
  });
  st.addEventListener('pointermove',function(e){
    if(!ptrs[e.pointerId]) return;
    ptrs[e.pointerId]={x:e.clientX,y:e.clientY};
    var ids=Object.keys(ptrs);
    if(ids.length>=2&&pinch){
      var a=ptrs[ids[0]], b=ptrs[ids[1]], d=dist(a,b), r=st.getBoundingClientRect();
      zoomAt(d/pinch.d,(a.x+b.x)/2-r.left,(a.y+b.y)/2-r.top); pinch.d=d;
    } else {
      tx+=e.clientX-lastX; ty+=e.clientY-lastY; lastX=e.clientX; lastY=e.clientY; apply();
    }
  });
  function up(e){ delete ptrs[e.pointerId]; pinch=null; var ids=Object.keys(ptrs); if(ids.length===1){ lastX=ptrs[ids[0]].x; lastY=ptrs[ids[0]].y; } }
  st.addEventListener('pointerup',up); st.addEventListener('pointercancel',up);
  st.addEventListener('wheel',function(e){ e.preventDefault(); var r=st.getBoundingClientRect(); zoomAt(e.deltaY<0?1.2:1/1.2,e.clientX-r.left,e.clientY-r.top); },{passive:false});
  window.addEventListener('resize',function(){ if(v.classList.contains('open')) fit(); });
  document.addEventListener('keydown',function(e){ if(!v.classList.contains('open')) return; if(e.key==='Escape') closePlan(); else if(e.key==='+') planZoom(1.5); else if(e.key==='-') planZoom(1/1.5); });
})();
</script>
"""

DATA = json.loads(m.group(1))
# Stations suisses : répartition des pistes publiée en % (clé "pct" dans pistes) → on la sort du dict
PISTES_PCT = set()
for _s in DATA:
    if isinstance(_s.get('pistes'), dict) and _s['pistes'].pop('pct', None):
        PISTES_PCT.add(_s['name'])
for _d in DOMAINES.values():
    if isinstance(_d.get('pistes'), dict) and _d['pistes'].pop('pct', None):
        _d['pistes_pct'] = True
def _pv(s, k):
    return '—' if s['name'] in PISTES_PCT else s['pistes'][k]
print(f"✓ {len(DATA)} stations chargées")

# Extraire les coordonnées GPS depuis recherche.html (dict COORDS par nom de station)
STATION_COORDS = {}
m_coords = re.search(r'const COORDS = (\{[^;]+?\});', content, re.DOTALL)
if m_coords:
    try:
        raw_coords = json.loads(m_coords.group(1))
        # Convertir [lat, lng] en {'lat':..,'lon':..} indexé par nom
        for name, latlng in raw_coords.items():
            if isinstance(latlng, list) and len(latlng) >= 2:
                STATION_COORDS[name] = {'lat': latlng[0], 'lon': latlng[1]}
        print(f"✓ {len(STATION_COORDS)} coordonnées GPS chargées")
    except Exception as e:
        print(f"⚠ Erreur parsing COORDS: {e}")
else:
    print("⚠ const COORDS non trouvé dans index.html — la météo sera désactivée")

# Rattachement stations françaises → massif Météo-France (neige simulée) : _scripts/station-massifs.json
STATION_MASSIFS, MASSIF_NOMS = {}, {}
try:
    with open(os.path.join(script_dir, 'station-massifs.json'), encoding='utf-8') as _f:
        _mm = json.load(_f)
    STATION_MASSIFS = _mm.get('stations', {})
    MASSIF_NOMS = _mm.get('_massifs', {})
    print(f"✓ {len(STATION_MASSIFS)} stations rattachées à un massif Météo-France")
except Exception as e:
    print(f"⚠ station-massifs.json illisible ({e}) : pas de comparaison à la normale")

# Normale de neige simulée (Météo-France, 1991-2025) : sert à la courbe « mois par mois » des fiches
NIVO_CLIM, NIVO_PERIODE = {}, ''
try:
    with open(os.path.join(os.path.dirname(script_dir), '_data', 'nivo-clim.json'), encoding='utf-8') as _f:
        _cc = json.load(_f)
    NIVO_CLIM = _cc.get('m', {})
    NIVO_PERIODE = _cc.get('periode', '')
    print(f"✓ normale de neige chargée ({len(NIVO_CLIM)} massifs)")
except Exception as e:
    print(f"⚠ nivo-clim.json illisible ({e}) : pas de courbe mensuelle")

_MOIS_J = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334, 365]

def nivo_mensuel(code, alt):
    """Hauteur de neige naturelle moyenne (cm) par mois (12 valeurs) à l'altitude alt, ou None."""
    c = NIVO_CLIM.get(str(code))
    if not c:
        return None
    ks = sorted(int(k) for k in c if c[k][0] and None not in c[k][0])
    if not ks or alt < ks[0] - 1 or alt > ks[-1] + 300:
        return None
    if alt >= ks[-1]:
        serie = c[str(ks[-1])][0]
    else:
        serie = None
        for a, b in zip(ks, ks[1:]):
            if a <= alt <= b:
                w = (alt - a) / (b - a)
                sa, sb = c[str(a)][0], c[str(b)][0]
                serie = [x + (y - x) * w for x, y in zip(sa, sb)]
                break
    if not serie or len(serie) < 365:
        return None
    return [sum(serie[_MOIS_J[m]:_MOIS_J[m + 1]]) / (_MOIS_J[m + 1] - _MOIS_J[m]) for m in range(12)]

NIVO_STATIONS_OUT = {}   # nom → [massif, altitude village, altitude sommet] : lu par la page « Enneigement »

# Index par massif pour les liens internes (repli si pas de coordonnées GPS)
by_massif = {}
for s in DATA:
    by_massif.setdefault(s['massif'], []).append(s)

def _haversine_km(lat1, lon1, lat2, lon2):
    """Distance à vol d'oiseau entre deux points GPS, en kilomètres."""
    R = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlmb / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))

def get_similar(s, n=4, exclude=None):
    """Stations réellement voisines géographiquement (et non plus « les mieux notées
    du même massif », qui mélangeait des stations de pays sans rapport — le massif
    n'est qu'une étiquette réutilisée pour les stations françaises et étrangères)."""
    exclude_names = set(exclude or [])
    exclude_names.add(s['name'])
    coord_s = STATION_COORDS.get(s['name'])
    if coord_s:
        dist = []
        for x in DATA:
            if x['name'] in exclude_names:
                continue
            cx = STATION_COORDS.get(x['name'])
            if cx:
                d = _haversine_km(coord_s['lat'], coord_s['lon'], cx['lat'], cx['lon'])
                dist.append((d, x))
        dist.sort(key=lambda t: t[0])
        return [x for _, x in dist[:n]]
    # Repli si la station n'a pas de coordonnées GPS : même massif, mieux notées
    candidates = [x for x in by_massif[s['massif']] if x['name'] not in exclude_names]
    candidates.sort(key=lambda x: -x['score'])
    return candidates[:n]

def render_similar_section(s, exclude=None):
    similar = get_similar(s, 4, exclude=exclude)
    if not similar:
        return ''
    cards = ''
    for sim in similar:
        sim_slug = slugify(sim['name'])
        sim_local = os.path.join(root_dir, 'img', f'{sim_slug}1.jpg')
        if os.path.exists(sim_local):
            photo = f'../img/{sim_slug}1.jpg'
        else:
            # On ignore sim.get('photo') car le DATA contient parfois des URLs incorrectes
            # (visages, gratte-ciels, couchers de soleil). Seules les photos uploadées
            # localement dans img/ sont conservées ; sinon, placeholder Unsplash réparti
            # de façon déterministe sur les 9 photos de PLACEHOLDER_URLS.
            photo = pick_placeholder(sim['name'], massif=sim.get('massif'), w=400)
        prix_nuit = round(sim['forfait'] * 2.4)
        cards += f"""
        <a href="{sim_slug}.html" style="display:block;border-radius:10px;overflow:hidden;background:white;box-shadow:0 2px 10px rgba(0,0,0,.08);text-decoration:none;transition:transform .2s,box-shadow .2s" onmouseover="this.style.transform='translateY(-3px)';this.style.boxShadow='0 6px 20px rgba(0,0,0,.12)'" onmouseout="this.style.transform='';this.style.boxShadow='0 2px 10px rgba(0,0,0,.08)'">
          <div style="position:relative;height:90px;overflow:hidden">
            <img src="{photo}" alt="{sim['name']}" style="width:100%;height:100%;object-fit:cover" loading="lazy" onerror="this.src='https://images.unsplash.com/photo-1551524559-8af4e6624178?w=400&q=80'">
            <div style="position:absolute;inset:0;background:linear-gradient(to top,rgba(0,0,0,.6),transparent)"></div>
            <div style="position:absolute;bottom:6px;left:8px;color:white;font-family:'DM Serif Display',serif;font-size:.85rem">{sim['name']}</div>
            <div style="position:absolute;top:6px;right:6px;background:#c49a6c;color:white;font-size:.65rem;font-weight:700;padding:2px 6px;border-radius:4px">{sim['score']:.1f} ⭐</div>
          </div>
          <div style="padding:8px 10px;display:flex;justify-content:space-between;align-items:center">
            <span style="font-size:.75rem;color:#5c4a35;font-weight:600">{(str(sim['km']) + ' km · ') if sim['km'] else ''}{sim['alt_max']}m</span>
            <span style="font-size:.72rem;color:#3a7db8;font-weight:700">~{prix_nuit}€/nuit</span>
          </div>
        </a>"""
    return f"""
  <div style="margin-top:20px">
    <div style="font-family:'DM Serif Display',serif;font-size:1rem;color:#8a7060;text-transform:uppercase;letter-spacing:.05em;margin-bottom:12px;padding-bottom:7px;border-bottom:2px solid #f7efe2">
      📍 Stations voisines
    </div>
    <div style="display:grid;grid-template-columns:repeat(2,1fr);gap:10px">
      {cards}
    </div>
    <a href="../recherche.html" style="display:block;text-align:center;margin-top:12px;padding:9px;background:#f7efe2;border-radius:8px;font-size:.82rem;font-weight:600;color:#3a7db8;border:1.5px solid #eddcbf">
      Voir toutes les stations →
    </a>
  </div>"""


def _rang(valeur, valeurs, plus_grand_mieux=True):
    """Rang (1 = meilleur) de `valeur` parmi `valeurs`, ex æquo compris."""
    if plus_grand_mieux:
        return 1 + sum(1 for v in valeurs if v > valeur)
    return 1 + sum(1 for v in valeurs if v < valeur)

def _duels_de(s):
    """Duels publiés (comparatifs/*.html) qui concernent cette station."""
    slug = slugify(s['name'])
    dossier = os.path.join(root_dir, 'comparatifs')
    out = []
    if os.path.isdir(dossier):
        for f in sorted(os.listdir(dossier)):
            if not f.endswith('.html') or '-vs-' not in f or f.startswith('tous-'):
                continue
            a, b = f[:-5].split('-vs-', 1)
            if slug in (a, b):
                autre = b if a == slug else a
                nom = next((x['name'] for x in DATA if slugify(x['name']) == autre), None)
                if nom:
                    out.append((nom, f))
    return out

def render_position_section(s):
    """Bloc « Où se situe la station » : classement chiffré parmi les stations du même pays
    et du même massif de stations-data.js. Uniquement des chiffres calculés, aucun texte inventé."""
    import statistics
    nom = s['name']
    pays = pays_code(s)
    groupe = [x for x in DATA if pays_code(x) == pays and x.get('massif') == s.get('massif')]
    if len(groupe) < 5:
        groupe = [x for x in DATA if pays_code(x) == pays]
        libelle = "les " + str(len(groupe)) + " stations " + PAYS_DE[pays] + " suivies par SnowFinder"
    else:
        libelle = "les " + str(len(groupe)) + " stations de la zone « " + str(s.get('massif')) + " »" + (
            "" if pays == 'FR' else " (" + PAYS_NOM[pays] + ")")
    if len(groupe) < 5:
        return ''
    lignes = []
    def ajoute(titre, cle, unite, plus_grand_mieux=True, fmt=lambda v: str(v)):
        v = s.get(cle) or 0
        vals = [x.get(cle) or 0 for x in groupe if (x.get(cle) or 0) > 0]
        if v <= 0 or len(vals) < 5:
            return
        med = statistics.median(vals)
        rang = _rang(v, vals, plus_grand_mieux)
        lignes.append((titre, fmt(v) + unite, str(rang) + ("er" if rang == 1 else "e") + " sur " + str(len(vals)),
                       fmt(int(round(med)) if cle != 'score' else med) + unite))
    ajoute("Taille du domaine", "km", " km")
    ajoute("Altitude du sommet", "alt_max", " m")
    ajoute("Forfait journée (du moins cher au plus cher)", "forfait", " €", plus_grand_mieux=False)
    ajoute("Nombre de remontées", "remontees", "")
    ajoute("Note SnowFinder", "score", " / 5", fmt=lambda v: ("%.2f" % v).replace('.', ','))
    if len(lignes) < 3:
        return ''
    phrases = []
    f = s.get('forfait') or 0
    fv = [x['forfait'] for x in groupe if (x.get('forfait') or 0) > 0]
    if f > 0 and len(fv) >= 5:
        med = statistics.median(fv)
        if med > 0 and abs(f - med) / med >= 0.05:
            ecart = round(abs(f - med) / med * 100)
            phrases.append("Son forfait journée à " + str(f) + " € est " + str(ecart) + " % " +
                           ("moins cher" if f < med else "plus cher") + " que la médiane de ces stations (" + str(int(round(med))) + " €).")
    td = '<td style="padding:7px 8px;border-bottom:1px solid #f0e6d6'
    rows = ''.join('<tr>' + td + '">' + a + '</td>' + td + ';font-weight:700">' + b + '</td>' + td + '">' + c +
                   '</td>' + td + ';color:#8a7060">' + d + '</td></tr>' for a, b, c, d in lignes)
    duels = _duels_de(s)
    duels_html = ''
    if duels:
        duels_html = '<p style="font-size:.85rem;margin-top:10px;line-height:1.7">⚔️ Duels : ' + ' · '.join(
            '<a href="../comparatifs/' + fn + '" style="color:#3a7db8;font-weight:600">' + nom + ' vs ' + n2 + '</a>'
            for n2, fn in duels) + '</p>'
    intro = ("Pour situer " + nom + ", voici son classement parmi " + libelle + ". "
             "Le rang 1 correspond à la valeur la plus élevée, sauf pour le forfait où il désigne le moins cher. " + ' '.join(phrases))
    return ('\n  <div style="margin-top:20px">\n    <div style="font-family:\'DM Serif Display\',serif;font-size:1rem;color:#8a7060;'
            'text-transform:uppercase;letter-spacing:.05em;margin-bottom:12px;padding-bottom:7px;border-bottom:2px solid #f7efe2">'
            '📊 Où se situe ' + nom + '</div>\n    <p style="font-size:.85rem;line-height:1.7;color:var(--text-mid)">' + intro +
            '</p>\n    <table style="width:100%;border-collapse:collapse;font-size:.82rem;margin-top:8px"><tr style="text-align:left;color:#8a7060">'
            '<th style="padding:6px 8px">Critère</th><th style="padding:6px 8px">' + nom + '</th><th style="padding:6px 8px">Rang</th>'
            '<th style="padding:6px 8px">Médiane</th></tr>' + rows + '</table>' + duels_html + '\n  </div>')

AMB_EMOJI = {
    "luxe": "💎", "festif": "🎉", "famille": "👨‍👩‍👧", 
    "nature": "🌿", "village": "🏡", "rider": "⚡", "soleil": "☀️"
}
AMB_DESC = {
    "luxe": "Destination premium, hébergements et services haut de gamme",
    "festif": "Après-ski animé, soirées et ambiance garantie",
    "famille": "Infrastructures pensées pour les enfants, pistes douces",
    "nature": "Cadre sauvage, authenticité, loin des grandes foules",
    "village": "Charme montagnard, architecture traditionnelle préservée",
    "rider": "Terrain technique, freeride et freestyle au programme",
    "soleil": "Exposition idéale, ensoleillement généreux en saison"
}
NIV_EMOJI = {"debutant": "🟢", "intermediaire": "🔵", "avance": "🔴", "expert": "⚫"}
NIV_DESC = {
    "debutant": "Larges pistes vertes et bleues, écoles de ski accessibles",
    "intermediaire": "Beau choix de bleues et rouges variées",
    "avance": "Rouges exigeantes et noires bien présentes",
    "expert": "Terrain technique, hors-piste et pentes raides"
}

# Pays de la station (champ 'pays' de stations-data.js, France par défaut)
PAYS_NOM = {"FR": "France", "CH": "Suisse", "IT": "Italie", "AT": "Autriche", "ES": "Espagne",
            "AD": "Andorre", "DE": "Allemagne", "SI": "Slovénie", "LI": "Liechtenstein"}
PAYS_DE = {"FR": "de France", "CH": "de Suisse", "IT": "d'Italie", "AT": "d'Autriche", "ES": "d'Espagne",
           "AD": "d'Andorre", "DE": "d'Allemagne", "SI": "de Slovénie", "LI": "du Liechtenstein"}
PAYS_ADJ = {"FR": "français", "CH": "suisse", "IT": "italien", "AT": "autrichien", "ES": "espagnol",
            "AD": "andorran", "DE": "allemand", "SI": "slovène", "LI": "liechtensteinois"}

def pays_code(s):
    return s.get('pays') or 'FR'


def generate_verdict(s):
    """Génère un avis éditorial riche et personnalisé (5-6 phrases) par station."""
    ambs  = s.get('amb', [])
    nivs  = s.get('niv', [])
    equip = s.get('equip', [])
    _dslug, _dom = get_domaine(s['name'])
    km    = _dom.get('km_propre', {}).get(s['name'], s['km']) if _dom else s['km']
    alt   = s['alt_max']
    alt_v = _dom.get('alt_village', {}).get(s['name'], s['alt_min']) if _dom else s['alt_min']
    if _dom and s['name'] in _dom.get('remontees_propre', {}):
        rem = _dom['remontees_propre'][s['name']]
    elif _dom and s['name'] in _dom.get('km_propre', {}) and _dom.get('km_total'):
        rem = round(_dom['remontees_total'] * _dom['km_propre'][s['name']] / _dom['km_total'])
    else:
        rem = s.get('remontees', 0)
    forfait = s['forfait']
    name  = s['name']
    nom_de = de_nom(name)
    nom_a = a_nom(name)
    massif = s.get('massif', '')
    pistes = s.get('pistes', {})
    total_pistes = (sum(pistes.values()) if pistes else 0) if s.get('name') not in PISTES_PCT else 0

    if _dom and is_sans_pistes(s):
        return ' '.join([
            f"{name} n'a pas de pistes au départ du village : c'est une porte d'entrée vers le domaine "
            f"{_dom['name']}, ses {_dom['km_total']} km de pistes et ses {_dom['remontees_total']} remontées, "
            f"que l'on rejoint par remontée mécanique.",
            f"Le village est à {alt_v} m et le domaine monte jusqu'à {alt} m : on dort en vallée "
            f"et on skie en altitude, avec l'enneigement du grand domaine.",
            f"Le forfait journée est celui du grand domaine, à {fmt_eur(forfait)}€. L'intérêt {nom_de} se joue surtout "
            f"côté hébergement, souvent plus abordable qu'en station d'altitude.",
            f"Il faut simplement compter chaque jour le trajet en remontée pour rejoindre les pistes.",
            f"En résumé : {name} convient à ceux qui veulent profiter du domaine {_dom['name']} en logeant au calme, en vallée.",
        ])

    # Texte construit uniquement à partir des données de la fiche : aucune appréciation inventée.
    pays = pays_code(s)
    groupe = [x for x in DATA if pays_code(x) == pays and x.get('massif') == massif]
    zone = "de sa zone"
    if len(groupe) < 5:
        groupe = [x for x in DATA if pays_code(x) == pays]
        zone = PAYS_DE.get(pays, 'de France') + " suivies par SnowFinder"
    parts = []

    # ── DOMAINE ──
    phrase = f"{name} compte {km} km de pistes"
    if rem:
        phrase += f" et environ {rem} remontées mécaniques"
    parts.append(phrase + ".")

    # ── NIVEAU ──
    total = sum((pistes.get(k) or 0) for k in ('v', 'b', 'r', 'n'))
    if total:
        faciles = round(((pistes.get('v') or 0) + (pistes.get('b') or 0)) * 100 / total)
        unite = "des kilomètres" if name in PISTES_PCT else "des pistes"
        if faciles >= 65:
            parts.append(f"Les vertes et les bleues représentent {faciles} % {unite} : un terrain plutôt accessible.")
            if pays == 'FR':
                parts.append('<a href="../articles/meilleures-stations-ski-debutants-france.html" style="color:#3a7db8;font-weight:600">Voir les stations les plus faciles pour débuter</a>.')
        elif faciles <= 40:
            parts.append(f"Les rouges et les noires représentent {100 - faciles} % {unite} : un terrain plutôt exigeant.")
        else:
            parts.append(f"On trouve {faciles} % de vertes et de bleues, et {100 - faciles} % de rouges et de noires.")

    # ── ALTITUDE ──
    alt_txt = f"Le départ est à {alt_v} m et le point le plus haut à {alt} m."
    if alt >= 2500:
        alt_txt += " Cette altitude est un atout en début et en fin de saison, sans garantir la neige."
    elif alt >= 2000:
        alt_txt += " Janvier et février sont en général les mois les plus favorables."
    else:
        alt_txt += " À cette hauteur, l'enneigement varie beaucoup d'une année à l'autre : consulte le bulletin avant de partir."
    parts.append(alt_txt)

    # ── BUDGET ──
    prix = [x['forfait'] for x in groupe if (x.get('forfait') or 0) > 0]
    if forfait and len(prix) >= 5:
        moins_chers = sum(1 for v in prix if v < forfait) / len(prix)
        plus_chers = sum(1 for v in prix if v > forfait) / len(prix)
        if plus_chers >= 2 / 3:
            niveau = "parmi les moins chers"
        elif moins_chers >= 2 / 3:
            niveau = "parmi les plus chers"
        else:
            niveau = "dans la moyenne"
        parts.append(f"Le forfait journée, à {fmt_eur(forfait)} €, se situe {niveau} des stations {zone}.")

    # ── PROFIL ──
    labels = {'famille': "famille", 'village': "village", 'nature': "nature", 'festif': "après-ski",
              'luxe': "haut de gamme", 'rider': "freeride et freestyle", 'soleil': "soleil"}
    profil = [labels[a] for a in ambs if a in labels]
    if profil:
        parts.append("Profil SnowFinder : " + ", ".join(profil) + ".")
    if 'famille' in ambs and 'garderie' in equip:
        parts.append("Une garderie figure dans les équipements : vérifie les âges et les réservations auprès de la station.")

    return ' '.join(parts)


def generate_pour_qui(s):
    """Génère les profils de voyageurs recommandés."""
    if s['name'] in POUR_QUI_OVERRIDE:
        return POUR_QUI_OVERRIDE[s['name']]
    ambs = s.get('amb', [])
    nivs = s.get('niv', [])
    items = []
    if 'famille' in ambs or 'debutant' in nivs:
        items.append(("👨‍👩‍👧", "Familles", "Parfait pour initier les enfants"))
    if 'festif' in ambs:
        items.append(("🎉", "Groupes d'amis", "Ambiance et après-ski au top"))
    if 'luxe' in ambs:
        items.append(("💎", "Voyageurs premium", "Services et hébergements haut de gamme"))
    if 'rider' in ambs or 'expert' in nivs:
        items.append(("🏂", "Riders & experts", "Terrain technique et off-piste"))
    if 'nature' in ambs or 'village' in ambs:
        items.append(("🌿", "Amoureux de nature", "Authenticité et cadre préservé"))
    if 'intermediaire' in nivs and len(items) < 3:
        items.append(("🔵", "Skieurs intermédiaires", "Beau choix de bleues et rouges"))
    if not items:
        items.append(("⛷", "Tous profils", "Station polyvalente et accessible"))
    return items


def generate_meilleure_periode(s):
    """Génère la meilleure période de visite selon l'altitude."""
    alt = s['alt_max']
    if alt >= 2800:
        return [
            ("Décembre", "⭐⭐⭐", "#2ea84e"),
            ("Janvier", "⭐⭐⭐⭐⭐", "#2ea84e"),
            ("Février", "⭐⭐⭐⭐⭐", "#2ea84e"),
            ("Mars", "⭐⭐⭐⭐", "#2ea84e"),
            ("Avril", "⭐⭐⭐", "#f0a500"),
        ]
    elif alt >= 2000:
        return [
            ("Décembre", "⭐⭐", "#f0a500"),
            ("Janvier", "⭐⭐⭐⭐⭐", "#2ea84e"),
            ("Février", "⭐⭐⭐⭐⭐", "#2ea84e"),
            ("Mars", "⭐⭐⭐⭐", "#2ea84e"),
            ("Avril", "⭐⭐", "#f0a500"),
        ]
    else:
        return [
            ("Décembre", "⭐⭐", "#f0a500"),
            ("Janvier", "⭐⭐⭐⭐", "#2ea84e"),
            ("Février", "⭐⭐⭐⭐", "#2ea84e"),
            ("Mars", "⭐⭐⭐", "#f0a500"),
            ("Avril", "⭐", "#cc2200"),
        ]


OFFICIAL_URLS = {
    # Autriche (lot 13)
    "Stuben": "https://www.stuben-arlberg.at/en/ski-vacation-arlberg",
    "Obergurgl – Hochgurgl": "https://www.tirol.tl/de/freizeit-aktiv/wintersport/skigebiete-in-tirol/obergurgl-hochgurgl-oetztal/",
    "Kirchberg in Tirol": "https://www.tirol.tl/de/freizeit-aktiv/wintersport/skigebiete-in-tirol/kitzski-kitzbuehel-kirchberg-kitzbueheler-alpen/",
    # Italie / Autriche (lot 12)
    "Passo San Pellegrino": "https://www.fassa.com/en/interesting-spots/passo-san-pellegrino-falcade",
    "Alpe Lusia": "https://www.fassa.com/it/cosa-fare/sci-alpino/skipass/prezzi-skipass-alpe-lusia-san-pellegrino",
    "Waidring": "https://www.tyrol.tl/en/leisure-activities/winter-sports/skiing-areas-in-tyrol/steinplatte-pillerseetal",
    # Italie (lot 11)
    "La Thuile": "https://lovevda.it/en/sport/downhill-skiing/la-thuile",
    "Gressoney-La-Trinité": "https://monterosaski.eu/en/",
    "Gressoney-Saint-Jean": "https://monterosaski.eu/en/",
    "Alpe di Mera": "https://monterosaski.eu/en/",
    "Bielmonte": "https://monterosaski.eu/en/",
    "Pejo 3000": "https://www.visittrentino.info/en/trentino/ski-areas/alpine-skiing/pejo_md_2187",
    "Civetta": "https://www.dolomitisuperski.com/en/Experience/Ski-areas/Civetta/Towns",
    "Artesina": "https://www.visitcuneese.it/en/dettaglio-punto-di-interesse/-/d/artesina-ski-station",
    "Schöneben – Haideralm": "https://south-tirol.com/ski-holidays-south-tyrol/skiing/schoeneben",
    "Campitello Matese": "https://www.italia.it/en/molise/campobasso/campitello-matese",
    # Suisse (lot 10)
    "Rigi": "https://www.rigi.ch/en/experience/winter-activites/the-perfect-ski-or-snowboarding-day",
    "Amden": "https://amden-weesen.ch/en/winter/skiing-amden",
    "Bosco Gurin": "https://www.ticino.ch/it/commons/details/Bosco-Gurin-Inverno/26945.html",
    "Carì": "https://www.ticino.ch/fr/commons/details/Station-de-ski-Carì/26953.html",
    "Les Bugnenets-Savagnières": "https://www.myswitzerland.com/en/destinations/bugnenets-savagnieres",
    "Tschappina Heinzenberg": "https://www.graubuenden.ch/en/activities/winter/skiing/ski-resorts/tschappina-heinzenberg",
    # Suisse (lot 9)
    "Thyon": "https://www.valais.ch/en/explore/activities/ski-snowboard/ski-areas/thyon",
    "La Tzoumaz": "https://www.valais.ch/en/explore/activities/ski-snowboard/ski-areas/la-tzoumaz",
    "Saint-Luc / Chandolin": "https://www.valais.ch/en/explore/activities/ski-snowboard/ski-areas/st-luc-et-chandolin",
    "Vercorin": "https://www.valais.ch/en/explore/activities/ski-snowboard/ski-areas/vercorin",
    "Nax Mont-Noble": "https://www.valais.ch/en/explore/activities/ski-snowboard/ski-areas/nax-mont-noble",
    "Ovronnaz": "https://www.valais.ch/en/explore/activities/ski-snowboard/ski-areas/ovronnaz",
    "Les Marécottes": "https://www.valais.ch/en/explore/activities/ski-snowboard/ski-areas/les-marecottes",
    "Champex-Lac": "https://www.valais.ch/en/explore/activities/ski-snowboard/ski-areas/champex-lac",
    "La Fouly": "https://www.valais.ch/en/explore/activities/ski-snowboard/ski-areas/la-fouly",
    "Belalp": "https://www.valais.ch/en/explore/activities/ski-snowboard/ski-areas/blatten-belalp",
    "Lauchernalp": "https://www.loetschental.ch/en/activities/lauchernalp-loetschental-ski-area-129",
    "Rosswald": "https://www.rosswald-bahnen.ch/en/?p=2149",
    "Visperterminen": "https://www.valais.ch/en/explore/activities/ski-snowboard/ski-areas/visperterminen",
    "Bürchen-Moosalp": "https://www.valais.ch/en/explore/activities/ski-snowboard/ski-areas/burchen-torbel",
    "Unterbäch": "https://unterbaech.ch/en/",
    "Eischoll": "https://www.valais.ch/en/explore/activities/ski-snowboard/ski-areas/eischoll",
    "Jeizinen": "https://www.valais.ch/en/explore/activities/ski-snowboard/ski-areas/jeizinen",
    "Les Rasses": "https://www.j3l.ch/en/P603/alpine-ski-area-sainte-croix-les-rasses",
    "Schwarzsee": "https://www.schwarzsee.ch/",
    "Obersaxen Mundaun": "https://www.graubuenden.ch/de/aktivitaeten/winter/skifahren/skigebiete/obersaxen-mundaun",
    "Scuol": "https://www.graubuenden.ch/de/aktivitaeten/winter/skifahren/skigebiete/scuol",
    "Disentis": "https://www.graubuenden.ch/de/aktivitaeten/winter/skifahren/skigebiete/disentis",
    "Brigels": "https://www.graubuenden.ch/en/activities/winter/skiing/ski-resorts/bergbahnen-brigels",
    "San Bernardino": "https://www.graubuenden.ch/de/aktivitaeten/winter/skifahren/skigebiete/san-bernardino",
    "Tschiertschen": "https://www.graubuenden.ch/de/aktivitaeten/winter/skifahren/skigebiete/tschiertschen",
    "Grüsch Danusa": "https://www.graubuenden.ch/de/aktivitaeten/winter/skifahren/skigebiete/gruesch-danusa",
    "Splügen": "https://www.graubuenden.ch/en/activities/winter/skiing/ski-resorts/splugen-tambo",
    "Vals": "https://www.graubuenden.ch/en/activities/winter/skiing/ski-resorts/vals",
    "Brambrüesch": "https://www.graubuenden.ch/de/aktivitaeten/winter/skifahren/skigebiete/chur-brambrueesch",
    "Bergün": "https://www.graubuenden.ch/de/aktivitaeten/winter/skifahren/skigebiete/berguen-filisur",
    "Sörenberg": "https://www.luzern.com/de/poi/skigebiet-soerenberg",
    "Stoos": "https://stoos-muotatal.ch/",
    "Elm": "https://glarnerland.ch/en/offers/experiences/winter-experiences/ski-snowboard.html",
    # AJOUTS AUDIT LIENS - lot 8 (Suisse / Italie / Autriche / Allemagne)
    "Grimentz-Zinal": "https://www.valais.ch/en/explore/activities/ski-snowboard/ski-areas/zinal",
    "Leukerbad": "https://leukerbad.ch/en/skiing",
    "Grächen": "https://graechen.ch",
    "Engstligenalp": "https://adelboden-lenk.ch/en/Experience/Region/Engstligenalp",
    "Savognin": "https://www.graubuenden.ch/de/aktivitaeten/winter/skifahren/skigebiete/savognin",
    "Bivio": "https://www.graubuenden.ch/de/aktivitaeten/winter/skifahren/skigebiete/bivio",
    "Pizol": "https://www.graubuenden.ch/de/aktivitaeten/winter/skifahren/skigebiete/pizol",
    "Ebenalp": "https://appenzell.ch/en/winter/skiing/skiing/wasserauen-ebenalp-cableway-ag.html",
    "Grindelwald First": "https://jungfrauregion.swiss/en/map/detail/grindelwald-first-ski-area-817e68d6-3c8b-424f-a220-8f432b54c268.html",
    "Torgon": "https://en.portesdusoleil.com/destination/resorts/torgon.html",
    "Champéry - Les Crosets - Champoussin - Morgins": "https://en.portesdusoleil.com",
    "Valtournenche": "https://lovevda.it/en/database/5/downhill-skiing/valtournenche/valtournenche-ski-resort/2629",
    "Plose": "https://www.plose.org/winter",
    "Corno del Renon": "https://www.ritten.com/en/3200-winter/21-skiing",
    "Meran 2000": "https://meranerland.org/en/leisure-activities/winter-sports/skiing-areas/merano-2000-skiing-area",
    "Speikboden": "https://www.pustertal.org/en/leisure-activities/winter-sports/skiing-areas/speikboden-skiing-area",
    "Alpe Cermis": "https://trentino.com/en/leisure-activities/winter-sports/skiing-areas-in-trentino/alpe-cermis-skiing-area",
    "Monte Bondone": "https://www.visittrentino.info/it/trentino/aree-sciistiche/trento-e-monte-bondone_md_2236",
    "Solda": "https://www.vinschgau.net/en/mountain-holidays/skiing-winter-sports/skiing-areas/121145666-skigebiet-sulden.html",
    "Sella Nevea": "https://www.turismofvg.it/livexperience/sella-nevea-la-regina-dello-sci-alpinismo",
    "Sappada": "https://www.dolomiti.it/it/sappada",
    "Paganella": "https://www.trentino.com/it/trentino/dolomiti-di-brenta-paganella/andalo/",
    "Piancavallo": "https://www.italia.it/it/friuli-venezia-giulia/pordenone/piancavallo",
    "Santa Caterina Valfurva": "https://www.italia.it/it/lombardia/sondrio/santa-caterina-valfurva",
    "Nauders": "https://nauders.com",
    "Achenkirch": "https://www.achensee.com",
    "Wendelstein": "https://wendelsteinbahn.de",
    # AJOUTS AUDIT LIENS - Suisse / Italie (lot 7) : sites ou offices de tourisme
    "Saas-Grund": "https://www.saas-fee.ch/en/about-the-holiday-region/saas-grund",
    "Saas-Almagell": "https://www.saas-fee.ch/en/about-the-holiday-region/saas-almagell",
    "Veysonnaz": "https://valais.ch/en/explore/activities/ski-snowboard/ski-areas/veysonnaz",
    "Anzère": "https://www.valais.ch/fr/explorer/activites/ski-snowboard/domaines-skiables/anzere",
    "Evolène": "https://www.evolene-region.ch",
    "Arolla": "https://www.evolene-region.ch/en/the-village-of-arolla-fp48573",
    "Bellwald": "https://www.bellwald.ch",
    "Gryon": "https://www.alpesvaudoises.ch/en/Z39/ski-areas-alpes-vaudoises",
    "Les Diablerets": "https://www.alpesvaudoises.ch/en/Z39/ski-areas-alpes-vaudoises",
    "Leysin": "https://www.alpesvaudoises.ch/en/Z39/ski-areas-alpes-vaudoises",
    "Les Mosses": "https://www.alpesvaudoises.ch/en/Z39/ski-areas-alpes-vaudoises",
    "La Berra": "https://fribourg.ch/en/la-gruyere/outdoor-activities/ski-and-snowboard-in-la-berra/",
    "Charmey": "https://fribourg.ch/en/inspiration/winter-sports-fribourg-pre-alps/",
    "Moléson": "https://fribourg.ch/en/inspiration/winter-sports-fribourg-pre-alps/",
    "Les Paccots": "https://fribourg.ch/en/inspiration/winter-sports-fribourg-pre-alps/",
    "Jakobshorn (Davos)": "https://www.davosklostersmountains.ch",
    "Rinerhorn (Davos)": "https://www.davosklostersmountains.ch",
    "Madrisa (Klosters)": "https://www.davosklostersmountains.ch",
    "Schatzalp (Davos)": "https://www.davosklostersmountains.ch",
    "Zuoz": "https://www.graubuenden.ch/en/activities/winter/skiing/ski-resorts/zuozengadin",
    "Gemsstock (Andermatt)": "https://www.andermatt-swissalps.ch/en/sports/skiing/",
    "Madesimo": "https://www.madesimo.eu",
    "Folgaria": "https://www.alpecimbra.it",
    "Lavarone": "https://www.alpecimbra.it",
    "San Martino di Castrozza": "https://www.dolomitisuperski.com/it/comprensori/san-martino-di-castrozza-passo-rolle",
    "Passo Rolle": "https://www.dolomitisuperski.com/it/comprensori/san-martino-di-castrozza-passo-rolle",
    "Gitschberg Jochtal": "https://www.dolomitisuperski.com/en/Experience/Ski-areas/Gitschberg-Jochtal-Brixen/Lifts",
    "Folgarida": "https://www.dolomiti.it/it/skiarea/campiglio-dolomiti-di-brenta",
    "Marilleva": "https://www.dolomiti.it/it/skiarea/campiglio-dolomiti-di-brenta",
    "Obereggen": "https://www.suedtirolerland.it/en/leisure-activities/winter-sports/skiing-areas-in-south-tyrol/latemar-obereggen/",
    "Pampeago": "https://www.trentino.com/en/leisure-activities/winter-sports/skiing-areas-in-trentino/ski-center-latemar/",
    "Predazzo": "https://www.trentino.com/en/leisure-activities/winter-sports/skiing-areas-in-trentino/ski-center-latemar/",
    "San Vigilio di Marebbe": "https://www.sanvigilio.com",
    "Santa Cristina": "https://www.val-gardena.com/it/santa-cristina/",
    "Val Senales": "https://meranerland.org/en/meranos-valleys/val-senales",
    "Antagnod": "https://lovevda.it/en/database/5/downhill-skiing/champoluc-ayas-antagnod/monterosa-ski-champoluc-ski-area/4028",
    "Roccaraso": "https://turismo.abruzzo.it/en/skiing-in-abruzzo-best-resorts/",
    "Ovindoli": "https://turismo.abruzzo.it/en/skiing-in-abruzzo-best-resorts/",
    "Campo Felice": "https://turismo.abruzzo.it/en/skiing-in-abruzzo-best-resorts/",
    "Limone Piemonte": "https://www.visitcuneese.it/en/dettaglio-localita/-/d/limone-piemonte-alpine-pearl-of-the-maritime-alps",
    # AJOUTS AUDIT LIENS - Autriche / Allemagne / Andorre (lot 6)
    "Söll": "https://www.skiwelt.at",
    "Ellmau": "https://www.skiwelt.at",
    "Scheffau": "https://www.skiwelt.at",
    "Going": "https://www.skiwelt.at",
    "Brixen im Thale": "https://www.skiwelt.at",
    "Westendorf": "https://www.skiwelt.at",
    "Hopfgarten": "https://www.skiwelt.at",
    "Glacier de Hintertux": "https://www.hintertuxergletscher.at",
    "Glacier du Kaunertal": "https://www.kaunertaler-gletscher.at",
    "Glacier du Pitztal": "https://www.pitztaler-gletscher.at",
    "Glacier du Stubai": "https://www.innsbruck.info/skifahren/ski-und-snowboard/skigebiete/stubaier-gletscher.html",
    "Alpbach": "https://www.skijuwel.com",
    "Wildschönau": "https://www.skijuwel.com",
    "Niederau": "https://www.skijuwel.com",
    "Hochfügen": "https://www.hochfuegenski.com",
    "Kaltenbach": "https://www.hochfuegenski.com",
    "Ehrwald": "https://zugspitzarena.com",
    "Lermoos": "https://zugspitzarena.com",
    "Berwang": "https://zugspitzarena.com",
    "Glungezer": "https://glungezerbahn.at/en/",
    "Kals-Matrei": "https://www.osttirol.com/en/active-outdoor/skiing/grossglockner-resort-kals-matrei",
    "St. Johann in Tirol": "https://www.kitzbueheler-alpen.com/en/stjo/wi/ski/st-johann-in-tirol-ski-area.html",
    "Kühtai": "https://www.tirol.at/aktivitaeten/sport/skifahren/skigebiete/skigebiet-kuehtai",
    "Axamer Lizum": "https://www.tirol.at/aktivitaeten/sport/skifahren/skigebiete/skigebiet-axamer-lizum",
    "Hochzeiger": "https://www.tirol.at/aktivitaeten/sport/skifahren/skigebiete/skigebiet-hochzeiger",
    "Galtür": "https://www.tirol.at/aktivitaeten/sport/skifahren/skigebiete/skigebiet-silvapark-galtuer",
    "Sillian": "https://www.tirol.at/aktivitaeten/sport/skifahren/skigebiete/skigebiet-hochpustertal-sillian",
    "Schlick 2000": "https://www.tirol.at/aktivitaeten/sport/skifahren/skigebiete/skigebiet-schlick-2000",
    "Kappl": "https://kappl.com",
    "See": "https://www.paznaun-ischgl.com",
    "St. Christoph": "https://www.arlberg.com/en/villages/st-christoph-am-arlberg/",
    "Winterberg": "https://www.skiliftkarussell.de/en/",
    "Willingen": "https://www.willingen.de",
    "Bolsterlang": "https://hoernerdoerfer.de",
    "Ofterschwang": "https://hoernerdoerfer.de",
    "Oberstdorf – Nebelhorn": "https://www.oberstdorf.de/en/skiing/",
    "Oberstdorf – Söllereck": "https://www.oberstdorf.de/en/skiing/",
    "Ordino Arcalís": "https://visitandorra.com/en/ski/ordino-arcalis-ski-resort/",
    # AJOUTS AUDIT LIENS - France (lot 5, dernier lot France) : offices de tourisme
    "Sixt-Fer-à-Cheval":            "https://hautesavoiemontblanc-tourisme.com/offres/haut-giffre-tourisme-bureau-de-sixt-fer-a-cheval-sixt-fer-a-cheval-fr-5869161/",
    "Col de Marcieu":               "https://www.chartreuse-tourisme.com/en/offers/domaine-alpin-du-col-de-marcieu-plateau-des-petites-roches-en-2716856",
    "Col d'Ornon":                  "https://www.alpes-isere.com/?p=79340",
    "Larche":                       "https://provence-alpes-cotedazur.com/decouvrir/les-stations-des-alpes/val-oronaye/",
    "Mijanès-Donezan":              "https://www.ariegepyrenees.com/loisir-sportif/station-de-mijanes-donezan/",
    "Le Mourtis":                   "https://www.tourisme-occitanie.com/station-du-mourtis/boutx",
    "Goulier":                      "https://www.ariegepyrenees.com/preparer/partir-a-la-neige/les-stations-de-ski/goulier/",
    "Beille":                       "https://en.pyrenees-ariegeoises.com/offers/nordic-skiing-at-beille-resort-les-cabannes-en-4565841/",
    "Le Schnepfenried":             "https://vallee-munster.eu/fiche-sit/F231004822_station-du-schnepfenried-le-schnepfenried",
    "Le Frenz":                     "https://visit.alsace/en/233002789-frenz-mountain-resort",
    "Espace Alpin Bellefontaine":   "https://www.jura-tourism.com/activite/station-de-bellefontaine/",
    "Brameloup":                    "https://www.tourisme-occitanie.com/fr/fiche/activite/station-de-ski-de-brameloup-saint-chely-d-aubrac_TFO12214-SPL-20221003161308921/",
    "Roubion-Les Buisses":          "https://provence-alpes-cotedazur.com/sejourner/informations-pratiques/tous-les-services-pratiques/station-de-ski-roubion-les-buisses-roubion-fr-6691194/",
    "Val d'Ese":                    "https://visit-corsica.com/nl/Mon-sejour/Activites-Loisirs/Toutes-les-activites/STATION-U-PIANU-D-ESE",
    # AJOUTS AUDIT LIENS - Autriche / Suisse / Italie (lot 4) : domaines confirmés par recherche
    "Serfaus":                      "https://www.serfaus-fiss-ladis.at",
    "Fiss":                         "https://www.serfaus-fiss-ladis.at",
    "Ladis":                        "https://www.serfaus-fiss-ladis.at",
    "Zell am Ziller":               "https://www.zillertalarena.com",
    "Gerlos":                       "https://www.zillertalarena.com",
    "Königsleiten":                 "https://www.zillertalarena.com",
    "Hochkrimml":                   "https://www.zillertalarena.com",
    "Wengen":                       "https://www.jungfrau.ch/en-gb/jungfrau-ski-region",
    "Mürren":                       "https://www.jungfrau.ch/en-gb/regions/muerren-schilthorn/",
    "Corvatsch":                    "https://www.corvatsch-diavolezza.ch",
    "Diavolezza":                   "https://www.corvatsch-diavolezza.ch",
    "Nendaz":                       "https://www.valais.ch/en/explore/activities/ski-snowboard/ski-areas/nendaz",
    "Alpe di Siusi":                "https://www.seiseralm.it",
    # AJOUTS AUDIT LIENS - France (lot 3) : offices de tourisme
    "Bellevaux-Hirmentaz":          "https://hautesavoiemontblanc-tourisme.com/offres/bellevaux-hirmentaz-bellevaux-fr-5887454/",
    "Bernex":                       "https://www.leman-mountains-explore.com/en/discover/les-stations/bernex/",
    "Les Aillons-Margeriaz":        "https://www.chamberymontagnes.com/en/fiche/les-aillons-margeriaz-tourist-information-center/aspect/hiver/",
    "Gresse-en-Vercors":            "https://www.trieves-vercors.fr/en/trieves-highlights/gresse-en-vercors/",
    "Col de Rousset":               "https://en.vercors-drome.com/a-la-neige/125288_domaine-alpin-du-col-de-rousset/",
    "Col de Porte":                 "https://chartreuse-tourisme.com/en/offers/alpin-ski-area-of-col-de-porte-sarcenas-en-2716692",
    "Saint-Pierre-de-Chartreuse":   "https://www.chartreuse-tourisme.com/en/essentials/winter/hit-the-slopes/",
    "Beuil-les-Launes":             "https://provence-alpes-cotedazur.com/decouvrir/les-stations-des-alpes/beuil-les-launes/",
    "Ancelle":                      "https://provence-alpes-cotedazur.com/en/get-inspired/alps-ski-resorts/ancelle-resort/",
    "Chaillol":                     "https://provence-alpes-cotedazur.com/decouvrir/les-stations-des-alpes/chaillol/",
    "Turini-Camp d'Argent":         "https://provence-alpes-cotedazur.com/decouvrir/les-stations-des-alpes/turini/",
    # AJOUTS AUDIT LIENS - France (lot 2) : site officiel ou office de tourisme régional/départemental
    "Le Lac Blanc":                 "https://www.lac-blanc.com",
    "Crévoux":                      "https://provence-alpes-cotedazur.com/decouvrir/les-stations-des-alpes/crevoux/",
    "Ceillac-en-Queyras":           "https://provence-alpes-cotedazur.com/decouvrir/les-stations-des-alpes/ceillac/",
    "La Colmiane":                  "https://provence-alpes-cotedazur.com/decouvrir/les-stations-des-alpes/la-colmiane/",
    "Montclar-les-2-Vallées":       "https://provence-alpes-cotedazur.com/decouvrir/les-stations-des-alpes/montclar-2-vallees/",
    "L'Audibergue":                 "https://provence-alpes-cotedazur.com/decouvrir/les-stations-des-alpes/audibergue-mouiliere/",
    "Gréolières-les-Neiges":        "https://cotedazurfrance.fr/a-faire/activites-neige-ski/greolieres-les-neiges/",
    "Ascou-Pailhères":              "https://www.ascou.ski",
    "Porte-Puymorens":              "https://www.tourisme-occitanie.com/station-de-ski-de-porte-puymorens/porte-puymorens",
    "Camurac":                      "https://www.tourisme-occitanie.com/domaine-skiable-de-camurac/camurac",
    "Artouste":                     "https://www.tourisme64.com/activites/artouste/LOIAQU064FS0006J-station-de-ski-dartouste/",
    "Laguiole":                     "https://www.tourisme-aveyron.com/en/diffusio/leisure/station-de-ski-de-laguiole-laguiole_TFO020711048813",
    "Le Bleymard-Mont Lozère":      "https://www.lemontlozere.com/",
    "Alti Aigoual":                 "https://www.tourismegard.com/fr/fiche/commerce-et-service/station-alti-aigoual-l-esperou_TFO6013209/",
    "Les Plans d'Hotonnes":         "https://www.ain-tourisme.com/en/offers/ski-alpin-aux-plans-dhotonnes-haut-valromey-en-5380973/",
    "La Source du Doubs-Mouthe":    "https://en.montagnes-du-jura.fr/nordic-ski-areas-in-the-jura-mountains/station-de-ski-alpin-espace-source-du-doubs",
    # AJOUTS AUDIT LIENS (oct. 2026) - domaines confirmés par recherche
    "Orcières Merlette 1850":       "https://www.orcieres.com",
    "Molines-en-Queyras":           "https://www.molines-en-queyras.com",
    "Valberg":                      "https://www.valberg.com",
    "Saint-Véran":                  "https://www.saintveran.com",
    "Réallon":                      "https://www.reallon-ski.com",
    "Lech":                         "https://www.lechzuers.com",
    "Zürs":                         "https://www.lechzuers.com",
    "Canazei":                      "https://www.fassa.com",
    "Campitello di Fassa":          "https://www.fassa.com",
    "Pozza di Fassa":               "https://www.fassa.com",
    "Vigo di Fassa":                "https://www.fassa.com",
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
    "Morillon":                     "https://www.haut-giffre.fr/",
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
    "Villard-de-Lans":              "https://www.villardcorrencon.com/fr/",
    "Corrençon-en-Vercors":         "https://www.villardcorrencon.com/fr/",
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
    "La Mongie":                    "https://www.grand-tourmalet.com",
    "Barèges":                      "https://www.grand-tourmalet.com",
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
    "La Bresse-Hohneck":            "https://labresse.labellemontagne.com/fr/",
    "Le Champ du Feu":              "https://destination.montchampdufeu.com/fr/",
    "La Bresse Lispach":            "https://lispach.com/",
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
    # AUTRICHE — TYROL (fin)
    "Hochkössen":                   "https://www.hochkoessen.at",
    "Buchensteinwand":              "https://www.bergbahn-pillersee.at",
    "Zettersfeld":                  "https://www.lienzer-bergbahnen.at",
    "Fügen – Spieljoch":            "https://www.spieljochbahn.at",
    "Seefeld – Rosshütte":          "https://www.seefeld.com",
    "Patscherkofel":                "https://www.patscherkofelbahn.at",
    "Kitzbüheler Horn":             "https://www.kitzski.at",
    "Muttereralm":                  "https://www.muttereralm.at",
    "Reutte – Hahnenkamm":          "https://www.reuttener-seilbahnen.at",
    "Vent":                         "https://www.vent.at",
    "Venet":                        "https://www.venet.at",
    "Kellerjoch":                   "https://www.kellerjochbahn.at",
    "Nordkette":                    "https://www.nordkette.com",
    "Obertilliach":                 "https://www.obertilliach.at",
    "Pertisau – Karwendel":         "https://www.karwendel-bergbahn.at",
    "Biberwier":                    "https://www.zugspitzarena.com",
    "Maurach – Rofan":              "https://www.rofanseilbahn.at",
    "Hoch-Imst":                    "https://www.hoch-imst.at",
    # AUTRICHE — SALZBOURG
    "Saalbach":                     "https://www.saalbach.com",
    "Hinterglemm":                  "https://www.saalbach.com",
    "Leogang":                      "https://www.saalfelden-leogang.com",
    "Fieberbrunn":                  "https://www.saalbach.com",
    "Flachau":                      "https://www.snow-space.com",
    "Wagrain":                      "https://www.snow-space.com",
    "St. Johann-Alpendorf":         "https://www.snow-space.com",
    "Maria Alm":                    "https://www.hochkoenig.at",
    "Dienten":                      "https://www.hochkoenig.at",
    "Mühlbach am Hochkönig":        "https://www.hochkoenig.at",
    "Bad Gastein":                  "https://www.gastein.com",
    "Bad Hofgastein":               "https://www.gastein.com",
    "Dorfgastein":                  "https://www.gastein.com",
    "Großarl":                      "https://www.grossarltal.info",
    "Kaprun":                       "https://www.kitzsteinhorn.at",
    "Zell am See":                  "https://www.schmitten.at",
    "Obertauern":                   "https://www.obertauern.com",
    "Wildkogel (Neukirchen – Bramberg)":"https://www.wildkogel-arena.at",
    "Zauchensee":                   "https://www.zauchensee.at",
    "Lofer":                        "https://www.lofer.com",
    "Mauterndorf – Grosseck-Speiereck":"https://www.grosseck-speiereck.at",
    "Dachstein West":               "https://www.dachstein-west.at",
    "Rauris":                       "https://www.raurisertal.at",
    "Werfenweng":                   "https://www.werfenweng.eu",
    "Kleinarl – Shuttleberg":       "https://www.shuttleberg.com",
    "Fanningberg":                  "https://www.fanningberg.info",
    "Uttendorf – Weissee":          "https://www.weissee.at",
    "Filzmoos":                     "https://www.filzmoos.at",
    "Sportgastein":                 "https://www.gastein.com",
    "Radstadt – Altenmarkt":        "https://www.radstadt.com",
    "Forstau – Fageralm":           "https://www.fageralm.at",
    "Unken – Heutal":               "https://www.unken.at",
    # AUTRICHE — VORARLBERG
    "Schruns":                      "https://www.silvretta-montafon.at",
    "St. Gallenkirch":              "https://www.silvretta-montafon.at",
    "Gaschurn":                     "https://www.silvretta-montafon.at",
    "Damüls":                       "https://www.damuels-mellau.at",
    "Mellau":                       "https://www.damuels-mellau.at",
    "Brand – Brandnertal":          "https://www.brandnertal.at",
    "Golm":                         "https://www.golm.at",
    "Gargellen":                    "https://www.gargellen.at",
    "Schoppernau – Diedamskopf":    "https://www.diedamskopf.at",
    "Mittelberg – Walmendingerhorn":"https://www.ok-bergbahnen.com",
    "Ifen (Kleinwalsertal)":        "https://www.ok-bergbahnen.com",
    "Sonnenkopf (Klösterle)":       "https://www.sonnenkopf.at",
    "Laterns – Gapfohl":            "https://www.laterns.at",
    "Bödele":                       "https://www.boedele.at",
    "Schetteregg":                  "https://www.schetteregg.at",
    "Hochhäderich":                 "https://www.hochhaederich.at",
    # AUTRICHE — STYRIE, CARINTHIE, HAUTE ET BASSE-AUTRICHE
    "Schladming":                   "https://www.planai.at",
    "Haus im Ennstal":              "https://www.hauser-kaibling.at",
    "Pichl – Reiteralm":            "https://www.reiteralm.at",
    "Tauplitz":                     "https://www.dietauplitz.com",
    "Turracher Höhe":               "https://www.turracherhoehe.at",
    "Kreischberg":                  "https://www.kreischberg.at",
    "Altaussee – Loser":            "https://www.loser.at",
    "Riesneralm":                   "https://www.riesneralm.at",
    "Lachtal":                      "https://www.lachtal.at",
    "Spital am Semmering – Stuhleck":"https://www.stuhleck.com",
    "Präbichl":                     "https://www.praebichl.at",
    "Planneralm":                   "https://www.planneralm.at",
    "St. Lambrecht – Grebenzen":    "https://www.grebenzen.at",
    "Pruggern – Galsterberg":       "https://www.galsterberg.at",
    "Obdach – Rieseralm":           "https://www.rieseralm.at",
    "Ramsau am Dachstein – Rittisberg":"https://www.ramsau.com",
    "Niederalpl":                   "https://www.niederalpl.at",
    "Hirschegg – Salzstiegl":       "https://www.salzstiegl.at",
    "Mariazell – Bürgeralpe":       "https://www.buergeralpe.at",
    "Hohentauern":                  "https://www.hohentauern.at",
    "Veitsch – Brunnalm":           "https://www.brunnalm.at",
    "Nassfeld":                     "https://www.nassfeld.at",
    "Bad Kleinkirchheim":           "https://www.badkleinkirchheim.at",
    "Katschberg":                   "https://www.katschberg.at",
    "Heiligenblut":                 "https://www.heiligenblut.at",
    "Gerlitzen":                    "https://www.gerlitzen.com",
    "Mölltaler Gletscher":          "https://www.gletscher.co.at",
    "Klippitztörl":                 "https://www.klippitztoerl.at",
    "Spittal – Goldeck":            "https://www.goldeck.at",
    "Hochrindl":                    "https://www.hochrindl.at",
    "Koralpe":                      "https://www.koralpe.at",
    "Weinebene":                    "https://www.weinebene.at",
    "Petzen":                       "https://www.petzen.net",
    "St. Urban – Simonhöhe":        "https://www.simonhoehe.at",
    "Arnoldstein – Dreiländereck":  "https://www.dreilaendereck.at",
    "Mallnitz – Ankogel":           "https://www.ankogel.at",
    "Flattnitz – Hirnkopf":         "https://www.flattnitz.at",
    "Falkert – Heidialm":           "https://www.heidialm.at",
    "Hinterstoder – Höss":          "https://www.hiwu.at",
    "Grünau – Kasberg":             "https://www.kasberg.at",
    "Spital am Pyhrn – Wurzeralm":  "https://www.hiwu.at",
    "Hochficht":                    "https://www.hochficht.at",
    "Obertraun – Krippenstein":     "https://www.dachstein-salzkammergut.com",
    "Ebensee – Feuerkogel":         "https://www.feuerkogel.net",
    "Göstling – Hochkar":           "https://www.hochkar.com",
    "Unterberg":                    "https://www.unterberg.at",
    "Lackenhof – Ötscher":          "https://www.oetscher.at",
    "Mitterbach – Gemeindealpe":    "https://www.gemeindealpe.at",
    "Semmering – Zauberberg":       "https://www.zauberberg.at",
    "Mönichkirchen – Mariensee":    "https://www.schischaukel.net",
    "Annaberg":                     "https://www.annaberg.info",
    # SLOVÉNIE
    "Maribor – Pohorje":            "https://www.pohorje.org",
    "Krvavec":                      "https://www.rtc-krvavec.si",
    "Vogel":                        "https://www.vogel.si",
    "Kranjska Gora":                "https://www.kranjska-gora.si",
    "Cerkno":                       "https://www.ski-cerkno.com",
    "Rogla":                        "https://www.rogla.eu",
    "Golte":                        "https://www.golte.si",
    "Stari vrh":                    "https://www.starivrh.si",
}
def de_nom(name):
    """Préposition française correcte : de / d' / du / des / de l'."""
    if name.startswith("Les "):
        return "des " + name[4:]
    if name.startswith("Le "):
        return "du " + name[3:]
    if name.startswith("L'") or name.startswith("L’"):
        return "de l" + name[1] + name[2:]
    if name[:1] in "AEIOUÀÂÉÈÊÎÔÛŒ":
        return "d'" + name
    return "de " + name


def a_nom(name):
    """Préposition française correcte : à / au / aux / à l'."""
    if name.startswith("Les "):
        return "aux " + name[4:]
    if name.startswith("Le "):
        return "au " + name[3:]
    if name.startswith("L'") or name.startswith("L’"):
        return "à l" + name[1] + name[2:]
    return "à " + name


def get_official_url(name):
    return OFFICIAL_URLS.get(name, f"https://www.google.com/search?q={name.replace(' ', '+').replace(chr(39), '+')}+station+ski+site+officiel")


# ── Coût de la vie sur place : échelle de 1 à 10 (affichée en 5 symboles € avec
# demi-crans, pour ne pas prendre plus de place sur les vignettes).
# Même formule que calcCoutVie() dans recherche.html/tinder.html — à garder synchronisées.
COUT_VIE_LABELS = ["", "Très abordable", "Abordable", "Moyen", "Élevé", "Premium"]

def cout_vie_groupe(n):
    """Regroupe l'indice 1-10 en 5 familles pour le libellé (1-2, 3-4, 5-6, 7-8, 9-10)."""
    import math as _math
    return _math.ceil(n / 2)

def calc_cout_vie(s):
    """Indice 1-10 d'après le budget d'une semaine par personne (s['budget'] = [forfait 6 j, location, logement, repas/courses/bars])."""
    b = s.get("budget")
    if b:
        tot = sum(b)
        t = 10
        for i, seuil in enumerate([650, 800, 950, 1100, 1250, 1400, 1600, 1800, 2100]):
            if tot < seuil:
                t = i + 1
                break
    else:
        f = s.get("forfait") or 0
        t = 10 if f >= 85 else 9 if f >= 78 else 8 if f >= 71 else 7 if f >= 64 else 6 if f >= 57 else 5 if f >= 50 else 4 if f >= 42 else 3 if f >= 34 else 2 if f >= 25 else 1
    if "luxe" in (s.get("amb") or []):
        t = max(t, 9)
    return t

def euro_scale_html(n):
    grp = cout_vie_groupe(n)
    full, half = n // 2, n % 2 == 1
    spans = []
    for i in range(1, 6):
        cls = "eu on" if i <= full else ("eu half" if half and i == full + 1 else "eu")
        spans.append(f'<span class="{cls}">€</span>')
    return f'<span class="euros" role="img" aria-label="Coût de la vie {n} sur 10" title="Coût de la vie sur place : {COUT_VIE_LABELS[grp]} ({n}/10)">{"".join(spans)}</span>'

def fmt_eur(v):
    """Prix affiché : 42 -> '42', 41.5 -> '41,50'."""
    return str(int(v)) if float(v) == int(v) else f"{v:.2f}".replace('.', ',')

# Infos pratiques complémentaires validées par la station (ajoutées après le forfait adulte)
# Crédit photo affiché en petit sur le héro de la fiche (clé = nom exact de la station)
PHOTO_CREDITS = {
    "Morillon": "Haut-Giffre Tourisme",
    "Sainte-Foy-Tarentaise": "David André",
    "Pralognan-la-Vanoise": "Pierre Guilbaud",
    "Saint-Jean-d'Aulps": "Vallée d'Aulps Tourisme – Jérémy Trolliet, Vincent Euzen, Lucie Tanguy",
    "Montriond": "Vallée d'Aulps Tourisme – Lucie Tanguy",
    "La Rosière": "Office de tourisme de La Rosière",
    "Le Grand-Bornand": "Le Grand-Bornand Tourisme – Loris Poussin, P. Guilbaud, C. Hudry, Tilby Vattard",
    "Le Champ du Feu": "@montchampdufeu",
    "Le Lioran": "Station du Lioran",
}

# Texte « domaine » des Informations pratiques fourni par l'office (remplace la phrase auto)
INFOS_DOMAINE_OVERRIDE = {
    "Morillon": "Le domaine relié comprend les stations de Morillon, Les Carroz, Flaine, Samoëns et Sixt-Fer-à-Cheval et s'étend entre 700 m et 2480 m. Il existe 2 types de forfait : le forfait Grand Massif comprenant le domaine entier et le forfait Village comprenant les stations de Morillon, Samoëns, Les Carroz et Sixt-Fer-à-Cheval.",
}
FORFAIT_LABEL = {"Morillon": "Forfait Village journée"}
# Liens officiels précis (webcams / plan des pistes) fournis par la station
LIENS_OFFICIELS = {
    "Morillon": {"webcam": "https://www.haut-giffre.fr/jy-suis/webcams/",
                 "plan": "https://www.haut-giffre.fr/domaines-skiables/grand-massif-domaines-skiables/"},
}
# Texte d'introduction des Informations pratiques fourni par l'office (remplace « est une station de ski du massif… »)
INFOS_INTRO_OVERRIDE = {
    "Le Grand-Bornand": "En Haute-Savoie, au cœur du Massif des Aravis entre Annecy, Chamonix et Genève, <strong>Le Grand-Bornand</strong> offre le charme d'un village de montagne traditionnel et les équipements d'une station de premier plan.",
}
# Descriptions « Ambiance », « Niveaux » et « Pour qui » fournies par l'office
AMB_DESC_OVERRIDE = {
    "Le Grand-Bornand": {
        "famille": "Infrastructures pensées pour les enfants, pistes vertes faciles, station labellisée Famille Plus",
        "village": "Destination d'Excellence™, charme montagnard, architecture traditionnelle préservée, 3 lieux-3 ambiances : Le Grand-Bornand Village, Chinaillon et la vallée du Bouchet",
    },
}
NIV_DESC_OVERRIDE = {
    "Le Grand-Bornand": {
        "debutant": "Larges pistes vertes et bleues, écoles de ski accessibles, 3 espaces de ski débutant",
        "intermediaire": "Beau choix de bleues et rouges variées possibles en connexion",
        "avance": "5 pistes noires, Dénivel'Maxx : 3 km de descente pour 1100 m de dénivelé, snowpark (lignes XS à XXL), boardercross, big air bag",
    },
}
POUR_QUI_OVERRIDE = {
    "Le Grand-Bornand": [
        ("👨‍👩‍👧", "Familles", "Parfait pour initier les enfants, séjours tout-compris via la centrale de réservation"),
        ("⛷", "Skieurs tranquilles, contemplatifs et sportifs", "Quelles que soient vos aptitudes ou vos envies, trouvez votre itinéraire"),
        ("🌿", "Amoureux de nature et grands espaces", "Authenticité et cadre calme et préservé"),
    ],
}
INFOS_PRATIQUES_EXTRA = {
    "Ascou-Pailhères": " Le domaine compte <strong>18 pistes</strong> (dont 7 rouges et 5 bleues) sur 15 km. Services sur place : location de ski, snacking et salle hors-sacs. Forfait demi-journée <strong>26€</strong> ; tarif réduit (juniors, étudiants, seniors) <strong>25€</strong> ; tarif famille (4 personnes minimum) <strong>27€</strong>.",
    "Le Champ du Feu": " Forfait adulte à la journée : <strong>27€</strong> pendant les vacances scolaires, <strong>22€</strong> hors vacances. Un tarif réduit est proposé aux débutants avec accès aux pistes dédiées.",
    "Le Grand-Bornand": " Tarification dynamique : achetez tôt, payez moins ! Jusqu'à <strong>50 %</strong> de remise sur le forfait en l'achetant à l'avance ; forfait 6 jours adulte à partir de <strong>129€</strong>. Pré-ouverture les 5 et 6 décembre 2026, ouverture en continu du 12 décembre 2026 au 11 avril 2027.",
    "Pralognan-la-Vanoise": " Tarif réduit : <strong>35€</strong>.",
    "Sainte-Foy-Tarentaise": " Le samedi, le forfait journée adulte descend à <strong>30€</strong>.",
    "La Bresse-Hohneck": " Forfait étudiant 1 jour : <strong>27€</strong>.",
    "La Bresse Lispach": " Pas besoin de louer votre matériel avant d'arriver : un service de location est disponible au pied des pistes (skis, raquettes, luges et vêtements). Sur place, une cafétéria et une terrasse exposée plein sud permettent de se restaurer en profitant de la vue sur les pistes et sur le lac.",
}

def region_prep(r):
    """(préposition, région) : 'dans les 3 Vallées, Savoie', 'dans le Grand Massif', sinon 'en ...'."""
    for art, pre in (("Les ", "dans les"), ("Le ", "dans le"), ("La ", "dans la")):
        if r.startswith(art):
            return pre, r[len(art):]
    if r.startswith("L'"):
        return "dans", r
    for nom, pre in (("Portes du Soleil", "dans les"), ("Grand Massif", "dans le")):
        if r.startswith(nom):
            return pre, r
    return "en", r


SECTEURS_CSS = """<style>
.sfs-intro{font-size:.84rem;line-height:1.6;color:#5c4a35;margin-bottom:12px}
.sfs-grille{display:grid;gap:12px}
.sfs-carte{background:#fff;border:1px solid #eddcbf;border-left:5px solid #1a5a8a;border-radius:14px;padding:13px 14px;box-shadow:0 3px 12px rgba(90,60,30,.07)}
.sfs-tete{display:flex;flex-wrap:wrap;align-items:center;gap:4px 10px;justify-content:space-between}
.sfs-nom{font-family:"DM Serif Display",serif;font-size:1.08rem;line-height:1.25;color:#2a1f14}
.sfs-alt{font-size:.68rem;font-weight:700;color:#1a5a8a;background:#e8f3fb;border-radius:20px;padding:3px 9px}
.sfs-pour{margin-top:8px;font-size:.76rem;line-height:1.45;color:#6b4a24;background:#f7efe2;border-radius:9px;padding:6px 10px}
.sfs-texte{font-size:.81rem;line-height:1.6;color:#5c4a35;margin-top:8px}
.sfs-plus{margin-top:10px;border-top:1px solid #f1e6d3}
.sfs-plus summary{cursor:pointer;list-style:none;display:flex;justify-content:space-between;align-items:center;padding:10px 0 1px;font-size:.78rem;font-weight:700;color:#1a5a8a}
.sfs-plus summary::-webkit-details-marker{display:none}
.sfs-plus summary::after{content:"+";font-size:1.15rem;line-height:1}
.sfs-plus[open] summary::after{content:"−"}
.sfs-plus ul{list-style:none;padding:0;margin:8px 0 0}
.sfs-plus li{display:flex;gap:10px;margin-top:9px;font-size:.78rem;line-height:1.5;color:#5c4a35}
.sfs-ico{flex:0 0 30px;height:30px;border-radius:9px;background:#e8f3fb;display:flex;align-items:center;justify-content:center;font-size:.9rem}
.sfs-lib{display:block;font-size:.64rem;font-weight:800;letter-spacing:.06em;text-transform:uppercase;color:#8a7060}
.sfs-paysage{background:linear-gradient(135deg,#e8f3fb,#f4f9fd);border-radius:12px;padding:11px 13px;font-size:.8rem;line-height:1.55;color:#33506a}
.sfs-balades{list-style:none;padding:0;margin:6px 0 0}
.sfs-balades li{position:relative;padding:11px 0 11px 18px;border-bottom:1px solid #f1e6d3;font-size:.79rem;line-height:1.55;color:#5c4a35}
.sfs-balades li:last-child{border-bottom:0}
.sfs-balades li::before{content:"";position:absolute;left:1px;top:17px;width:8px;height:8px;border-radius:50%;background:#c49a6c}
.sfs-balades strong{display:block;color:#2a1f14;font-size:.83rem}
.sfs-balades span{display:block}
.sfs-note{font-size:.72rem;line-height:1.5;color:#8a7060;margin-top:10px}
</style>"""


LIEUX = {'charme': '🏘️ Village de charme', 'village': '🏡 Village', 'ville': '🏙️ Ville', 'station': "🏔️ Station d'altitude ou intégrée"}
ACTIVITES = {'piscine': '🏊 Piscine', 'thermes': '♨️ Spa / thermes', 'lugerail': '🎢 Luge sur rail', 'bobsleigh': '🛷 Bobsleigh',
             'luge': '🛷 Luge', 'chiens': '🐕 Chiens de traîneau', 'motoneige': '🏍️ Motoneige', 'patinoire': '⛸️ Patinoire'}


def render_activites_html(s):
    """Type de lieu et activités hors ski (champs lieu / act de stations-data.js)."""
    lieu, act = LIEUX.get(s.get('lieu')), [ACTIVITES[a] for a in s.get('act') or [] if a in ACTIVITES]
    if not lieu and not act:
        return ''
    puce = 'display:inline-block;font-size:.82rem;font-weight:700;background:#f7efe2;border-radius:20px;padding:6px 12px;margin:0 6px 7px 0'
    html = '<div class="section">'
    if lieu:
        html += f'<div class="section-title">Type de lieu</div><div><span style="{puce};background:#e6f0fa;color:#12365a">{lieu}</span></div>'
    if act:
        html += ('<div class="section-title" style="margin-top:10px">Activités hors ski</div><div>'
                 + ''.join(f'<span style="{puce}">{a}</span>' for a in act) + '</div>'
                 '<p style="font-size:.72rem;color:var(--text-light);margin-top:2px">Selon la saison et l\'enneigement : à confirmer auprès de l\'office de tourisme.</p>')
    return html + '</div>'


def render_secteurs_html(s):
    """Bloc « Quel village choisir ? » et « Sans les skis » (paysages, balades) (secteurs.json)."""
    try:
        with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'secteurs.json'), encoding='utf-8') as f:
            info = json.load(f).get(s['name'])
    except (OSError, ValueError):
        return ''
    if not info:
        return ''
    html = ''
    reperes = (('pistes', '⛷️', 'Accès aux pistes'), ('soleil', '☀️', 'Soleil et orientation'), ('cadre', '🌲', 'Cadre'),
               ('services', '🛍️', 'Sur place'), ('acces', '🚌', 'Se déplacer'))
    teintes = ('#1a5a8a', '#c49a6c', '#2f7d6d', '#7a5c99', '#b5654a')

    def _carte(i, v):
        lignes = ''.join(
            f'<li><span class="sfs-ico">{ico}</span><div><span class="sfs-lib">{lib}</span><span>{v[k]}</span></div></li>'
            for k, ico, lib in reperes if v.get(k))
        details = f'<details class="sfs-plus"><summary>Les infos pratiques</summary><ul>{lignes}</ul></details>' if lignes else ''
        return (f'<div class="sfs-carte" style="border-left-color:{teintes[i % len(teintes)]}">'
                f'<div class="sfs-tete"><div class="sfs-nom">{v["nom"]}</div><span class="sfs-alt">{v["alt"]}</span></div>'
                f'<div class="sfs-pour"><strong>Pour qui :</strong> {v["pour"]}</div>'
                f'<p class="sfs-texte">{v["texte"]}</p>{details}</div>')

    cartes = ''.join(_carte(i, v) for i, v in enumerate(info.get('villages', [])))
    tableau = ''
    t = info.get('tableau')
    if t:
        cell = 'padding:7px 8px;border-bottom:1px solid #eddcbf;text-align:left;vertical-align:top'
        tete = ''.join(f'<th style="{cell}">{c}</th>' for c in t['colonnes'])
        corps = ''.join('<tr>' + ''.join(f'<td style="{cell}">{c}</td>' for c in ligne) + '</tr>' for ligne in t['lignes'])
        tableau = (f'<div style="font-weight:700;font-size:.88rem;margin:16px 0 6px">{t["titre"]}</div>'
                   f'<div style="overflow-x:auto"><table style="width:100%;min-width:480px;border-collapse:collapse;font-size:.76rem">'
                   f'<thead><tr>{tete}</tr></thead><tbody>{corps}</tbody></table></div>'
                   f'<p style="font-size:.74rem;line-height:1.55;color:var(--text-soft);margin-top:6px">{t["note"]}</p>')
    if info.get('villages'):
        apropos = f'<p class="sfs-note">{info["apropos"]}</p>' if info.get('apropos') else ''
        html = (f'<div class="section" data-secteurs><div class="section-title">{info["titre"]}</div>'
                f'<p class="sfs-intro">{info["intro"]}</p>'
                f'<div class="sfs-grille">{cartes}</div>{tableau}{apropos}</div>')
    b = info.get('balades')
    if b:
        items = ''.join(f'<li><strong>{x["nom"]}</strong><span>{x["texte"]}</span></li>' for x in b['liste'])
        html += ('<div class="section"><div class="section-title">Sans les skis : paysages et balades</div>'
                 f'<p class="sfs-intro">{b["resume"]}</p>'
                 f'<div class="sfs-paysage"><span class="sfs-lib">🏔️ Paysages</span>{b["paysage"]}</div>'
                 f'<ul class="sfs-balades">{items}</ul>'
                 '<p class="sfs-note">Les itinéraires d\'hiver dépendent de la neige et de la météo : vérifiez leur ouverture auprès de l\'office de tourisme.</p></div>')
    if html:
        html = SECTEURS_CSS + html
    return html


def render_saison_html(s):
    """Date d'ouverture vérifiée (ouvertures.json) et relevé de neige du jour (station-neige.js)."""
    if pays_code(s) != 'FR':
        return ''
    try:
        with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'ouvertures.json'), encoding='utf-8') as f:
            data = json.load(f)
    except (OSError, ValueError):
        data = {}
    info = data.get('stations', {}).get(s['name'])
    date_html = ''
    if info:
        import datetime as _dt
        jours = ['lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi', 'dimanche']
        mois = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre']
        def fr(iso, jour=True):
            d = _dt.date.fromisoformat(iso)
            return (jours[d.weekday()] + ' ' if jour else '') + f"{'1er' if d.day == 1 else d.day} {mois[d.month-1]} {d.year}"
        liens = ' et '.join(f'<a href="{u}" target="_blank" rel="noopener nofollow" style="color:var(--blue-mid)">{n}</a>' for n, u in data.get('sources', []))
        note = f" {info['note']}" if info.get('note') else ''
        date_html = (f'<p style="font-size:.88rem;line-height:1.7;color:var(--text-mid)">Ouverture annoncée pour la saison {data["saison"]} : '
                     f'<strong>{fr(info["date"])}</strong>, sous réserve de l\'enneigement.{note}</p>')
    from html import escape as _esc
    nom = _esc(s['name'], quote=True)
    cache = '' if date_html else ';display:none'
    return (f'<div class="section" id="sf-saison" style="margin-bottom:14px{cache}">'
            f'<div class="section-title">📅 {s["name"]} : la saison</div>{date_html}'
            f'<p id="sf-neige" data-station="{nom}" style="display:none;font-size:.85rem;line-height:1.6;margin-top:8px;color:var(--text-mid)"></p></div>'
            f'<script src="/station-neige.js" defer></script>')


def render_page(s):
    slug = slugify(s['name'])
    canonical = f"https://snowfinder.fr/stations/{slug}.html"
    # Détection automatique de toutes les photos uploadées : slug photo (sans tirets) + numéro
    # Convention : chamonix1.jpg, valthorens1.jpg, alpedhuez1.jpg, saintlarysoulan1.jpg
    all_photos = get_station_photos(s['name'])
    photo_is_placeholder = not all_photos
    hero_illu_note = '<div class="hero-illu-note">Photo d\'illustration</div>' if photo_is_placeholder else ''
    if all_photos:
        photo = all_photos[0]  # photo 1 = hero
    else:
        # On ignore s.get('photo') car le DATA contient parfois des URLs incorrectes
        # (visages, gratte-ciels, couchers de soleil). Seules les photos uploadées
        # localement dans img/ sont conservées ; sinon, placeholder Unsplash réparti
        # de façon déterministe sur les 9 photos de PLACEHOLDER_URLS.
        photo = pick_placeholder(s['name'], massif=s.get('massif'), w=1200)
    # Photo 2 (utilisée dans "Notre avis" comme aujourd'hui)
    photo_station = all_photos[1] if len(all_photos) >= 2 else None
    # Toutes les photos pour le carrousel (au moins 1 — la photo hero ou fallback)
    carousel_sources = list(all_photos) if all_photos else [photo]
    # HTML des slides du carrousel
    carousel_slides_html = "\n".join(
        f'    <img class="hero-slide{" active" if i==0 else ""}" data-idx="{i}" src="{p}" alt="{s["name"]} photo {i+1}" loading="{("eager" if i==0 else "lazy")}" onclick="heroLightbox({i})">'
        for i, p in enumerate(carousel_sources)
    )
    # JS array des URLs pour le lightbox du carrousel
    carousel_urls_js = "[" + ",".join(f'"{p}"' for p in carousel_sources) + "]"
    # Indicateurs (dots) seulement si plus d'1 photo
    if len(carousel_sources) > 1:
        carousel_dots_html = "\n".join(
            f'      <button class="hero-dot{" active" if i==0 else ""}" data-idx="{i}" onclick="heroGoTo({i})" aria-label="Photo {i+1}"></button>'
            for i in range(len(carousel_sources))
        )
        carousel_nav_html = f'''  <button class="hero-nav hero-prev" onclick="heroPrev()" aria-label="Précédente">‹</button>
  <button class="hero-nav hero-next" onclick="heroNext()" aria-label="Suivante">›</button>
  <div class="hero-dots">
{carousel_dots_html}
  </div>'''
    else:
        carousel_nav_html = ''
    # Photos supplémentaires (3, 4, 5, ...) — utilisées par le carrousel hero uniquement
    extra_photos = all_photos[2:] if len(all_photos) >= 3 else []
    # Pas de galerie séparée : les photos sont toutes dans le carrousel hero
    gallery_html = ''
    gallery_urls_js = carousel_urls_js
    _pc = PHOTO_CREDITS.get(s['name'])
    _photo_credit_html = f'<div class="hero-photo-credit">📷 © {_pc}</div>' if _pc else ''
    # (Galerie séparée supprimée — toutes les photos sont dans le carrousel hero)
    if False:
        pass
    prix_nuit = round(s['forfait'] * 2.4)
    niveaux = ", ".join(NIV.get(n, n) for n in s.get('niv', []))
    # Répartition des pistes en pourcentage + nombre total (dérivés des chiffres vérifiés v/b/r/n)
    _pistes_total = sum(s['pistes'].values()) or 1
    pct_v = round(s['pistes']['v'] * 100 / _pistes_total)
    pct_b = round(s['pistes']['b'] * 100 / _pistes_total)
    pct_r = round(s['pistes']['r'] * 100 / _pistes_total)
    pct_n = round(s['pistes']['n'] * 100 / _pistes_total)
    pts = s.get('pts', [])
    pts_html = "\n".join(f'<li style="padding:5px 0;border-bottom:1px solid #f7efe2">{p}</li>' for p in pts)
    anecdote_html = render_anecdote_html(s['name'])
    expo_html = render_expo_html(s)
    # ── Onglet « Les secteurs » : seulement si on a des infos sur les villages/secteurs.
    #    Sinon le bloc « Sans les skis » reste dans l'onglet « La station ».
    secteurs_html = render_secteurs_html(s)
    secteurs_en_onglet = 'data-secteurs' in secteurs_html
    secteurs_tab_btn = '<button class="tab-btn" id="btnSecteurs" onclick="switchTab(\'secteurs\',this)">🏘️ Les secteurs</button>' if secteurs_en_onglet else ''
    secteurs_tab_html = f'<div class="tab-content" id="tab-secteurs">{secteurs_html}</div>' if secteurs_en_onglet else ''
    secteurs_infos_html = secteurs_html
    if secteurs_en_onglet:
        secteurs_infos_html = ('<div class="section"><div class="section-title">Où loger ? Les secteurs de la station</div>'
                               '<p style="font-size:.83rem;line-height:1.65;color:var(--text-mid);margin-bottom:10px">Ambiance, accès aux pistes et balades sans les skis : comparez les secteurs avant de réserver.</p>'
                               '<button type="button" onclick="switchTab(\'secteurs\',document.getElementById(\'btnSecteurs\'));window.scrollTo({top:document.getElementById(\'tabNavWrap\').getBoundingClientRect().top+window.pageYOffset-80,behavior:\'smooth\'})" '
                               'style="font:inherit;font-size:.82rem;font-weight:700;cursor:pointer;background:#12365a;color:#fff;border:0;border-radius:8px;padding:10px 16px">Comparer les secteurs →</button></div>')
    expo_tab_btn = '<button class="tab-btn" onclick="switchTab(\'expo\',this)">🧭 Exposition</button>' if expo_html else ''
    # ── Plan des pistes (onglet présent uniquement si un plan existe dans plan-des-pistes/) ──
    plan_src, plan_credit = get_plan_pistes(s['name'])
    _plan_alt = f"Plan des pistes {de_nom(s['name'].replace(chr(34), '').replace(chr(39), chr(8217)))}"
    plan_tab_btn = '<button class="tab-btn" onclick="switchTab(\'plan\',this)">🗺️ Plan des pistes</button>' if plan_src else ''
    plan_tab_html = (f'<div class="tab-content" id="tab-plan">{render_plan_figure(plan_src, _plan_alt, plan_credit)}</div>' if plan_src else '')
    plan_viewer_html = PLAN_VIEWER_HTML if plan_src else ''
    # ── Domaine skiable relié (si la station en fait partie) ──
    domaine_slug, domaine = get_domaine(s['name'])
    if domaine:
        domaine_url = f"../domaines/{domaine_slug}.html"
        soeurs = [n for n in domaine['stations'] if n != s['name']]
        _dm_photo = get_domaine_photos_smart(domaine_slug, domaine)[0][0]
        # Bandeau photo simple — juste le nom + lien vers la fiche complète, sans les chiffres
        # (les chiffres sont déjà dans la carte "Aperçu du domaine skiable" juste en dessous)
        domaine_highlight_box = f'''<a href="{domaine_url}" class="domaine-box">
    <img src="{_dm_photo}" alt="{domaine['name']}" loading="lazy">
    <div class="domaine-box-overlay">
      <div class="domaine-box-tag">🏔️ Domaine skiable relié</div>
      <div class="domaine-box-name">{domaine['name']} <span class="domaine-box-arrow">→</span></div>
    </div>
  </a>'''
        domaine_tab_btn = '<button class="tab-btn" onclick="switchTab(\'domaine\',this)">🔗 Grand domaine</button>'
        hero_domaine_html = f'''<a href="{domaine_url}" class="hero-link-card">
    <img src="{_dm_photo}" alt="" loading="lazy">
    <div class="hero-link-card-overlay">
      <div class="hero-link-card-tag">🏔️ Grand domaine</div>
      <div class="hero-link-card-name">{domaine["short"]} <span>→</span></div>
    </div>
  </a>'''
        # Vignettes des autres stations du domaine — photo de la station concernée en fond
        # (photo perso si dispo, sinon placeholder déterministe — jamais de fond vide)
        def _soeur_photo(n):
            sp = get_station_photos(n)
            return sp[0] if sp else pick_placeholder(n, massif=domaine.get('massif'), w=600)
        soeurs_cards = "\n".join(
            f'''<a href="{slugify(n)}.html" class="domaine-soeur-card">
        <img src="{_soeur_photo(n)}" alt="{n}" loading="lazy">
        <div class="domaine-soeur-overlay">
          <div class="domaine-soeur-name">{n}</div>
          <div class="domaine-soeur-stats">
            <span>🏘 {get_alt_village(domaine, n) or '?'}m</span>
            <span>🎿 {domaine.get('km_propre', {}).get(n, '—')}{' km' if domaine.get('km_propre', {}).get(n) else ''}</span>
          </div>
          <div class="domaine-soeur-sub">Voir la fiche →</div>
        </div>
      </a>''' for n in soeurs
        )
        # ── Répartition des pistes du domaine (agrégée depuis DOMAINES['pistes'], si renseignée) ──
        _dP = domaine.get('pistes')
        if _dP and sum(_dP.values()) > 0:
            _dTot = sum(_dP.values())
            _dPctV = round(_dP['v'] * 100 / _dTot)
            _dPctB = round(_dP['b'] * 100 / _dTot)
            _dPctR = round(_dP['r'] * 100 / _dTot)
            _dPctN = round(_dP['n'] * 100 / _dTot)
            domaine_circles_html = f'''<div class="piste-circles">
            <div class="piste-circle-item">
              <div class="piste-circle" style="background:#2ea84e"></div>
              <div class="piste-circle-val"><b>{'—' if domaine.get('pistes_pct') else _dP['v']}</b></div>
              <div class="piste-circle-pct">{_dPctV}%</div>
              <div class="piste-circle-lbl">Vertes</div>
            </div>
            <div class="piste-circle-item">
              <div class="piste-circle" style="background:#3a7db8"></div>
              <div class="piste-circle-val"><b>{'—' if domaine.get('pistes_pct') else _dP['b']}</b></div>
              <div class="piste-circle-pct">{_dPctB}%</div>
              <div class="piste-circle-lbl">Bleues</div>
            </div>
            <div class="piste-circle-item">
              <div class="piste-circle" style="background:#cc2200"></div>
              <div class="piste-circle-val"><b>{'—' if domaine.get('pistes_pct') else _dP['r']}</b></div>
              <div class="piste-circle-pct">{_dPctR}%</div>
              <div class="piste-circle-lbl">Rouges</div>
            </div>
            <div class="piste-circle-item">
              <div class="piste-circle" style="background:#222"></div>
              <div class="piste-circle-val"><b>{'—' if domaine.get('pistes_pct') else _dP['n']}</b></div>
              <div class="piste-circle-pct">{_dPctN}%</div>
              <div class="piste-circle-lbl">Noires</div>
            </div>
          </div>'''
            domaine_pistes_tile = f'''<div class="icon-stat-tile">
              <span class="icon-stat-ico">🎿</span>
              <div class="icon-stat-val">{_dTot}</div>
              <div class="icon-stat-lbl">Nombre de pistes</div>
            </div>'''
        else:
            domaine_circles_html = ''
            domaine_pistes_tile = ''
        # Le "gros encadré" du domaine relié (nom, chiffres, lien vers la fiche complète)
        # n'apparaît QUE dans l'onglet Grand domaine — jamais en haut de la page,
        # quel que soit l'onglet actif.
        domaine_tab_html = f'''<div class="tab-content" id="tab-domaine">
        {domaine_highlight_box}
        <div class="dt-hero">
          <h3>🏔️ {domaine['name']}</h3>
          <div class="readmore-wrap" id="rm-domaine" style="--rm-bg:#154a86;--rm-max:82px">
            <p>{domaine['desc']}</p>
          </div>
          <div class="readmore-btn" style="color:#e4c766" onclick="toggleReadMore('rm-domaine',this)">Lire plus ▼</div>
        </div>
        <div class="section" style="margin-top:16px">
          <div class="section-title">Aperçu du domaine skiable</div>
          {domaine_circles_html}
          <div class="icon-stat-grid">
            {domaine_pistes_tile}
            <div class="icon-stat-tile">
              <span class="icon-stat-ico">⛰️</span>
              <div class="icon-stat-val">{domaine['km_total']} km</div>
              <div class="icon-stat-lbl">Pistes skiables</div>
            </div>
            <div class="icon-stat-tile">
              <span class="icon-stat-ico">🏘️</span>
              <div class="icon-stat-val">{domaine['alt_min']}m</div>
              <div class="icon-stat-lbl">Altitude mini</div>
            </div>
            <div class="icon-stat-tile">
              <span class="icon-stat-ico">🗻</span>
              <div class="icon-stat-val">{domaine['alt_max']}m</div>
              <div class="icon-stat-lbl">Altitude maxi</div>
            </div>
            <div class="icon-stat-tile">
              <span class="icon-stat-ico">🚡</span>
              <div class="icon-stat-val">{domaine['remontees_total']}</div>
              <div class="icon-stat-lbl">Remontées</div>
            </div>
            <div class="icon-stat-tile">
              <span class="icon-stat-ico">💶</span>
              <div class="icon-stat-val">{domaine['forfait_domaine']}€</div>
              <div class="icon-stat-lbl">Forfait domaine/j</div>
            </div>
          </div>
        </div>
        {'<p class="dt-warn">⚠️ Liaison ouverte selon enneigement uniquement.</p>' if domaine.get('conditionnel') else ''}
        <a href="{domaine_url}" class="domaine-see-all">Voir la fiche complète du domaine →</a>
        {f'<h4 class="dt-subtitle">Les autres stations du domaine</h4><div class="domaine-soeurs-grid">{soeurs_cards}</div>' if soeurs else ''}
      </div>'''
    else:
        domaine_tab_btn = ''
        domaine_tab_html = ''
        hero_domaine_html = ''
        soeurs = []
    # Quand la vignette "Grand domaine" est présente dans le hero, on décale la petite
    # mention "Photo d'illustration" plus haut pour qu'elle ne se retrouve pas cachée
    # derrière la vignette (toutes deux ancrées en bas à droite).
    if domaine and photo_is_placeholder:
        hero_illu_note = '<div class="hero-illu-note" style="bottom:112px">Photo d\'illustration</div>'
    # Valeurs affichées dans les stat-box principales : on privilégie le chiffre
    # PROPRE à la station quand il est connu (domaine['km_propre'] / alt_village),
    # pour ne pas confondre "km de la station" et "km du domaine entier"
    # (le domaine entier reste affiché séparément dans l'encadré or + l'onglet Domaine).
    if domaine:
        _unifie = domaine.get('unifie', False)
        _km_p = domaine.get('km_propre', {}).get(s['name'])
        display_alt_min = domaine.get('alt_village', {}).get(s['name'], s['alt_min'])
        display_alt_max = domaine.get('alt_max_propre', {}).get(s['name'], s['alt_max'])
        alt_max_lbl = "Sommet" if s['name'] in domaine.get('alt_max_propre', {}) else ("Sommet" if _unifie else "Sommet (domaine)")
        if _km_p:
            # Chiffre propre à la station, vérifié
            display_km = _km_p
            km_lbl = "Pistes skiables"
            if s['name'] in domaine.get('remontees_propre', {}):
                display_remontees = domaine['remontees_propre'][s['name']]
                remontees_lbl = "Remontées"
            else:
                display_remontees = round(domaine['remontees_total'] * _km_p / domaine['km_total'])
                remontees_lbl = "Remontées (estim.)"
        elif _unifie:
            # Domaine réellement mutualisé : aucune source ne publie de découpage
            # par village, les stations partagent le même domaine skiable.
            display_km = domaine['km_total']
            km_lbl = "Pistes (domaine partagé)"
            display_remontees = domaine['remontees_total']
            remontees_lbl = "Remontées (partagées)"
        else:
            display_km = s['km']
            km_lbl = "Pistes (secteur)"
            display_remontees = s['remontees']
            remontees_lbl = "Remontées (domaine)"
    else:
        display_km = s['km']
        display_alt_min = s['alt_min']
        km_lbl = "Pistes skiables"
        display_alt_max = s['alt_max']
        alt_max_lbl = "Sommet"
        display_remontees = s['remontees']
        remontees_lbl = "Remontées"
    sans_pistes = bool(domaine) and is_sans_pistes(s)
    if sans_pistes:
        display_remontees = s.get('remontees') or 1
        remontees_lbl = "Liaison vers le domaine"
    _dom_partage = DOMAINE_PARTAGE.get(s['name'])
    note_partage = (
        f'<p style="font-size:.72rem;line-height:1.5;color:var(--text-soft);margin-top:.5rem">'
        f'\u2139\ufe0f Ces chiffres correspondent au domaine <strong>{_dom_partage}</strong>, '
        f'commun \u00e0 plusieurs stations : kilom\u00e8tres de pistes, nombre de pistes, '
        f'remont\u00e9es m\u00e9caniques et forfait sont partag\u00e9s. Les valeurs affich\u00e9es ici '
        f'et sur les fiches des stations voisines d\u00e9signent donc le m\u00eame domaine skiable '
        f'et le m\u00eame titre de transport : elles ne s\u2019additionnent pas.'
        f'</p>'
    ) if _dom_partage and not sans_pistes else ''
    # Textes qui citent les km : version « accès au domaine » pour une station sans pistes
    if sans_pistes:
        km_meta_txt = f"pas de pistes au village, accès au domaine {domaine['name']} ({domaine['km_total']} km)"
        km_og_txt = f"Accès {domaine['short']} {domaine['km_total']} km"
        infos_domaine_txt = (
            f"Le village n'a pas de pistes propres : il est relié au domaine "
            f"<strong>{domaine['name']}</strong> ({domaine['km_total']} km de pistes, jusqu'à {display_alt_max} m) "
            f"par remontée mécanique.")
    else:
        km_meta_txt = f"{display_km} km de pistes"
        km_og_txt = f"{display_km} km"
        infos_domaine_txt = (
            f"Le domaine s'étend sur <strong>{display_km} km de pistes</strong> entre {display_alt_min} m et "
            f"{display_alt_max} m, desservi par {display_remontees} remontées mécaniques.")
    if s['name'] in INFOS_DOMAINE_OVERRIDE:
        infos_domaine_txt = INFOS_DOMAINE_OVERRIDE[s['name']]
    _km_partage = {"Peisey-Vallandry": "Pistes (Les Arcs–Peisey)", "Châtel": "Pistes (Espace Liberté)",
                   "La Chapelle d'Abondance": "Pistes (Espace Liberté)"}
    if s['name'] in _km_partage:
        km_lbl = _km_partage[s['name']]; remontees_lbl = "Remontées (domaine partagé)"
    if s['name'] == "Morillon":
        # Chiffres du domaine Village (office du tourisme), pas du secteur Morillon seul
        display_km = s['km']; km_lbl = "Pistes (domaine Village)"
        display_remontees = s['remontees']; remontees_lbl = "Remontées (domaine Village)"
        km_meta_txt = f"{display_km} km de pistes"; km_og_txt = f"{display_km} km"
    _region_pre, _region_nom = region_prep(s['region'])
    from urllib.parse import quote as _q
    _bk_pays = {"ES": "espagne", "AD": "andorre", "CH": "suisse", "IT": "italie", "DE": "allemagne", "LI": "liechtenstein", "AT": "autriche", "SI": "slovenie"}.get(s.get('pays'), "france")
    _bk_base = f"https://www.booking.com/searchresults.fr.html?ss={_q(s['name']+' ski '+_bk_pays)}&lang=fr"
    booking_url = f"{BOOKING_CJ}?sid=station-{slug}&url={_q(_bk_base)}"
    _exp_base = "https://www.expedia.fr/go/hotel/search/Destination/?CityName=" + _q(s['name']) + "&City=" + _q(s['name']) + "&SortBy=distance&NumRoom=1&NumAdult1=1"
    expedia_url = f"https://www.jdoqocy.com/click-101709262-13904689?sid=station-{slug}&url={_q(_exp_base)}"
    verdict = generate_verdict(s)
    pour_qui = generate_pour_qui(s)
    periode = generate_meilleure_periode(s)

    # Fiabilité enneigement (pré-calculé pour éviter backslash dans f-string — Python < 3.12)
    if s['alt_max'] >= 2000:
        snow_reliability = "Au-dessus de 2 000 m, l'enneigement est souvent meilleur en haut du domaine, sans être garanti."
    elif s['alt_max'] >= 1500:
        snow_reliability = "À cette altitude, l'enneigement dépend des conditions de l'année. Vérifiez l'état des pistes avant de partir."
    else:
        snow_reliability = "L'altitude modérée rend l'enneigement sensible aux variations climatiques. Privilégiez les mois de janvier et février."

    # Références neige village/sommet (estimations basées sur l'altitude et s['snow'])
    snow_ref = s.get('snow', 100)
    alt_range = max(1, s['alt_max'] - s['alt_min'])
    # Village = ~50-65% de la référence station (stations situées en bas)
    snow_ref_village = max(10, round(snow_ref * 0.55))
    # Sommet = ~130-160% de la référence selon le dénivelé
    snow_ref_sommet  = round(snow_ref * (1.0 + min(0.6, alt_range / 2000)))

    # HTML "Pour qui?"
    pour_qui_html = ''.join(f'''
      <div style="display:flex;align-items:flex-start;gap:12px;padding:12px 0;border-bottom:1px solid var(--wood-pale)">
        <span style="font-size:1.6rem;flex-shrink:0">{ico}</span>
        <div>
          <div style="font-weight:700;font-size:.88rem;color:var(--text);margin-bottom:2px">{label}</div>
          <div style="font-size:.78rem;color:var(--text-light)">{desc}</div>
        </div>
      </div>''' for ico, label, desc in pour_qui)

    # Quand skier ? Neige naturelle moyenne mois par mois (simulation Météo-France) ; sinon simple conseil général
    _nm = STATION_MASSIFS.get(s['name'])
    _mens = nivo_mensuel(_nm, s['alt_max']) if _nm is not None else None
    if _mens:
        _noms = ['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.']
        _ordre = [10, 11, 0, 1, 2, 3, 4]
        _vals = [round(_mens[m]) for m in _ordre]
        _vmax = max(max(_vals), 1)
        _best = _vals.index(max(_vals))
        _cols = ''
        for _i, _m in enumerate(_ordre):
            _h = max(3, round(_vals[_i] / _vmax * 70))
            _c = '#1a5a8a' if _i == _best else '#a9c3dc'
            _w = '800' if _i == _best else '600'
            _cols += (f'<div style="text-align:center;flex:1"><div style="font-size:.7rem;font-weight:{_w};color:#1a5a8a;margin-bottom:3px">{_vals[_i]}</div>'
                      f'<div style="height:72px;display:flex;align-items:flex-end;justify-content:center"><div style="width:70%;max-width:34px;height:{_h}px;background:{_c};border-radius:4px 4px 0 0"></div></div>'
                      f'<div style="font-size:.64rem;font-weight:700;color:var(--text-light);margin-top:4px">{_noms[_m]}</div></div>')
        _mnom = MASSIF_NOMS.get(str(_nm), '')
        periode_section = (
            '<div class="section"><div class="section-title">Neige naturelle moyenne par mois (cm)</div>'
            f'<div style="display:flex;gap:4px;margin-top:6px">{_cols}</div>'
            '</div>')
    else:
        periode_section = (
            '<div class="section"><div class="section-title">Quand skier ?</div>'
            '<p style="font-size:.85rem;line-height:1.6;color:var(--text-mid);margin-top:4px">En règle générale, le cœur de l\u2019hiver (janvier à mars) est la période la plus sûre pour l\u2019enneigement. '
            'Hauteur de neige non disponible pour cette station : consulte le bulletin officiel avant de partir.</p></div>')

    # HTML profil ambiance (grandes tuiles)
    amb_tiles = ''.join(f'''
      <div style="background:var(--wood-pale);border-radius:12px;padding:14px 12px;text-align:center;border:1.5px solid var(--wood-light)">
        <div style="font-size:1.8rem;margin-bottom:5px">{AMB_EMOJI.get(a,"⛷")}</div>
        <div style="font-weight:700;font-size:.82rem;color:var(--text-mid);margin-bottom:3px">{AMB.get(a,a)}</div>
        <div style="font-size:.68rem;color:var(--text-light);line-height:1.4">{AMB_DESC_OVERRIDE.get(s['name'],{}).get(a) or AMB_DESC.get(a,"")}</div>
      </div>''' for a in s.get('amb', []))

    # HTML niveaux (grandes tuiles)
    niv_tiles = ''.join(f'''
      <div style="background:var(--blue-light);border-radius:12px;padding:14px 12px;text-align:center;border:1.5px solid #c8dff0">
        <div style="font-size:1.5rem;margin-bottom:5px">{NIV_EMOJI.get(n,"⛷")}</div>
        <div style="font-weight:700;font-size:.82rem;color:var(--blue-dark);margin-bottom:3px">{NIV.get(n,n)}</div>
        <div style="font-size:.68rem;color:#4a7a9b;line-height:1.4">{NIV_DESC_OVERRIDE.get(s['name'],{}).get(n) or NIV_DESC.get(n,"")}</div>
      </div>''' for n in s.get('niv', []))
    official_url = get_official_url(s['name'])
    _lo = LIENS_OFFICIELS.get(s['name'])
    liens_officiels_html = (
        '<div style="display:flex;gap:8px;margin:-4px 0 12px">'
        f'<a href="{_lo["webcam"]}" target="_blank" rel="noopener" style="flex:1;text-align:center;font-size:.75rem;font-weight:700;color:var(--blue-dark);background:var(--blue-light);border:1.5px solid #c8dff0;border-radius:10px;padding:8px 6px;text-decoration:none">📹 Webcams</a>'
        f'<a href="{_lo["plan"]}" target="_blank" rel="noopener" style="flex:1;text-align:center;font-size:.75rem;font-weight:700;color:var(--blue-dark);background:var(--blue-light);border:1.5px solid #c8dff0;border-radius:10px;padding:8px 6px;text-decoration:none">🗺️ Plan des pistes</a>'
        '</div>') if _lo else ''
    has_official = s['name'] in OFFICIAL_URLS
    nom_de = de_nom(s['name'])
    nom_a = a_nom(s['name'])
    off_title = f"Site officiel {nom_de}" if has_official else f"Trouver le site {nom_de}"
    off_badge = "✓ Officiel" if has_official else "🔍 Recherche"
    off_chip = "ℹ️ Infos officielles" if has_official else "ℹ️ Infos pratiques"
    off_cta = "C'est par ici →" if has_official else "Lancer la recherche →"
    off_mobile = "🎿 Site officiel" if has_official else "🎿 Trouver le site"
    off_skip = "continuer vers le site officiel" if has_official else "rechercher le site"
    coords = STATION_COORDS.get(s['name'], {})
    snow_lat = coords.get('lat', 'null')
    snow_lon = coords.get('lon', 'null')
    _nm = STATION_MASSIFS.get(s['name'])
    nivo_massif_js = str(int(_nm)) if _nm is not None else 'null'
    nivo_nom_js = json.dumps(MASSIF_NOMS.get(str(_nm), '') if _nm is not None else '', ensure_ascii=False)
    nivo_name_js = json.dumps(s['name'], ensure_ascii=False).replace('</', '<\\/')
    if _nm is not None:
        NIVO_STATIONS_OUT[s['name']] = [int(_nm), int(display_alt_min), int(s['alt_max'])]
    station_name_esc = s['name'].replace("'", "\\'")
    desc_long = s.get('desc_long') or s.get('desc', '')
    schema_obj = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "TouristAttraction",
                "@id": canonical + "#attraction",
                "name": s["name"],
                "description": s.get("desc", ""),
                "url": canonical,
                "image": photo,
                "touristType": "Skier",
                "address": {
                    "@type": "PostalAddress",
                    "addressCountry": "FR",
                    "addressRegion": s.get("region", "")
                },
                "amenityFeature": ([] if not s["km"] else [
                    {"@type": "LocationFeatureSpecification", "name": "Pistes de ski", "value": str(s["km"]) + " km"}]) + [
                    {"@type": "LocationFeatureSpecification", "name": "Remontees mecaniques", "value": str(s["remontees"])},
                    {"@type": "LocationFeatureSpecification", "name": "Altitude maximale", "value": str(s["alt_max"]) + " m"},
                    {"@type": "LocationFeatureSpecification", "name": "Altitude minimale", "value": str(s["alt_min"]) + " m"}
                ]
            },
            {
                "@type": "WebPage",
                "@id": canonical + "#webpage",
                "url": canonical,
                "name": s["name"] + " — Station de ski : pistes, enneigement, hébergements | SnowFinder",
                "isPartOf": {"@id": "https://snowfinder.fr/#website"},
                "inLanguage": "fr-FR",
                "breadcrumb": {
                    "@type": "BreadcrumbList",
                    "itemListElement": [
                        {"@type": "ListItem", "position": 1, "name": "Accueil", "item": "https://snowfinder.fr/"},
                        {"@type": "ListItem", "position": 2, "name": "Stations de ski", "item": "https://snowfinder.fr/recherche.html"},
                        {"@type": "ListItem", "position": 3, "name": s["massif"], "item": "https://snowfinder.fr/recherche.html"},
                        {"@type": "ListItem", "position": 4, "name": s["name"], "item": canonical}
                    ]
                }
            },
            {
                "@type": "Offer",
                "@id": canonical + "#offer",
                "name": "Forfait ski " + s["name"],
                "price": str(s["forfait"]),
                "priceCurrency": "EUR",
                "description": "Forfait journée adulte",
                "url": canonical
            }
        ]
    }
    schema = json.dumps(schema_obj, ensure_ascii=False)
    similar_html = render_position_section(s) + render_similar_section(s, exclude=soeurs)
    if sans_pistes:
        apercu_pistes_html = f'''<div style="background:var(--blue-light);border:1.5px solid #c8dff0;border-radius:12px;padding:12px 14px;margin-bottom:14px;font-size:.85rem;line-height:1.6;color:var(--text-mid)">
            🚡 <strong>Pas de pistes au départ {nom_de}.</strong> La station est reliée au domaine
            <a href="{domaine_url}" style="color:var(--blue-mid);font-weight:700;text-decoration:underline">{domaine['name']}</a>
            ({domaine['km_total']} km de pistes) par remontée mécanique. Le détail des pistes est dans l'onglet « Grand domaine ».
          </div>
          <div class="icon-stat-grid">
            <div class="icon-stat-tile">
              <span class="icon-stat-ico">🔗</span>
              <div class="icon-stat-val">{domaine['km_total']} km</div>
              <div class="icon-stat-lbl">Accès {domaine['short']}</div>
            </div>
            <div class="icon-stat-tile">
              <span class="icon-stat-ico">🚡</span>
              <div class="icon-stat-val">{display_remontees}</div>
              <div class="icon-stat-lbl">{remontees_lbl}</div>
            </div>
            <div class="icon-stat-tile">
              <span class="icon-stat-ico">🏘️</span>
              <div class="icon-stat-val">{display_alt_min}m</div>
              <div class="icon-stat-lbl">Altitude village</div>
            </div>
            <div class="icon-stat-tile">
              <span class="icon-stat-ico">🗻</span>
              <div class="icon-stat-val">{display_alt_max}m</div>
              <div class="icon-stat-lbl">{alt_max_lbl}</div>
            </div>
            <div class="icon-stat-tile">
              <span class="icon-stat-ico">⛷️</span>
              <div class="icon-stat-val">{domaine['remontees_total']}</div>
              <div class="icon-stat-lbl">Remontées du domaine</div>
            </div>
            <div class="icon-stat-tile">
              <span class="icon-stat-ico">💶</span>
              <div class="icon-stat-val">{'Fermée' if s.get('ferme') else fmt_eur(s['forfait']) + '€'}</div>
              <div class="icon-stat-lbl">{'Remontées à l’arrêt' if s.get('ferme') else 'Forfait / jour *'}</div>
            </div>
          </div>
'''
    else:
        apercu_pistes_html = f'''<div class="piste-circles">
            <div class="piste-circle-item">
              <div class="piste-circle" style="background:#2ea84e"></div>
              <div class="piste-circle-val"><b>{_pv(s,'v')}</b></div>
              <div class="piste-circle-pct">{pct_v}%</div>
              <div class="piste-circle-lbl">Vertes</div>
            </div>
            <div class="piste-circle-item">
              <div class="piste-circle" style="background:#3a7db8"></div>
              <div class="piste-circle-val"><b>{_pv(s,'b')}</b></div>
              <div class="piste-circle-pct">{pct_b}%</div>
              <div class="piste-circle-lbl">Bleues</div>
            </div>
            <div class="piste-circle-item">
              <div class="piste-circle" style="background:#cc2200"></div>
              <div class="piste-circle-val"><b>{_pv(s,'r')}</b></div>
              <div class="piste-circle-pct">{pct_r}%</div>
              <div class="piste-circle-lbl">Rouges</div>
            </div>
            <div class="piste-circle-item">
              <div class="piste-circle" style="background:#222"></div>
              <div class="piste-circle-val"><b>{_pv(s,'n')}</b></div>
              <div class="piste-circle-pct">{pct_n}%</div>
              <div class="piste-circle-lbl">Noires</div>
            </div>
          </div>
          <div class="icon-stat-grid">
            <div class="icon-stat-tile">
              <span class="icon-stat-ico">🎿</span>
              <div class="icon-stat-val">{_pistes_total}</div>
              <div class="icon-stat-lbl">Nombre de pistes</div>
            </div>
            <div class="icon-stat-tile">
              <span class="icon-stat-ico">⛰️</span>
              <div class="icon-stat-val">{display_km} km</div>
              <div class="icon-stat-lbl">{km_lbl}</div>
            </div>
            <div class="icon-stat-tile">
              <span class="icon-stat-ico">🏘️</span>
              <div class="icon-stat-val">{display_alt_min}m</div>
              <div class="icon-stat-lbl">Altitude village</div>
            </div>
            <div class="icon-stat-tile">
              <span class="icon-stat-ico">🗻</span>
              <div class="icon-stat-val">{display_alt_max}m</div>
              <div class="icon-stat-lbl">{alt_max_lbl}</div>
            </div>
            <div class="icon-stat-tile">
              <span class="icon-stat-ico">🚡</span>
              <div class="icon-stat-val">{display_remontees}</div>
              <div class="icon-stat-lbl">{remontees_lbl}</div>
            </div>
            <div class="icon-stat-tile">
              <span class="icon-stat-ico">💶</span>
              <div class="icon-stat-val">{'Fermée' if s.get('ferme') else fmt_eur(s['forfait']) + '€'}</div>
              <div class="icon-stat-lbl">{'Remontées à l’arrêt' if s.get('ferme') else 'Forfait / jour *'}</div>
            </div>
          </div>
'''
    cout_vie = calc_cout_vie(s)
    cout_vie_grp = cout_vie_groupe(cout_vie)
    cout_vie_hero_html = f'<div class="hero-cout" title="Coût de la vie sur place : {COUT_VIE_LABELS[cout_vie_grp]} ({cout_vie}/10)">Coût sur place {euro_scale_html(cout_vie)}</div>'
    cv_detail_html = ''
    _b = s.get("budget")
    if _b and len(_b) == 4:
        _lg = "relevé" if s.get("bsrc") == "rel" else "estimé"
        cv_detail_html = (
            f'<div class="cv-detail">Budget d’une semaine par personne : <b>≈ {sum(_b):,} €</b>'.replace(",", " ")
            + f' — forfait 6 jours ≈ {_b[0]} € · location du matériel ≈ {_b[1]} € · logement ≈ {_b[2]} € ({_lg}) · repas, courses et bars ≈ {_b[3]} €. '
            + 'Estimation SnowFinder à partir de relevés de prix 2026-27, hors transport.</div>'
        )
    cout_vie_block_html = f'''<div class="cout-vie-row">
            <div>
              <div class="cv-title">🛒 Coût de la vie sur place</div>
              <div class="cv-sub">{COUT_VIE_LABELS[cout_vie_grp]} ({cout_vie}/10) · indice SnowFinder de € (le moins cher) à €€€€€ (le plus cher)</div>
              {cv_detail_html}
            </div>
            <div class="cv-scale">{euro_scale_html(cout_vie)}</div>
          </div>'''
    cout_vie_block_html = ''  # bloc « Coût de la vie sur place » retiré de toutes les fiches (30 déc. 2026) ; l'échelle € reste dans l'entête et les vignettes

    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no">
  <title>{s['name']}{'' if pays_code(s) == 'FR' else ' (' + PAYS_NOM.get(pays_code(s), '') + ')'} — Station de ski : pistes, enneigement, hébergements | SnowFinder</title>
  <meta name="description" content="{(s['name'] + ' : ' + s.get('desc','')[:150]) if s.get('ferme') else (s['name'] + ' : ' + km_meta_txt + ', altitude ' + str(display_alt_min) + '-' + str(display_alt_max) + 'm, forfait ' + fmt_eur(s['forfait']) + '€/jour. ' + s.get('desc','')[:100])}">
  <link rel="canonical" href="{canonical}">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="SnowFinder">
  <meta property="og:url" content="{canonical}">
  <meta property="og:title" content="{s['name']}{'' if pays_code(s) == 'FR' else ' (' + PAYS_NOM.get(pays_code(s), '') + ')'} — Station de ski | SnowFinder">
  <meta property="og:description" content="{(s.get('desc','')[:150]) if s.get('ferme') else (str(km_og_txt) + ' · ' + str(display_alt_max) + 'm · ' + fmt_eur(s['forfait']) + '€/j · ' + s['massif'])}">
  <meta property="og:image" content="{photo}">
  <meta property="og:locale" content="fr_FR">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{s['name']} — Station de ski | SnowFinder">
  <meta name="twitter:image" content="{photo}">
  <script type="application/ld+json">{schema}</script>
  <script src="https://cdn.onesignal.com/sdks/web/v16/OneSignalSDK.page.js" defer></script>
  <script>
    window.OneSignalDeferred = window.OneSignalDeferred || [];
    OneSignalDeferred.push(async function(OneSignal) {{
      await OneSignal.init({{
        appId: "9530c745-8578-41e9-ad9f-2fa5348ad0b8",
        safari_web_id: "web.onesignal.auto.5c6acdd7-2576-4d7e-9cb0-efba7bf8602e",
        serviceWorkerPath: "../sw.js",
        notifyButton: {{ enable: false }},
      }});
    }});
  </script>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link href="https://fonts.googleapis.com/css2?family=DM+Serif+Display:ital@0;1&family=DM+Sans:wght@400;500;600;700&display=swap" rel="stylesheet">
  <style>
    *{{box-sizing:border-box;margin:0;padding:0}}
    :root{{
      --wood-pale:#f7efe2;--wood-light:#eddcbf;--wood:#c49a6c;--wood-dark:#8b5e3c;
      --blue-light:#e8f3fb;--blue-mid:#3a7db8;--blue-dark:#1a5a8a;
      --text:#2a1f14;--text-mid:#5c4a35;--text-light:#8a7060;
      --white:#fff;--bg:#f5f1ec;--radius:14px;
    }}
    html,body{{touch-action:pan-x pan-y;overflow-x:hidden;max-width:100%}}
    /* Filet de sécurité : aucun média ou tableau ne peut élargir la page */
    img,table,pre,iframe{{max-width:100%}}
    body{{font-family:"DM Sans",sans-serif;color:var(--text);background:linear-gradient(135deg,#e8f3fb 0%,#d0e7f5 50%,#e8f3fb 100%);background-attachment:fixed;min-height:100vh;position:relative;padding-top:58px;padding-bottom:66px}}
    /* Le canvas des flocons est au-dessus du fond mais sous tout contenu */
    #snowCanvas{{position:fixed;inset:0;width:100vw;height:100vh;pointer-events:none;z-index:1;mix-blend-mode:screen}}
    /* Tout le reste passe au-dessus du canvas */
    .nav,.hero,.container,.mobile-bar,.footer,#officialSheet,#officialOverlay{{position:relative;z-index:2}}
    a{{color:inherit;text-decoration:none}}

    /* NAV */
    .nav{{
      background:var(--white);border-bottom:1.5px solid var(--wood-light);
      padding:0 24px;height:58px;display:flex;align-items:center;
      justify-content:space-between;position:sticky;top:0;z-index:100;
      box-shadow:0 2px 12px rgba(0,0,0,.06)
    }}
    .nav-logo{{display:flex;align-items:center;gap:9px;font-family:"DM Serif Display",serif;font-size:1.15rem;color:var(--blue-dark)}}
    .nav-logo img{{width:34px;height:34px;border-radius:8px}}
    .nav-back{{
      display:flex;align-items:center;gap:6px;font-size:.83rem;font-weight:600;
      color:var(--blue-mid);background:var(--blue-light);
      padding:7px 16px;border-radius:22px;transition:background .15s
    }}
    .nav-back:hover{{background:#d4eaf8}}

    /* HERO */
    .hero{{position:relative;height:clamp(320px,52vh,560px);overflow:hidden}}
    /* CARROUSEL HERO */
    .hero-slides{{position:absolute;inset:0;width:100%;height:100%}}
    .hero-slide{{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;display:block;opacity:0;transition:opacity .45s ease-in-out;cursor:zoom-in}}
    .hero-slide.active{{opacity:1;z-index:1}}
    .hero-nav{{
      position:absolute;top:50%;transform:translateY(-50%);width:44px;height:44px;border-radius:50%;
      background:rgba(255,255,255,.18);border:none;color:white;font-size:1.7rem;cursor:pointer;z-index:6;
      display:flex;align-items:center;justify-content:space-around;backdrop-filter:blur(6px);
      transition:background .15s,transform .15s;line-height:1;padding-bottom:4px
    }}
    .hero-nav:hover{{background:rgba(255,255,255,.32);transform:translateY(-50%) scale(1.06)}}
    .hero-prev{{left:14px}}
    .hero-next{{right:14px}}
    .hero-photo-credit{{position:absolute;bottom:6px;right:10px;z-index:6;font-size:.62rem;color:rgba(255,255,255,.85);text-shadow:0 1px 3px rgba(0,0,0,.7);pointer-events:none}}
    .hero-dots{{
      position:absolute;bottom:14px;left:50%;transform:translateX(-50%);z-index:6;
      display:flex;gap:7px;background:rgba(0,0,0,.32);padding:6px 12px;border-radius:20px;backdrop-filter:blur(6px)
    }}
    .hero-dot{{
      width:8px;height:8px;border-radius:50%;background:rgba(255,255,255,.45);border:none;cursor:pointer;
      padding:0;transition:background .2s,transform .2s
    }}
    .hero-dot.active{{background:white;transform:scale(1.3)}}
    .hero-dot:hover{{background:rgba(255,255,255,.75)}}
    /* FLÈCHE PRÉCÉDENT (haut gauche) */
    .hero-back{{
      position:absolute;top:16px;left:16px;width:46px;height:46px;border-radius:50%;
      background:rgba(0,0,0,.5);backdrop-filter:blur(8px);border:1.5px solid rgba(255,255,255,.4);
      color:white;font-size:1.5rem;line-height:1;cursor:pointer;z-index:20;
      display:flex;align-items:center;justify-content:center;transition:all .15s;box-shadow:0 4px 14px rgba(0,0,0,.25)
    }}
    .hero-back:hover{{background:rgba(0,0,0,.75);transform:scale(1.08)}}
    /* CROIX DE FERMETURE */
    .hero-close{{
      position:absolute;top:18px;right:18px;width:42px;height:42px;border-radius:50%;
      background:rgba(0,0,0,.5);backdrop-filter:blur(8px);border:1.5px solid rgba(255,255,255,.35);
      color:white;font-size:1.1rem;cursor:pointer;z-index:20;
      display:flex;align-items:center;justify-content:center;transition:all .15s
    }}
    .hero-close:hover{{background:rgba(0,0,0,.75);transform:scale(1.08)}}
    /* Décaler le score pour pas chevaucher la croix */
    .hero-overlay{{
      position:absolute;inset:0;z-index:3;
      background:linear-gradient(to top,rgba(0,0,0,.88) 0%,rgba(0,0,0,.3) 45%,rgba(0,0,0,.05) 100%)
    }}
    .hero-score{{
      position:absolute;top:22px;right:74px;z-index:15;
      background:var(--wood);color:white;font-weight:700;font-size:.95rem;
      padding:6px 13px;border-radius:9px;box-shadow:0 2px 8px rgba(0,0,0,.25)
    }}
    .hero-content{{position:absolute;bottom:0;left:0;right:0;padding:28px 194px 32px 28px;z-index:10;pointer-events:none}}
    @media(max-width:400px){{.hero-content{{padding-right:154px}}}}
    .hero-massif{{
      display:inline-block;background:rgba(255,255,255,.16);
      border:1px solid rgba(255,255,255,.28);border-radius:22px;
      padding:4px 14px;font-size:.7rem;font-weight:700;color:rgba(255,255,255,.92);
      text-transform:uppercase;letter-spacing:.08em;margin-bottom:8px;backdrop-filter:blur(8px)
    }}
    h1{{font-family:"DM Serif Display",serif;font-size:clamp(2rem,6vw,3.2rem);color:white;line-height:1.05;margin-bottom:6px}}
    .hero-region{{color:rgba(255,255,255,.75);font-size:.85rem;display:flex;align-items:center;gap:5px}}
    .euros{{display:inline-flex;gap:1px;font-weight:800;line-height:1}}
    .euros .eu{{color:#fff;-webkit-text-stroke:.7px #bfc6ce;paint-order:stroke fill}}
    .euros .eu.on{{color:#f2a900;-webkit-text-stroke:.5px #9a6500;text-shadow:0 1px 2px rgba(160,110,0,.45)}}
    .euros .eu.half{{position:relative;color:#fff}}.euros .eu.half::before{{content:"€";position:absolute;left:0;top:0;width:50%;overflow:hidden;color:#f2a900;-webkit-text-stroke:.5px #9a6500}}
    .hero-cout{{display:inline-flex;align-items:center;gap:7px;margin-top:8px;background:rgba(0,0,0,.45);backdrop-filter:blur(6px);color:rgba(255,255,255,.9);font-size:.74rem;font-weight:600;padding:4px 11px;border-radius:20px}}
    .hero-cout .euros{{font-size:.95rem}}
    .hero-cout .eu{{color:rgba(255,255,255,.22);-webkit-text-stroke:0}}
    .hero-cout .eu.on{{color:#ffc400;-webkit-text-stroke:0;text-shadow:0 0 6px rgba(255,196,0,.6)}}
    .hero-cout .eu.half{{position:relative;color:rgba(255,255,255,.22)}}.hero-cout .eu.half::before{{content:"€";position:absolute;left:0;top:0;width:50%;overflow:hidden;color:#ffc400;-webkit-text-stroke:0}}
    .cout-vie-row{{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-top:10px;background:#fdf6e3;border:1.5px solid #f1dfa8;border-radius:11px;padding:11px 14px}}
    .cv-title{{font-weight:700;font-size:.85rem;color:var(--text)}}
    .cv-sub{{font-size:.68rem;color:var(--text-mid);margin-top:2px;line-height:1.4}}
    .cv-detail{{font-size:.66rem;color:var(--text-mid);margin-top:5px;line-height:1.45}}
    .cv-scale .euros{{font-size:1.35rem}}
    .partner-badge-hero{{position:absolute;top:76px;right:14px;z-index:11;display:block;pointer-events:auto;filter:drop-shadow(0 3px 8px rgba(0,0,0,.4));transition:transform .15s}}
    a.partner-badge-hero:hover{{transform:scale(1.06)}}
    .partner-badge-hero img{{display:block;width:88px;height:auto}}
    @media(min-width:768px){{.partner-badge-hero{{top:88px;right:26px}}.partner-badge-hero img{{width:124px}}}}
    .hero-illu-note{{font-style:italic;font-size:.66rem;color:rgba(255,255,255,.55);text-shadow:0 1px 4px rgba(0,0,0,.6)}}
    .hero-illu-note{{position:absolute;bottom:8px;right:14px;z-index:6;font-style:italic;font-size:.66rem;color:rgba(255,255,255,.55);text-shadow:0 1px 4px rgba(0,0,0,.6)}}
    /* Vignette "Grand domaine" — en bas à droite. Le padding-droit de .hero-content
       (ci-dessus) réserve toujours assez de place pour qu'elle ne chevauche jamais
       le titre / la région, quelle que soit la largeur d'écran. */
    .hero-link-card{{position:absolute;bottom:14px;right:14px;z-index:12;pointer-events:auto;width:168px;border-radius:14px;overflow:hidden;text-decoration:none;display:block;box-shadow:0 8px 22px rgba(0,0,0,.4);border:2px solid rgba(212,175,55,.7);background:#0d3a6e;transition:transform .15s,box-shadow .15s}}
    .hero-link-card:hover{{transform:translateY(-2px);box-shadow:0 12px 28px rgba(0,0,0,.48)}}
    .hero-link-card img{{width:100%;height:66px;object-fit:cover;display:block;opacity:.8}}
    .hero-link-card-overlay{{position:absolute;inset:0;background:linear-gradient(to top,rgba(9,26,49,.96) 0%,rgba(9,26,49,.32) 62%,rgba(9,26,49,.05) 100%);display:flex;flex-direction:column;justify-content:flex-end;padding:8px 12px 10px}}
    .hero-link-card-tag{{font-size:.58rem;text-transform:uppercase;letter-spacing:.06em;color:#e4c766;font-weight:800;margin-bottom:2px}}
    .hero-link-card-name{{font-family:"DM Serif Display",serif;font-size:.98rem;color:white;line-height:1.2;display:flex;align-items:center;gap:5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
    .hero-link-card-name span{{font-size:.8rem;color:#e4c766;flex-shrink:0}}
    @media(max-width:400px){{
      .hero-link-card{{width:132px;right:10px;bottom:10px}}
      .hero-link-card img{{height:54px}}
      .hero-link-card-name{{font-size:.86rem}}
    }}

    /* CONTAINER */
    .container{{max-width:980px;margin:0 auto;padding:20px 14px 50px}}
    @media(max-width:480px){{.container{{padding:14px 6px 40px}}}}
    @media(min-width:1200px){{
      .container{{max-width:1240px}}
      .main-grid{{grid-template-columns:minmax(0,1fr) 400px;gap:28px}}
      .hero{{border-radius:22px}}
      .stats-grid{{gap:14px}}
    }}

    /* BREADCRUMB */
    .breadcrumb{{font-size:.75rem;color:var(--text-light);margin-bottom:24px;display:flex;align-items:center;gap:6px;flex-wrap:wrap}}
    .breadcrumb a{{color:var(--blue-mid);font-weight:500}}
    .breadcrumb a:hover{{text-decoration:underline}}

    /* STATS */
    .stats-grid{{display:grid;grid-template-columns:repeat(5,1fr);gap:8px;margin-bottom:14px}}
    @media(max-width:700px){{.stats-grid{{grid-template-columns:repeat(3,1fr);gap:6px}}}}
    /* Grille de tuiles (ambiance, niveaux) : colonnes fixes et prévisibles,
       jamais d'auto-fill dont le calcul peut déborder dans certaines WebView */
    .tile-grid{{display:grid;grid-template-columns:repeat(2,1fr);gap:10px}}
    @media(min-width:480px) and (max-width:700px){{.tile-grid{{grid-template-columns:repeat(3,1fr)}}}}
    @media(min-width:700px){{.tile-grid{{grid-template-columns:repeat(4,1fr)}}}}

    /* ONGLETS — navigation coulissante horizontale, avec indice de scroll visible */
    .tab-nav-wrap{{position:relative;background:white;border-bottom:1px solid var(--border);box-shadow:0 2px 8px rgba(0,0,0,.04)}}
    .tab-nav{{display:flex;flex-wrap:nowrap;gap:2px;max-width:1240px;margin:0 auto;padding:0 2px;overflow-x:auto;scroll-behavior:smooth;-webkit-overflow-scrolling:touch;scrollbar-width:none}}
    .tab-nav::-webkit-scrollbar{{display:none}}
    .tab-btn{{flex:0 0 auto;min-width:88px;padding:12px 14px 10px;border:none;background:transparent;cursor:pointer;font-family:"DM Sans",sans-serif;font-size:.74rem;font-weight:700;color:var(--text-light);transition:color .15s,border-color .15s;letter-spacing:0;white-space:nowrap;border-bottom:3px solid transparent;text-align:center;line-height:1.2}}
    .tab-btn.active{{color:var(--blue-dark);border-bottom-color:var(--blue-mid);background:transparent}}
    .tab-btn:hover:not(.active){{color:var(--blue-mid)}}
    /* Indice visuel : dégradé + flèche animée tant qu'il reste du contenu à faire défiler */
    .tab-scroll-hint{{position:absolute;top:0;right:0;bottom:0;width:38px;display:none;align-items:center;justify-content:flex-end;pointer-events:none;background:linear-gradient(to right,rgba(255,255,255,0),rgba(255,255,255,.94) 55%);z-index:2}}
    .tab-scroll-hint.show{{display:flex}}
    .tab-scroll-hint span{{font-size:1rem;color:var(--blue-mid);margin-right:4px;animation:tabHintPulse 1.4s ease-in-out infinite}}
    .tab-nav-wrap.scrolled-end .tab-scroll-hint{{display:none}}
    @keyframes tabHintPulse{{0%,100%{{transform:translateX(0);opacity:.55}}50%{{transform:translateX(3px);opacity:1}}}}
    .tab-content{{display:none;background:white;border:1px solid var(--border);border-radius:14px;padding:18px 14px;min-height:200px}}
    .tab-content.active{{display:block}}
    {PLAN_CSS if plan_src else ''}
    /* LIRE PLUS / VOIR MOINS — textes longs (avis, description) */
    .readmore-wrap{{position:relative;max-height:var(--rm-max,118px);overflow:hidden;transition:max-height .35s ease}}
    .readmore-wrap.expanded{{max-height:3000px}}
    .readmore-wrap:not(.expanded)::after{{content:'';position:absolute;bottom:0;left:0;right:0;height:38px;background:linear-gradient(transparent,var(--rm-bg,white))}}
    .readmore-btn{{display:flex;align-items:center;justify-content:center;gap:4px;margin-top:10px;font-size:.78rem;font-weight:800;color:var(--blue-mid);cursor:pointer;padding:6px;user-select:none}}

    /* ORIENTATION / EXPOSITION */
    .compass-card{{display:flex;align-items:center;gap:22px;background:linear-gradient(135deg,var(--blue-light),var(--wood-pale));border-radius:14px;padding:22px;margin-bottom:18px;flex-wrap:wrap}}
    .compass-wheel{{width:110px;height:110px;flex:0 0 110px;border-radius:50%;background:white;border:2px solid var(--border);position:relative;box-shadow:0 2px 10px rgba(0,0,0,.08)}}
    .compass-wheel .cw-label{{position:absolute;font-size:.62rem;font-weight:800;color:var(--text-light)}}
    .compass-wheel .cw-n{{top:4px;left:50%;transform:translateX(-50%)}}
    .compass-wheel .cw-s{{bottom:4px;left:50%;transform:translateX(-50%)}}
    .compass-wheel .cw-e{{right:6px;top:50%;transform:translateY(-50%)}}
    .compass-wheel .cw-w{{left:6px;top:50%;transform:translateY(-50%)}}
    .compass-wheel .cw-needle{{position:absolute;top:50%;left:50%;width:4px;border-radius:3px;background:linear-gradient(var(--blue-mid),var(--blue-mid));transform-origin:bottom center}}
    .compass-wheel .cw-sun{{position:absolute;font-size:1.3rem;top:50%;left:50%;transform:translate(-50%,-50%)}}
    .compass-info{{flex:1;min-width:180px}}
    .compass-expo{{font-family:"DM Serif Display",serif;font-size:1.25rem;color:var(--text)}}
    .compass-expo-sub{{font-size:.78rem;color:var(--text-light);margin-top:2px;text-transform:uppercase;letter-spacing:.05em;font-weight:700}}
    .expo-impact-grid{{display:grid;grid-template-columns:1fr 1fr;gap:12px}}
    @media(max-width:560px){{.expo-impact-grid{{grid-template-columns:1fr}}}}
    .expo-impact-card{{background:var(--bg);border:1px solid var(--border);border-radius:12px;padding:14px 16px}}
    .expo-impact-card .eic-icon{{font-size:1.3rem;margin-bottom:6px}}
    .expo-impact-card .eic-title{{font-family:"DM Serif Display",serif;font-size:.92rem;color:var(--text);margin-bottom:4px}}
    .expo-impact-card .eic-text{{font-size:.83rem;line-height:1.6;color:var(--text-mid)}}
    .anecdote-box{{display:flex;gap:14px;background:linear-gradient(135deg,#fff8ec,#f7efe2);border:1px solid var(--wood-light);border-left:4px solid var(--wood);border-radius:12px;padding:16px 18px;margin-top:14px}}
    .anecdote-box .ab-icon{{font-size:1.4rem;flex:0 0 auto}}
    .anecdote-box .ab-label{{font-size:.68rem;font-weight:800;text-transform:uppercase;letter-spacing:.06em;color:var(--wood-dark);margin-bottom:4px}}
    .anecdote-box .ab-text{{font-size:.87rem;line-height:1.68;color:var(--text-mid)}}
    .anecdote-box .ab-text + .ab-text{{margin-top:10px}}

    /* BOOKING/EXPEDIA INLINE */
    .be-cards{{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:6px}}
    .be-card{{border-radius:12px;overflow:hidden;text-decoration:none;display:block;transition:transform .18s,box-shadow .18s}}
    .be-card:hover{{transform:translateY(-2px);box-shadow:0 6px 18px rgba(0,0,0,.14)}}
    .be-card-img{{width:100%;height:90px;object-fit:cover}}
    .be-card-body{{padding:10px 12px;background:#f8f6f3}}
    .be-card-brand{{font-size:.62rem;font-weight:800;text-transform:uppercase;letter-spacing:.08em;color:var(--text-light)}}
    .be-card-txt{{font-size:.82rem;font-weight:700;color:var(--text);margin-top:2px;line-height:1.3}}
    .stat-box{{
      background:var(--white);border-radius:10px;
      padding:9px 4px;text-align:center;
      box-shadow:0 2px 8px rgba(0,0,0,.05);border:1px solid var(--wood-light)
    }}
    .stat-val{{font-family:"DM Serif Display",serif;font-size:1.05rem;color:var(--blue-dark);line-height:1}}
    .stat-lbl{{font-size:.56rem;color:var(--text-light);text-transform:uppercase;letter-spacing:.02em;margin-top:3px;line-height:1.2}}

    /* SECTIONS */
    .section{{background:var(--white);border-radius:var(--radius);padding:18px 16px;min-width:0;margin-bottom:14px;box-shadow:0 2px 10px rgba(0,0,0,.05);border:1px solid var(--wood-light)}}
    @media(max-width:480px){{.section{{padding:16px 11px}}}}
    .section-title{{font-family:"DM Serif Display",serif;font-size:1rem;color:var(--text-mid);margin-bottom:14px;padding-bottom:10px;border-bottom:2px solid var(--wood-pale)}}

    /* PISTES */
    .piste-row{{display:flex;align-items:center;gap:14px;padding:13px 0;border-bottom:1px solid var(--wood-pale)}}
    .piste-row:last-child{{border-bottom:none}}
    .piste-dot{{width:15px;height:15px;border-radius:50%;flex-shrink:0}}
    .piste-bar-wrap{{flex:1;height:7px;background:var(--wood-pale);border-radius:4px;overflow:hidden}}
    .piste-bar{{height:100%;border-radius:4px;transition:width .4s ease}}
    .piste-count{{font-weight:800;font-size:1rem;min-width:30px;text-align:right;color:var(--text)}}

    /* RÉPARTITION DES PISTES — cercles + pourcentages (façon appli des stations) */
    .piste-circles{{display:grid;grid-template-columns:repeat(4,1fr);gap:6px;margin-bottom:16px}}
    @media(max-width:380px){{.piste-circles{{grid-template-columns:repeat(4,1fr);gap:4px}}}}
    .piste-circle-item{{text-align:center}}
    .piste-circle{{width:30px;height:30px;border-radius:50%;margin:0 auto 6px;box-shadow:0 2px 6px rgba(0,0,0,.14)}}
    .piste-circle-val{{font-family:"DM Serif Display",serif;font-size:.92rem;color:var(--text);line-height:1.2}}
    .piste-circle-val b{{font-size:1.05rem}}
    .piste-circle-pct{{font-size:.66rem;color:var(--text-light);font-weight:600}}
    .piste-circle-lbl{{font-size:.62rem;color:var(--text-mid);font-weight:600;margin-top:3px}}

    /* TUILES CHIFFRES DU DOMAINE — icône + valeur, façon appli des stations */
    .icon-stat-grid{{display:grid;grid-template-columns:repeat(2,1fr);gap:10px;margin-top:2px}}
    @media(min-width:480px){{.icon-stat-grid{{grid-template-columns:repeat(3,1fr)}}}}
    .icon-stat-tile{{background:var(--blue-light);border-radius:11px;padding:12px 8px;text-align:center}}
    .icon-stat-ico{{font-size:1.15rem;display:block;margin-bottom:5px}}
    .icon-stat-val{{font-family:"DM Serif Display",serif;font-size:1.1rem;color:var(--blue-dark);line-height:1}}
    .icon-stat-lbl{{font-size:.65rem;color:var(--text-mid);font-weight:600;margin-top:3px}}

    /* TAGS */
    .tag{{display:inline-block;border-radius:22px;padding:4px 12px;font-size:.73rem;font-weight:600;margin:3px 2px}}
    .tag-niv{{background:var(--blue-light);color:var(--blue-dark)}}
    .tag-amb{{background:var(--wood-pale);color:var(--wood-dark)}}
    .tag-eq{{background:#e6f5eb;color:#1a6a2a}}

    /* PHOTO STATION */
    .photo-station{{width:100%;height:200px;object-fit:cover;border-radius:10px;margin-bottom:16px;display:block}}

    /* GALERIE PHOTOS (3+ photos supplémentaires) */
    .photo-gallery{{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-top:8px}}
    .photo-gallery-item{{position:relative;aspect-ratio:4/3;border-radius:10px;overflow:hidden;cursor:pointer;background:#e8f3fb;transition:transform .2s,box-shadow .2s}}
    .photo-gallery-item:hover{{transform:translateY(-2px);box-shadow:0 6px 18px rgba(26,90,138,.25)}}
    .photo-gallery-item img{{width:100%;height:100%;object-fit:cover;display:block;transition:transform .4s ease}}
    .photo-gallery-item:hover img{{transform:scale(1.06)}}
    .photo-gallery-item::after{{
      content:"🔍";position:absolute;bottom:8px;right:8px;background:rgba(0,0,0,.55);color:white;
      width:28px;height:28px;border-radius:50%;display:flex;align-items:center;justify-content:center;
      font-size:.78rem;opacity:0;transition:opacity .2s;backdrop-filter:blur(4px)
    }}
    .photo-gallery-item:hover::after{{opacity:1}}
    @media(max-width:600px){{.photo-gallery{{grid-template-columns:repeat(2,1fr);gap:6px}}}}

    /* LIGHTBOX */
    .lightbox{{
      position:fixed;inset:0;background:rgba(0,0,0,.93);z-index:1000;display:none;
      align-items:center;justify-content:center;padding:20px;
      animation:lbFadeIn .25s ease
    }}
    .lightbox.open{{display:flex}}
    @keyframes lbFadeIn{{from{{opacity:0}}to{{opacity:1}}}}
    .lightbox-img{{max-width:100%;max-height:88vh;object-fit:contain;border-radius:8px;box-shadow:0 10px 40px rgba(0,0,0,.5)}}
    .lightbox-close{{
      position:absolute;top:18px;right:20px;width:44px;height:44px;border-radius:50%;
      background:rgba(255,255,255,.16);border:none;color:white;font-size:1.5rem;cursor:pointer;
      display:flex;align-items:center;justify-content:center;backdrop-filter:blur(8px);transition:background .15s
    }}
    .lightbox-close:hover{{background:rgba(255,255,255,.28)}}
    .lightbox-nav{{
      position:absolute;top:50%;transform:translateY(-50%);width:54px;height:54px;border-radius:50%;
      background:rgba(255,255,255,.14);border:none;color:white;font-size:1.6rem;cursor:pointer;
      display:flex;align-items:center;justify-content:center;backdrop-filter:blur(8px);transition:background .15s
    }}
    .lightbox-nav:hover{{background:rgba(255,255,255,.26)}}
    .lightbox-prev{{left:20px}}
    .lightbox-next{{right:20px}}
    .lightbox-count{{
      position:absolute;bottom:22px;left:50%;transform:translateX(-50%);color:rgba(255,255,255,.85);
      font-size:.85rem;font-weight:600;background:rgba(0,0,0,.45);padding:6px 14px;border-radius:20px;backdrop-filter:blur(8px)
    }}
    @media(max-width:600px){{
      .lightbox-nav{{width:42px;height:42px;font-size:1.2rem}}
      .lightbox-prev{{left:8px}}
      .lightbox-next{{right:8px}}
    }}

    /* BOOKING CTA */
    .booking-cta{{
      background:linear-gradient(135deg,#1a5a8a 0%,#2e7ab5 100%);
      border-radius:var(--radius);overflow:hidden;margin-bottom:16px;
      box-shadow:0 4px 20px rgba(26,90,138,.22)
    }}
    .booking-cta-top{{padding:22px 24px 18px}}
    .booking-cta-label{{color:rgba(255,255,255,.7);font-size:.7rem;font-weight:700;text-transform:uppercase;letter-spacing:.08em;margin-bottom:4px}}
    .booking-cta-price{{font-family:"DM Serif Display",serif;color:white;font-size:1.8rem;line-height:1}}
    .booking-cta-sub{{color:rgba(255,255,255,.65);font-size:.78rem;margin-top:2px}}
    .booking-cta-badges{{display:flex;gap:7px;margin-top:12px;flex-wrap:wrap}}
    .booking-badge{{background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.22);border-radius:20px;padding:3px 10px;font-size:.68rem;color:rgba(255,255,255,.88);font-weight:600}}
    .booking-btns{{display:grid;grid-template-columns:1fr 1fr;border-top:1px solid rgba(255,255,255,.12)}}
    .btn-booking{{
      display:flex;flex-direction:column;align-items:center;justify-content:center;
      padding:15px 10px;background:#003580;text-decoration:none;gap:2px;transition:background .15s
    }}
    .btn-booking:hover{{background:#00286a}}
    .btn-expedia{{
      display:flex;flex-direction:column;align-items:center;justify-content:center;
      padding:15px 10px;background:#ffcc00;text-decoration:none;gap:2px;
      border-left:1px solid rgba(0,0,0,.08);transition:background .15s
    }}
    .btn-expedia:hover{{background:#f0be00}}
    .btn-label{{font-weight:700;font-size:.82rem}}
    .btn-sub{{font-size:.66rem;opacity:.75}}

    /* EXPLORER LINKS */
    .related-link{{
      display:flex;align-items:center;justify-content:space-between;
      padding:11px 14px;background:var(--bg);border-radius:9px;margin-bottom:8px;
      border:1.5px solid var(--wood-light);font-size:.83rem;font-weight:600;
      color:var(--blue-mid);transition:background .15s,border-color .15s
    }}
    .related-link:hover{{background:var(--blue-light);border-color:var(--blue-mid)}}
    .related-link:last-child{{margin-bottom:0}}

    /* MAIN GRID */
    .main-grid{{display:grid;grid-template-columns:minmax(0,1fr) 340px;gap:16px;align-items:start}}
    .main-grid>*{{min-width:0}}
    .tab-nav-wrap,.tab-content,.section{{max-width:100%}}
    @media(max-width:800px){{.main-grid{{grid-template-columns:minmax(0,1fr)}}}}

    /* SIDEBAR STICKY */
    .sidebar{{position:sticky;top:74px}}

    /* WIDGET MÉTÉO */
    .meteo-widget{{
      background:linear-gradient(135deg,#1a5a8a 0%,#3a7db8 100%);
      border-radius:var(--radius);padding:22px 26px;margin-bottom:16px;
      color:white;box-shadow:0 6px 22px rgba(26,90,138,.25);position:relative;overflow:hidden
    }}
    .meteo-widget::before{{
      content:"";position:absolute;top:-20px;right:-20px;width:140px;height:140px;
      background:radial-gradient(circle,rgba(255,255,255,.18) 0%,transparent 70%);pointer-events:none
    }}
    .meteo-head{{display:flex;align-items:flex-start;justify-content:space-between;margin-bottom:16px;gap:12px}}
    .meteo-title{{font-family:"DM Serif Display",serif;font-size:1.15rem;line-height:1.2;color:white}}
    .meteo-sub{{font-size:.78rem;color:rgba(255,255,255,.72);margin-top:3px}}
    .meteo-now{{display:flex;align-items:center;gap:10px;background:rgba(255,255,255,.12);border-radius:12px;padding:8px 14px;backdrop-filter:blur(6px)}}
    .meteo-now-temp{{font-family:"DM Serif Display",serif;font-size:1.7rem;line-height:1;color:white}}
    .meteo-now-ico{{font-size:2.3rem;line-height:1;filter:drop-shadow(0 3px 5px rgba(0,0,0,.3))}}
    .meteo-now-snow{{white-space:nowrap;font-size:.72rem;color:rgba(255,255,255,.78);margin-top:2px}}
    .meteo-grid{{display:grid;grid-template-columns:repeat(7,1fr);gap:6px}}
    .meteo-day{{background:rgba(255,255,255,.1);border:1px solid rgba(255,255,255,.14);border-radius:10px;padding:9px 4px;text-align:center;transition:background .15s}}
    .meteo-day:hover{{background:rgba(255,255,255,.18)}}
    .meteo-day-lbl{{font-size:.68rem;font-weight:700;color:rgba(255,255,255,.82);text-transform:uppercase;letter-spacing:.04em;margin-bottom:4px}}
    .meteo-day-ico{{font-size:2.1rem;line-height:1.1;margin-bottom:2px;filter:drop-shadow(0 2px 4px rgba(0,0,0,.28))}}
    .meteo-day-desc{{font-size:.62rem;font-weight:600;color:rgba(255,255,255,.9);line-height:1.15;min-height:2.3em;display:flex;align-items:center;justify-content:center;margin-bottom:3px;padding:0 2px}}
    .meteo-day-t{{font-size:.78rem;font-weight:700;color:white}}
    .meteo-day-snow{{font-size:.65rem;color:#a8d8ff;margin-top:3px;font-weight:600}}
    .meteo-loading{{text-align:center;padding:14px 0;font-size:.85rem;color:rgba(255,255,255,.7)}}
    .meteo-error{{text-align:center;padding:14px 0;font-size:.82rem;color:rgba(255,255,255,.7)}}
    @media(max-width:520px){{
      .meteo-grid{{grid-template-columns:repeat(4,1fr);gap:4px}}
      .meteo-day{{padding:7px 2px}}
      .meteo-day-lbl{{font-size:.6rem}}
      .meteo-day-t{{font-size:.72rem}}
    }}

    /* BIG CTA BOTTOM */
    .big-cta{{
      background:linear-gradient(135deg,#1a5a8a,#3a7db8);
      border-radius:var(--radius);padding:32px 28px;text-align:center;margin-top:8px;
      box-shadow:0 6px 28px rgba(26,90,138,.25)
    }}
    .big-cta h2{{font-family:"DM Serif Display",serif;color:white;font-size:1.5rem;margin-bottom:8px}}
    .big-cta p{{color:rgba(255,255,255,.78);font-size:.88rem;margin-bottom:20px}}
    .big-cta-btns{{display:flex;gap:12px;justify-content:center;flex-wrap:wrap}}
    .big-cta-btn{{font-weight:700;padding:13px 28px;border-radius:28px;font-size:.9rem;transition:transform .15s,box-shadow .15s}}
    .big-cta-btn:hover{{transform:translateY(-2px);box-shadow:0 6px 20px rgba(0,0,0,.2)}}

    /* ÉTOILE FAVORIS */
    .fav-star{{
      position:absolute;top:16px;left:70px;z-index:15;
      background:rgba(255,255,255,.92);backdrop-filter:blur(8px);
      border:2px solid #ffd451;border-radius:50%;
      width:46px;height:46px;display:flex;align-items:center;justify-content:center;
      cursor:pointer;font-size:1.35rem;transition:all .2s;
      box-shadow:0 4px 14px rgba(0,0,0,.25);color:#d49b00;
    }}
    .fav-star:hover{{background:#fff7d6;border-color:#ffb900;transform:scale(1.08)}}
    .fav-star.active{{background:rgba(255,255,255,.95);border-color:#ffb900;box-shadow:0 4px 16px rgba(255,180,0,.5)}}
    .compare-star{{
      position:absolute;top:16px;left:124px;z-index:15;
      background:rgba(255,255,255,.92);backdrop-filter:blur(8px);
      border:2px solid #3a7db8;border-radius:50%;
      width:46px;height:46px;display:flex;align-items:center;justify-content:center;
      cursor:pointer;font-size:1.15rem;transition:all .2s;
      box-shadow:0 4px 14px rgba(0,0,0,.25);color:#1a5a8a;
    }}
    .compare-star:hover{{background:#eaf4ff;border-color:#1a5a8a;transform:scale(1.08)}}
    .compare-star.active{{background:#1a5a8a;border-color:#0d3a6e;box-shadow:0 4px 16px rgba(26,90,138,.5)}}

    /* DOMAINE SKIABLE RELIÉ — bandeau photo, sobre, juste le lien vers la fiche complète */
    .domaine-box{{
      display:block;text-decoration:none;color:inherit;margin:18px 0;border-radius:16px;overflow:hidden;
      position:relative;height:96px;border:1px solid #0d3a6e;
      box-shadow:0 6px 20px rgba(13,58,110,.26);transition:transform .15s,box-shadow .15s
    }}
    .domaine-box:hover{{transform:translateY(-2px);box-shadow:0 10px 28px rgba(13,58,110,.36)}}
    .domaine-box img{{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}}
    .domaine-box-overlay{{position:absolute;inset:0;background:linear-gradient(120deg,rgba(9,26,49,.9) 0%,rgba(13,58,110,.5) 55%,rgba(13,58,110,.25) 100%);display:flex;flex-direction:column;justify-content:center;padding:14px 22px}}
    .domaine-box-tag{{font-size:.66rem;font-weight:800;text-transform:uppercase;letter-spacing:.06em;color:#e4c766;margin-bottom:4px}}
    .domaine-box-name{{font-family:"DM Serif Display",serif;font-size:1.28rem;color:#fff;display:flex;align-items:center;gap:8px;text-shadow:0 2px 10px rgba(0,0,0,.35)}}
    .domaine-box-arrow{{font-size:1.05rem;color:#e4c766}}

    /* Onglet Domaine */
    .dt-hero{{background:linear-gradient(145deg,#0d3a6e 0%,#1a5a8a 100%);border:1px solid #0d3a6e;border-radius:14px;padding:16px 18px;margin-bottom:16px}}
    @media(max-width:480px){{.dt-hero{{padding:14px 13px}}}}
    .dt-hero h3{{font-family:"DM Serif Display",serif;font-size:1.3rem;color:#fff;margin-bottom:6px}}
    .dt-hero p{{color:rgba(255,255,255,.85);font-size:.88rem;line-height:1.6}}
    .dt-warn{{font-size:.8rem;color:#a05a2c;background:#fff4e6;padding:8px 12px;border-radius:8px;margin:12px 0}}
    .dt-subtitle{{margin:22px 0 12px;font-size:1.02rem;font-family:"DM Serif Display",serif;color:var(--text)}}
    .domaine-stats-mini{{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin:14px 0}}
    .domaine-stats-mini div{{background:#f0f6fb;border-radius:10px;padding:12px 8px;text-align:center}}
    .domaine-stats-mini strong{{display:block;font-size:1.15rem;color:#0d3a6e;font-family:"DM Serif Display",serif}}
    .domaine-stats-mini span{{font-size:.65rem;color:var(--text-mid);text-transform:uppercase;letter-spacing:.04em}}
    @media(max-width:480px){{.domaine-stats-mini{{grid-template-columns:repeat(2,1fr)}}}}
    .domaine-see-all{{display:inline-block;margin-top:2px;color:#1a5a8a;font-weight:700;text-decoration:none;font-size:.85rem}}
    .domaine-see-all:hover{{text-decoration:underline}}
    .domaine-soeurs-grid{{display:grid;grid-template-columns:1fr;gap:12px}}
    @media(min-width:420px){{.domaine-soeurs-grid{{grid-template-columns:repeat(2,1fr)}}}}
    @media(min-width:700px){{.domaine-soeurs-grid{{grid-template-columns:repeat(3,1fr)}}}}
    .domaine-soeur-card{{
      display:block;position:relative;height:148px;border-radius:13px;overflow:hidden;text-decoration:none;
      transition:transform .15s,box-shadow .15s;box-shadow:0 3px 12px rgba(0,0,0,.14)
    }}
    .domaine-soeur-card:hover{{transform:translateY(-2px);box-shadow:0 8px 20px rgba(0,0,0,.22)}}
    .domaine-soeur-card img{{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}}
    .domaine-soeur-overlay{{position:absolute;inset:0;background:linear-gradient(to top,rgba(13,34,64,.94) 0%,rgba(13,34,64,.4) 55%,rgba(13,34,64,.08) 100%);display:flex;flex-direction:column;justify-content:flex-end;padding:12px 14px}}
    .domaine-soeur-name{{font-weight:800;color:#fff;font-size:.95rem;margin-bottom:5px;text-shadow:0 1px 6px rgba(0,0,0,.4)}}
    .domaine-soeur-stats{{display:flex;gap:10px;font-size:.72rem;color:rgba(255,255,255,.88);margin-bottom:5px}}
    .domaine-soeur-sub{{font-size:.72rem;color:#e4c766;font-weight:700}}

    /* FOOTER */
    .mobile-bar{{
      display:none;position:fixed;bottom:52px;left:0;right:0;
      background:white;border-top:1.5px solid var(--wood-light);
      padding:10px 14px 12px;gap:10px;z-index:80;
      box-shadow:0 -4px 20px rgba(0,0,0,.1)
    }}
    @media(max-width:800px){{
      .mobile-bar{{display:flex}}
      body{{padding-bottom:132px}}
    }}
    .mobile-bar-btn{{
      flex:1;position:relative;overflow:hidden;border-radius:13px;padding:0;
      height:58px;border:1.5px solid rgba(212,175,55,.55);cursor:pointer;
      font-family:"DM Sans",sans-serif;text-decoration:none;display:block;
      box-shadow:0 4px 14px rgba(0,0,0,.18)
    }}
    .mobile-bar-btn img{{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}}
    .mobile-bar-btn-overlay{{
      position:relative;z-index:1;height:100%;display:flex;align-items:center;
      justify-content:center;gap:6px;font-weight:800;font-size:.86rem;color:white;
      text-shadow:0 1px 5px rgba(0,0,0,.55)
    }}
    .mobile-bar-official .mobile-bar-btn-overlay{{background:linear-gradient(rgba(9,26,49,.4),rgba(9,26,49,.72))}}
    .mobile-bar-booking .mobile-bar-btn-overlay{{background:linear-gradient(rgba(0,53,128,.5),rgba(0,53,128,.8))}}

    /* BOUTON SITE OFFICIEL */
    .official-btn{{
      width:100%;border:2px solid #d4af37;border-radius:var(--radius);
      padding:0;cursor:pointer;overflow:hidden;
      margin-bottom:16px;position:relative;
      box-shadow:0 8px 26px rgba(13,34,64,.3);
      display:block;min-height:132px;
      transition:transform .15s,box-shadow .15s
    }}
    .official-btn:hover{{transform:translateY(-2px);box-shadow:0 12px 34px rgba(13,34,64,.4)}}
    .official-btn-bg{{
      position:absolute;inset:0;
      background-size:cover;background-position:center;
    }}
    .official-btn-bg::after{{
      content:'';position:absolute;inset:0;
      background:linear-gradient(160deg,rgba(9,26,49,.94) 0%,rgba(13,58,110,.86) 100%);
    }}
    .official-btn-badge{{
      position:absolute;top:12px;right:12px;z-index:2;
      background:#e4c766;color:#0d3a6e;font-weight:800;font-size:.62rem;
      text-transform:uppercase;letter-spacing:.05em;
      padding:4px 10px;border-radius:20px;
      box-shadow:0 2px 8px rgba(0,0,0,.25)
    }}
    .official-btn-content{{
      position:relative;z-index:1;padding:18px 18px 16px;
      text-align:left;color:white;
    }}
    .official-btn-chips{{
      display:flex;gap:6px;flex-wrap:wrap;margin-bottom:9px;
    }}
    .official-btn-chip{{
      background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.28);
      border-radius:14px;padding:3px 9px;font-size:.68rem;font-weight:700;
      color:white;backdrop-filter:blur(4px);white-space:nowrap
    }}
    .official-btn-title{{
      font-family:"DM Serif Display",serif;font-size:1.2rem;line-height:1.25;
    }}
    .official-btn-cta{{
      display:inline-flex;align-items:center;gap:5px;margin-top:10px;
      background:#e4c766;color:#0d3a6e;font-weight:800;font-size:.8rem;
      padding:7px 15px;border-radius:20px
    }}

    /* FOOTER */
    .footer{{background:var(--blue-dark);color:rgba(255,255,255,.65);text-align:center;padding:26px 20px;font-size:.78rem;margin-top:40px;line-height:1.8}}
    .footer a{{color:rgba(255,255,255,.85);font-weight:600}}
    .footer a:hover{{color:white}}

    /* ══ TOPBAR / BOTTOM NAV APP ══ */
    .sf-topbar{{position:fixed;top:0;left:0;right:0;height:58px;background:rgba(255,255,255,.96);backdrop-filter:blur(6px);border-bottom:2px solid var(--wood-light);display:flex;align-items:center;justify-content:space-between;padding:0 14px;z-index:600;transition:transform .28s ease;overflow:visible}}
    .sf-topbar.sf-hide{{transform:translateY(-100%)}}
    .sf-topbar-logo{{display:flex;align-items:center;gap:7px;text-decoration:none;flex-shrink:0}}
    .sf-topbar-logo img{{width:42px;height:42px;border-radius:10px;object-fit:contain;box-shadow:0 4px 12px rgba(0,0,0,.18);background:white;flex-shrink:0}}
    .sf-topbar-logo span{{font-family:"DM Serif Display",serif;font-size:1.02rem;color:var(--blue-dark);white-space:nowrap}}
    .sf-topbar-app{{display:flex;align-items:center;gap:5px;background:linear-gradient(135deg,var(--blue-light),#eaf4ff);border:1px solid var(--blue-mid);border-radius:16px;padding:5px 12px;font-size:.72rem;font-weight:700;color:var(--blue-dark);text-decoration:none;white-space:nowrap;box-shadow:0 2px 8px rgba(58,125,184,.18)}}
    .sf-topbar-fav{{display:flex;align-items:center;gap:4px;text-decoration:none;color:var(--blue-dark);font-weight:700;font-size:.85rem;flex-shrink:0;padding:5px 9px;border-radius:16px}}
    @media(max-width:480px){{.sf-topbar-logo span{{display:none}}.sf-topbar-app{{font-size:.68rem;padding:5px 9px}}}}
    .sf-bottomnav{{position:fixed;bottom:0;left:0;right:0;height:52px;background:rgba(255,255,255,.98);backdrop-filter:blur(6px);border-top:2px solid var(--wood-light);display:flex;align-items:center;justify-content:space-around;z-index:550;box-shadow:0 -2px 16px rgba(0,0,0,.08);padding-bottom:env(safe-area-inset-bottom)}}
    .sf-bn-item{{flex:1;display:flex;align-items:center;justify-content:center;height:52px;font-size:1.25rem;text-decoration:none;color:var(--text-mid);position:relative}}
    .sf-bn-home{{flex:0 0 52px;margin-top:-20px}}
    .sf-bn-home-circle{{width:48px;height:48px;border-radius:50%;background:linear-gradient(135deg,var(--blue-dark),var(--blue-mid));display:flex;align-items:center;justify-content:center;font-size:1.4rem;box-shadow:0 6px 18px rgba(26,90,138,.4);border:3px solid var(--white)}}
  </style>
</head>
<body>
<canvas id="snowCanvas"></canvas>
<script>
(function(){{
  var canvas=document.getElementById('snowCanvas');
  if(!canvas) return;
  var ctx=canvas.getContext('2d');
  var W,H,flakes=[];
  function resize(){{W=canvas.width=window.innerWidth;H=canvas.height=window.innerHeight;}}
  function init(){{
    flakes=[];
    var N=Math.min(120,Math.round(W*H/14000));
    for(var i=0;i<N;i++){{
      flakes.push({{x:Math.random()*W,y:Math.random()*H,r:1+Math.random()*2.6,vy:0.3+Math.random()*1.1,vx:-0.4+Math.random()*0.8,o:0.35+Math.random()*0.5}});
    }}
  }}
  function tick(){{
    ctx.clearRect(0,0,W,H);
    for(var i=0;i<flakes.length;i++){{
      var f=flakes[i];
      f.y+=f.vy;f.x+=f.vx;
      if(f.y>H+5){{f.y=-5;f.x=Math.random()*W;}}
      if(f.x>W+5)f.x=-5;
      if(f.x<-5)f.x=W+5;
      ctx.globalAlpha=f.o;
      ctx.beginPath();
      ctx.arc(f.x,f.y,f.r,0,Math.PI*2);
      ctx.fillStyle='#ffffff';
      ctx.fill();
    }}
    ctx.globalAlpha=1;
    requestAnimationFrame(tick);
  }}
  resize();init();tick();
  window.addEventListener('resize',function(){{resize();init();}});
}})();
</script>

<div class="sf-topbar" id="sfTopbar">
  <a href="../index.html" class="sf-topbar-logo">
    <img src="../logo.png" alt="SnowFinder">
    <span>SnowFinder</span>
  </a>
  <a href="https://play.google.com/store/apps/details?id=fr.snowfinder.twa" class="sf-topbar-app">📲 L'app est dispo !</a>
  <a href="../comparateur.html" class="sf-topbar-fav">⚖️ <span id="sfCompareCount">0</span></a>
  <a href="../favoris.html" class="sf-topbar-fav">⭐ <span id="sfFavCount">0</span></a>
</div>
<script>
(function(){{
  var bar = document.getElementById("sfTopbar");
  var lastY = window.scrollY, ticking = false;
  window.addEventListener("scroll", function(){{
    if(ticking) return;
    ticking = true;
    requestAnimationFrame(function(){{
      var y = window.scrollY;
      if(y > lastY && y > 60) bar.classList.add("sf-hide");
      else bar.classList.remove("sf-hide");
      lastY = y;
      ticking = false;
    }});
  }}, {{passive:true}});
  function updateFavCount(){{
    var favs = [];
    try {{ favs = JSON.parse(localStorage.getItem("sf_favorites")||"[]"); }} catch(e){{}}
    var el = document.getElementById("sfFavCount");
    if(el) el.textContent = favs.length;
  }}
  function updateCompareCount(){{
    var c = [];
    try {{ c = JSON.parse(localStorage.getItem("sf_compare")||"[]"); }} catch(e){{}}
    var el = document.getElementById("sfCompareCount");
    if(el) el.textContent = c.length;
  }}
  updateFavCount();
  updateCompareCount();
  window.addEventListener("storage", function(){{updateFavCount();updateCompareCount();}});
  window.addEventListener("focus", function(){{updateFavCount();updateCompareCount();}});
}})();
</script>

<div class="hero">
  <div class="hero-slides">
{carousel_slides_html}
  </div>
  <div class="hero-overlay"></div>
  <button class="hero-back" onclick="closeStation()" title="Précédent" aria-label="Précédent">←</button>
  <button class="hero-close" onclick="closeStation()" title="Retour" aria-label="Retour">✕</button>
  {'' if s.get('ferme') else '<div class="hero-score">' + format(s['score'], '.1f') + ' ⭐</div>'}
  <button class="fav-star" id="favBtn" onclick="toggleFav()" title="Ajouter aux favoris">☆</button>
  <button class="compare-star" id="compareBtn" onclick="toggleCompare()" title="Ajouter au comparateur">⚖️</button>
{carousel_nav_html}
  {_photo_credit_html}
  <div class="hero-content">
    <div class="hero-massif">⛷ {s['massif']}</div>
    <h1>{s['name']}</h1>
    <div class="hero-region">📍 {s['region']}</div>
    {cout_vie_hero_html}
  </div>
  {badge_html(s['name'], 'hero')}
  {hero_illu_note}
  {hero_domaine_html}
</div>

<!-- NAVIGATION ONGLETS — coulissante horizontalement, avec indice de scroll visible -->
<div class="tab-nav-wrap" id="tabNavWrap">
  <div class="tab-nav" id="tabNav">
    <button class="tab-btn active" onclick="switchTab('infos',this)">📖 La station</button>
    {secteurs_tab_btn}
    {domaine_tab_btn}
    {plan_tab_btn}
    {expo_tab_btn}
    <button class="tab-btn" onclick="switchTab('pourqui',this)">👥 Pour qui ?</button>
    <button class="tab-btn" onclick="switchTab('meteo',this)">🌤 Météo &amp; enneigement</button>
  </div>
  <div class="tab-scroll-hint" id="tabScrollHint"><span>▶</span></div>
</div>

<script>
var STATION_ID = {s['id']};
function getFavs(){{return JSON.parse(localStorage.getItem('sf_favorites')||'[]');}}
function saveFavs(f){{localStorage.setItem('sf_favorites',JSON.stringify(f));}}
function updateStar(){{
  var favs=getFavs();
  var isFav=favs.indexOf(STATION_ID)!==-1;
  var btn=document.getElementById('favBtn');
  if(isFav){{
    if(btn){{btn.textContent='⭐';btn.classList.add('active');btn.title='Retirer des favoris';}}
  }}else{{
    if(btn){{btn.textContent='☆';btn.classList.remove('active');btn.title='Ajouter aux favoris';}}
  }}
}}
function toggleFav(){{
  var favs=getFavs();
  var idx=favs.indexOf(STATION_ID);
  if(idx===-1){{
    favs.push(STATION_ID);
    showFavToast(true);
    checkSnowForNewFav();
    if(typeof OneSignal!=='undefined') OneSignal.User.addTag('fav_'+STATION_ID,'1');
  }}else{{
    favs.splice(idx,1);
    showFavToast(false);
    if(typeof OneSignal!=='undefined') OneSignal.User.removeTag('fav_'+STATION_ID);
  }}
  saveFavs(favs);updateStar();
  var favCountEl=document.getElementById('sfFavCount');
  if(favCountEl) favCountEl.textContent=favs.length;
}}
function getCompareList(){{try{{return JSON.parse(localStorage.getItem('sf_compare')||'[]');}}catch(e){{return [];}}}}
function saveCompareList(arr){{try{{localStorage.setItem('sf_compare',JSON.stringify(arr));}}catch(e){{}}}}
function updateCompareBtn(){{
  var c=getCompareList();
  var isIn=c.indexOf(STATION_ID)!==-1;
  var btn=document.getElementById('compareBtn');
  if(btn){{
    btn.classList.toggle('active',isIn);
    btn.title=isIn?'Retirer du comparateur':'Ajouter au comparateur';
  }}
}}
function toggleCompare(){{
  var c=getCompareList();
  var idx=c.indexOf(STATION_ID);
  if(idx>=0){{
    c.splice(idx,1);
  }}else{{
    if(c.length>=3){{alert("Vous pouvez comparer 3 stations maximum. Retirez-en une avant d'en ajouter une nouvelle.");return;}}
    c.push(STATION_ID);
  }}
  saveCompareList(c);updateCompareBtn();
  var compareCountEl=document.getElementById('sfCompareCount');
  if(compareCountEl) compareCountEl.textContent=c.length;
}}
updateCompareBtn();
function checkSnowForNewFav(){{
  var coords={{lat:{snow_lat},lon:{snow_lon}}};
  if(!coords.lat) return;
  fetch('https://api.open-meteo.com/v1/forecast?latitude='+coords.lat+'&longitude='+coords.lon+'&daily=snowfall_sum&forecast_days=7&timezone=Europe%2FParis')
    .then(function(r){{return r.json();}})
    .then(function(data){{
      var maxSnow=Math.round(Math.max.apply(null,data.daily.snowfall_sum.map(function(v){{return v||0;}})));
      if(maxSnow>=15){{
        setTimeout(function(){{
          var t=document.createElement('div');
          t.innerHTML='🌨️ <strong>'+maxSnow+'cm de neige prévus à {station_name_esc} !</strong><br><span style="font-size:.78rem;opacity:.85">Va vite réserver avant que les prix montent !</span>';
          t.style.cssText='position:fixed;bottom:100px;left:50%;transform:translateX(-50%);background:#1a3f6e;color:white;padding:14px 22px;border-radius:16px;font-size:.88rem;font-weight:700;z-index:999;box-shadow:0 6px 28px rgba(0,0,0,.35);pointer-events:none;text-align:center;max-width:280px;line-height:1.5;transition:opacity .4s';
          document.body.appendChild(t);
          setTimeout(function(){{t.style.opacity='0';}},3500);
          setTimeout(function(){{t.remove();}},4000);
        }},500);
      }}
    }}).catch(function(){{}});
}}
function showFavToast(added){{
  var t=document.createElement('div');
  t.textContent=added?'⭐ Ajouté aux favoris !':'☆ Retiré des favoris';
  t.style.cssText='position:fixed;bottom:100px;left:50%;transform:translateX(-50%);background:#2a1f14;color:white;padding:12px 22px;border-radius:30px;font-size:.88rem;font-weight:700;z-index:999;box-shadow:0 4px 20px rgba(0,0,0,.3);pointer-events:none;transition:opacity .3s';
  document.body.appendChild(t);
  setTimeout(function(){{t.style.opacity='0';}},1800);
  setTimeout(function(){{t.remove();}},2100);
}}
updateStar();

// ── ONGLETS ──
function switchTab(name, btn){{
  document.querySelectorAll('.tab-content').forEach(function(el){{el.classList.remove('active');}});
  document.querySelectorAll('.tab-btn').forEach(function(el){{el.classList.remove('active');}});
  document.getElementById('tab-'+name).classList.add('active');
  btn.classList.add('active');
}}
function toggleReadMore(id, btn){{
  var el = document.getElementById(id);
  var expanded = el.classList.toggle('expanded');
  btn.textContent = expanded ? 'Voir moins ▲' : 'Lire plus ▼';
}}
(function(){{
  var nav = document.getElementById('tabNav'), wrap = document.getElementById('tabNavWrap'), hint = document.getElementById('tabScrollHint');
  if(!nav||!wrap) return;
  function check(){{
    var overflow = nav.scrollWidth > nav.clientWidth + 4;
    if(hint) hint.classList.toggle('show', overflow);
    wrap.classList.toggle('scrolled-end', nav.scrollLeft + nav.clientWidth >= nav.scrollWidth - 4);
  }}
  nav.addEventListener('scroll', check);
  window.addEventListener('resize', check);
  check();
}})();

// ── MÉTÉO LIVE (Open-Meteo) ──
(function loadMeteo(){{
  var lat={snow_lat}, lon={snow_lon};
  if(lat===null||lon===null||isNaN(parseFloat(lat))){{
    var ld=document.getElementById('meteoLoading');
    if(ld) ld.textContent='Météo indisponible pour cette station';
    return;
  }}
  var url='https://api.open-meteo.com/v1/forecast?latitude='+lat+'&longitude='+lon+'&current=temperature_2m,weathercode,wind_speed_10m&daily=weathercode,temperature_2m_max,temperature_2m_min,snowfall_sum&timezone=Europe%2FParis&forecast_days=7';
  function wmo(c){{
    if(c==null) return ['☁️','Couvert'];
    if(c===0) return ['☀️','Ensoleillé'];
    if(c===1) return ['🌤️','Peu nuageux'];
    if(c===2) return ['⛅','Nuageux'];
    if(c===3) return ['☁️','Couvert'];
    if(c<=48) return ['🌫️','Brouillard'];
    if(c<=55) return ['🌦️','Bruine'];
    if(c<=57) return ['🧊','Verglas'];
    if(c<=63) return ['🌧️','Pluie'];
    if(c===65) return ['🌧️','Forte pluie'];
    if(c<=67) return ['🧊','Pluie verglaçante'];
    if(c===71) return ['🌨️','Neige faible'];
    if(c===73) return ['❄️','Neige'];
    if(c===75) return ['❄️','Forte neige'];
    if(c===77) return ['🌨️','Grésil'];
    if(c<=82) return ['🌦️','Averses'];
    if(c===85) return ['🌨️','Averses de neige'];
    if(c===86) return ['❄️','Fortes averses de neige'];
    return ['⛈️','Orage'];
  }}
  function ico(c){{ return wmo(c)[0]; }}
  var DAY_LBL=['Dim','Lun','Mar','Mer','Jeu','Ven','Sam'];
  fetch(url).then(function(r){{return r.json();}}).then(function(d){{
    var ld=document.getElementById('meteoLoading');
    if(ld) ld.style.display='none';
    if(d.current){{
      var nowEl=document.getElementById('meteoNow');
      var t=Math.round(d.current.temperature_2m);
      document.getElementById('meteoNowTemp').textContent=t+'°';
      document.getElementById('meteoNowIco').textContent=ico(d.current.weathercode);
      var sub=wmo(d.current.weathercode)[1];
      if(d.current.wind_speed_10m!=null) sub+='<br>Vent '+Math.round(d.current.wind_speed_10m)+' km/h';
      document.getElementById('meteoNowSnow').innerHTML=sub;
      nowEl.style.display='flex';
    }}
    if(d.daily&&d.daily.time){{
      var g=document.getElementById('meteoGrid');
      var h='';
      var DAY_LBL=['Dim','Lun','Mar','Mer','Jeu','Ven','Sam'];
      for(var i=0;i<d.daily.time.length;i++){{
        var dt=new Date(d.daily.time[i]+'T12:00:00');
        var lbl=i===0?'Auj.':DAY_LBL[dt.getDay()];
        var tmax=Math.round(d.daily.temperature_2m_max[i]);
        var tmin=Math.round(d.daily.temperature_2m_min[i]);
        var sf=Math.round(d.daily.snowfall_sum[i]||0);
        h+='<div class="meteo-day">'
          +'<div class="meteo-day-lbl">'+lbl+'</div>'
          +'<div class="meteo-day-ico">'+ico(d.daily.weathercode[i])+'</div>'
          +'<div class="meteo-day-desc">'+wmo(d.daily.weathercode[i])[1]+'</div>'
          +'<div class="meteo-day-t">'+tmax+'° / '+tmin+'°</div>'
          +(sf>0?'<div class="meteo-day-snow">❄ ≈'+sf+'cm</div>':'')
          +'</div>';
      }}
      g.innerHTML=h;
      g.style.display='grid';

      // Barres de chutes prévues dans l'onglet Enneigement
      var barsEl=document.getElementById('snowForecastBars');
      var lblsEl=document.getElementById('snowForecastLabels');
      if(barsEl&&lblsEl&&d.daily.snowfall_sum){{
        var sfArr=d.daily.snowfall_sum.map(function(v){{return Math.round(v||0);}});
        var sfMax=Math.max(1,Math.max.apply(null,sfArr));
        var bH='';var bL='';
        for(var i=0;i<sfArr.length;i++){{
          var dt=new Date(d.daily.time[i]+'T12:00:00');
          var lbl=i===0?'Auj.':DAY_LBL[dt.getDay()];
          var pct=Math.round((sfArr[i]/sfMax)*100);
          var color=sfArr[i]>0?'#3a7db8':'#e0eaf5';
          bH+='<div style="flex:1;display:flex;flex-direction:column;align-items:center;gap:3px">'
            +'<div style="font-size:.68rem;font-weight:700;color:#1a5a8a">'+(sfArr[i]>0?'≈'+sfArr[i]+'cm':'')+'</div>'
            +'<div style="width:100%;background:'+color+';border-radius:4px 4px 0 0;height:'+Math.max(4,pct*0.55)+'px;transition:height .3s"></div>'
            +'</div>';
          bL+='<div style="flex:1;text-align:center;font-size:.65rem;color:var(--text-light);font-weight:600">'+lbl+'</div>';
        }}
        barsEl.style.cssText='display:flex;gap:6px;align-items:flex-end;height:80px;padding-bottom:0';
        barsEl.innerHTML=bH;
        lblsEl.style.cssText='display:flex;gap:6px;margin-top:4px';
        lblsEl.innerHTML=bL;
      }}
    }}
  }}).catch(function(){{
    var ld=document.getElementById('meteoLoading');
    if(ld) ld.textContent='Météo momentanément indisponible';
  }});
}})();

// ── ENNEIGEMENT : neige naturelle simulée (Météo-France) vs normale 1991-2025 + relevé officiel ──
(function loadNivo(){{
 function start(){{
  var MASSIF={nivo_massif_js}, ALT_V={display_alt_min}, ALT_S={s['alt_max']}, NAME={nivo_name_js}, MNOM={nivo_nom_js};
  var body=document.getElementById('nivoBody'), rel=document.getElementById('nivoReleve');
  if(!body) return;
  var MOIS=['janv.','févr.','mars','avr.','mai','juin','juil.','août','sept.','oct.','nov.','déc.'];
  function jl(iso){{ var dd=new Date(iso+'T12:00:00'); return dd.getDate()+' '+MOIS[dd.getMonth()]; }}
  function esc(t){{ return String(t).replace(/[&<>]/g,function(c){{ return {{'&':'&amp;','<':'&lt;','>':'&gt;'}}[c]; }}); }}
  function interp(b,alt){{
    var ks=Object.keys(b).map(Number).sort(function(x,y){{return x-y;}});
    if(!ks.length||alt<ks[0]-1||alt>ks[ks.length-1]+300) return null;
    if(alt>=ks[ks.length-1]) return b[ks[ks.length-1]].slice();
    for(var i=0;i<ks.length-1;i++){{
      if(alt>=ks[i]&&alt<=ks[i+1]){{
        var t=(alt-ks[i])/(ks[i+1]-ks[i]), a=b[ks[i]], c=b[ks[i+1]];
        return a.map(function(v,j){{ return v+(c[j]-v)*t; }});
      }}
    }}
    return null;
  }}
  function col(titre,alt,v,maxAll){{
    var now=Math.round(v[0]), mean=Math.round(v[1]), q1=Math.round(v[2]), q3=Math.round(v[3]);
    var hn=Math.max(3,Math.round(now/maxAll*80)), hm=Math.max(3,Math.round(mean/maxAll*80));
    var verdict, color, detail;
    if(now<1&&mean>=3){{ verdict='Pas de neige naturelle'; detail='Moyenne '+mean+' cm à cette date'; color='#5a6b7b'; }}
    else if(mean<10){{ verdict='Peu de neige à cette date'; detail='Moyenne '+mean+' cm'; color='#5a6b7b'; }}
    else{{
      var pct=Math.round(now/mean*100);
      if(now>q3){{ verdict='Plus que la normale'; color='#2ea84e'; }}
      else if(now<q1){{ verdict='Moins que la normale'; color='#cc2200'; }}
      else{{ verdict='Dans la normale'; color='#1a5a8a'; }}
      detail=pct+' % · '+q1+'–'+q3+' cm';
    }}
    function bar(val,h,c,tc,lbl){{
      return '<div style="width:62px;text-align:center"><div style="font-size:.78rem;font-weight:800;color:'+tc+';margin-bottom:2px">'+val+' cm</div>'
        +'<div style="width:34px;height:'+h+'px;background:'+c+';border-radius:5px 5px 0 0;margin:0 auto"></div>'
        +'<div style="font-size:.62rem;color:var(--text-light);font-weight:600;margin-top:4px">'+lbl+'</div></div>';
    }}
    return '<div style="background:white;border-radius:10px;padding:12px">'
      +'<div style="font-size:.62rem;font-weight:700;color:var(--text-light);text-transform:uppercase;margin-bottom:8px">'+titre+' · '+Math.round(alt)+' m</div>'
      +'<div style="display:flex;gap:12px;align-items:flex-end;justify-content:center">'+bar(now,hn,'#1a5a8a','#1a5a8a','Aujourd’hui')+bar(mean,hm,'#a9c3dc','#6f8fae','Moyenne')+'</div>'
      +'<div style="font-size:.7rem;font-weight:800;color:'+color+';margin-top:10px;line-height:1.25">'+verdict+'</div>'
      +'<div style="font-size:.66rem;font-weight:600;color:var(--text-light);margin-top:2px;line-height:1.25;white-space:nowrap">'+detail+'</div></div>';
  }}
  // Relevé officiel transmis par la station (neige.json), affiché tel quel
  fetch('/neige.json?v='+Math.floor(Date.now()/600000)).then(function(r){{ return r.json(); }}).then(function(d){{
    var e=null,k;
    for(k in (d.stations||{{}})){{ if((d.stations[k].couvre||[k]).indexOf(NAME)>=0){{ e=d.stations[k]; break; }} }}
    var age=(e&&e.date)?(Date.now()-new Date(e.date+'T12:00:00'))/86400000:null;
    if(e&&e.haut!=null&&e.bas!=null&&age!==null&&age<=4){{
      rel.innerHTML='<div style="background:white;border-radius:10px;padding:12px;margin-top:10px">'
        +'<div style="font-size:.62rem;font-weight:700;color:var(--text-light);text-transform:uppercase;margin-bottom:6px">Relevé officiel de la station · '+jl(e.date)+'</div>'
        +'<div style="display:flex;gap:18px;flex-wrap:wrap;font-size:.85rem;color:var(--text)"><span>En bas ('+e.alt_bas+' m) : <b>'+e.bas+' cm</b></span><span>En haut ('+e.alt_haut+' m) : <b>'+e.haut+' cm</b></span></div>'
        +'</div>';
      return;
    }}
    for(k in (d.fermees||{{}})){{
      if((d.fermees[k].couvre||[k]).indexOf(NAME)>=0){{
        rel.innerHTML='<div style="background:white;border-radius:10px;padding:12px;margin-top:10px;font-size:.78rem;color:var(--text-mid)"><b>Relevé officiel de la station :</b> en attente de données</div>';
        break;
      }}
    }}
  }}).catch(function(){{}});
  if(MASSIF===null){{
    body.innerHTML='<div style="background:white;border-radius:10px;padding:14px;font-size:.8rem;color:var(--text-mid);line-height:1.5">Hauteur de neige non disponible pour cette station. Consulte le bulletin officiel avant de partir.</div>';
    return;
  }}
  fetch('/nivo.json?v='+Math.floor(Date.now()/600000)).then(function(r){{ return r.json(); }}).then(function(d){{
    var m=d.massifs&&d.massifs[String(MASSIF)];
    var age=(Date.now()-new Date(d.date+'T12:00:00'))/86400000;
    if(!m||age>6){{ body.textContent='Données de neige momentanément indisponibles.'; return; }}
    var vv=interp(m.b,ALT_V), vs=interp(m.b,ALT_S);
    if(vv&&vs&&ALT_S-ALT_V<300) vv=null;
    var cols=[];
    var maxAll=3;
    [vv,vs].forEach(function(v){{ if(v) maxAll=Math.max(maxAll,v[0],v[1]); }});
    if(vv) cols.push(col('Village',ALT_V,vv,maxAll));
    if(vs) cols.push(col(vv?'Sommet':'Altitude',ALT_S,vs,maxAll));
    if(!cols.length){{ body.textContent='Altitude hors de la plage couverte par la simulation.'; return; }}
    body.innerHTML='<div style="display:grid;grid-template-columns:'+(cols.length>1?'minmax(0,1fr) minmax(0,1fr)':'1fr')+';gap:10px">'+cols.join('')+'</div>';
  }}).catch(function(){{ body.textContent='Données de neige momentanément indisponibles.'; }});
 }}
 if(document.readyState==='loading') document.addEventListener('DOMContentLoaded',start); else start();
}})();

// ── CARROUSEL HERO ──
var HERO_URLS = {carousel_urls_js};
var heroIdx = 0;
var heroAuto = null;
function heroShow(i){{
  if(!HERO_URLS.length) return;
  heroIdx = (i + HERO_URLS.length) % HERO_URLS.length;
  document.querySelectorAll('.hero-slide').forEach(function(el){{
    el.classList.toggle('active', parseInt(el.dataset.idx) === heroIdx);
  }});
  document.querySelectorAll('.hero-dot').forEach(function(el){{
    el.classList.toggle('active', parseInt(el.dataset.idx) === heroIdx);
  }});
}}
function heroNext(){{ heroShow(heroIdx + 1); resetHeroAuto(); }}
function heroPrev(){{ heroShow(heroIdx - 1); resetHeroAuto(); }}
function heroGoTo(i){{ heroShow(i); resetHeroAuto(); }}
function resetHeroAuto(){{
  if(heroAuto) clearInterval(heroAuto);
  if(HERO_URLS.length > 1) heroAuto = setInterval(function(){{ heroShow(heroIdx + 1); }}, 5000);
}}
// Démarrer le défilement auto si plus d'1 photo
if(HERO_URLS.length > 1) resetHeroAuto();
// Pause au survol (desktop)
var heroEl = document.querySelector('.hero');
if(heroEl && HERO_URLS.length > 1){{
  heroEl.addEventListener('mouseenter', function(){{ if(heroAuto) clearInterval(heroAuto); }});
  heroEl.addEventListener('mouseleave', resetHeroAuto);
}}
// Swipe sur mobile
if(heroEl && HERO_URLS.length > 1){{
  var sx = 0;
  heroEl.addEventListener('touchstart', function(e){{ sx = e.touches[0].clientX; }}, {{passive:true}});
  heroEl.addEventListener('touchend', function(e){{
    var dx = e.changedTouches[0].clientX - sx;
    if(dx > 50) heroPrev();
    else if(dx < -50) heroNext();
  }});
}}

// Clic sur slide = ouvrir lightbox
function heroLightbox(i){{
  if(typeof openLightbox === 'function') openLightbox(i);
}}

// CROIX DE FERMETURE : retour à la page précédente (filtres préservés via sessionStorage côté recherche.html)
function closeStation(){{
  if(document.referrer && document.referrer.indexOf(window.location.origin) === 0){{
    history.back();
  }} else {{
    window.location.href = '../recherche.html';
  }}
}}
</script>

<div class="container">

  <nav class="breadcrumb">
    <a href="../index.html">Accueil</a> ›
    <a href="../recherche.html">Stations de ski</a> ›
    <a href="../recherche.html">{s['massif']}</a> ›
    <span>{s['name']}</span>
  </nav>

  <!-- Les statistiques de la station et l'encadré du grand domaine relié vivent désormais
       chacun dans leur propre onglet (La station / Grand domaine), plus jamais affichés
       ici de façon permanente au-dessus des onglets. -->

  <div class="main-grid">

    <!-- COLONNE PRINCIPALE : ONGLETS -->
    <div>

      <!-- ONGLET 1 : LA STATION — chiffres + présentation éditoriale -->
      <div class="tab-content active" id="tab-infos">
{render_saison_html(s)}

        <!-- PISTES — cercles colorés + pourcentages, façon appli des stations -->
        <div class="section">
          <div class="section-title">Aperçu du domaine skiable</div>
          {apercu_pistes_html}
          {cout_vie_block_html}
        </div>

        <!-- SECTEURS / VILLAGES -->
        {render_activites_html(s)}
        {secteurs_infos_html}

        <!-- INFOS PRATIQUES -->
        <div class="section">
          <div class="section-title">Informations pratiques</div>
          <p style="font-size:.83rem;line-height:1.65;color:var(--text-mid)">
            {INFOS_INTRO_OVERRIDE.get(s['name']) or (f"<strong>{s['name']}</strong> est une station de ski du massif <strong>{s['massif']}</strong>, {_region_pre} <strong>{_region_nom}</strong>.")} {infos_domaine_txt} {'' if s.get('ferme') else FORFAIT_LABEL.get(s['name'],'Forfait journée') + ' <strong>' + fmt_eur(s['forfait']) + '€</strong> par adulte.'}{INFOS_PRATIQUES_EXTRA.get(s['name'], '')}
          </p>
          <p style="font-size:.72rem;line-height:1.5;color:var(--text-soft);margin-top:.5rem">
            * Prix par adulte pour 1 journée, tarif public haute saison. Des tarifs réduits
            (achat en ligne, hors vacances scolaires, familles, enfants, seniors) sont
            généralement proposés par la station.
          </p>
          {note_partage}
        </div>

        <!-- À PROPOS -->
        <div class="section" style="margin-bottom:0">
          <div class="section-title">À propos {nom_de}</div>
          {f'<img src="{photo_station}" alt="{s["name"]} pistes de ski" class="photo-station" loading="lazy">' if photo_station else ''}
          <div class="readmore-wrap" id="rm-desc">
            <p style="font-size:.85rem;line-height:1.7;color:var(--text-mid)">{desc_long}</p>
          </div>
          <div class="readmore-btn" onclick="toggleReadMore('rm-desc',this)">Lire plus ▼</div>
          {f'<ul style="margin-top:14px;padding-left:0;list-style:none">{pts_html}</ul>' if pts_html else ''}
          {anecdote_html}
        </div>

      </div>

      <!-- ONGLET 3 : POUR QUI ? (+ notre avis) -->
      <div class="tab-content" id="tab-pourqui">

        <div class="section">
          <div class="section-title">Ambiance &amp; caractère</div>
          <div class="tile-grid" style="margin-bottom:4px">
            {amb_tiles}
          </div>
        </div>

        <div class="section">
          <div class="section-title">Niveaux recommandés</div>
          <div class="tile-grid">
            {niv_tiles}
          </div>
        </div>

        <div class="section">
          <div class="section-title">Pour qui ?</div>
          <div style="padding-top:4px">{pour_qui_html}</div>
        </div>

        {periode_section}

        <div class="section" style="margin-bottom:0;border-left:4px solid var(--blue-mid);background:linear-gradient(135deg,var(--white) 0%,var(--blue-light) 100%);--rm-bg:var(--blue-light)">
          <div class="section-title" style="color:var(--blue-dark)">📋 {s['name']} en bref</div>
          <div class="readmore-wrap" id="rm-avis">
            <p style="font-size:.85rem;line-height:1.7;color:var(--text-mid)">{verdict}</p>
          </div>
          <div class="readmore-btn" onclick="toggleReadMore('rm-avis',this)">Lire plus ▼</div>
        </div>

{gallery_html}

        {similar_html}

      </div>

      {secteurs_tab_html}

      {domaine_tab_html}

      {plan_tab_html}

      <!-- ONGLET EXPOSITION : ORIENTATION DU VILLAGE ET DU DOMAINE (omis si aucune donnée vérifiée) -->
      {f'<div class="tab-content" id="tab-expo">{expo_html}</div>' if expo_html else ''}

      <!-- ONGLET MÉTÉO & ENNEIGEMENT (fusionnés) -->
      <div class="tab-content" id="tab-meteo">
        <div class="meteo-widget" id="meteoWidget">
          <div class="meteo-head">
            <div>
              <div class="meteo-title">❄️ Météo {nom_a}</div>
              <div class="meteo-sub">Conditions actuelles &amp; prévisions 7 jours</div>
            </div>
            <div class="meteo-now" id="meteoNow" style="display:none">
              <span class="meteo-now-ico" id="meteoNowIco">☁️</span>
              <div>
                <div class="meteo-now-temp" id="meteoNowTemp">—°</div>
                <div class="meteo-now-snow" id="meteoNowSnow"></div>
              </div>
            </div>
          </div>
          <div class="meteo-loading" id="meteoLoading">Chargement…</div>
          <div class="meteo-grid" id="meteoGrid" style="display:none"></div>
        </div>
        <p style="font-size:.75rem;color:rgba(255,255,255,.6);text-align:center;margin-top:10px">Source : Open-Meteo.com · Données actualisées en temps réel</p>

        <!-- Enneigement : neige naturelle simulée (Météo-France) vs normale 1991-2025 + relevé officiel de la station -->
        <div style="background:linear-gradient(135deg,#e8f3fb,#d0e7f5);border-radius:14px;padding:20px;margin-bottom:14px">
          <div style="font-size:.68rem;font-weight:800;text-transform:uppercase;letter-spacing:.07em;color:#3a7db8;margin-bottom:14px">❄️ Enneigement en ce moment</div>
          <div id="nivoBody" style="font-size:.8rem;color:var(--text-mid)">Chargement…</div>
          <div id="nivoReleve"></div>
        </div>

        <!-- Chutes de neige prévues -->
        <div style="background:white;border:1px solid var(--border);border-radius:12px;padding:16px;margin-bottom:14px">
          <div style="font-size:.68rem;font-weight:800;text-transform:uppercase;letter-spacing:.07em;color:var(--text-light);margin-bottom:10px">🌨 Chutes de neige prévues — 7 jours </div>
          <div id="snowForecastBars" style="display:flex;gap:8px;align-items:flex-end;height:80px">
            <div style="color:var(--text-light);font-size:.75rem">Chargement…</div>
          </div>
          <div id="snowForecastLabels" style="display:flex;gap:8px;margin-top:6px"></div>
        </div>

        <!-- Altitudes (faits) + conseil général -->
        <div style="background:linear-gradient(135deg,#f8f5f0,#f0e8da);border:1px solid var(--wood-pale);border-radius:12px;padding:16px">
          <div style="font-size:.68rem;font-weight:800;text-transform:uppercase;letter-spacing:.07em;color:var(--text-light);margin-bottom:10px">📊 Altitude &amp; neige</div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px">
            <div>
              <div style="font-size:.68rem;font-weight:700;color:var(--text-light);margin-bottom:4px">Altitude de départ</div>
              <div style="font-size:.85rem;font-weight:700;color:var(--text)">{display_alt_min} m</div>
            </div>
            <div>
              <div style="font-size:.68rem;font-weight:700;color:var(--text-light);margin-bottom:4px">Altitude du sommet</div>
              <div style="font-size:.85rem;font-weight:700;color:var(--text)">{s['alt_max']} m</div>
            </div>
          </div>
        </div>

      </div>

    </div>

    <!-- SIDEBAR -->
    <div class="sidebar">

      <!-- SITE OFFICIEL (avec interstitiel) — mis en avant en premier -->
      <button onclick="showOfficialSheet()" class="official-btn">
        <div class="official-btn-bg" style="background-image:url('{photo}')"></div>
        <div class="official-btn-badge">{off_badge}</div>
        <div class="official-btn-content">
          <div class="official-btn-chips">
            <span class="official-btn-chip">📹 Webcams</span>
            <span class="official-btn-chip">🗺️ Plan des pistes</span>
            <span class="official-btn-chip">{off_chip}</span>
          </div>
          <div class="official-btn-title">{off_title}</div>
          <div class="official-btn-cta">{off_cta}</div>
        </div>
      </button>
      {liens_officiels_html}

      <!-- BOOKING / EXPEDIA — style index -->
      <div class="sej-ancre" style="border-radius:16px;overflow:hidden;box-shadow:0 8px 28px rgba(13,34,64,.18);margin-bottom:16px">

        <a href="{booking_url}" target="_blank" rel="noopener sponsored"
           style="display:block;text-decoration:none;overflow:hidden;position:relative"
           onmouseover="this.querySelector('img').style.transform='scale(1.05)'"
           onmouseout="this.querySelector('img').style.transform='scale(1)'">
          <div style="position:relative;overflow:hidden;height:130px">
            <img src="../img/chalet-booking.jpg" alt="Réserver sur Booking" loading="lazy"
                 style="width:100%;height:100%;object-fit:cover;display:block;transition:transform .5s ease"
                 onerror="this.src='https://images.unsplash.com/photo-1502784444187-359ac186c5bb?w=600&q=80'">
            <div style="position:absolute;inset:0;background:linear-gradient(to right,rgba(0,35,110,.82) 0%,rgba(0,35,110,.4) 55%,transparent 100%);display:flex;align-items:center;padding:0 18px;gap:12px">
              <span style="font-size:1.7rem;filter:drop-shadow(0 2px 6px rgba(0,0,0,.5))">🏨</span>
              <div>
                <div style="color:white;font-weight:800;font-size:.95rem;text-shadow:0 1px 5px rgba(0,0,0,.6)">Booking.com</div>
                <div style="color:rgba(255,255,255,.82);font-size:.7rem;margin-top:1px">Dès ~{prix_nuit}€/nuit · Annulation gratuite</div>
              </div>
              <div style="margin-left:auto;background:white;color:#003d96;font-size:.75rem;font-weight:800;padding:6px 12px;border-radius:20px;white-space:nowrap">Voir →</div>
            </div>
          </div>
        </a>

        <a href="{expedia_url}" target="_blank" rel="noopener sponsored"
           style="display:block;text-decoration:none;overflow:hidden;position:relative;border-top:2px solid white"
           onmouseover="this.querySelector('img').style.transform='scale(1.05)'"
           onmouseout="this.querySelector('img').style.transform='scale(1)'">
          <div style="position:relative;overflow:hidden;height:130px">
            <img src="../img/chalet-expedia.jpg" alt="Réserver sur Expedia" loading="lazy"
                 style="width:100%;height:100%;object-fit:cover;display:block;transition:transform .5s ease"
                 onerror="this.src='https://images.unsplash.com/photo-1520250497591-112f2f40a3f4?w=600&q=80'">
            <div style="position:absolute;inset:0;background:linear-gradient(to right,rgba(140,95,0,.85) 0%,rgba(140,95,0,.4) 55%,transparent 100%);display:flex;align-items:center;padding:0 18px;gap:12px">
              <span style="font-size:1.7rem;filter:drop-shadow(0 2px 6px rgba(0,0,0,.5))">✈️</span>
              <div>
                <div style="color:white;font-weight:800;font-size:.95rem;text-shadow:0 1px 5px rgba(0,0,0,.6)">Expedia</div>
                <div style="color:rgba(255,255,255,.82);font-size:.7rem;margin-top:1px">Vol + Hôtel · Packs ski</div>
              </div>
              <div style="margin-left:auto;background:#ffcc00;color:#1a2060;font-size:.75rem;font-weight:800;padding:6px 12px;border-radius:20px;white-space:nowrap">Réserver →</div>
            </div>
          </div>
        </a>

        <div style="text-align:center;font-size:.62rem;color:var(--text-light);padding:7px 0;background:#faf9f7">Liens affiliés — prix identiques pour vous</div>
      </div>

      <!-- EXPLORER -->
      <div class="section" style="margin-bottom:0">
        <div class="section-title">Explorer</div>
        <a href="../recherche.html" class="related-link">📍 Autres stations {s['massif']} <span>→</span></a>
        <a href="../comparateur.html" class="related-link">⚖️ Comparer des stations <span>→</span></a>
        <a href="../enneigement.html" class="related-link">❄️ Enneigement en direct <span>→</span></a>
        <a href="../hebergement.html" class="related-link">🏨 Rechercher un hébergement <span>→</span></a>
      </div>

    </div>
  </div>

</div>

<!-- BOTTOM SHEET INTERSTITIEL -->
<div id="officialOverlay" onclick="hideOfficialSheet()" style="display:none;position:fixed;inset:0;background:rgba(0,0,0,.55);z-index:900;backdrop-filter:blur(4px)"></div>
<div id="officialSheet" style="display:none;position:fixed;bottom:0;left:0;right:0;z-index:901;background:#f5f1ec;border-radius:26px 26px 0 0;padding:0 0 36px;box-shadow:0 -12px 50px rgba(0,0,0,.3);transform:translateY(100%);transition:transform .38s cubic-bezier(.32,.72,0,1);max-height:92vh;overflow-y:auto">

  <!-- Poignée -->
  <div style="padding:14px 0 0;display:flex;justify-content:center">
    <div style="width:44px;height:5px;background:#ddd;border-radius:3px"></div>
  </div>

  <!-- Header -->
  <div style="padding:18px 24px 14px;text-align:center">
    <div style="font-size:1.7rem;font-weight:900;color:#2a1f14;margin-bottom:6px">🏔️ Hop, une seconde !</div>
    <p style="font-size:1.05rem;font-weight:700;color:#2a1f14;margin-bottom:8px">T'as pensé à dormir où <span style="color:#1a5a8a">{nom_a}</span> ?</p>
    <p style="font-size:.9rem;color:#5c4a35;line-height:1.7">Les hébergements {nom_a} partent vite en haute saison — surtout pendant les vacances scolaires.<br>Deux clics maintenant, et t'éviteras de dormir dans ta voiture. 🚗❄️</p>
  </div>

  <!-- Cards hébergement -->
  <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;padding:0 20px 16px">

    <!-- Booking -->
    <a href="{booking_url}" target="_blank" rel="noopener sponsored" onclick="hideOfficialSheet()" style="text-decoration:none;border-radius:16px;overflow:hidden;box-shadow:0 4px 20px rgba(0,0,0,.15);display:block">
      <div style="position:relative;height:120px;overflow:hidden">
        <img src="../img/chalet-booking.jpg" alt="Chalet ski Booking" onerror="this.src='https://images.unsplash.com/photo-1502784444187-359ac186c5bb?w=400&q=80'" style="width:100%;height:100%;object-fit:cover">
        <div style="position:absolute;inset:0;background:linear-gradient(to top,rgba(0,35,128,.9) 0%,rgba(0,35,128,.3) 60%,transparent 100%)"></div>
        <div style="position:absolute;bottom:10px;left:12px;right:8px">
          <div style="color:white;font-weight:900;font-size:1rem">🏨 Booking</div>
          <div style="color:rgba(255,255,255,.85);font-size:.72rem;font-weight:600">Dès ~{prix_nuit}€/nuit</div>
        </div>
      </div>
      <div style="background:#003580;padding:11px 12px;text-align:center">
        <span style="color:white;font-weight:800;font-size:.88rem">Voir les offres →</span>
      </div>
    </a>

    <!-- Expedia -->
    <a href="{expedia_url}" target="_blank" rel="noopener sponsored" onclick="hideOfficialSheet()" style="text-decoration:none;border-radius:16px;overflow:hidden;box-shadow:0 4px 20px rgba(0,0,0,.15);display:block">
      <div style="position:relative;height:120px;overflow:hidden">
        <img src="../img/chalet-expedia.jpg" alt="Chalet montagne Expedia" onerror="this.src='https://images.unsplash.com/photo-1520250497591-112f2f40a3f4?w=400&q=80'" style="width:100%;height:100%;object-fit:cover">
        <div style="position:absolute;inset:0;background:linear-gradient(to top,rgba(0,35,100,.85) 0%,rgba(0,0,0,.2) 60%,transparent 100%)"></div>
        <div style="position:absolute;bottom:10px;left:12px;right:8px">
          <div style="color:white;font-weight:900;font-size:1rem">✈️ Expedia</div>
          <div style="color:rgba(255,255,255,.85);font-size:.72rem;font-weight:600">Comparer les prix</div>
        </div>
      </div>
      <div style="background:#ffcc00;padding:11px 12px;text-align:center">
        <span style="color:#003580;font-weight:800;font-size:.88rem">Réserver →</span>
      </div>
    </a>

  </div>

  <!-- Lien site officiel -->
  <div style="text-align:center;padding:0 24px">
    <a href="{official_url}" target="_blank" rel="noopener" onclick="hideOfficialSheet()" style="display:inline-block;font-size:.88rem;color:#5c4a35;font-weight:600;text-decoration:underline;padding:8px 16px">
      Non merci — {off_skip} {nom_de} →
    </a>
  </div>

</div>

<!-- BARRE MOBILE FIXE -->
<div class="mobile-bar">
  <button onclick="showOfficialSheet()" class="mobile-bar-btn mobile-bar-official">
    <img src="{photo}" alt="" loading="lazy">
    <span class="mobile-bar-btn-overlay">{off_mobile}</span>
  </button>
  <a href="{booking_url}" target="_blank" rel="noopener sponsored" class="mobile-bar-btn mobile-bar-booking">
    <img src="../img/chalet-booking.jpg" alt="" loading="lazy" onerror="this.src='https://images.unsplash.com/photo-1502784444187-359ac186c5bb?w=400&q=80'">
    <span class="mobile-bar-btn-overlay">🏨 Réserver</span>
  </a>
</div>

<script>
function showOfficialSheet(){{
  document.getElementById('officialOverlay').style.display='block';
  var s = document.getElementById('officialSheet');
  s.style.display='block';
  requestAnimationFrame(function(){{
    requestAnimationFrame(function(){{
      s.style.transform='translateY(0)';
    }});
  }});
  document.body.style.overflow='hidden';
}}
function hideOfficialSheet(){{
  var s = document.getElementById('officialSheet');
  s.style.transform='translateY(100%)';
  document.getElementById('officialOverlay').style.display='none';
  document.body.style.overflow='';
  setTimeout(function(){{ s.style.display='none'; }}, 380);
}}
</script>

<footer class="footer">
  <strong>SnowFinder</strong> — Le guide complet des stations de ski en Europe<br>
  <a href="../index.html">Accueil</a> · <a href="../recherche.html">Recherche</a> · <a href="../comparateur.html">Comparateur</a> · <a href="../toutes-les-stations.html">Toutes les stations</a> · <a href="../mentions-legales.html">Mentions légales</a><br>
  <span style="font-size:.7rem;opacity:.7">Données indicatives · Forfaits haute saison adulte · À vérifier sur le site officiel de chaque station</span>
</footer>

<!-- LIGHTBOX GALERIE -->
{plan_viewer_html}
<div class="lightbox" id="lightbox" onclick="if(event.target===this)closeLightbox()">
  <button class="lightbox-close" onclick="closeLightbox()" aria-label="Fermer">✕</button>
  <button class="lightbox-nav lightbox-prev" onclick="lightboxPrev()" aria-label="Précédente">‹</button>
  <img class="lightbox-img" id="lightboxImg" src="" alt="">
  <button class="lightbox-nav lightbox-next" onclick="lightboxNext()" aria-label="Suivante">›</button>
  <div class="lightbox-count" id="lightboxCount"></div>
</div>
<script>
var GALLERY_URLS = {gallery_urls_js};
var lbIdx = 0;
function openLightbox(i){{
  if(!GALLERY_URLS.length) return;
  lbIdx = i;
  document.getElementById('lightboxImg').src = GALLERY_URLS[lbIdx];
  document.getElementById('lightboxCount').textContent = (lbIdx+1)+' / '+GALLERY_URLS.length;
  document.getElementById('lightbox').classList.add('open');
  document.body.style.overflow = 'hidden';
}}
function closeLightbox(){{
  document.getElementById('lightbox').classList.remove('open');
  document.body.style.overflow = '';
}}
function lightboxPrev(){{
  if(!GALLERY_URLS.length) return;
  lbIdx = (lbIdx - 1 + GALLERY_URLS.length) % GALLERY_URLS.length;
  document.getElementById('lightboxImg').src = GALLERY_URLS[lbIdx];
  document.getElementById('lightboxCount').textContent = (lbIdx+1)+' / '+GALLERY_URLS.length;
}}
function lightboxNext(){{
  if(!GALLERY_URLS.length) return;
  lbIdx = (lbIdx + 1) % GALLERY_URLS.length;
  document.getElementById('lightboxImg').src = GALLERY_URLS[lbIdx];
  document.getElementById('lightboxCount').textContent = (lbIdx+1)+' / '+GALLERY_URLS.length;
}}
document.addEventListener('keydown', function(e){{
  if(!document.getElementById('lightbox').classList.contains('open')) return;
  if(e.key==='Escape') closeLightbox();
  else if(e.key==='ArrowLeft') lightboxPrev();
  else if(e.key==='ArrowRight') lightboxNext();
}});
</script>

<nav class="sf-bottomnav">
  <a href="../recherche.html" class="sf-bn-item" title="Trouver ma station">🔍</a>
  <a href="../enneigement.html" class="sf-bn-item" title="Météo & enneigement">❄️</a>
  <a href="../index.html" class="sf-bn-item sf-bn-home" title="Accueil"><span class="sf-bn-home-circle">🏡</span></a>
  <a href="../tinder.html" class="sf-bn-item" title="Tinder du ski">💕</a>
  <a href="../hebergement.html" class="sf-bn-item" title="Hébergement">🛏️</a>
</nav>

</body>
</html>"""

def build_dm_analyse(d, membres):
    """Section « Notre analyse » d'une page de domaine : texte et questions/réponses calculés
    UNIQUEMENT à partir des chiffres du domaine (aucun fait inventé), pour étoffer la page."""
    def eur(x):
        return f"{x:g}".replace(".", ",")
    km = d.get("km_total") or 0
    forfait = d.get("forfait_domaine") or 0
    alt_min, alt_max = d.get("alt_min") or 0, d.get("alt_max") or 0
    deniv = alt_max - alt_min
    nb = len(d.get("stations", []))
    nom = d["name"]
    para = []
    if nom.startswith("Les "):
        de_nom = "des " + nom[4:]
    elif nom.startswith("Le "):
        de_nom = "du " + nom[3:]
    elif nom.startswith("La "):
        de_nom = "de la " + nom[3:]
    elif nom[:2] in ("L'", "L\u2019"):
        de_nom = "de l\u2019" + nom[2:]
    elif nom[:1] in "AEIOUYÀÂÄÉÈÊËÎÏÔÖÛÜ":
        de_nom = "d\u2019" + nom
    else:
        de_nom = "de " + nom

    # Profil de pistes
    P = d.get("pistes")
    niveau = ""
    if P and sum(P.values()) > 0:
        tot = sum(P.values())
        pc = {k: round(P.get(k, 0) / tot * 100) for k in ("v", "b", "r", "n")}
        facile = pc["v"] + pc["b"]
        dur = pc["r"] + pc["n"]
        if facile >= 55:
            niveau = "débutants, familles et skieurs qui veulent progresser tranquillement"
            lecture = "le domaine est surtout fait de pistes faciles"
        elif dur >= 45:
            niveau = "skieurs confirmés qui cherchent du relief et des pistes exigeantes"
            lecture = "la part de pistes rouges et noires est élevée"
        else:
            niveau = "tous les niveaux, avec de quoi progresser comme de quoi se challenger"
            lecture = "la répartition des pistes est équilibrée"
        para.append(
            f"Sur {nom}, les pistes se répartissent ainsi : {pc['v']} % de vertes, {pc['b']} % de bleues, "
            f"{pc['r']} % de rouges et {pc['n']} % de noires. Autrement dit, {lecture} : "
            f"il convient surtout aux {niveau}."
        )

    # Taille, altitude, dénivelé
    if km and alt_max:
        if alt_max >= 2500:
            neige = f"Culminant à {alt_max} m, il profite d'une altitude plutôt favorable à l'enneigement en cœur d'hiver."
        elif alt_max >= 1900:
            neige = "Avec un sommet à cette altitude, l'enneigement dépend davantage de la saison, surtout dans les villages du bas."
        else:
            neige = "Domaine de moyenne montagne : l'enneigement est plus aléatoire, il vaut mieux viser le cœur de l'hiver et vérifier les conditions avant de partir."
        para.append(
            f"{nom} totalise {km} km de pistes entre {alt_min} et {alt_max} m, soit {deniv} m de dénivelé"
            + (f" et {d['remontees_total']} remontées mécaniques" if d.get("remontees_total") else "")
            + f". {neige}"
        )

    # Budget
    if forfait and km:
        cout_km = forfait / km
        autres = [x for x in DOMAINES.values() if x.get("forfait_domaine") and x.get("km_total")]
        moy = sum(x["forfait_domaine"] / x["km_total"] for x in autres) / len(autres) if autres else None
        phrase = (f"Le forfait journée donnant accès à tout le domaine est affiché à {eur(forfait)} €, "
                  f"soit environ {eur(round(cout_km, 2))} € par kilomètre de piste.")
        if moy:
            if cout_km < moy * 0.85:
                phrase += " C'est moins cher que la moyenne des domaines référencés sur SnowFinder, à surface skiable comparable."
            elif cout_km > moy * 1.15:
                phrase += " C'est plus cher que la moyenne des domaines référencés sur SnowFinder, ce qui se paie en confort et en renommée."
            else:
                phrase += " C'est proche de la moyenne des domaines référencés sur SnowFinder."
        para.append(phrase)

    # Où loger
    conseils = []
    if membres:
        moins_cher = min(membres, key=lambda x: x["forfait"])
        mieux = max(membres, key=lambda x: x["score"])
        haut = max(membres, key=lambda x: d.get("alt_village", {}).get(x["name"], x["alt_min"]))
        av = d.get("alt_village", {}).get(haut["name"], haut["alt_min"])
        conseils.append(f"Pour le meilleur rapport qualité-prix, regardez {moins_cher['name']} (forfait local à {moins_cher['forfait']} €).")
        conseils.append(f"{mieux['name']} est la station la mieux notée du domaine ({mieux['score']:.1f}/5).")
        conseils.append(f"Pour loger le plus haut en altitude, {haut['name']} est le village le plus élevé du domaine ({av} m).")
    if d.get("conditionnel"):
        conseils.append("La liaison entre certaines stations dépend de l'enneigement : vérifiez son ouverture avant de réserver.")
    if len(d.get("pays", [])) > 1:
        conseils.append("Le domaine est transfrontalier : emportez une pièce d'identité et vérifiez la monnaie des restaurants d'altitude.")

    html = ['<div class="dm-section">', '  <div class="dm-section-title">Notre analyse</div>', '  <div class="dm-card">']
    for t in para:
        html.append(f"    <p class=\"dm-analyse-p\">{t}</p>")
    if conseils:
        html.append('    <h3 class="dm-analyse-h">Où loger et que choisir ?</h3>')
        html.append("    <ul class=\"dm-analyse-ul\">" + "".join(f"<li>{c}</li>" for c in conseils) + "</ul>")
    # Questions fréquentes (réponses tirées des mêmes chiffres)
    qa = []
    if forfait:
        qa.append((f"Combien coûte le forfait pour skier sur l'ensemble du domaine {de_nom} ?",
                   f"Le forfait journée donnant accès à tout le domaine est affiché à {eur(forfait)} € ; les tarifs varient selon la saison et la durée, vérifiez-les auprès de la station."))
    if km:
        qa.append((f"Quelle est la taille du domaine {de_nom} ?",
                   f"{km} km de pistes" + (f" répartis sur {nb} stations" if nb > 1 else "") + f", entre {alt_min} et {alt_max} m d'altitude."))
    if niveau:
        qa.append((f"{nom} convient-il aux débutants ?",
                   f"Il convient surtout aux {niveau}."))
    if qa:
        html.append('    <h3 class="dm-analyse-h">Questions fréquentes</h3>')
        for q, a in qa:
            html.append(f'    <details class="dm-faq"><summary>{q}</summary><p>{a}</p></details>')
    html += ["  </div>", "</div>"]
    html.append("<style>.dm-analyse-p{font-size:.92rem;line-height:1.75;color:#5c4a35;margin:0 0 12px}.dm-analyse-h{font-size:1rem;margin:16px 0 8px;color:#2a1f14}.dm-analyse-ul{margin:0 0 8px 20px;font-size:.9rem;line-height:1.7;color:#5c4a35}.dm-faq{border-top:1px solid #eddcbf;padding:10px 0;font-size:.9rem;color:#5c4a35}.dm-faq summary{cursor:pointer;font-weight:600;color:#2a1f14}.dm-faq p{margin:8px 0 0;line-height:1.7}</style>")
    return "\n".join(html)


def render_domaine_page(slug, d):
    canonical = f"https://snowfinder.fr/domaines/{slug}.html"
    pays_txt = " · ".join(d["pays"])

    # ── Photos du domaine : cascade domaine dédié -> stations membres -> placeholder ──
    dm_carousel_sources, dm_photo_source = get_domaine_photos_smart(slug, d)
    plan_src, plan_credit = get_plan_domaine(slug, d)
    _plan_alt = f"Plan des pistes {d['name'].replace(chr(34), '').replace(chr(39), chr(8217))}"
    plan_section_html = (f'<div class="dm-section" id="plan-des-pistes"><div class="dm-section-title">Plan des pistes</div><div class="dm-card">{render_plan_figure(plan_src, _plan_alt, plan_credit)}</div></div>' if plan_src else '')
    plan_viewer_html = PLAN_VIEWER_HTML if plan_src else ''
    dm_hero_illu_note = '<div class="hero-illu-note">Photo d\'illustration</div>' if dm_photo_source == 'placeholder' else ''
    dm_carousel_slides_html = "\n".join(
        f'  <img class="hero-slide{" active" if i==0 else ""}" data-idx="{i}" src="{p}" alt="{d["name"]} photo {i+1}" loading="{("eager" if i==0 else "lazy")}">'
        for i, p in enumerate(dm_carousel_sources)
    )
    dm_carousel_urls_js = "[" + ",".join(f'"{p}"' for p in dm_carousel_sources) + "]"
    if len(dm_carousel_sources) > 1:
        dm_carousel_dots_html = "\n".join(
            f'    <button class="hero-dot{" active" if i==0 else ""}" data-idx="{i}" onclick="dmHeroGoTo({i})" aria-label="Photo {i+1}"></button>'
            for i in range(len(dm_carousel_sources))
        )
        dm_carousel_nav_html = f'''<button class="hero-nav hero-prev" onclick="dmHeroPrev()" aria-label="Précédente">‹</button>
<button class="hero-nav hero-next" onclick="dmHeroNext()" aria-label="Suivante">›</button>
<div class="hero-dots">
{dm_carousel_dots_html}
</div>'''
    else:
        dm_carousel_nav_html = ''

    # Classement par taille parmi tous les domaines
    rang = sorted(DOMAINES.values(), key=lambda x: -x['km_total']).index(d) + 1
    rang_txt = ("Top 3 des plus grands domaines référencés" if rang <= 3
                else f"{rang}e plus grand domaine référencé")

    # Stations membres présentes dans DATA
    membres = [x for x in DATA if x['name'] in d['stations']]
    membres.sort(key=lambda x: -(d.get('km_propre', {}).get(x['name']) or 0))

    transfrontalier_badge = (
        f'<div class="dm-flag">🌍 Domaine transfrontalier — {pays_txt}</div>'
        if len(d["pays"]) > 1 else ''
    )
    conditionnel_html = (
        '<div class="dm-warn">⚠️ La liaison entre les stations de ce domaine n\'est ouverte que lorsque '
        'l\'enneigement le permet — vérifiez son statut avant de partir.</div>'
        if d.get('conditionnel') else ''
    )
    unifie_html = (
        '<div class="dm-note">ℹ️ Les stations de ce domaine partagent le même domaine skiable : '
        'les kilomètres de pistes ne sont pas répartis village par village.</div>'
        if d.get('unifie') and len(d['stations']) > 1 else ''
    )

    # ── Aperçu du domaine skiable : cercles + tuiles chiffrées (même identité que les fiches station) ──
    P = d.get('pistes')
    if P and sum(P.values()) > 0:
        tot = sum(P.values())
        circle_items = []
        for key, lbl, col in (("v","Vertes","#2ea84e"),("b","Bleues","#3a7db8"),
                              ("r","Rouges","#cc2200"),("n","Noires","#222")):
            pc = round(P[key] / tot * 100)
            circle_items.append(f'''<div class="piste-circle-item">
      <div class="piste-circle" style="background:{col}"></div>
      <div class="piste-circle-val"><b>{'—' if d.get('pistes_pct') else P[key]}</b></div>
      <div class="piste-circle-pct">{pc}%</div>
      <div class="piste-circle-lbl">{lbl}</div>
    </div>''')
        circles_html = f'<div class="piste-circles">{"".join(circle_items)}</div>'
        pistes_tile = f'''<div class="icon-stat-tile">
      <span class="icon-stat-ico">🎿</span>
      <div class="icon-stat-val">{'—' if d.get('pistes_pct') else tot}</div>
      <div class="icon-stat-lbl">Nombre de pistes</div>
    </div>'''
    else:
        circles_html = ''
        pistes_tile = ''
    apercu_html = f'''<div class="dm-section">
  <div class="dm-section-title">Aperçu du domaine skiable</div>
  <div class="dm-card">
    {circles_html}
    <div class="icon-stat-grid">
      {pistes_tile}
      <div class="icon-stat-tile">
        <span class="icon-stat-ico">⛰️</span>
        <div class="icon-stat-val">{d['km_total']} km</div>
        <div class="icon-stat-lbl">Pistes skiables</div>
      </div>
      <div class="icon-stat-tile">
        <span class="icon-stat-ico">🏘️</span>
        <div class="icon-stat-val">{d['alt_min']}m</div>
        <div class="icon-stat-lbl">Altitude mini</div>
      </div>
      <div class="icon-stat-tile">
        <span class="icon-stat-ico">🗻</span>
        <div class="icon-stat-val">{d['alt_max']}m</div>
        <div class="icon-stat-lbl">Altitude maxi</div>
      </div>
      <div class="icon-stat-tile">
        <span class="icon-stat-ico">🚡</span>
        <div class="icon-stat-val">{d['remontees_total']}</div>
        <div class="icon-stat-lbl">Remontées</div>
      </div>
      <div class="icon-stat-tile">
        <span class="icon-stat-ico">💶</span>
        <div class="icon-stat-val">{d['forfait_domaine']}€</div>
        <div class="icon-stat-lbl">Forfait domaine/j</div>
      </div>
    </div>
  </div>
</div>'''

    # ── Chiffres clés dérivés ──
    faits = []
    if membres:
        moins_cher = min(membres, key=lambda x: x['forfait'])
        faits.append(("💶", f"{moins_cher['forfait']}€", f"Forfait le moins cher — {moins_cher['name']}"))
        plus_haut = max(membres, key=lambda x: d.get('alt_village', {}).get(x['name'], x['alt_min']))
        av = d.get('alt_village', {}).get(plus_haut['name'], plus_haut['alt_min'])
        faits.append(("🏔️", f"{av}m", f"Village le plus haut — {plus_haut['name']}"))
        mieux_note = max(membres, key=lambda x: x['score'])
        faits.append(("⭐", f"{mieux_note['score']:.1f}/5", f"Mieux notée — {mieux_note['name']}"))
    faits.append(("📏", f"{d['alt_max'] - d['alt_min']}m", "Dénivelé total du domaine"))
    faits_html = "".join(
        f'<div class="dm-fait"><span class="dm-fait-ico">{i}</span>'
        f'<span class="dm-fait-val">{v}</span><span class="dm-fait-lbl">{l}</span></div>'
        for i, v, l in faits
    )

    # ── Tableau comparatif des stations ──
    rows = []
    for st in membres:
        km_p = d.get('km_propre', {}).get(st['name'])
        km_txt = f"{km_p} km" if km_p else ("accès par remontée" if is_sans_pistes(st) else ("partagé" if d.get('unifie') else "—"))
        av = d.get('alt_village', {}).get(st['name'], st['alt_min'])
        tags = "".join(f'<span class="dm-tag">{AMB.get(a, a)}</span>' for a in st.get('amb', [])[:3])
        rows.append(f'''<tr onclick="location.href='../stations/{slugify(st['name'])}.html'">
      <td class="dm-t-name">{st['name']}</td>
      <td>{av}m</td><td>{km_txt}</td><td>{st['forfait']}€</td>
      <td>⭐{st['score']:.1f}</td>
      <td class="dm-t-tags">{tags}</td>
      <td class="dm-t-go">→</td>
    </tr>''')
    tableau_html = f'''<div class="dm-section">
  <div class="dm-section-title">Les {len(d['stations'])} stations du domaine</div>
  <div class="dm-card dm-table-wrap">
    <table class="dm-table">
      <thead><tr><th>Station</th><th>Village</th><th>Pistes</th><th>Forfait</th><th>Note</th><th>Ambiance</th><th></th></tr></thead>
      <tbody>{"".join(rows)}</tbody>
    </table>
  </div>
</div>'''

    # ── Réconciliation des km : domaine complet vs stations référencées ──
    _kp = [d.get('km_propre', {}).get(st['name']) for st in membres]
    _kp = [x for x in _kp if x]
    _somme = sum(_kp)
    km_mode = 'ok'
    km_note_html = ''
    if not d.get('unifie') and len(_kp) >= 2:
        _tot = d['km_total']
        if d.get('km_note'):
            km_mode = 'recoupe'
            km_note_html = f'<div class="dm-km-note">ℹ️ {d["km_note"]}</div>'
        elif abs(_somme - _tot) <= 3:
            km_mode = 'ok'
        elif _somme < _tot and d.get('autres_secteurs'):
            km_mode = 'reste'
            km_note_html = (f'<div class="dm-km-note">ℹ️ Total du domaine : <b>{_tot:g} km</b> = '
                            f'{_somme:g} km sur les {len(_kp)} stations référencées ci-dessus + '
                            f'{_tot - _somme:g} km sur d\'autres secteurs ({d["autres_secteurs"]}), '
                            f'pas encore référencés sur SnowFinder.</div>')
        else:
            km_mode = 'recoupe'
            km_note_html = (f'<div class="dm-km-note">ℹ️ Les km affichés par station incluent des secteurs '
                            f'communs à plusieurs stations : ils ne s\'additionnent pas. '
                            f'Le domaine complet fait <b>{_tot:g} km</b>.</div>')
    # ── Cartes stations (visuel) — avec photo, et favoris/comparateur en un clic ──
    cards = []
    for st in membres:
        km_p = d.get('km_propre', {}).get(st['name'])
        km_line = (f"🎿 {km_p} km propres" if km_mode in ('ok','reste') else f"🎿 {km_p} km de secteur (partagés)") if km_p else ("🚡 pas de pistes, accès par remontée" if is_sans_pistes(st) else "🎿 domaine partagé")
        av = d.get('alt_village', {}).get(st['name'], st['alt_min'])
        st_photos = get_station_photos(st['name'])
        st_photo = st_photos[0] if st_photos else pick_placeholder(st['name'], massif=st.get('massif'), w=700)
        cards.append(f'''<a href="../stations/{slugify(st['name'])}.html" class="dm-station-card">
      <div class="dm-sc-photo" style="background-image:url('{st_photo}')">
        <div class="dm-sc-overlay"></div>
        <button type="button" class="dm-sc-fav" data-sid="{st['id']}" aria-label="Ajouter aux favoris">☆</button>
        <button type="button" class="dm-sc-cmp" data-sid="{st['id']}" aria-label="Ajouter au comparateur">⚖️</button>
        <div class="dm-sc-name">{st['name']}</div>
      </div>
      <div class="dm-station-body">
        <div class="dm-station-meta">🏘 {av}m · ⛰ {st['alt_max']}m · 💶 {st['forfait']}€</div>
        <div class="dm-station-km">{km_line}</div>
        <div class="dm-station-cta">Voir la fiche →</div>
      </div>
    </a>''')
    stations_html = "\n".join(cards)

    # ── Autres domaines du même massif — avec photo, et favoris/comparateur en un clic ──
    autres = [(s2, d2) for s2, d2 in DOMAINES.items()
              if d2['massif'] == d['massif'] and s2 != slug]
    autres_html = ''
    if autres:
        other_cards = []
        for s2, d2 in sorted(autres, key=lambda x: -x[1]['km_total'])[:6]:
            o_photos, _o_src = get_domaine_photos_smart(s2, d2)
            o_photo = o_photos[0]
            other_cards.append(f'''<a href="{s2}.html" class="dm-other">
      <div class="dm-other-photo" style="background-image:url('{o_photo}')">
        <div class="dm-other-overlay"></div>
        <button type="button" class="dm-other-fav" data-dslug="{s2}" aria-label="Ajouter aux favoris">☆</button>
        <button type="button" class="dm-other-cmp" data-dslug="{s2}" aria-label="Ajouter au comparateur">⚖️</button>
        <div class="dm-other-name">{d2["name"]}</div>
      </div>
      <div class="dm-other-foot"><span>{d2["km_total"]} km</span></div>
    </a>''')
        links = "\n".join(other_cards)
        autres_html = f'''<div class="dm-section">
  <div class="dm-section-title">Autres domaines — {d['massif']}</div>
  <div class="dm-other-grid">{links}</div>
</div>'''

    analyse_html = build_dm_analyse(d, membres)

    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no">
<title>{d['name']} — Domaine skiable {d['km_total']} km, {len(d['stations'])} stations | SnowFinder</title>
<meta name="description" content="{d['name']} : {d['km_total']} km de pistes reliées, {len(d['stations'])} stations ({', '.join(d['stations'][:4])}...). Forfait {d['forfait_domaine']}€/jour, altitude {d['alt_min']}-{d['alt_max']}m.">
<link rel="canonical" href="{canonical}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="SnowFinder">
<meta property="og:url" content="{canonical}">
<meta property="og:title" content="{d['name']} — {d['km_total']} km reliés">
<meta property="og:description" content="{d['km_total']} km · {d['remontees_total']} remontées · {d['forfait_domaine']}€/j · {len(d['stations'])} stations reliées">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800;900&family=DM+Serif+Display&display=swap" rel="stylesheet">
<script type="application/ld+json">
{{"@context":"https://schema.org","@type":"SkiResort","name":"{d['name']}","url":"{canonical}",
"description":"{d['desc']}","containedInPlace":{{"@type":"Place","name":"{d['massif']}"}}}}
</script>
<style>
  :root{{--wood-pale:#f7efe2;--wood-light:#eddcbf;--wood:#c49a6c;--wood-dark:#8b5e3c;--blue:#5b9fd4;--blue-light:#e8f3fb;--blue-mid:#3a7db8;--blue-dark:#1a5a8a;--text:#2a1f14;--text-mid:#5c4a35;--text-light:#8a7060;--navy:#1a5a8a;--border:#e8d8c4;--bg:#f5f1ec}}
  *{{box-sizing:border-box;margin:0;padding:0}}
  html,body{{touch-action:pan-x pan-y;overflow-x:hidden;max-width:100%}}
  body{{font-family:"DM Sans",sans-serif;color:var(--text);background:linear-gradient(135deg,#e8f3fb 0%,#d0e7f5 50%,#e8f3fb 100%);background-attachment:fixed;min-height:100vh;padding-top:58px;padding-bottom:76px}}
  a{{color:inherit}}
  /* BARRE DU HAUT — identique aux fiches station */
  .sf-topbar{{position:fixed;top:0;left:0;right:0;height:58px;background:rgba(255,255,255,.96);backdrop-filter:blur(6px);border-bottom:2px solid var(--wood-light);display:flex;align-items:center;justify-content:space-between;padding:0 14px;z-index:600;transition:transform .28s ease;overflow:visible}}
  .sf-topbar.sf-hide{{transform:translateY(-100%)}}
  .sf-topbar-logo{{display:flex;align-items:center;gap:7px;text-decoration:none;flex-shrink:0}}
  .sf-topbar-logo img{{width:42px;height:42px;border-radius:10px;object-fit:contain;box-shadow:0 4px 12px rgba(0,0,0,.18);background:white;flex-shrink:0}}
  .sf-topbar-logo span{{font-family:"DM Serif Display",serif;font-size:1.02rem;color:var(--blue-dark);white-space:nowrap}}
  .sf-topbar-app{{display:flex;align-items:center;gap:5px;background:linear-gradient(135deg,var(--blue-light),#eaf4ff);border:1px solid var(--blue-mid);border-radius:16px;padding:5px 12px;font-size:.72rem;font-weight:700;color:var(--blue-dark);text-decoration:none;white-space:nowrap;box-shadow:0 2px 8px rgba(58,125,184,.18)}}
  .sf-topbar-fav{{display:flex;align-items:center;gap:4px;text-decoration:none;color:var(--blue-dark);font-weight:700;font-size:.85rem;flex-shrink:0;padding:5px 9px;border-radius:16px}}
  @media(max-width:480px){{.sf-topbar-logo span{{display:none}}.sf-topbar-app{{font-size:.68rem;padding:5px 9px}}}}
  .dm-wrap{{max-width:980px;margin:0 auto}}
  {PLAN_CSS if plan_src else ''}
  @media(min-width:1200px){{.dm-wrap{{max-width:1180px}}}}
  .dm-hero{{position:relative;overflow:hidden;height:clamp(300px,46vh,480px);display:flex;align-items:flex-end;color:white}}
  /* CARROUSEL HERO (photos du domaine) — identique au hero des fiches stations */
  .hero-slides{{position:absolute;inset:0;width:100%;height:100%;z-index:0}}
  .hero-slide{{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;display:block;opacity:0;transition:opacity .45s ease-in-out}}
  .hero-slide.active{{opacity:1}}
  .dm-hero-overlay{{position:absolute;inset:0;z-index:1;background:linear-gradient(to top,rgba(0,0,0,.88) 0%,rgba(0,0,0,.3) 45%,rgba(0,0,0,.05) 100%)}}
  .dm-hero-content{{position:relative;z-index:2;padding:28px 28px 32px;text-align:left;width:100%}}
  .hero-nav{{position:absolute;top:50%;transform:translateY(-50%);width:38px;height:38px;border-radius:50%;background:rgba(255,255,255,.18);border:none;color:white;font-size:1.5rem;cursor:pointer;z-index:6;display:flex;align-items:center;justify-content:center;backdrop-filter:blur(6px);transition:background .15s;line-height:1;padding-bottom:3px}}
  .hero-nav:hover{{background:rgba(255,255,255,.32)}}
  .hero-prev{{left:12px}}
  .hero-next{{right:12px}}
  .hero-dots{{position:absolute;bottom:14px;left:50%;transform:translateX(-50%);z-index:6;display:flex;gap:7px;background:rgba(0,0,0,.32);padding:6px 12px;border-radius:20px;backdrop-filter:blur(6px)}}
  .hero-dot{{width:8px;height:8px;border-radius:50%;background:rgba(255,255,255,.45);border:none;cursor:pointer;padding:0;transition:background .2s,transform .2s}}
  .hero-dot.active{{background:white;transform:scale(1.3)}}
  .dm-hero-massif{{display:inline-block;background:rgba(255,255,255,.16);border:1px solid rgba(255,255,255,.28);border-radius:22px;padding:4px 14px;font-size:.7rem;font-weight:700;color:rgba(255,255,255,.92);text-transform:uppercase;letter-spacing:.08em;margin-bottom:8px;backdrop-filter:blur(8px)}}
  .dm-hero h1{{font-family:"DM Serif Display",serif;font-size:clamp(2rem,6vw,3.2rem);color:white;margin-bottom:6px;line-height:1.05;text-shadow:0 2px 12px rgba(0,0,0,.5)}}
  .dm-km-note{{margin:-4px 0 20px;padding:10px 14px;background:#fff8e6;border:1px solid #f1dfa8;border-radius:12px;font-size:.84rem;line-height:1.45;color:#5b4a1e}}
  .dm-hero-meta{{color:rgba(255,255,255,.75);font-size:.85rem;display:flex;align-items:center;gap:5px;text-shadow:0 1px 8px rgba(0,0,0,.4)}}
  .hero-illu-note{{position:absolute;bottom:8px;right:14px;z-index:6;font-style:italic;font-size:.66rem;color:rgba(255,255,255,.55);text-shadow:0 1px 4px rgba(0,0,0,.6)}}
  .dm-rank{{display:inline-block;margin-top:12px;background:linear-gradient(135deg,#d4a017,#b8860b);color:white;font-weight:700;font-size:.78rem;padding:6px 14px;border-radius:20px;box-shadow:0 2px 8px rgba(0,0,0,.25)}}
  .dm-fav{{position:absolute;top:16px;left:16px;z-index:20;background:rgba(255,255,255,.92);backdrop-filter:blur(8px);
    border:2px solid #ffd451;border-radius:50%;width:46px;height:46px;display:flex;align-items:center;justify-content:center;
    cursor:pointer;font-size:1.35rem;transition:all .2s;box-shadow:0 4px 14px rgba(0,0,0,.25);color:#d49b00}}
  .dm-fav:hover{{background:#fff7d6;border-color:#ffb900;transform:scale(1.08)}}
  .dm-fav.active{{background:rgba(255,255,255,.95);border-color:#ffb900;box-shadow:0 4px 16px rgba(255,180,0,.5)}}
  .dm-compare{{position:absolute;top:16px;left:70px;z-index:20;background:rgba(255,255,255,.92);backdrop-filter:blur(8px);
    border:2px solid #3a7db8;border-radius:50%;width:46px;height:46px;display:flex;align-items:center;justify-content:center;
    cursor:pointer;font-size:1.15rem;transition:all .2s;box-shadow:0 4px 14px rgba(0,0,0,.25);color:#1a5a8a}}
  .dm-compare:hover{{background:#eaf4ff;border-color:#1a5a8a;transform:scale(1.08)}}
  .dm-compare.active{{background:#1a5a8a;border-color:#0d3a6e;box-shadow:0 4px 16px rgba(26,90,138,.5)}}
  .dm-close{{position:absolute;top:18px;right:18px;width:42px;height:42px;border-radius:50%;background:rgba(0,0,0,.5);backdrop-filter:blur(8px);border:1.5px solid rgba(255,255,255,.35);color:white;font-size:1.1rem;display:flex;align-items:center;justify-content:center;text-decoration:none;cursor:pointer;z-index:20;transition:all .15s}}
  .dm-close:hover{{background:rgba(0,0,0,.75);transform:scale(1.08)}}
  .dm-breadcrumb{{padding:14px 20px 0;font-size:.78rem;color:var(--text-mid)}}
  .dm-breadcrumb a{{text-decoration:none;color:#1a5a8a;font-weight:600}}
  .dm-flag,.dm-warn,.dm-note{{margin:14px 20px;padding:11px 16px;border-radius:10px;font-size:.82rem;font-weight:600;line-height:1.5}}
  .dm-flag{{background:var(--blue-light);color:var(--blue-dark)}}
  .dm-warn{{background:#fff4e6;color:#a05a2c}}
  .dm-note{{background:var(--wood-pale);color:var(--text-mid)}}
  .dm-section{{margin:26px 0;padding:0 20px}}
  .dm-section-title{{font-family:"DM Serif Display",serif;font-size:1.15rem;color:var(--text-mid);margin-bottom:14px;padding-bottom:10px;border-bottom:2px solid var(--wood-pale)}}
  .dm-card{{background:white;border-radius:14px;padding:18px 20px;box-shadow:0 2px 10px rgba(0,0,0,.05);border:1px solid var(--wood-light)}}
  .dm-desc{{font-size:.93rem;line-height:1.75;color:var(--text-mid)}}
  .readmore-wrap{{position:relative;max-height:var(--rm-max,100px);overflow:hidden;transition:max-height .35s ease}}
  .readmore-wrap.expanded{{max-height:3000px}}
  .readmore-wrap:not(.expanded)::after{{content:'';position:absolute;bottom:0;left:0;right:0;height:38px;background:linear-gradient(transparent,var(--rm-bg,white))}}
  .readmore-btn{{display:flex;align-items:center;justify-content:center;gap:4px;margin-top:10px;font-size:.78rem;font-weight:800;color:var(--blue-mid);cursor:pointer;padding:6px;user-select:none}}
  .dm-faits{{display:grid;grid-template-columns:repeat(2,1fr);gap:11px}}
  @media(min-width:620px){{.dm-faits{{grid-template-columns:repeat(4,1fr)}}}}
  .dm-fait{{background:white;border-radius:12px;padding:14px 12px;text-align:center;box-shadow:0 2px 8px rgba(0,0,0,.04);border:1px solid var(--wood-light)}}
  .dm-fait-ico{{display:block;font-size:1.3rem}}
  .dm-fait-val{{display:block;font-family:"DM Serif Display",serif;font-size:1.15rem;color:var(--navy);margin:3px 0}}
  .dm-fait-lbl{{display:block;font-size:.66rem;color:var(--text-mid);line-height:1.35}}
  .dm-piste-row{{display:flex;align-items:center;gap:9px;margin-bottom:9px}}
  .dm-piste-row:last-child{{margin-bottom:0}}
  .dm-piste-dot{{width:11px;height:11px;border-radius:50%;flex-shrink:0}}
  .dm-piste-lbl{{flex:0 0 58px;font-size:.83rem;color:var(--text-mid)}}
  .dm-piste-bar{{flex:1;height:8px;background:var(--wood-pale);border-radius:5px;overflow:hidden}}
  .dm-piste-bar i{{display:block;height:100%;border-radius:5px}}
  .dm-piste-n{{flex:0 0 30px;text-align:right;font-weight:800;font-size:.85rem}}

  /* Cercles + tuiles chiffrées — même identité visuelle que les fiches station */
  .piste-circles{{display:grid;grid-template-columns:repeat(4,1fr);gap:6px;margin-bottom:16px}}
  .piste-circle-item{{text-align:center}}
  .piste-circle{{width:30px;height:30px;border-radius:50%;margin:0 auto 6px;box-shadow:0 2px 6px rgba(0,0,0,.14)}}
  .piste-circle-val{{font-family:"DM Serif Display",serif;font-size:.92rem;color:var(--text);line-height:1.2}}
  .piste-circle-val b{{font-size:1.05rem}}
  .piste-circle-pct{{font-size:.66rem;color:var(--text-light);font-weight:600}}
  .piste-circle-lbl{{font-size:.62rem;color:var(--text-mid);font-weight:600;margin-top:3px}}
  .icon-stat-grid{{display:grid;grid-template-columns:repeat(2,1fr);gap:10px;margin-top:2px}}
  @media(min-width:480px){{.icon-stat-grid{{grid-template-columns:repeat(3,1fr)}}}}
  .icon-stat-tile{{background:var(--blue-light);border-radius:11px;padding:12px 8px;text-align:center}}
  .icon-stat-ico{{font-size:1.15rem;display:block;margin-bottom:5px}}
  .icon-stat-val{{font-family:"DM Serif Display",serif;font-size:1.1rem;color:var(--blue-dark);line-height:1}}
  .icon-stat-lbl{{font-size:.65rem;color:var(--text-mid);font-weight:600;margin-top:3px}}
  .dm-reco-grid{{display:grid;grid-template-columns:1fr;gap:11px}}
  @media(min-width:520px){{.dm-reco-grid{{grid-template-columns:repeat(2,1fr)}}}}
  .dm-reco{{display:block;background:white;border-radius:12px;padding:14px 16px;text-decoration:none;box-shadow:0 2px 8px rgba(0,0,0,.05);border:1px solid var(--wood-light);border-left:4px solid var(--blue-dark);transition:transform .15s}}
  .dm-reco:hover{{transform:translateX(3px)}}
  .dm-reco-t{{font-size:.72rem;font-weight:800;text-transform:uppercase;letter-spacing:.05em;color:var(--text-mid)}}
  .dm-reco-n{{font-family:"DM Serif Display",serif;font-size:1.1rem;color:var(--navy);margin:2px 0}}
  .dm-reco-w{{font-size:.76rem;color:var(--text-light)}}
  .dm-table-wrap{{padding:6px 8px;overflow-x:auto}}
  .dm-table{{width:100%;border-collapse:collapse;font-size:.84rem}}
  .dm-table th{{text-align:left;font-size:.66rem;text-transform:uppercase;letter-spacing:.05em;color:var(--text-light);padding:9px 8px;border-bottom:1px solid var(--border)}}
  .dm-table td{{padding:11px 8px;border-bottom:1px solid var(--wood-pale)}}
  .dm-table tr:last-child td{{border-bottom:none}}
  .dm-table tbody tr{{cursor:pointer;transition:background .12s}}
  .dm-table tbody tr:hover{{background:var(--wood-pale)}}
  .dm-t-name{{font-weight:800;color:var(--text)}}
  .dm-t-go{{color:var(--navy);font-weight:800;text-align:right}}
  .dm-t-tags{{white-space:nowrap}}
  .dm-tag{{display:inline-block;background:var(--wood-pale);color:var(--text-mid);border-radius:20px;padding:3px 9px;font-size:.68rem;font-weight:700;margin-right:4px}}
  .dm-stations-grid{{display:grid;grid-template-columns:1fr;gap:12px}}
  @media(min-width:460px){{.dm-stations-grid{{grid-template-columns:repeat(2,1fr)}}}}
  @media(min-width:760px){{.dm-stations-grid{{grid-template-columns:repeat(3,1fr)}}}}
  .dm-station-card{{display:block;background:white;border-radius:14px;overflow:hidden;text-decoration:none;box-shadow:0 2px 10px rgba(0,0,0,.05);border:1px solid var(--wood-light);transition:transform .15s,box-shadow .15s;position:relative}}
  .dm-station-card:hover{{transform:translateY(-3px);box-shadow:0 8px 20px rgba(0,0,0,.1)}}
  .dm-sc-photo{{height:118px;position:relative;background-size:cover;background-position:center;display:flex;align-items:flex-end;padding:9px 12px}}
  .dm-sc-overlay{{position:absolute;inset:0;background:linear-gradient(to top,rgba(9,26,49,.88) 0%,rgba(9,26,49,.2) 55%,transparent 100%)}}
  .dm-sc-name{{position:relative;z-index:1;color:white;font-weight:800;font-size:.98rem;text-shadow:0 2px 8px rgba(0,0,0,.6);line-height:1.15}}
  .dm-sc-fav,.dm-sc-cmp{{position:absolute;top:8px;z-index:2;width:30px;height:30px;border-radius:50%;background:rgba(255,255,255,.9);backdrop-filter:blur(6px);display:flex;align-items:center;justify-content:center;cursor:pointer;font-size:.92rem;box-shadow:0 2px 8px rgba(0,0,0,.25);transition:all .15s}}
  .dm-sc-fav{{right:44px;border:1.5px solid #ffd451;color:#d49b00}}
  .dm-sc-fav:hover{{background:#fff7d6}}
  .dm-sc-fav.active{{background:rgba(255,255,255,.98);border-color:#ffb900;box-shadow:0 2px 10px rgba(255,180,0,.5)}}
  .dm-sc-cmp{{right:8px;border:1.5px solid #3a7db8;color:#1a5a8a}}
  .dm-sc-cmp:hover{{background:#eaf4ff}}
  .dm-sc-cmp.active{{background:#1a5a8a;border-color:#0d3a6e;box-shadow:0 2px 10px rgba(26,90,138,.5)}}
  .dm-station-body{{padding:12px 15px 14px}}
  .dm-station-meta{{font-size:.76rem;color:var(--text-mid);margin-bottom:5px}}
  .dm-station-km{{font-size:.74rem;color:#1a5a8a;font-weight:700}}
  .dm-station-cta{{margin-top:8px;font-size:.78rem;font-weight:800;color:var(--navy)}}
  .dm-other-grid{{display:grid;grid-template-columns:1fr;gap:11px}}
  @media(min-width:520px){{.dm-other-grid{{grid-template-columns:repeat(2,1fr)}}}}
  .dm-other{{display:block;position:relative;background:white;border-radius:12px;overflow:hidden;text-decoration:none;box-shadow:0 2px 8px rgba(0,0,0,.04);border:1px solid var(--wood-light);transition:transform .15s,box-shadow .15s}}
  .dm-other:hover{{transform:translateY(-2px);box-shadow:0 6px 16px rgba(0,0,0,.09)}}
  .dm-other-photo{{height:82px;position:relative;background-size:cover;background-position:center;display:flex;align-items:flex-end;padding:7px 10px}}
  .dm-other-overlay{{position:absolute;inset:0;background:linear-gradient(to top,rgba(9,26,49,.85) 0%,rgba(9,26,49,.15) 60%,transparent 100%)}}
  .dm-other-name{{position:relative;z-index:1;color:white;font-weight:800;font-size:.85rem;text-shadow:0 2px 6px rgba(0,0,0,.6);line-height:1.15}}
  .dm-other-fav,.dm-other-cmp{{position:absolute;top:6px;z-index:2;width:25px;height:25px;border-radius:50%;background:rgba(255,255,255,.9);backdrop-filter:blur(6px);display:flex;align-items:center;justify-content:center;cursor:pointer;font-size:.76rem;box-shadow:0 2px 6px rgba(0,0,0,.22);transition:all .15s}}
  .dm-other-fav{{right:35px;border:1.3px solid #ffd451;color:#d49b00}}
  .dm-other-fav:hover{{background:#fff7d6}}
  .dm-other-fav.active{{background:rgba(255,255,255,.98);border-color:#ffb900}}
  .dm-other-cmp{{right:6px;border:1.3px solid #3a7db8;color:#1a5a8a}}
  .dm-other-cmp:hover{{background:#eaf4ff}}
  .dm-other-cmp.active{{background:#1a5a8a;border-color:#0d3a6e}}
  .dm-other-foot{{display:flex;justify-content:flex-end;padding:6px 10px;font-size:.72rem;color:var(--text-light);font-weight:800}}
  .footer{{text-align:center;padding:30px 20px 20px;font-size:.8rem;color:var(--text-mid)}}
  .footer a{{color:#1a5a8a;text-decoration:none;font-weight:600}}
  .sf-bottomnav{{position:fixed;bottom:0;left:0;right:0;background:white;display:flex;justify-content:space-around;align-items:center;padding:8px 0;box-shadow:0 -2px 10px rgba(0,0,0,.08);z-index:80}}
  .sf-bn-item{{text-decoration:none;font-size:1.3rem;padding:6px 10px}}
  .sf-bn-home-circle{{background:var(--navy);color:white;border-radius:50%;width:42px;height:42px;display:flex;align-items:center;justify-content:center;font-size:1.2rem}}
</style>
</head>
<body>

<div class="sf-topbar" id="sfTopbar">
  <a href="../index.html" class="sf-topbar-logo">
    <img src="../logo.png" alt="SnowFinder">
    <span>SnowFinder</span>
  </a>
  <a href="https://play.google.com/store/apps/details?id=fr.snowfinder.twa" class="sf-topbar-app">📲 L'app est dispo !</a>
  <a href="../comparateur.html" class="sf-topbar-fav">⚖️ <span id="sfCompareCount">0</span></a>
  <a href="../favoris.html" class="sf-topbar-fav">⭐ <span id="sfFavCount">0</span></a>
</div>
<script>
(function(){{
  var bar = document.getElementById("sfTopbar");
  var lastY = window.scrollY, ticking = false;
  window.addEventListener("scroll", function(){{
    if(ticking) return;
    ticking = true;
    requestAnimationFrame(function(){{
      var y = window.scrollY;
      if(y > lastY && y > 60) bar.classList.add("sf-hide");
      else bar.classList.remove("sf-hide");
      lastY = y;
      ticking = false;
    }});
  }}, {{passive:true}});
  function updateFavCount(){{
    var favs = [], domFavs = [];
    try {{ favs = JSON.parse(localStorage.getItem("sf_favorites")||"[]"); }} catch(e){{}}
    try {{ domFavs = JSON.parse(localStorage.getItem("sf_fav_domaines")||"[]"); }} catch(e){{}}
    var el = document.getElementById("sfFavCount");
    if(el) el.textContent = favs.length + domFavs.length;
  }}
  function updateCompareCount(){{
    var c = [], domC = [];
    try {{ c = JSON.parse(localStorage.getItem("sf_compare")||"[]"); }} catch(e){{}}
    try {{ domC = JSON.parse(localStorage.getItem("sf_compare_domaines")||"[]"); }} catch(e){{}}
    var el = document.getElementById("sfCompareCount");
    if(el) el.textContent = c.length + domC.length;
  }}
  window.sfUpdateFavCount = updateFavCount;
  window.sfUpdateCompareCount = updateCompareCount;
  updateFavCount();
  updateCompareCount();
  window.addEventListener("storage", function(){{updateFavCount();updateCompareCount();}});
  window.addEventListener("focus", function(){{updateFavCount();updateCompareCount();}});
}})();
</script>

<div class="dm-hero">
  <div class="hero-slides">
{dm_carousel_slides_html}
  </div>
  <div class="dm-hero-overlay"></div>
  <a href="#" class="dm-close" id="dmClose" aria-label="Retour">✕</a>
  <button class="dm-fav" id="dmFav" type="button" aria-label="Ajouter aux favoris">☆</button>
  <button class="dm-compare" id="dmCompare" type="button" aria-label="Ajouter au comparateur">⚖️</button>
<script>
// ── Favoris & comparateur DOMAINES — script autonome, indépendant du reste du hero ──
// (clés séparées des favoris/comparateur stations : sf_fav_domaines / sf_compare_domaines)
(function(){{
  var DOM_SLUG = "{slug}";
  function domFavs(){{try{{return JSON.parse(localStorage.getItem('sf_fav_domaines')||'[]');}}catch(e){{return [];}}}}
  function saveDomFavs(f){{try{{localStorage.setItem('sf_fav_domaines',JSON.stringify(f));}}catch(e){{}}}}
  function domCompares(){{try{{return JSON.parse(localStorage.getItem('sf_compare_domaines')||'[]');}}catch(e){{return [];}}}}
  function saveDomCompares(c){{try{{localStorage.setItem('sf_compare_domaines',JSON.stringify(c));}}catch(e){{}}}}
  function renderDomFav(){{
    var b=document.getElementById('dmFav');
    if(!b)return;
    var on=domFavs().indexOf(DOM_SLUG)!==-1;
    b.textContent=on?'⭐':'☆';
    b.classList.toggle('active',on);
    b.title=on?'Retirer des favoris':'Ajouter aux favoris';
  }}
  function renderDomCompare(){{
    var b=document.getElementById('dmCompare');
    if(!b)return;
    var on=domCompares().indexOf(DOM_SLUG)!==-1;
    b.classList.toggle('active',on);
    b.title=on?'Retirer du comparateur':'Ajouter au comparateur';
  }}
  var favBtn=document.getElementById('dmFav');
  if(favBtn) favBtn.addEventListener('click',function(){{
    var f=domFavs(),i=f.indexOf(DOM_SLUG);
    if(i===-1) f.push(DOM_SLUG); else f.splice(i,1);
    saveDomFavs(f);renderDomFav();
    if(window.sfUpdateFavCount) window.sfUpdateFavCount();
  }});
  var cmpBtn=document.getElementById('dmCompare');
  if(cmpBtn) cmpBtn.addEventListener('click',function(){{
    var c=domCompares(),i=c.indexOf(DOM_SLUG);
    if(i===-1){{
      if(c.length>=3){{alert("Vous pouvez comparer 3 domaines maximum. Retirez-en un avant d'en ajouter un nouveau.");return;}}
      c.push(DOM_SLUG);
    }}else{{c.splice(i,1);}}
    saveDomCompares(c);renderDomCompare();
    if(window.sfUpdateCompareCount) window.sfUpdateCompareCount();
  }});
  renderDomFav();
  renderDomCompare();
}})();
</script>
  {dm_carousel_nav_html}
  <div class="dm-hero-content">
    <div class="dm-hero-massif">⛷ {d['massif']}</div>
    <h1>{d['name']}</h1>
    <div class="dm-hero-meta">🎿 {d['km_total']:g} km au total · {len(d['stations'])} stations référencées · {d['forfait_domaine']:g}€/jour</div>
    <div class="dm-rank">{rang_txt}</div>
  </div>
  {dm_hero_illu_note}
</div>

<div class="dm-wrap">

<div class="dm-breadcrumb">
  <a href="../index.html">Accueil</a> › <a href="../recherche.html">Stations de ski</a> › {d['name']}
</div>

{transfrontalier_badge}
{conditionnel_html}
{unifie_html}

<div class="dm-section">
  <div class="dm-section-title">À propos du domaine</div>
  <div class="dm-card">
    <div class="readmore-wrap" id="rm-dmdesc" style="--rm-bg:white">
      <div class="dm-desc">{d['desc']}</div>
    </div>
    <div class="readmore-btn" onclick="toggleReadMore('rm-dmdesc',this)">Lire plus ▼</div>
  </div>
</div>

{apercu_html}

{plan_section_html}

<div class="dm-section">
  <div class="dm-section-title">Chiffres clés</div>
  <div class="dm-faits">{faits_html}</div>
</div>

{analyse_html}

{tableau_html}
{km_note_html}

<div class="dm-section">
  <div class="dm-section-title">Explorer les stations</div>
  <div class="dm-stations-grid">
    {stations_html}
  </div>
</div>

{autres_html}

{plan_viewer_html}

<script>
// ── Favoris & comparateur directement depuis les vignettes (stations + autres domaines) ──
(function(){{
  function getList(k){{try{{return JSON.parse(localStorage.getItem(k)||'[]');}}catch(e){{return [];}}}}
  function saveList(k,arr){{try{{localStorage.setItem(k,JSON.stringify(arr));}}catch(e){{}}}}
  function refreshTopbar(){{
    if(window.sfUpdateFavCount) window.sfUpdateFavCount();
    if(window.sfUpdateCompareCount) window.sfUpdateCompareCount();
  }}
  function render(btn,on,isFav){{
    if(isFav){{
      btn.textContent = on ? '⭐' : '☆';
      btn.title = on ? 'Retirer des favoris' : 'Ajouter aux favoris';
    }} else {{
      btn.title = on ? 'Retirer du comparateur' : 'Ajouter au comparateur';
    }}
    btn.classList.toggle('active', on);
  }}
  function wire(selector, storageKey, isFav, maxN, idFromBtn, noun){{
    document.querySelectorAll(selector).forEach(function(btn){{
      var id = idFromBtn(btn);
      render(btn, getList(storageKey).indexOf(id) !== -1, isFav);
      btn.addEventListener('click', function(e){{
        e.preventDefault(); e.stopPropagation();
        var list = getList(storageKey);
        var i = list.indexOf(id);
        if(i === -1){{
          if(!isFav && list.length >= maxN){{
            alert('Vous pouvez comparer ' + maxN + ' ' + noun + ' maximum. Retirez-en un avant d\\'en ajouter un nouveau.');
            return;
          }}
          list.push(id);
        }} else {{
          list.splice(i,1);
        }}
        saveList(storageKey, list);
        render(btn, list.indexOf(id) !== -1, isFav);
        refreshTopbar();
      }});
    }});
  }}
  wire('.dm-sc-fav', 'sf_favorites', true, 0, function(b){{return parseInt(b.dataset.sid,10);}}, 'stations');
  wire('.dm-sc-cmp', 'sf_compare', false, 3, function(b){{return parseInt(b.dataset.sid,10);}}, 'stations');
  wire('.dm-other-fav', 'sf_fav_domaines', true, 0, function(b){{return b.dataset.dslug;}}, 'domaines');
  wire('.dm-other-cmp', 'sf_compare_domaines', false, 3, function(b){{return b.dataset.dslug;}}, 'domaines');
}})();
</script>

<footer class="footer">
  <strong>SnowFinder</strong> — Le guide complet des stations de ski en Europe<br>
  <a href="../index.html">Accueil</a> · <a href="../recherche.html">Recherche</a> · <a href="../comparateur.html">Comparateur</a> · <a href="../toutes-les-stations.html">Toutes les stations</a> · <a href="../mentions-legales.html">Mentions légales</a><br>
  <span style="font-size:.7rem;opacity:.7">Données indicatives · Forfaits haute saison adulte · À vérifier sur le site officiel du domaine</span>
</footer>

</div>

<nav class="sf-bottomnav">
  <a href="../recherche.html" class="sf-bn-item" title="Trouver ma station">🔍</a>
  <a href="../enneigement.html" class="sf-bn-item" title="Météo &amp; enneigement">❄️</a>
  <a href="../index.html" class="sf-bn-item sf-bn-home" title="Accueil"><span class="sf-bn-home-circle">🏡</span></a>
  <a href="../tinder.html" class="sf-bn-item" title="Tinder du ski">💕</a>
  <a href="../hebergement.html" class="sf-bn-item" title="Hébergement">🛏️</a>
</nav>

<script>
function toggleReadMore(id, btn){{
  var el = document.getElementById(id);
  var expanded = el.classList.toggle('expanded');
  btn.textContent = expanded ? 'Voir moins ▲' : 'Lire plus ▼';
}}
// ── CARROUSEL HERO (photos du domaine) ──
var DM_HERO_URLS = {dm_carousel_urls_js};
var dmHeroIdx = 0, dmHeroAuto = null;
function dmHeroShow(i){{
  if(!DM_HERO_URLS.length) return;
  dmHeroIdx = (i + DM_HERO_URLS.length) % DM_HERO_URLS.length;
  document.querySelectorAll('.hero-slide').forEach(function(el){{
    el.classList.toggle('active', parseInt(el.dataset.idx) === dmHeroIdx);
  }});
  document.querySelectorAll('.hero-dot').forEach(function(el){{
    el.classList.toggle('active', parseInt(el.dataset.idx) === dmHeroIdx);
  }});
}}
function dmHeroNext(){{ dmHeroShow(dmHeroIdx + 1); dmResetHeroAuto(); }}
function dmHeroPrev(){{ dmHeroShow(dmHeroIdx - 1); dmResetHeroAuto(); }}
function dmHeroGoTo(i){{ dmHeroShow(i); dmResetHeroAuto(); }}
function dmResetHeroAuto(){{
  if(dmHeroAuto) clearInterval(dmHeroAuto);
  if(DM_HERO_URLS.length > 1) dmHeroAuto = setInterval(function(){{ dmHeroShow(dmHeroIdx + 1); }}, 5000);
}}
if(DM_HERO_URLS.length > 1) dmResetHeroAuto();
var dmHeroEl = document.querySelector('.dm-hero');
if(dmHeroEl && DM_HERO_URLS.length > 1){{
  dmHeroEl.addEventListener('mouseenter', function(){{ if(dmHeroAuto) clearInterval(dmHeroAuto); }});
  dmHeroEl.addEventListener('mouseleave', dmResetHeroAuto);
  var dsx = 0;
  dmHeroEl.addEventListener('touchstart', function(e){{ dsx = e.touches[0].clientX; }}, {{passive:true}});
  dmHeroEl.addEventListener('touchend', function(e){{
    var ddx = e.changedTouches[0].clientX - dsx;
    if(ddx > 50) dmHeroPrev(); else if(ddx < -50) dmHeroNext();
  }});
}}

// (Favoris & comparateur domaines : voir le script autonome juste après les
// boutons dans le hero, plus haut — indépendant de ce bloc.)

// La croix revient à la page précédente (fiche station d'origine),
// avec repli sur la recherche si on est arrivé directement sur cette page.
document.getElementById('dmClose').addEventListener('click', function(e){{
  e.preventDefault();
  if (document.referrer && document.referrer.indexOf(location.host) !== -1 && history.length > 1) {{
    history.back();
  }} else {{
    location.href = '../recherche.html';
  }}
}});
</script>

</body>
</html>"""


PAYS_CODE = {"France": "FR", "Suisse": "CH", "Italie": "IT", "Espagne": "ES", "Andorre": "AD", "Allemagne": "DE", "Liechtenstein": "LI", "Autriche": "AT", "Slovénie": "SI"}

# Nombre minimum de stations partenaires pour afficher le bandeau (accueil) et la pastille (recherche).
# Tant qu'il y en a moins, la page partenaires.html renvoie vers l'accueil (et reste noindex).

def _partenaires_liste():
    out = []
    for s in DATA:
        if s['name'] in PARTNER_STATIONS:
            photos = get_station_photos(s['name'])
            out.append({
                "n": s['name'], "u": f"/stations/{slugify(s['name'])}.html",
                "r": s.get('region', ''), "m": s.get('massif', ''),
                "p": (('/' + photos[0][3:]) if photos and photos[0].startswith('../') else (photos[0] if photos else '')), "km": s.get('km'), "sc": s.get('score'),
            })
    return sorted(out, key=lambda x: x['n'])

def render_toutes_stations():
    """Page « Toutes les stations » : un simple lien texte par station, classé par pays puis massif.
    Sert de plan du site pour les visiteurs et pour Google (liens internes vers toutes les fiches)."""
    ordre = ["FR", "CH", "IT", "AT", "ES", "AD", "DE", "SI", "LI"]
    groupes = {}
    for s in DATA:
        groupes.setdefault(pays_code(s), {}).setdefault(s.get('massif') or 'Autres', []).append(s)
    total = sum(len(v) for g in groupes.values() for v in g.values())
    blocs = []
    for pc in [p for p in ordre if p in groupes] + [p for p in groupes if p not in ordre]:
        nb = sum(len(v) for v in groupes[pc].values())
        blocs.append(f'<section class="ts-pays"><h2>{PAYS_NOM.get(pc, pc)} <small>{nb} stations</small></h2>')
        for massif in sorted(groupes[pc]):
            items = sorted(groupes[pc][massif], key=lambda x: x['name'].lower())
            liens = " ".join(f'<a href="stations/{slugify(x["name"])}.html">{x["name"]}</a>' for x in items)
            blocs.append(f'<div class="ts-massif"><h3>{massif}</h3><p>{liens}</p></div>')
        blocs.append('</section>')
    corps = "\n".join(blocs)
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no">
<title>Toutes les stations de ski | SnowFinder</title>
<meta name="description" content="Les {total} stations de ski suivies par SnowFinder, classées par pays et par massif : France, Suisse, Italie, Autriche, Espagne, Andorre.">
<link rel="canonical" href="https://snowfinder.fr/toutes-les-stations.html">
<meta property="og:type" content="website">
<meta property="og:site_name" content="SnowFinder">
<meta property="og:title" content="Toutes les stations de ski">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800;900&family=DM+Serif+Display&display=swap" rel="stylesheet">
<style>
  :root{{--blue:#5b9fd4;--blue-light:#e8f3fb;--blue-mid:#3a7db8;--blue-dark:#1a5a8a;--text:#2a1f14;--text-mid:#5c4a35;--navy:#0d2a4a}}
  *{{box-sizing:border-box;margin:0;padding:0}}
  html,body{{overflow-x:hidden;max-width:100%}}
  body{{font-family:"DM Sans",sans-serif;color:var(--text);background:linear-gradient(135deg,#e8f3fb 0%,#d0e7f5 50%,#e8f3fb 100%);background-attachment:fixed;min-height:100vh;padding-bottom:84px}}
  a{{color:inherit}}
  .ts-hero{{background:linear-gradient(160deg,var(--blue-dark) 0%,var(--blue-mid) 50%,var(--blue) 100%);color:#fff;padding:40px 20px 34px;text-align:center}}
  .ts-hero h1{{font-family:"DM Serif Display",serif;font-size:2rem;margin-bottom:9px;line-height:1.15}}
  .ts-hero p{{opacity:.9;font-size:.92rem;max-width:560px;margin:0 auto}}
  .ts-wrap{{max-width:1000px;margin:0 auto;padding:22px 18px 10px}}
  .ts-pays{{background:#fff;border-radius:16px;padding:20px 20px 8px;margin-bottom:16px;box-shadow:0 4px 18px rgba(20,60,120,.08)}}
  .ts-pays h2{{font-family:"DM Serif Display",serif;font-size:1.4rem;color:var(--navy);margin-bottom:10px}}
  .ts-pays h2 small{{font-family:"DM Sans",sans-serif;font-size:.75rem;color:var(--text-mid);font-weight:600;margin-left:6px}}
  .ts-massif{{margin-bottom:14px}}
  .ts-massif h3{{font-size:.82rem;text-transform:uppercase;letter-spacing:.04em;color:var(--blue-dark);margin-bottom:5px}}
  .ts-massif p{{line-height:2;font-size:.88rem}}
  .ts-massif p a{{display:inline-block;margin:0 10px 0 0;color:var(--blue-dark);text-decoration:none;font-weight:600}}
  .ts-massif p a:hover{{text-decoration:underline}}
  .footer{{text-align:center;padding:26px 20px 20px;font-size:.8rem;color:var(--text-mid)}}
  .footer a{{color:var(--blue-dark);text-decoration:none;font-weight:600}}
</style>
</head>
<body>
<div class="ts-hero">
  <h1>Toutes les stations de ski</h1>
  <p>Les {total} stations suivies par SnowFinder, par pays et par massif. Cliquez sur une station pour voir sa fiche : pistes, enneigement, forfaits, hébergements.</p>
</div>
<div class="ts-wrap">
{corps}
</div>
<footer class="footer">
  <strong>SnowFinder</strong> — Le guide complet des stations de ski en Europe<br>
  <a href="index.html">Accueil</a> · <a href="recherche.html">Recherche</a> · <a href="comparateur.html">Comparateur</a> · <a href="domaines.html">Domaines skiables</a> · <a href="mentions-legales.html">Mentions légales</a>
</footer>
</body>
</html>
"""

def render_partenaires():
    liste = _partenaires_liste()
    cards = []
    for x in liste:
        photo = x['p'] if x['p'].startswith('http') or x['p'].startswith('/') else '/' + x['p'].lstrip('./')
        cards.append(f'''<a href="{x['u']}" class="pt-card">
      <div class="pt-top" style="background-image:url('{photo}')">
        <div class="pt-top-overlay"></div>
        <img class="pt-badge" src="/img/badge-partenaire-pastille.svg" alt="Partenaire officiel SnowFinder">
        <div class="pt-top-text"><div class="pt-name">{x['n']}</div><div class="pt-region">{x['r']}</div></div>
      </div>
      <div class="pt-foot"><span>⭐ {x['sc']:.1f}/5</span><span>🎿 {x['km']} km</span><span class="pt-go">Voir la fiche →</span></div>
    </a>''')
    n = len(liste)
    cards_html = "\n".join(cards)
    noindex = '' if n >= MIN_PARTENAIRES_AFFICHES else '<meta name="robots" content="noindex,follow"><meta http-equiv="refresh" content="0;url=/">'
    intro = (f"{n} stations nous font déjà confiance." if n > 1 else
             "Une première station nous fait confiance." if n == 1 else "Les premières stations partenaires arrivent.")
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no">
<title>Nos stations partenaires | SnowFinder</title>
<meta name="description" content="Les stations de ski partenaires officielles de SnowFinder : fiches vérifiées avec les offices du tourisme, plans des pistes et informations à jour.">
<link rel="canonical" href="https://snowfinder.fr/partenaires.html">
{noindex}
<meta property="og:type" content="website">
<meta property="og:site_name" content="SnowFinder">
<meta property="og:title" content="Nos stations partenaires">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800;900&family=DM+Serif+Display&display=swap" rel="stylesheet">
<style>
  :root{{--wood-pale:#f7efe2;--wood:#c49a6c;--wood-dark:#8b5e3c;--blue:#5b9fd4;--blue-light:#e8f3fb;--blue-mid:#3a7db8;--blue-dark:#1a5a8a;--text:#2a1f14;--text-mid:#5c4a35;--text-light:#8a7560;--border:#e0d4c0;--navy:#0B2942}}
  *{{box-sizing:border-box;margin:0;padding:0}}
  html,body{{overflow-x:hidden;max-width:100%}}
  body{{font-family:"DM Sans",sans-serif;color:var(--text);background:linear-gradient(135deg,#e8f3fb 0%,#d0e7f5 50%,#e8f3fb 100%);background-attachment:fixed;min-height:100vh;padding-bottom:84px}}
  a{{color:inherit}}
  .pt-hero{{background:linear-gradient(160deg,var(--blue-dark) 0%,var(--blue-mid) 50%,var(--blue) 100%);color:#fff;padding:40px 20px 34px;text-align:center;position:relative}}
  .pt-hero h1{{font-family:"DM Serif Display",serif;font-size:2rem;margin-bottom:9px;line-height:1.15}}
  .pt-hero p{{opacity:.9;font-size:.92rem;max-width:560px;margin:0 auto}}
  .pt-close{{position:absolute;top:16px;right:16px;width:40px;height:40px;border-radius:50%;background:rgba(255,255,255,.18);border:1px solid rgba(255,255,255,.35);color:#fff;display:flex;align-items:center;justify-content:center;text-decoration:none;font-size:1.1rem}}
  .pt-wrap{{max-width:1080px;margin:0 auto;padding:26px 20px 10px}}
  .pt-grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:18px;padding-bottom:30px}}
  .pt-card{{display:block;background:#fff;border-radius:16px;overflow:hidden;text-decoration:none;box-shadow:0 4px 18px rgba(20,60,120,.10);transition:transform .25s,box-shadow .35s}}
  .pt-card:hover{{transform:translateY(-4px);box-shadow:0 12px 40px rgba(0,0,0,.15)}}
  .pt-top{{height:190px;position:relative;display:flex;align-items:flex-end;padding:16px;background-size:cover;background-position:center;background-color:#1a5a8a}}
  .pt-top-overlay{{position:absolute;inset:0;background:linear-gradient(to top,rgba(8,28,58,.82) 0%,rgba(10,30,60,.2) 55%,transparent 100%)}}
  .pt-badge{{position:absolute;top:12px;right:12px;width:66px;height:auto;z-index:2;filter:drop-shadow(0 2px 5px rgba(0,0,0,.4))}}
  .pt-top-text{{position:relative;z-index:1}}
  .pt-name{{font-family:"DM Serif Display",serif;font-size:1.35rem;color:#fff;text-shadow:0 2px 10px rgba(0,0,0,.7)}}
  .pt-region{{font-size:.74rem;color:rgba(255,255,255,.8)}}
  .pt-foot{{display:flex;align-items:center;gap:14px;padding:12px 15px;font-size:.8rem;font-weight:600;color:var(--text-mid)}}
  .pt-go{{margin-left:auto;font-weight:800;color:var(--blue-dark)}}
  .pt-empty{{background:#fff;border-radius:16px;padding:26px 20px;text-align:center;color:var(--text-mid);box-shadow:0 4px 18px rgba(20,60,120,.08)}}
  .pt-join{{background:#fff;border-radius:18px;padding:26px 22px;box-shadow:0 4px 18px rgba(20,60,120,.10);margin-bottom:30px}}
  .pt-join h2{{font-family:"DM Serif Display",serif;font-size:1.4rem;margin-bottom:6px;color:var(--navy)}}
  .pt-join > p{{font-size:.88rem;color:var(--text-mid);margin-bottom:16px;line-height:1.55}}
  .pt-perks{{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:12px;margin-bottom:20px}}
  .pt-perk{{background:var(--blue-light);border-radius:12px;padding:14px;font-size:.82rem;line-height:1.5;color:var(--text-mid)}}
  .pt-perk b{{display:block;color:var(--blue-dark);margin-bottom:3px;font-size:.88rem}}
  .pt-cta{{display:inline-block;background:linear-gradient(135deg,#F0D78C,#C9982F);color:var(--navy);font-weight:900;text-decoration:none;padding:12px 24px;border-radius:30px;font-size:.9rem}}
  .footer{{text-align:center;padding:26px 20px 20px;font-size:.8rem;color:var(--text-mid)}}
  .footer a{{color:var(--blue-dark);text-decoration:none;font-weight:600}}
  .sf-bottomnav{{position:fixed;bottom:0;left:0;right:0;background:#fff;display:flex;justify-content:space-around;align-items:center;padding:8px 0;box-shadow:0 -2px 10px rgba(0,0,0,.1);z-index:50}}
  .sf-bn-item{{text-decoration:none;font-size:1.3rem;padding:6px 10px}}
  .sf-bn-home-circle{{background:var(--blue-dark);color:#fff;border-radius:50%;width:42px;height:42px;display:flex;align-items:center;justify-content:center;font-size:1.3rem}}
</style>
</head>
<body>
<div class="pt-hero">
  <a href="index.html" class="pt-close" aria-label="Retour">✕</a>
  <h1>🤝 Nos stations partenaires</h1>
  <p>{intro} Leurs fiches sont relues avec leur office du tourisme : chiffres, forfaits, plans des pistes et photos à jour.</p>
</div>
<div class="pt-wrap">
  {('<div class="pt-grid">' + cards_html + '</div>') if n else '<div class="pt-empty">Les premières stations partenaires seront présentées ici très bientôt.</div>'}
  <div class="pt-join">
    <h2>Vous représentez une station ?</h2>
    <p>Devenir partenaire est gratuit : envoyez-nous le plan des pistes officiel et placez un lien vers SnowFinder sur votre site. En retour :</p>
    <div class="pt-perks">
      <div class="pt-perk"><b>🏅 Badge « Partenaire »</b>Sur votre fiche et sur votre vignette dans les résultats de recherche.</div>
      <div class="pt-perk"><b>✅ Fiche relue avec vous</b>Chiffres, forfaits, textes et photos validés par votre office du tourisme.</div>
      <div class="pt-perk"><b>🤝 Page partenaires</b>Votre station présentée sur cette page et sur l'accueil de SnowFinder.</div>
    </div>
    <a class="pt-cta" href="index.html#contact">Devenir partenaire</a>
  </div>
</div>
<footer class="footer">
  <strong>SnowFinder</strong> — Le guide complet des stations de ski en Europe<br>
  <a href="index.html">Accueil</a> · <a href="recherche.html">Recherche</a> · <a href="comparateur.html">Comparateur</a> · <a href="grille-tarifaire.html">Partenariats</a> · <a href="mentions-legales.html">Mentions légales</a>
</footer>
<nav class="sf-bottomnav">
  <a href="recherche.html" class="sf-bn-item" title="Trouver ma station">🔍</a>
  <a href="enneigement.html" class="sf-bn-item" title="Météo &amp; enneigement">❄️</a>
  <a href="index.html" class="sf-bn-item" title="Accueil"><span class="sf-bn-home-circle">🏡</span></a>
  <a href="tinder.html" class="sf-bn-item" title="Tinder du ski">💕</a>
  <a href="hebergement.html" class="sf-bn-item" title="Hébergement">🛏️</a>
</nav>
</body>
</html>"""


def render_domaines_index():
    """Page racine listant les grands domaines skiables reliés."""
    massifs = sorted({d['massif'] for d in DOMAINES.values()})
    filtres = "".join(
        f'<button class="di-f" data-m="{m}">{m}</button>' for m in massifs
    )
    cards = []
    for slug, d in sorted(DOMAINES.items(), key=lambda x: -x[1]['km_total']):
        membres = [x for x in DATA if x['name'] in d['stations']]
        chips = "".join(f'<span class="di-chip">{n}</span>' for n in d['stations'][:5])
        if len(d['stations']) > 5:
            chips += f'<span class="di-chip di-chip-more">+{len(d["stations"])-5}</span>'
        flags = ''
        if len(d['pays']) > 1:
            flags += f'<span class="di-flag">🌍 {" · ".join(d["pays"])}</span>'
        if d.get('conditionnel'):
            flags += '<span class="di-flag di-flag-warn">⚠️ Liaison selon enneigement</span>'
        score_badge = ''
        if membres:
            avg = sum(x["score"] for x in membres) / len(membres)
            score_badge = f'<span class="di-score-tag">⭐ {avg:.1f}</span>'

        # Photo de vignette : cascade domaine dédié -> stations membres -> placeholder
        dom_photos, _dom_src = get_domaine_photos_smart(slug, d)
        dom_thumb = dom_photos[0]
        illu_note = '<div class="di-illu-note">Photo d\'illustration</div>' if _dom_src == 'placeholder' else ''

        # Mini répartition des pistes (mêmes puces colorées que les vignettes stations)
        P = d.get('pistes')
        pistes_dots = ''
        if P and sum(P.values()) > 0:
            pistes_dots = f'''<div class="di-pistes">
        <span class="pd pd-v"><span class="pd-dot"></span>{P.get('v',0)}{'%' if d.get('pistes_pct') else ''}</span>
        <span class="pd pd-b"><span class="pd-dot"></span>{P.get('b',0)}{'%' if d.get('pistes_pct') else ''}</span>
        <span class="pd pd-r"><span class="pd-dot"></span>{P.get('r',0)}{'%' if d.get('pistes_pct') else ''}</span>
        <span class="pd pd-n"><span class="pd-dot"></span>{P.get('n',0)}{'%' if d.get('pistes_pct') else ''}</span>
      </div>'''

        # Texte de recherche libre : nom du domaine, nom court, massif, toutes les
        # stations membres — pour retrouver un domaine en tapant "portes du soleil",
        # "avoriaz", "morzine"...
        search_txt = _search_norm(' '.join([d['name'], d.get('short', ''), d['massif']] + d['stations']))
        cards.append(f'''<a href="domaines/{slug}.html" class="di-card" data-m="{d['massif']}" data-pays="{' '.join(PAYS_CODE.get(p, p) for p in d['pays'])}" data-search="{search_txt}">
      <div class="di-top" style="background-image:url('{dom_thumb}')">
        <div class="di-top-overlay"></div>
        <div class="di-massif-tag">⛷ {d['massif']}</div>
        <div class="di-km-tag">{d['km_total']} km</div>
        <div class="di-top-text">
          <div class="di-name">{d['name']}</div>
          <div class="di-region-inline">{len(d['stations'])} station{'s' if len(d['stations'])>1 else ''} reliées</div>
        </div>
        {illu_note}
      </div>
      <div class="di-body">
        <div class="di-stats">
          <span>🚡 {d['remontees_total']} remontées</span>
          <span>⛰ {d['alt_min']}-{d['alt_max']}m</span>
          {score_badge}
        </div>
        {pistes_dots}
        {f'<div class="di-flags">{flags}</div>' if flags else ''}
        <div class="di-chips">{chips}</div>
      </div>
      <div class="di-footer">
        <div><span class="di-price">{d['forfait_domaine']}€</span><span class="di-price-lbl">/jour</span></div>
        <div class="di-go">Voir le domaine →</div>
      </div>
    </a>''')
    cards_html = "\n".join(cards)
    total_km = sum(d['km_total'] for d in DOMAINES.values())
    total_st = len({s for d in DOMAINES.values() for s in d['stations']})

    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no">
<title>Les grands domaines skiables reliés en Europe | SnowFinder</title>
<meta name="description" content="Les {len(DOMAINES)} grands domaines skiables reliés d'Europe : Portes du Soleil, 3 Vallées, 4 Vallées, Ski Arlberg, Val Gardena, Grandvalira... Kilomètres de pistes, stations membres, forfaits et altitudes.">
<link rel="canonical" href="https://snowfinder.fr/domaines.html">
<meta property="og:type" content="website">
<meta property="og:site_name" content="SnowFinder">
<meta property="og:title" content="Les grands domaines skiables reliés en Europe">
<meta property="og:description" content="{len(DOMAINES)} domaines, {total_st} stations reliées. Comparez les kilomètres de pistes, forfaits et altitudes.">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800;900&family=DM+Serif+Display&display=swap" rel="stylesheet">
<style>
  :root{{--wood-pale:#f7efe2;--wood-light:#eddcbf;--wood:#c49a6c;--wood-dark:#8b5e3c;--blue:#5b9fd4;--blue-light:#e8f3fb;--blue-mid:#3a7db8;--blue-dark:#1a5a8a;--text:#2a1f14;--text-mid:#5c4a35;--text-light:#8a7060;--navy:#1a5a8a;--border:#e8d8c4;--bg:#f5f1ec}}
  *{{box-sizing:border-box;margin:0;padding:0}}
  html,body{{touch-action:pan-x pan-y;overflow-x:hidden;max-width:100%}}
  body{{font-family:"DM Sans",sans-serif;color:var(--text);background:linear-gradient(135deg,#e8f3fb 0%,#d0e7f5 50%,#e8f3fb 100%);background-attachment:fixed;min-height:100vh;padding-bottom:76px}}
  a{{color:inherit}}
  .di-hero{{background:linear-gradient(160deg,var(--blue-dark) 0%,var(--blue-mid) 50%,var(--blue) 100%);color:white;padding:40px 20px 32px;text-align:center;position:relative}}
  .di-hero h1{{font-family:"DM Serif Display",serif;font-size:2rem;margin-bottom:9px;line-height:1.15}}
  .di-hero p{{opacity:.88;font-size:.9rem;max-width:560px;margin:0 auto}}
  .di-close{{position:absolute;top:16px;right:16px;width:40px;height:40px;border-radius:50%;background:rgba(255,255,255,.18);border:1px solid rgba(255,255,255,.35);color:white;font-size:1.05rem;display:flex;align-items:center;justify-content:center;text-decoration:none}}
  .di-tot{{display:flex;justify-content:center;gap:22px;margin-top:16px;flex-wrap:wrap}}
  .di-tot div{{text-align:center}}
  .di-tot b{{display:block;font-family:"DM Serif Display",serif;font-size:1.35rem}}
  .di-tot span{{font-size:.64rem;text-transform:uppercase;letter-spacing:.06em;opacity:.8}}
  .di-wrap{{max-width:1080px;margin:0 auto;padding:0 20px}}
  .di-search-box{{padding:20px 0 0;display:flex;gap:8px;align-items:center}}
  .di-search{{flex:1;min-width:0;padding:12px 16px;border-radius:24px;border:1.5px solid var(--border);background:white;
    font-family:"DM Sans",sans-serif;font-size:.88rem;color:var(--text);outline:none;transition:border-color .15s}}
  .di-search:focus{{border-color:var(--blue-dark)}}
  .di-search::placeholder{{color:var(--text-light)}}
  .di-pays-btn{{flex-shrink:0;display:inline-flex;align-items:center;gap:4px;padding:10px 12px;background:white;border:1.5px solid var(--border);
    border-radius:24px;font-family:"DM Sans",sans-serif;font-size:.85rem;font-weight:700;color:var(--text-mid);cursor:pointer}}
  .di-pays-btn .car{{font-size:.62rem;margin-left:1px}}
  .di-pays-sheet-ov{{position:fixed;inset:0;background:rgba(0,0,0,.45);z-index:9000;display:flex;align-items:flex-end;justify-content:center}}
  .di-pays-sheet{{width:100%;max-width:440px;background:#fff;border-radius:18px 18px 0 0;padding:18px 18px calc(18px + env(safe-area-inset-bottom,0px));
    font-family:"DM Sans",sans-serif}}
  .di-pays-sheet h3{{margin:0 0 4px;font-family:"DM Serif Display",serif;font-size:1.15rem;font-weight:400;color:var(--text)}}
  .di-pays-sheet p{{margin:0 0 14px;font-size:.78rem;color:var(--text-light)}}
  .di-pays-row{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px}}
  .di-pays-flag{{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:5px;padding:10px 4px;background:white;
    border:1.5px solid var(--border);border-radius:10px;cursor:pointer;font-family:"DM Sans",sans-serif;font-size:.7rem;font-weight:600;color:var(--text-mid)}}
  .di-pays-flag span:first-child{{font-size:1.4rem}}
  .di-pays-flag.on{{border-color:var(--blue-mid);background:var(--blue-light);color:var(--text)}}
  .di-pays-sheet .sf-sheet-ok{{width:100%;margin-top:16px;padding:12px;background:var(--blue-mid);color:#fff;border:none;border-radius:10px;
    font:inherit;font-size:.88rem;font-weight:700;cursor:pointer}}
  .di-filters{{display:flex;gap:8px;flex-wrap:wrap;padding:20px 0 6px}}
  .di-f{{padding:8px 15px;border-radius:20px;border:1.5px solid var(--border);background:white;
    font-family:"DM Sans",sans-serif;font-size:.8rem;font-weight:700;color:var(--text-mid);cursor:pointer;transition:all .15s}}
  .di-f:hover{{border-color:var(--blue-dark);color:var(--blue-dark)}}
  .di-f.on{{background:var(--blue-dark);border-color:var(--blue-dark);color:white}}
  .di-count{{font-size:.78rem;color:var(--text-mid);padding:6px 0 14px}}
  .di-grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:18px;padding-bottom:30px}}
  /* CARTE — même structure que les vignettes stations (.card) */
  .di-card{{display:block;background:white;border-radius:16px;border:1px solid rgba(200,220,240,.6);overflow:hidden;
    text-decoration:none;box-shadow:0 4px 18px rgba(20,60,120,.10);transition:box-shadow .35s,transform .25s;position:relative}}
  .di-card:hover{{transform:translateY(-4px);box-shadow:0 12px 40px rgba(0,0,0,.15)}}
  .di-top{{height:190px;position:relative;display:flex;align-items:flex-end;padding:16px;background-size:cover;background-position:center}}
  .di-top-overlay{{position:absolute;inset:0;background:linear-gradient(to top,rgba(8,28,58,.82) 0%,rgba(10,30,60,.25) 50%,transparent 100%)}}
  .di-massif-tag{{position:absolute;top:11px;left:11px;background:rgba(0,0,0,.55);backdrop-filter:blur(6px);color:white;font-size:.62rem;font-weight:700;padding:3px 9px;border-radius:20px;text-transform:uppercase;letter-spacing:.05em;z-index:1}}
  .di-km-tag{{position:absolute;top:11px;right:11px;background:var(--wood);color:white;font-size:.78rem;font-weight:700;padding:3px 9px;border-radius:20px;z-index:1}}
  .di-top-text{{position:relative;z-index:1}}
  .di-name{{font-family:"DM Serif Display",serif;font-size:1.28rem;color:white;text-shadow:0 2px 10px rgba(0,0,0,.7);line-height:1.2;letter-spacing:-.01em}}
  .di-region-inline{{font-size:.7rem;color:rgba(255,255,255,.75);margin-top:2px}}
  .di-illu-note{{position:absolute;bottom:6px;right:11px;z-index:1;font-style:italic;font-size:.6rem;color:rgba(255,255,255,.5);text-shadow:0 1px 4px rgba(0,0,0,.6)}}
  .di-body{{padding:12px 15px 8px}}
  .di-stats{{display:flex;flex-wrap:wrap;align-items:center;gap:5px 12px;font-size:.78rem;color:var(--text-mid);margin-bottom:9px;font-weight:500}}
  .di-score-tag{{display:inline-flex;align-items:center;gap:4px;background:linear-gradient(135deg,#d4a017,#b8860b);color:white;border-radius:20px;padding:3px 10px;font-size:.72rem;font-weight:700;white-space:nowrap}}
  .di-pistes{{display:flex;gap:6px;align-items:center;margin-bottom:9px;flex-wrap:wrap}}
  .pd{{display:flex;align-items:center;gap:3px;background:var(--bg);border-radius:6px;padding:3px 7px;font-size:.72rem;font-weight:700}}
  .pd-dot{{width:9px;height:9px;border-radius:50%;flex-shrink:0}}
  .pd-v .pd-dot{{background:#2ea84e}}.pd-b .pd-dot{{background:#3a7db8}}.pd-r .pd-dot{{background:#cc2200}}.pd-n .pd-dot{{background:#222}}
  .pd-v{{color:#1a7a38}}.pd-b{{color:#1a4a8a}}.pd-r{{color:#aa1800}}.pd-n{{color:#111}}
  .di-flags{{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:9px}}
  .di-flag{{font-size:.66rem;font-weight:700;background:var(--blue-light);color:var(--blue-dark);padding:3px 9px;border-radius:20px}}
  .di-flag-warn{{background:#fff4e6;color:#a05a2c}}
  .di-chips{{display:flex;flex-wrap:wrap;gap:5px;margin-bottom:2px}}
  .di-chip{{font-size:.68rem;font-weight:600;background:var(--wood-pale);color:var(--wood-dark)}}
  .di-chip{{padding:3px 9px;border-radius:20px}}
  .di-chip-more{{background:var(--blue-dark);color:white;font-weight:800}}
  .di-footer{{padding:10px 15px 13px;border-top:1px solid rgba(200,220,240,.5);display:flex;align-items:center;justify-content:space-between;background:linear-gradient(135deg,#f0f7ff,#f8f9ff)}}
  .di-price{{font-family:"DM Serif Display",serif;font-size:1.15rem;color:var(--blue-mid)}}
  .di-price-lbl{{font-size:.7rem;color:var(--text-light);margin-left:3px}}
  .di-go{{font-size:.78rem;font-weight:800;color:var(--blue-dark)}}
  .di-empty{{text-align:center;padding:40px 20px;color:var(--text-mid);font-size:.9rem}}
  .footer{{text-align:center;padding:26px 20px 20px;font-size:.8rem;color:var(--text-mid)}}
  .footer a{{color:var(--blue-dark);text-decoration:none;font-weight:600}}
  .sf-bottomnav{{position:fixed;bottom:0;left:0;right:0;background:white;display:flex;justify-content:space-around;align-items:center;padding:8px 0;box-shadow:0 -2px 10px rgba(0,0,0,.08);z-index:80}}
  .sf-bn-item{{text-decoration:none;font-size:1.3rem;padding:6px 10px}}
  .sf-bn-home-circle{{background:var(--blue-dark);color:white;border-radius:50%;width:42px;height:42px;display:flex;align-items:center;justify-content:center;font-size:1.2rem}}
</style>
</head>
<body>

<div class="di-hero">
  <a href="recherche.html" class="di-close" aria-label="Retour">✕</a>
  <h1>🏔️ Les grands domaines reliés</h1>
  <p>Plusieurs stations connectées skis aux pieds, sous un seul forfait. Le vrai critère quand on cherche du grand ski.</p>
  <div class="di-tot">
    <div><b>{len(DOMAINES)}</b><span>domaines</span></div>
    <div><b>{total_st}</b><span>stations reliées</span></div>
    <div><b>{total_km}</b><span>km cumulés</span></div>
  </div>
</div>

<div class="di-wrap">
  <div class="di-search-box">
    <input type="text" id="diSearch" class="di-search" placeholder="Rechercher un domaine, une station… (ex: Portes du Soleil, Avoriaz)" autocomplete="off">
    <button type="button" class="di-pays-btn" id="diPaysBtnMain">🌍 <span id="diPaysBtnLbl">Pays</span><span class="car">▾</span></button>
  </div>
  <div class="di-filters">
    <button class="di-f on" data-m="">Tous</button>
    {filtres}
  </div>
  <div class="di-count" id="diCount"></div>
  <div class="di-grid" id="diGrid">
    {cards_html}
  </div>
  <div class="di-empty" id="diEmpty" style="display:none">Aucun domaine dans ce massif.</div>
</div>

<footer class="footer">
  <strong>SnowFinder</strong> — Le guide complet des stations de ski en Europe<br>
  <a href="index.html">Accueil</a> · <a href="recherche.html">Recherche</a> · <a href="comparateur.html">Comparateur</a> · <a href="mentions-legales.html">Mentions légales</a><br>
  <span style="font-size:.7rem;opacity:.7">Données indicatives · Forfaits haute saison adulte · À vérifier sur le site officiel du domaine</span>
</footer>

<nav class="sf-bottomnav">
  <a href="recherche.html" class="sf-bn-item" title="Trouver ma station">🔍</a>
  <a href="enneigement.html" class="sf-bn-item" title="Météo &amp; enneigement">❄️</a>
  <a href="index.html" class="sf-bn-item sf-bn-home" title="Accueil"><span class="sf-bn-home-circle">🏡</span></a>
  <a href="tinder.html" class="sf-bn-item" title="Tinder du ski">💕</a>
  <a href="hebergement.html" class="sf-bn-item" title="Hébergement">🛏️</a>
</nav>

<script>
(function(){{
  var cards = [].slice.call(document.querySelectorAll('.di-card'));
  var btns  = [].slice.call(document.querySelectorAll('.di-f'));
  var count = document.getElementById('diCount');
  var empty = document.getElementById('diEmpty');
  var searchInput = document.getElementById('diSearch');
  var curM = '';
  function deacc(str){{ return (str||'').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g,''); }}
  // Filtre pays : même stockage que Recherche/Accueil (localStorage "sf_pays_v1"),
  // avec ici son propre sélecteur de drapeaux (domaines.html est une page autonome
  // qui ne charge pas le module JS partagé window.SFPays).
  var NOMS = {{FR:"France",CH:"Suisse",IT:"Italie",ES:"Espagne",AD:"Andorre",DE:"Allemagne",LI:"Liechtenstein",AT:"Autriche",SI:"Slovénie"}};
  var EMOJI = {{FR:"🇫🇷",CH:"🇨🇭",IT:"🇮🇹",ES:"🇪🇸",AD:"🇦🇩",DE:"🇩🇪",LI:"🇱🇮",AT:"🇦🇹",SI:"🇸🇮"}};
  var ORDER = ["FR","CH","IT","ES","AD","AT","DE","SI","LI"];
  var availablePays = (function(){{
    var seen = {{}};
    cards.forEach(function(c){{ (c.dataset.pays||"FR").split(" ").forEach(function(p){{ if(p) seen[p]=1; }}); }});
    return ORDER.filter(function(p){{ return seen[p]; }});
  }})();
  var pays = availablePays.slice();
  try {{ var v = JSON.parse(localStorage.getItem("sf_pays_v1")); if (Array.isArray(v) && v.length) pays = v.filter(function(p){{ return availablePays.indexOf(p)>-1; }}); if(!pays.length) pays = availablePays.slice(); }} catch(e) {{}}
  function savePays(){{ try{{ localStorage.setItem("sf_pays_v1", JSON.stringify(pays)); }}catch(e){{}} }}
  function paysOk(c){{
    return (c.dataset.pays || "FR").split(" ").some(function(p){{ return pays.indexOf(p) > -1; }});
  }}
  var paysBtn = document.getElementById('diPaysBtnMain');
  var paysBtnLbl = document.getElementById('diPaysBtnLbl');
  function majPaysBtn(){{
    if(paysBtn) paysBtn.style.display = availablePays.length < 2 ? 'none' : '';
    if(!paysBtnLbl) return;
    if(pays.length === availablePays.length) paysBtnLbl.textContent = 'Tous pays';
    else if(pays.length === 1) paysBtnLbl.textContent = EMOJI[pays[0]] || NOMS[pays[0]] || pays[0];
    else paysBtnLbl.textContent = pays.length + ' pays';
  }}
  function openPaysSheet(){{
    var ov = document.createElement('div');
    ov.className = 'di-pays-sheet-ov';
    ov.innerHTML = '<div class="di-pays-sheet" role="dialog" aria-modal="true" aria-label="Choix des pays">' +
      '<h3>Pays</h3><p>Touche un drapeau pour l\\'ajouter ou le retirer. Ton choix est mémorisé sur cet appareil.</p>' +
      '<div class="di-pays-row"></div>' +
      '<button type="button" class="sf-sheet-ok">Valider</button></div>';
    document.body.appendChild(ov);
    var prevOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    function renderRow(){{
      var row = ov.querySelector('.di-pays-row');
      row.innerHTML = availablePays.map(function(p){{
        var on = pays.indexOf(p) > -1;
        return '<button type="button" class="di-pays-flag'+(on?' on':'')+'" data-p="'+p+'"><span>'+(EMOJI[p]||'🏳️')+'</span><span>'+(NOMS[p]||p)+'</span></button>';
      }}).join('');
    }}
    renderRow();
    ov.addEventListener('click', function(e){{
      var f = e.target.closest && e.target.closest('.di-pays-flag[data-p]');
      if(f){{
        var p = f.getAttribute('data-p');
        var i = pays.indexOf(p);
        if(i>-1){{ if(pays.length>1) pays.splice(i,1); }} else pays.push(p);
        savePays(); renderRow(); majPaysBtn(); apply(curM);
        return;
      }}
      if(e.target === ov || (e.target.closest && e.target.closest('.sf-sheet-ok'))){{
        ov.remove(); document.body.style.overflow = prevOverflow;
      }}
    }});
  }}
  if(paysBtn) paysBtn.addEventListener('click', openPaysSheet);
  function apply(m){{
    curM = m;
    var q = deacc(searchInput ? searchInput.value.trim() : '');
    var n = 0;
    cards.forEach(function(c){{
      var ok = (!m || c.dataset.m === m) && paysOk(c) && (!q || (c.dataset.search || '').indexOf(q) > -1);
      c.style.display = ok ? '' : 'none';
      if (ok) n++;
    }});
    count.textContent = n + (n > 1 ? ' domaines' : ' domaine');
    empty.style.display = n ? 'none' : 'block';
  }}
  btns.forEach(function(b){{
    b.addEventListener('click', function(){{
      btns.forEach(function(x){{ x.classList.remove('on'); }});
      b.classList.add('on');
      apply(b.dataset.m);
    }});
  }});
  if(searchInput){{
    // La recherche filtre au fur et à mesure de la frappe, mais ne doit jamais faire
    // défiler la page pendant que l'utilisateur écrit (cf. focus mobile).
    searchInput.addEventListener('input', function(){{ apply(curM); }});
  }}
  majPaysBtn();
  apply('');
}})();
</script>

</body>
</html>"""


# Générer

# ── Bandeau du site (identique à index.html) ─────────────────────────────────
# Appliqué à chaque page générée juste avant l'écriture : remplace l'ancien
# petit bandeau (logo + app + ⭐) par le bandeau complet de l'accueil
# (logo + slogan, « L'app est dispo ! », ⚖️, ⭐, menu ☰ avec contact / notifs /
# mentions légales). Les compteurs restent gérés par le script de chaque page.
import re as _re_topbar
SF_TOPBAR_STYLE = r'''<style>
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
</style>'''
SF_TOPBAR_HTML = r'''<div class="sf-topbar" id="sfTopbar">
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
'''
SF_TOPBAR_MENU = r'''<div class="sf-sheet-overlay" id="sfMenuOverlay" onclick="closeSfMenu()"></div>
<div class="sf-sheet" id="sfMenuSheet">
  <div class="sf-sheet-handle"></div>
  <div class="sf-sheet-title">Menu</div>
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
</script>
'''
SF_TOPBAR_FULL = r'''<!-- ══ TOP BAR APP — identique à index.html (se cache au scroll vers le bas) ══ -->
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
_SF_OLD_CSS = _re_topbar.compile(r'^\s*(\.sf-topbar|@media\(max-width:480px\)\{\.sf-topbar-logo span)')
_SF_FONTS = '<link rel="preconnect" href="https://fonts.googleapis.com">\n<link href="https://fonts.googleapis.com/css2?family=DM+Serif+Display:ital@0;1&family=DM+Sans:wght@300;400;500;600&display=swap" rel="stylesheet">\n'


_SF_GA = '<!-- Google tag (gtag.js) -->\n<script async src="https://www.googletagmanager.com/gtag/js?id=G-S0C748Y0DX"></script>\n<script>try{if(localStorage.getItem("sf_cookie_consent")==="refused")window["ga-disable-G-S0C748Y0DX"]=true;}catch(e){}window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}gtag("js",new Date());gtag("config","G-S0C748Y0DX");</script>\n'


def add_ga(page_html):
    """Ajoute le tag Google Analytics s'il est absent."""
    if 'googletagmanager.com/gtag' not in page_html:
        page_html = page_html.replace('</head>', _SF_GA + '</head>', 1)
    return page_html


def harmonize_topbar(page_html):
    page_html = add_ga(page_html)
    if 'DM+Serif+Display' not in page_html:
        page_html = page_html.replace('</head>', _SF_FONTS + '</head>', 1)
    start = page_html.find('<div class="sf-topbar" id="sfTopbar">')
    if start == -1:
        b = page_html.index('>', page_html.index('<body')) + 1
        return page_html[:b] + '\n' + SF_TOPBAR_FULL + page_html[b:]
    page_html = '\n'.join(l for l in page_html.split('\n') if not _SF_OLD_CSS.match(l))
    start = page_html.find('<div class="sf-topbar" id="sfTopbar">')
    end = page_html.index('</div>', start) + len('</div>')
    return page_html[:start] + SF_TOPBAR_STYLE + '\n' + SF_TOPBAR_HTML + SF_TOPBAR_MENU + page_html[end:]

stations_dir = os.path.join(root_dir, 'stations')
os.makedirs(stations_dir, exist_ok=True)
count = 0
errors = []
for s in DATA:
    slug = slugify(s['name'])
    try:
        html = render_page(s)
        with open(os.path.join(stations_dir, f'{slug}.html'), 'w', encoding='utf-8') as f:
            f.write(harmonize_topbar(html))
        count += 1
    except Exception as e:
        errors.append(f"{s['name']}: {e}")

print(f"✓ {count}/{len(DATA)} pages générées dans stations/")

# Générer les fiches domaines
domaines_dir = os.path.join(root_dir, 'domaines')
os.makedirs(domaines_dir, exist_ok=True)
dcount = 0
derrors = []
for dslug, d in DOMAINES.items():
    try:
        dhtml = render_domaine_page(dslug, d)
        with open(os.path.join(domaines_dir, f'{dslug}.html'), 'w', encoding='utf-8') as f:
            f.write(harmonize_topbar(dhtml))
        dcount += 1
    except Exception as e:
        derrors.append(f"{dslug}: {e}")

print(f"✓ {dcount}/{len(DOMAINES)} fiches domaines générées dans domaines/")
if derrors:
    print("Erreurs domaines:", derrors)
if errors:
    print("Erreurs:", errors)

# Page « Nos stations partenaires » + données pour le bandeau d'accueil / la pastille de recherche

# Stations couvertes par la neige simulée Météo-France, avec les altitudes affichées sur les fiches (lu par enneigement.html)
try:
    with open(os.path.join(root_dir, 'nivo-stations.json'), 'w', encoding='utf-8') as f:
        json.dump({'_comment': 'Généré par generate_stations.py : nom → [massif Météo-France, altitude village, altitude sommet]', 'stations': NIVO_STATIONS_OUT}, f, ensure_ascii=False, separators=(',', ':'))
    print(f"✓ nivo-stations.json ({len(NIVO_STATIONS_OUT)} stations)")
except Exception as e:
    print("Erreur nivo-stations.json :", e)

try:
    with open(os.path.join(root_dir, 'partenaires.html'), 'w', encoding='utf-8') as f:
        f.write(harmonize_topbar(render_partenaires()))
    _pl = _partenaires_liste()
    with open(os.path.join(root_dir, 'partenaires-data.js'), 'w', encoding='utf-8') as f:
        f.write("window.SF_PARTNERS=" + json.dumps({"min": MIN_PARTENAIRES_AFFICHES, "list": _pl}, ensure_ascii=False) + ";\n")
    print(f"✓ partenaires.html + partenaires-data.js générés ({len(_pl)} station(s))")
except Exception as e:
    print("Erreur partenaires :", e)

# Générer la page index des domaines
try:
    with open(os.path.join(root_dir, 'domaines.html'), 'w', encoding='utf-8') as f:
        f.write(harmonize_topbar(render_domaines_index()))
    print("✓ domaines.html généré à la racine")
except Exception as e:
    print("Erreur domaines.html :", e)

# Page « Toutes les stations » (liens vers toutes les fiches, pour les visiteurs et Google)
try:
    with open(os.path.join(root_dir, 'toutes-les-stations.html'), 'w', encoding='utf-8') as f:
        f.write(render_toutes_stations())
    print("✓ toutes-les-stations.html généré à la racine")
except Exception as e:
    print("Erreur toutes-les-stations.html :", e)
