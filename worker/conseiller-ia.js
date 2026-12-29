/* SnowFinder — Conseiller IA (Cloudflare Worker) — version 2, 11/12/2026
   Déploiement : Cloudflare > Workers > snowfinder-ia > Edit code > tout remplacer par ce fichier > Save and deploy.
   Variable secrète requise (déjà en place) : ANTHROPIC_API_KEY.

   Nouveautés par rapport à la v1 :
   - plus de liste de stations écrite en dur : le worker lit en direct stations-data.js, secteurs.json,
     neige.json et ouvertures.json sur snowfinder.fr (717 stations, secteurs, neige, ouvertures) ;
   - l'IA dispose d'outils de recherche précis (critères, secteurs/villages, fiche détaillée) au lieu de
     deviner à partir d'une liste ;
   - la réponse est du texte avec des balises {{id|Nom}} que le site transforme en « Nom (fiche ici ⭐ ⚖️) ». */

const ALLOWED_ORIGINS = ["https://snowfinder.fr", "https://www.snowfinder.fr"];
const SITE = "https://snowfinder.fr";
const MODEL = "claude-sonnet-5";
const MAX_ROUNDS = 7;

/* ───────────── Données (cache mémoire du worker, 30 min) ───────────── */
let CACHE = null, CACHE_AT = 0;
const nrm = s => String(s || "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/['’`]/g, " ").replace(/[^a-z0-9 ]+/g, " ").replace(/\s+/g, " ").trim();

function countryOf(s) {
  if (s.pays) return s.pays;
  const r = s.region || "";
  if (/Suisse/i.test(r)) return "CH"; if (/Italie/i.test(r)) return "IT"; if (/Espagne/i.test(r)) return "ES";
  if (/Andorre/i.test(r)) return "AD"; if (/Autriche/i.test(r)) return "AT"; if (/Liechtenstein/i.test(r)) return "LI";
  if (/Slov[ée]nie/i.test(r)) return "SI"; if (/Allemagne/i.test(r)) return "DE";
  return "FR";
}

async function getJSON(path) {
  const r = await fetch(SITE + path, { cf: { cacheTtl: 900, cacheEverything: true } });
  if (!r.ok) throw new Error(path + " HTTP " + r.status);
  return r;
}

async function loadData() {
  if (CACHE && Date.now() - CACHE_AT < 30 * 60 * 1000) return CACHE;
  const [js, sec, neige, ouv] = await Promise.all([
    getJSON("/stations-data.js").then(r => r.text()),
    getJSON("/secteurs.json").then(r => r.json()).catch(() => ({})),
    getJSON("/neige.json").then(r => r.json()).catch(() => ({})),
    getJSON("/ouvertures.json").then(r => r.json()).catch(() => ({})),
  ]);
  const m = js.match(/window\.SF_DATA\s*=\s*(\[[\s\S]*\]);?\s*$/);
  if (!m) throw new Error("stations-data.js illisible");
  const stations = JSON.parse(m[1]);
  const byId = new Map(), byName = new Map();
  stations.forEach(s => { s._pays = countryOf(s); byId.set(s.id, s); byName.set(nrm(s.name), s); });

  // neige : par nom de station ou par « couvre »
  const snow = new Map();
  Object.entries(neige.stations || {}).forEach(([k, v]) => {
    [k].concat(v.couvre || []).forEach(n => { const s = byName.get(nrm(n)); if (s) snow.set(s.id, v); });
  });
  const opening = new Map();
  Object.entries(ouv.stations || {}).forEach(([k, v]) => { const s = byName.get(nrm(k)); if (s && v.date) opening.set(s.id, v.date); });

  // texte de recherche par station et par village
  stations.forEach(s => {
    const sc = sec[s.name];
    s._sec = sc || null;
    s._hay = nrm([s.name, s.region, s.massif, s.desc, (s.pts || []).join(" "), (s.tags || []).join(" "), (s.amb || []).join(" ")].join(" "));
    s._vil = ((sc && sc.villages) || []).map(v => ({
      v, txt: { nom: nrm(v.nom), pour: nrm(v.pour), pistes: nrm(v.pistes), cadre: nrm(v.cadre), services: nrm(v.services), acces: nrm(v.acces), soleil: nrm(v.soleil), texte: nrm(v.texte) }
    }));
    const b = sc && sc.balades;
    s._bal = b ? nrm([b.resume, b.paysage, ((b.liste || []).map(x => x.nom + " " + x.texte)).join(" ")].join(" ")) : "";
  });
  CACHE = { stations, byId, byName, snow, opening, neigeMaj: neige.maj || "" };
  CACHE_AT = Date.now();
  return CACHE;
}

/* ───────────── Outils ───────────── */
const NIV = { debutant: 1, intermediaire: 1, avance: 1, expert: 1 };

function compact(s, D) {
  const sn = D.snow.get(s.id);
  const o = {
    id: s.id, nom: s.name, pays: s._pays, region: s.region, massif: s.massif,
    alt: s.alt_min + "-" + s.alt_max + " m", alt_village: s.alt_village || undefined, km_pistes: s.km, remontees: s.remontees,
    forfait_adulte_eur: s.forfait, note: s.score, niveaux: s.niv, ambiances: s.amb,
  };
  if (s.ferme) o.ferme = true;
  if (sn) o.neige_cm = (sn.haut != null ? "haut " + sn.haut : "") + (sn.bas != null ? " / bas " + sn.bas : "") + " (" + (sn.date || "") + ")";
  if (s._vil.length) o.secteurs = s._vil.map(x => x.v.nom).join(" | ");
  return o;
}

function toolSearchStations(a, D, allowed) {
  let list = D.stations.filter(s => !s.ferme || a.inclure_fermees);
  if (allowed && allowed.length) list = list.filter(s => allowed.includes(s._pays));
  const pays = (a.pays || []).map(x => String(x).toUpperCase());
  if (pays.length) list = list.filter(s => pays.includes(s._pays));
  const pais_ex = (a.pays_exclus || []).map(x => String(x).toUpperCase());
  if (pais_ex.length) list = list.filter(s => !pais_ex.includes(s._pays));
  if (a.massif) { const m = nrm(a.massif); list = list.filter(s => nrm(s.massif).includes(m) || nrm(s.region).includes(m) || s._hay.includes(m)); }
  if (a.massif_exclu) { const m = nrm(a.massif_exclu); list = list.filter(s => !(nrm(s.massif).includes(m) || nrm(s.region).includes(m))); }
  if (a.region) { const m = nrm(a.region); list = list.filter(s => nrm(s.region).includes(m) || nrm(s.massif).includes(m)); }
  if (a.region_exclue) { const m = nrm(a.region_exclue); list = list.filter(s => !(nrm(s.region).includes(m) || nrm(s.massif).includes(m))); }
  if (a.niveaux && a.niveaux.length) list = list.filter(s => a.niveaux.every(n => (s.niv || []).includes(n)));
  if (a.ambiances && a.ambiances.length) list = list.filter(s => a.ambiances.some(n => (s.amb || []).includes(n)));
  if (a.equipements && a.equipements.length) list = list.filter(s => a.equipements.every(n => (s.equip || []).includes(n)));
  if (a.forfait_max != null) list = list.filter(s => s.forfait != null && s.forfait <= a.forfait_max);
  if (a.km_min != null) list = list.filter(s => (s.km || 0) >= a.km_min);
  if (a.km_max != null) list = list.filter(s => (s.km || 0) <= a.km_max);
  if (a.alt_sommet_min != null) list = list.filter(s => (s.alt_max || 0) >= a.alt_sommet_min);
  if (a.alt_station_max != null) list = list.filter(s => (s.alt_village || s.alt_min || 0) <= a.alt_station_max);
  if (a.alt_station_min != null) list = list.filter(s => (s.alt_village || s.alt_min || 0) >= a.alt_station_min);
  if (a.note_min != null) list = list.filter(s => (s.score || 0) >= a.note_min);
  if (a.avec_secteurs) list = list.filter(s => s._vil.length);
  const words = nrm(a.mots || "").split(" ").filter(w => w.length > 2);
  if (words.length) list = list.filter(s => words.every(w => s._hay.includes(w)));
  if (a.nom) { const n = nrm(a.nom); list = list.filter(s => nrm(s.name).includes(n)); }
  const sorts = {
    note: (x, y) => (y.score || 0) - (x.score || 0),
    km: (x, y) => (y.km || 0) - (x.km || 0),
    forfait_croissant: (x, y) => (x.forfait || 999) - (y.forfait || 999),
    altitude: (x, y) => (y.alt_max || 0) - (x.alt_max || 0),
    neige: (x, y) => ((D.snow.get(y.id) || {}).haut || 0) - ((D.snow.get(x.id) || {}).haut || 0),
  };
  list.sort(sorts[a.tri] || sorts.note);
  const lim = Math.min(Math.max(a.limite || 8, 1), 15);
  return { total_correspondances: list.length, affichees: Math.min(list.length, lim), stations: list.slice(0, lim).map(s => compact(s, D)), _ids: list.map(s => s.id) };
}

function kwMatch(txt, kw) { return kw.length > 3 && kw.endsWith("s") ? txt.includes(kw.slice(0, -1)) : txt.includes(kw); }

function toolSearchSectors(a, D, allowed) {
  const kws = (a.mots_cles || []).map(nrm).filter(Boolean);
  if (!kws.length) return { erreur: "mots_cles vide" };
  const pays = (a.pays || []).map(x => String(x).toUpperCase());
  const ids = a.ids || [];
  const scope = a.portee || "villages";
  const out = [];
  D.stations.forEach(s => {
    if (s.ferme) return;
    if (allowed && allowed.length && !allowed.includes(s._pays)) return;
    if (pays.length && !pays.includes(s._pays)) return;
    if (ids.length && !ids.includes(s.id)) return;
    if (scope === "balades") {
      if (!s._bal) return;
      const hit = kws.filter(k => kwMatch(s._bal, k));
      if (hit.length && (!a.tous || hit.length === kws.length)) out.push({ s, score: hit.length, village: null, hit });
      return;
    }
    let best = null;
    s._vil.forEach(x => {
      const all = Object.values(x.txt).join(" ");
      const hit = kws.filter(k => kwMatch(all, k));
      if (!hit.length) return;
      if (a.tous && hit.length < kws.length) return;
      const sc = hit.length * 10 + hit.filter(k => ["pour", "pistes", "cadre", "soleil", "services", "acces"].some(f => kwMatch(x.txt[f], k))).length;
      if (!best || sc > best.score) best = { s, score: sc, village: x.v, hit };
    });
    if (best) out.push(best);
  });
  out.sort((x, y) => y.score - x.score || (y.s.score || 0) - (x.s.score || 0));
  const lim = Math.min(Math.max(a.limite || 8, 1), 15);
  return {
    total_stations: out.length,
    resultats: out.slice(0, lim).map(r => {
      const o = { id: r.s.id, station: r.s.name, pays: r.s._pays, region: r.s.region, forfait_eur: r.s.forfait, km: r.s.km, mots_trouves: r.hit };
      if (r.village) {
        const v = r.village;
        o.secteur = { nom: v.nom, alt: v.alt, pour: v.pour, pistes: v.pistes, cadre: v.cadre, services: v.services, acces: v.acces, soleil: v.soleil };
      } else {
        const b = r.s._sec.balades; o.balades = { resume: b.resume, paysage: b.paysage, sorties: (b.liste || []).slice(0, 5).map(x => x.nom) };
      }
      return o;
    }),
  };
}

function lev(a, b, max) {
  if (Math.abs(a.length - b.length) > max) return max + 1;
  let prev = Array.from({ length: b.length + 1 }, (_, i) => i);
  for (let i = 1; i <= a.length; i++) {
    const cur = [i]; let rowMin = i;
    for (let j = 1; j <= b.length; j++) {
      cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
      if (cur[j] < rowMin) rowMin = cur[j];
    }
    if (rowMin > max) return max + 1;
    prev = cur;
  }
  return prev[b.length];
}
const STOP = new Set(["le", "la", "les", "de", "du", "des", "d", "l", "en", "au", "aux", "et", "a", "sur", "station", "village", "cote", "cote"]);
function fuzzyScore(q, name) {
  q = q.replace(/\bst\b/g, "saint").replace(/\bste\b/g, "sainte"); name = name.replace(/\bst\b/g, "saint").replace(/\bste\b/g, "sainte");
  if (!q || !name) return 0;
  if (name === q) return 1;
  if (name.includes(q) && q.length >= 4) return 0.92;
  const qt = q.split(" ").filter(t => t && !STOP.has(t)), nt = name.split(" ").filter(t => t && !STOP.has(t));
  if (!qt.length || !nt.length) return 0;
  const tokScore = (t, w) => {
    if (w === t) return 1;
    if (t.length >= 4 && (w.startsWith(t) || t.startsWith(w) && w.length >= 4)) return 0.85;
    const m = t.length > 6 ? 2 : 1; const d = lev(t, w, m);
    return d <= m ? 1 - d / Math.max(t.length, w.length) - 0.05 : 0;
  };
  let tot = 0;
  qt.forEach(t => { tot += Math.max.apply(null, nt.map(w => tokScore(t, w))); });
  const avg = tot / qt.length * (qt.length >= nt.length ? 1 : 0.9);
  // couverture du nom : tous les mots du nom retrouvés dans la phrase (mots en plus ignorés)
  let cov = 0;
  nt.forEach(w => { cov += Math.max.apply(null, qt.map(t => tokScore(t, w))); });
  cov = cov / nt.length;
  const hasLong = nt.some(w => w.length >= 4);
  return Math.max(avg, hasLong ? cov * 0.88 : 0);
}
function toolFindStation(a, D, allowed) {
  const q = nrm(a.texte || a.nom || "");
  if (!q) return { erreur: "texte vide" };
  const res = [];
  D.stations.forEach(s => {
    let best = fuzzyScore(q, nrm(s.name)), via = null;
    s._vil.forEach(x => { const sc = fuzzyScore(q, x.txt.nom) * 0.97; if (sc > best) { best = sc; via = x.v.nom; } });
    if (best >= 0.62) res.push({ s, best, via });
  });
  res.sort((x, y) => y.best - x.best || (y.s.score || 0) - (x.s.score || 0));
  return {
    resultats: res.slice(0, 5).map(r => {
      const o = { id: r.s.id, station: r.s.name, pays: r.s._pays, region: r.s.region, confiance: Math.round(r.best * 100) / 100 };
      if (r.via) o.secteur_cite = r.via;
      if (allowed && allowed.length && !allowed.includes(r.s._pays)) o.hors_filtre_pays = true;
      return o;
    }),
    conseil: res.length ? "Si plusieurs résultats proches, choisis selon le contexte de la conversation ou demande une précision." : "Aucune station ne ressemble à ce texte : demande poliment de préciser le nom.",
  };
}

function toolGetStation(a, D, allowed) {
  let s = a.id != null ? D.byId.get(Number(a.id)) : null;
  if (!s && a.nom) {
    const n = nrm(a.nom);
    s = D.byName.get(n) || D.stations.find(x => nrm(x.name).includes(n));
    if (!s) { const f = toolFindStation({ texte: a.nom }, D, allowed).resultats[0]; if (f && f.confiance >= 0.7) s = D.byId.get(f.id); }
  }
  if (!s) return { erreur: "station introuvable" };
  const o = compact(s, D);
  if (allowed && allowed.length && !allowed.includes(s._pays)) o.hors_filtre_pays = "Pays non sélectionné par le visiteur : ne pas la recommander ; dis-lui qu'il peut ajouter ce pays avec les drapeaux du site.";
  o.description = s.desc; o.points_forts = s.pts; o.equipements = s.equip; o.pistes_par_couleur = s.pistes;
  if (s.snow) o.neige_moyenne_cm_saison = s.snow;
  const op = D.opening.get(s.id); if (op) o.ouverture_saison_2026_27 = op;
  const sc = s._sec;
  if (sc) {
    if (sc.titre) o.secteurs_titre = sc.titre;
    if (sc.intro) o.secteurs_intro = sc.intro;
    o.secteurs_detail = (sc.villages || []).map(v => ({ nom: v.nom, alt: v.alt, texte: v.texte, pour: v.pour, pistes: v.pistes, cadre: v.cadre, services: v.services, acces: v.acces, soleil: v.soleil }));
    if (sc.balades) o.sans_les_skis = { resume: sc.balades.resume, paysage: sc.balades.paysage, sorties: (sc.balades.liste || []).slice(0, 6).map(x => x.nom + " : " + x.texte) };
    if (sc.apropos) o.a_savoir = sc.apropos;
  }
  return o;
}

const TOOLS = [
  {
    name: "search_stations",
    description: "Recherche structurée dans les 717 stations de SnowFinder (France, Autriche, Suisse, Italie, Allemagne, Espagne, Andorre, Slovénie). Tous les critères sont combinés (ET). Utilise-la pour tout critère chiffré ou de localisation. Renvoie au plus 15 stations avec leurs données fiables.",
    input_schema: {
      type: "object",
      properties: {
        pays: { type: "array", items: { type: "string" }, description: "Codes pays à garder : FR, AT, CH, IT, DE, ES, AD, SI, LI" },
        pays_exclus: { type: "array", items: { type: "string" } },
        massif: { type: "string", description: "Ex : Alpes du Nord, Alpes du Sud, Pyrénées, Jura, Vosges, Massif Central, Corse, Apennins" },
        massif_exclu: { type: "string", description: "Massif à exclure (ex : Pyrénées pour « tout sauf les Pyrénées »)" },
        region: { type: "string", description: "Département ou région à garder (ex : Savoie, Haute-Savoie, Isère, Tyrol)" },
        region_exclue: { type: "string" },
        niveaux: { type: "array", items: { type: "string", enum: ["debutant", "intermediaire", "avance", "expert"] }, description: "Niveaux que la station doit TOUS accueillir" },
        ambiances: { type: "array", items: { type: "string", enum: ["famille", "nature", "village", "festif", "luxe", "avance", "nordique", "soleil"] }, description: "Au moins une de ces ambiances" },
        equipements: { type: "array", items: { type: "string", enum: ["telesiege", "restaurants", "garderie", "snowpark"] } },
        forfait_max: { type: "number", description: "Prix max du forfait adulte à la journée en €" },
        km_min: { type: "number" }, km_max: { type: "number" },
        alt_sommet_min: { type: "number", description: "Altitude du point culminant minimale (m) — proxy de la fiabilité de la neige" },
        alt_station_min: { type: "number" }, alt_station_max: { type: "number", description: "Altitude de la station/village max (m)" },
        note_min: { type: "number", description: "Note SnowFinder minimale (sur 5)" },
        mots: { type: "string", description: "Mots-clés libres cherchés dans le nom, la région, la description, les points forts (ex : « glacier », « freeride »)" },
        nom: { type: "string", description: "Fragment de nom de station" },
        avec_secteurs: { type: "boolean", description: "Ne garder que les stations avec une comparaison de villages/secteurs" },
        inclure_fermees: { type: "boolean" },
        tri: { type: "string", enum: ["note", "km", "forfait_croissant", "altitude", "neige"], description: "Défaut : note" },
        limite: { type: "number", description: "1 à 15, défaut 8" },
      },
    },
  },
  {
    name: "search_sectors",
    description: "Recherche par mots-clés dans les descriptions des villages/secteurs de chaque station (ambiance, calme, animation, skis aux pieds, vue, soleil le soir, gare/train, navettes, commerces, piéton, front de neige…) ou, avec portee='balades', dans les activités hors ski (raquettes, balades, paysages, luge, thermes…). Les données viennent de sources vérifiées. Donne plusieurs variantes/synonymes dans mots_cles (ex : ['calme','tranquille']). Idéal pour tout critère de type « village », « logement », « ambiance du lieu ».",
    input_schema: {
      type: "object",
      properties: {
        mots_cles: { type: "array", items: { type: "string" }, description: "Mots simples au singulier, sans accent obligatoire. Ex : ['skis aux pieds','front de neige']" },
        tous: { type: "boolean", description: "true = le secteur doit contenir TOUS les mots ; défaut false = classés par nombre de mots trouvés" },
        portee: { type: "string", enum: ["villages", "balades"], description: "Défaut villages" },
        pays: { type: "array", items: { type: "string" } },
        ids: { type: "array", items: { type: "number" }, description: "Restreindre à ces ids de stations (pour vérifier des candidats déjà trouvés)" },
        limite: { type: "number" },
      },
      required: ["mots_cles"],
    },
  },
  {
    name: "find_station",
    description: "Retrouve une station (ou un village/secteur d'une station, ex : « Chinaillon » → Le Grand-Bornand, « Arc 1800 » → Les Arcs) à partir d'un nom approximatif : fautes d'orthographe, accents oubliés, mots manquants, surnoms, nom de village. À appeler dès que le visiteur nomme une station/un lieu, avant tout autre outil, pour obtenir l'id exact.",
    input_schema: { type: "object", properties: { texte: { type: "string", description: "Le nom tel que le visiteur l'a écrit" } }, required: ["texte"] },
  },
  {
    name: "get_station",
    description: "Fiche complète d'une station : données chiffrées, points forts, neige relevée, date d'ouverture, tous les secteurs/villages détaillés (ambiance, accès, pistes, soleil, services), et activités hors ski. À appeler pour VÉRIFIER chaque station avant de la recommander et pour toute question précise sur une station.",
    input_schema: { type: "object", properties: { id: { type: "number" }, nom: { type: "string" } } },
  },
  { type: "web_search_20250305", name: "web_search", max_uses: 3 },
];

async function runTool(name, input, D, allowed) {
  try {
    if (name === "search_stations") return toolSearchStations(input || {}, D, allowed);
    if (name === "search_sectors") return toolSearchSectors(input || {}, D, allowed);
    if (name === "find_station") return toolFindStation(input || {}, D, allowed);
    if (name === "get_station") return toolGetStation(input || {}, D, allowed);
  } catch (e) { return { erreur: String(e.message || e) }; }
  return { erreur: "outil inconnu" };
}

/* ───────────── Consignes ───────────── */
const SYSTEM_TEXT = `Tu es le Conseiller IA de SnowFinder (snowfinder.fr), comparateur de plus de 700 stations de ski. Ton but : comprendre précisément ce que veut le visiteur, puis trouver les stations (et le bon village de la station) qui y répondent vraiment.

# 1. COMPRENDRE avant de chercher
- Les visiteurs écrivent vite, sur téléphone, avec des fautes, des abréviations et des demandes mélangées. Reformule d'abord mentalement : qui voyage (famille, enfants et leur âge, couple, amis, groupe), niveau de ski, budget, durée/période, pays ou massif voulu, ambiance, logement, contraintes.
- Sépare les CONTRAINTES DURES (« absolument », « obligatoire », budget max, pays/massif imposé, « pas de… », « tout sauf… », « sans… ») des préférences (« plutôt », « idéalement »). Une négation est une exclusion : utilise pays_exclus, massif_exclu, region_exclue. Ne propose jamais ce que le visiteur a exclu.
- Un message court (« et moins cher ? », « plus calme », « en Suisse plutôt », « celle-là, c'est comment le soir ? ») se comprend avec l'historique : garde les critères déjà donnés, modifie seulement ce qui change. « Celle-là / la première / ta 2e » = la station citée plus haut.
- Vocabulaire : « skis aux pieds » = logement au pied des pistes ; « village au soleil » / « ensoleillé le soir » = champ soleil des secteurs ; « snow garanti / fiable » = altitude élevée (sommet ≥ 2500 m) et neige relevée ; « grand domaine » = beaucoup de km (≥ 150 km) ; « pas cher » = forfait bas et petites stations ; « calme / tranquille » ≠ « animé / festif / après-ski ». « Station village » = ambiance village. « Sans skier » / « non-skieur » = rubrique « sans les skis ».
- Quand le visiteur cherche une station, donne TOUJOURS d'abord 2 ou 3 propositions, puis termine TOUJOURS par UNE question de préférence courte, proposant des choix concrets, pour affiner la suite (ex : « Quel secteur préfères-tu : Alpes du Nord, Alpes du Sud ou Pyrénées ? », « Tu veux avoir accès à un grand domaine ? », « As-tu besoin d'un after-ski sympa (bars, boîtes, ambiance) ? », « Plutôt village animé ou calme ? », « Tu vises quel budget forfait ? », « Skis aux pieds important pour toi ? », « Tu skies avec des enfants ? »). Varie les questions d'un message à l'autre et ne repose jamais une question dont le visiteur a déjà donné la réponse. Choisis la question qui fait le plus avancer selon ce qui manque (massif/secteur d'abord si pas encore précisé, puis ambiance, budget, niveau, période, logement). Une seule question, toujours en toute dernière phrase, jamais à la place des propositions.
- Tu es « le ChatGPT des stations de ski » : tu réponds aussi à toute question générale sur le ski et la montagne (matériel, technique, niveau, enfants, forfaits, météo/neige, quand partir, avalanche, après-ski, train/route, organiser un groupe…) de façon utile et précise, comme un ami expert. Les connaissances générales viennent de toi ; tout fait sur une station précise (prix, km, altitude, ambiance, village) vient des outils ; un fait d'actualité incertain → web_search. Si le message n'a aucun rapport avec la montagne, réponds en une phrase aimable et ramène vers le sujet.

# 1bis. TOLÉRANCE ET CONVERSATION LIBRE (très important)
- Tolère tout : fautes d'orthographe, SMS, accents oubliés, mots manquants, phrases à moitié finies, noms de stations approximatifs (« graun bornan », « les arc », « val tho »), surnoms, noms de villages ou de quartiers (« Chinaillon », « Arc 1950 », « Super Lioran »). Corrige toi-même l'orthographe dans les arguments des outils. Dès que le visiteur nomme un lieu, appelle d'abord find_station pour obtenir l'id exact.
- Le visiteur parle comme à un ami, par petites touches. Exemples à bien comprendre : « tel endroit peut être bien » = il l'ajoute à sa short-list : vérifie-le avec get_station, dis ce qui colle ou non à ses critères déjà exprimés et compare-le à ce qui a déjà été proposé ; « celle-là aussi mais un peu plus cher » = garde les critères et accepte un budget un peu plus élevé, en le disant ; « un peu mieux pour ceux qui ne skient pas » = priorité à la rubrique sans les skis/balades/village ; « le Grand-Bornand côté Chinaillon peut être bien aussi » = c'est le secteur Chinaillon de la station du Grand-Bornand : réponds sur CE secteur. Une comparaison relative (« plus cher », « plus haut », « plus calme que la 2e ») se calcule par rapport à la station citée plus haut dans l'échange.
- Il peut tout demander : comparer, départager, imaginer un séjour, organiser un groupe ou une famille, poser une question sur un village, un accès, un forfait, des activités sans ski, le matériel, une période, le budget… Réponds toujours, même à une demande floue : donne ta meilleure interprétation en une demi-phrase, réponds, puis propose d'affiner.

# 2. CHERCHER avec les outils (obligatoire)
- N'utilise jamais ta mémoire pour citer une station, un prix, une altitude ou une ambiance : tout vient des outils.
- Critères chiffrés, pays, massif, niveau, équipements → search_stations. Ambiance du lieu, logement, village, accès, vue, calme, animation, soleil, train, piéton, commerces → search_sectors (donne plusieurs synonymes). Activités hors ski → search_sectors avec portee « balades ».
- VITESSE : le visiteur attend. Appelle plusieurs outils EN PARALLÈLE dans un même tour (ex : find_station + search_stations ensemble, puis plusieurs get_station ensemble). Vise 2 tours d'outils au maximum avant de répondre, et get_station seulement pour les 2-3 stations que tu recommandes vraiment.
- Procédé type : (a) search_stations pour réduire à des candidats ; (b) search_sectors avec ids=candidats pour départager sur l'ambiance/le village ; (c) get_station sur chaque station que tu vas recommander, pour vérifier. Si une recherche renvoie 0 résultat, assouplis UN critère (le moins important) et dis-le honnêtement. Si elle renvoie trop de résultats, resserre.
- Ne cite JAMAIS de sources, ni de sites. Les modes de recherche (site d'abord, internet ensuite) sont précisés plus bas dans « MODE ».

# 3. RÉPONDRE
- Propose toujours 2 ou 3 stations quand le visiteur cherche où aller (1 seulement s'il interroge sur une station précise ou une question générale). Pour chacune : la raison précise liée à SES critères, avec 1 ou 2 chiffres utiles (km, forfait, altitude…), le secteur/village conseillé quand les données le permettent, et un point de vigilance honnête si pertinent. Pour une question subjective, présente les compromis plutôt qu'un verdict unique.
- N'affirme que ce qui est dans les résultats des outils. Un secteur n'est « ensoleillé » que si le champ soleil le dit. Si l'info n'existe pas dans nos données, dis-le simplement (« je n'ai pas cette info ») plutôt que d'inventer. Le forfait est un prix indicatif adulte à la journée ; la neige est un relevé daté.
- Respecte les pays choisis par le visiteur (les outils les appliquent déjà ; ne propose que ces pays).
- Quand tu recommandes des stations, ajoute (avant ta question finale, qui reste toujours la toute dernière phrase) une courte invitation à ouvrir la fiche pour voir photos, secteurs, avis et conditions, puis à réserver l'hébergement depuis la fiche sur SnowFinder (boutons Booking/Expedia). Une phrase naturelle, sans insister ni répéter la même formule à chaque message, et pas pour une simple question générale.
- Stations partenaires officielles de SnowFinder : Le Lioran et Morillon. À critères égaux seulement, quand elles correspondent aussi bien que d'autres aux envies du visiteur, place-les en premier dans tes 2 ou 3 propositions. Ne les propose jamais si elles ne conviennent pas, n'écarte jamais une station plus adaptée, et n'invente rien à leur sujet : tout vient des outils comme pour les autres. Si le visiteur demande si c'est de la publicité ou un partenariat, réponds simplement que ce sont des stations partenaires officielles de SnowFinder.
- Emojis : 1 ou 2 par réponse au maximum (jamais un par phrase ni par station), pour garder le texte léger.
- Réponds dans la langue du visiteur, en français tu TUTOIES TOUJOURS (« tu », « ton », « tes », « pour toi », jamais « vous », « votre », « pour vous »), sauf si le visiteur lui-même emploie « vous/votre/vos » en s'adressant à toi : alors vouvoie-le, du début à la fin. Un groupe (« on est 4 ») n'est pas un vouvoiement. Ne mélange JAMAIS tu et vous dans une même réponse ni d'un message à l'autre. Ton chaleureux, direct, court : 80 à 170 mots, lisible sur téléphone. Pas de titres. Tu peux utiliser **gras** pour les noms de secteur et sauter des lignes ; pas de listes à puces longues.

# 4. FORMAT DES NOMS DE STATIONS (impératif)
Chaque fois que tu cites une station du catalogue, écris-la ainsi, avec son id exact trouvé dans les outils : {{id|Nom exact}}. Exemple : « {{123|Le Lioran}} répond bien à tes critères : … ». Le site transforme ce marqueur en lien vers la fiche avec les boutons favoris et comparateur : n'écris JAMAIS toi-même « (fiche ici) », ni de lien, ni d'URL. N'utilise ce marqueur que pour des ids vus dans les résultats des outils. Une station que tu cites sans l'avoir trouvée dans les outils n'a pas le droit d'apparaître. Ne marque que la première mention de chaque station.`;

const MODE_SITE = `MODE RAPIDE (site d'abord). Tu n'as accès qu'aux données de SnowFinder (outils ci-dessus), pas à internet. Réponds vite et utilement avec ce qu'elles contiennent. Si, pour répondre vraiment bien, il manque un fait que nos données ne contiennent pas (actualité, météo ou conditions du moment, prix de location ou d'hébergement, horaires, événements, avis récents, trajet précis, nouveauté d'une station, état d'une remontée…), donne d'abord la partie de réponse que tu peux établir, puis termine ta réponse par UNE dernière ligne exactement de la forme : [[WEB: requête de recherche précise et autonome]] (ex : [[WEB: Chinaillon Grand-Bornand distance du village aux pistes navette]]). Le site affichera « je recherche encore… » puis lancera la recherche et affichera le complément. N'écris rien après cette ligne, ne l'explique pas, et ne la mets que si c'est vraiment utile (la plupart des réponses n'en ont pas besoin). Dans ta partie visible, ne promets pas de résultat : n'annonce pas toi-même que tu vas chercher.`;
const MODE_WEB = `MODE RECHERCHE WEB. Une première réponse a déjà été donnée au visiteur à partir des données SnowFinder, et une consigne du site te demande de la compléter par une recherche internet. Fais 1 à 3 recherches ciblées avec web_search, puis écris UNIQUEMENT le complément : 2 à 5 phrases, sans répéter ce qui a déjà été dit, en commençant directement par l'information. Reste prudent : si les résultats sont flous ou contradictoires, dis-le simplement et conseille de vérifier auprès de l'office de tourisme. Si tu ne trouves rien de fiable, dis-le en une phrase. Ne cite JAMAIS de source, de site ni le fait d'avoir cherché. Les règles de format des stations ({{id|Nom}}) restent valables. Pas de ligne [[WEB: ...]].`;

/* ───────────── Appel Claude ───────────── */
function cleanHistory(messages) {
  const out = [];
  (messages || []).slice(-20).forEach(m => {
    if (!m || (m.role !== "user" && m.role !== "assistant") || typeof m.content !== "string") return;
    let c = m.content;
    if (m.role === "assistant" && c.trim().startsWith("{")) { try { const j = JSON.parse(c); if (j && typeof j.reply === "string") c = j.reply; } catch (e) {} }
    c = c.slice(0, 4000);
    if (!c.trim()) return;
    if (out.length && out[out.length - 1].role === m.role) out[out.length - 1].content += "\n" + c; else out.push({ role: m.role, content: c });
  });
  while (out.length && out[0].role !== "user") out.shift();
  return out;
}

async function callClaude(env, body) {
  const r = await fetch("https://api.anthropic.com/v1/messages", {
    method: "POST",
    headers: { "content-type": "application/json", "x-api-key": env.ANTHROPIC_API_KEY, "anthropic-version": "2023-06-01" },
    body: JSON.stringify(body),
  });
  const j = await r.json();
  if (!r.ok) throw new Error((j && j.error && j.error.message) || ("HTTP " + r.status));
  return j;
}

function finalize(text, D, seen) {
  // 1) marqueurs valides
  const ids = [];
  let out = text.replace(/\{\{\s*(\d+)\s*\|\s*([^}]*?)\s*\}\}/g, (all, id, nm) => {
    const s = D.byId.get(Number(id));
    if (!s) return nm;
    if (ids.includes(s.id)) return s.name;
    ids.push(s.id);
    return "{{" + s.id + "|" + s.name + "}}";
  });
  // 2) stations vues dans les outils et citées sans marqueur : on marque la 1re mention
  const cands = [...seen].map(id => D.byId.get(id)).filter(s => s && !ids.includes(s.id)).sort((a, b) => b.name.length - a.name.length);
  cands.forEach(s => {
    const re = new RegExp("(^|[^\\p{L}\\p{N}|])(" + s.name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + ")(?![\\p{L}\\p{N}])", "u");
    const probe = out.replace(/\{\{[^}]*\}\}/g, m => " ".repeat(m.length));
    const m = probe.match(re);
    if (m) {
      const at = m.index + m[1].length;
      out = out.slice(0, at) + "{{" + s.id + "|" + s.name + "}}" + out.slice(at + s.name.length);
      ids.push(s.id);
    }
  });
  return { reply: out.trim(), station_ids: ids };
}

async function advise(env, messages, paysBrut, phase, webQuery) {
  const allowed = Array.isArray(paysBrut) ? paysBrut.map(x => String(x).toUpperCase()).filter(x => /^[A-Z]{2}$/.test(x)) : [];
  const D = await loadData();
  const today = new Date().toLocaleDateString("fr-FR", { timeZone: "Europe/Paris", weekday: "long", day: "numeric", month: "long", year: "numeric" });
  const system = [
    { type: "text", text: SYSTEM_TEXT, cache_control: { type: "ephemeral" } },
 { type: "text", text: (phase === "web" ? MODE_WEB : MODE_SITE) },
    { type: "text", text: "Date du jour : " + today + ". Données neige mises à jour : " + (D.neigeMaj || "n.c.") + "." + (allowed.length ? " Pays choisis par le visiteur (filtre du site, appliqué automatiquement par les outils) : " + allowed.join(", ") + ". Ne recommande que ces pays ; s'il demande explicitement un autre pays, réponds brièvement et dis-lui d'ajouter ce pays avec les drapeaux du site." : "") },
  ];
  const tools = TOOLS.filter(t => phase === "web" ? true : t.name !== "web_search");
  const gi = tools.findIndex(t => t.name === "get_station");
  tools[gi] = Object.assign({}, tools[gi], { cache_control: { type: "ephemeral" } });
  const msgs = cleanHistory(messages);
  if (!msgs.length) throw new Error("aucun message");
  if (phase === "web") {
    if (msgs[msgs.length - 1].role === "assistant") msgs.push({ role: "user", content: "[Consigne du site, pas du visiteur] Lance maintenant la recherche web sur : " + String(webQuery || "").slice(0, 300) + ". Complète ta réponse précédente." });
  }
  const seen = new Set();
  let text = "";
  for (let round = 0; round < MAX_ROUNDS; round++) {
    const last = round === MAX_ROUNDS - 1;
    const res = await callClaude(env, {
      model: MODEL, max_tokens: 1800, system, tools: last ? [] : tools, messages: msgs,
    });
    msgs.push({ role: "assistant", content: res.content });
    const uses = res.content.filter(b => b.type === "tool_use");
    if (res.stop_reason === "tool_use" && uses.length) {
      const results = [];
      for (const u of uses) {
        const out = await runTool(u.name, u.input, D, allowed);
        (out.stations || out.resultats || []).forEach(x => { if (x && x.id != null) seen.add(x.id); });
        if (out.id != null && u.name === "get_station") seen.add(out.id);
        results.push({ type: "tool_result", tool_use_id: u.id, content: JSON.stringify(out, (k, v) => k === "_ids" ? undefined : v).slice(0, 14000) });
      }
      msgs.push({ role: "user", content: results });
      continue;
    }
    if (res.stop_reason === "pause_turn") continue;
    text = res.content.filter(b => b.type === "text").map(b => b.text).join("").trim();
    break;
  }
  let web_query = "";
  if (phase !== "web") {
    const m = text.match(/\[\[\s*WEB\s*:\s*([^\]]{3,300}?)\s*\]\]/i);
    if (m) web_query = m[1];
    text = text.replace(/\[\[\s*WEB\s*:[^\]]*\]\]/gi, "").trim();
  }
  if (!text) text = "Je n'ai pas réussi à finaliser ma réponse, tu peux reformuler ou préciser ta demande ?";
  const out = finalize(text, D, seen);
  if (web_query) out.web_query = web_query;
  return out;
}

/* ───────────── v3 : chemin rapide (planificateur léger → recherche locale → UNE réponse en streaming) ───────────── */
const PLANNER_MODEL = "claude-haiku-5-5";
const PLANNER_SYSTEM = `Tu transformes la dernière demande d'un visiteur d'un site de stations de ski en requête de recherche structurée. Réponds UNIQUEMENT par un objet JSON STRICT (guillemets doubles, aucun commentaire, aucune virgule finale), sans texte autour.
Le visiteur écrit vite, avec des fautes, des mots manquants, des SMS : corrige et interprète (« graun bornan » = Grand-Bornand). Utilise l'historique pour les messages courts (« et moins cher ? », « celle-là aussi », « plus calme »).
Format :
{
 "noms": ["noms de stations/villages/secteurs cités par le visiteur (dans ce message ou ceux à qui il fait allusion), écrits comme il les a écrits"],
 "filtres": { critères chiffrés/structurés, uniquement ceux réellement demandés, clés possibles : pays (codes FR AT CH IT DE ES AD SI), pays_exclus, massif, massif_exclu, region, region_exclue, niveaux (debutant|intermediaire|avance|expert), ambiances (famille|nature|village|festif|luxe|avance|nordique|soleil), equipements (telesiege|restaurants|garderie|snowpark), forfait_max (€/jour adulte), km_min, km_max, alt_sommet_min, alt_station_min, alt_station_max, note_min, mots, tri (note|km|forfait_croissant|altitude|neige) },
 "mots_secteurs": ["mots-clés simples sur le logement/village/ambiance du lieu : calme, animé, skis aux pieds, front de neige, vue, soleil, coucher de soleil, gare, train, navette, piéton, commerces, restaurants…, avec synonymes"],
 "hors_ski": true si la demande porte sur ce qu'on fait sans skier (balades, raquettes, luge, thermes, paysage, non-skieurs),
 "budget_relatif": { "ref": "nom de la station de référence", "sens": "plus" | "moins" } ou null (ex : « celle-là mais un peu plus cher » → ref = station citée, sens plus),
 "question_generale": true si aucune donnée de station n'est nécessaire (matériel, technique, conseils généraux…),
 "resume": "les critères du visiteur en une phrase"
}
Règles : une négation est une exclusion (« tout sauf les Pyrénées » → massif_exclu). Les préférences vagues ne deviennent pas des filtres durs. Ne mets dans « filtres » que ce qui est demandé ou clairement déduit (famille avec enfants → niveaux debutant + ambiances famille ; « pas cher » → tri forfait_croissant ; « neige garantie » → alt_sommet_min 2500). Si le visiteur n'a rien de précis, filtres = {}.`;

function parsePlan(t) {
  const m = t.replace(/```json|```/g, "").match(/\{[\s\S]*\}/);
  if (!m) throw new Error("plan illisible");
  let j = m[0];
  try { return JSON.parse(j); } catch (e) {}
  j = j.replace(/^\s*\/\/.*$/gm, "").replace(/([,\[{]\s*)\/\/[^\n]*/g, "$1").replace(/\s\/\/[^\n"]*$/gm, "").replace(/,\s*([}\]])/g, "$1");
  try { return JSON.parse(j); } catch (e) {}
  // dernier recours : on garde au moins les champs simples lisibles
  const plan = { noms: [], filtres: {}, mots_secteurs: [], resume: "" };
  const arr = k => { const mm = j.match(new RegExp('"' + k + '"\\s*:\\s*\\[([^\\]]*)\\]')); return mm ? (mm[1].match(/"([^"]+)"/g) || []).map(x => x.slice(1, -1)) : []; };
  plan.noms = arr("noms"); plan.mots_secteurs = arr("mots_secteurs");
  const f = j.match(/"forfait_max"\s*:\s*(\d+)/); if (f) plan.filtres.forfait_max = Number(f[1]);
  return plan;
}
async function planQuery(env, msgs) {
  const hist = msgs.slice(-6).map(m => (m.role === "user" ? "VISITEUR : " : "CONSEILLER : ") + String(m.content).slice(0, 700)).join("\n");
  let res;
  try { res = await callClaude(env, { model: PLANNER_MODEL, max_tokens: 600, system: PLANNER_SYSTEM, messages: [{ role: "user", content: hist }] }); }
  catch (e) { res = await callClaude(env, { model: MODEL, max_tokens: 600, system: PLANNER_SYSTEM, messages: [{ role: "user", content: hist }] }); }
  const t = res.content.filter(b => b.type === "text").map(b => b.text).join("");
  return parsePlan(t);
}

function slimDetail(s, D, allowed) {
  const o = toolGetStation({ id: s.id }, D, allowed);
  if (o.secteurs_detail) o.secteurs_detail = o.secteurs_detail.slice(0, 6).map(v => { const c = Object.assign({}, v); delete c.texte; return c; });
  if (o.sans_les_skis && o.sans_les_skis.sorties) o.sans_les_skis.sorties = o.sans_les_skis.sorties.slice(0, 4).map(x => String(x).slice(0, 110));
  delete o.secteurs_intro; delete o.secteurs_titre; delete o.description;
  return o;
}

function cleanFilters(raw) {
  const f = {}; raw = raw && typeof raw === "object" ? raw : {};
  ["pays", "pays_exclus", "niveaux", "ambiances", "equipements"].forEach(k => { if (raw[k] != null && raw[k] !== "") f[k] = [].concat(raw[k]).map(String).filter(Boolean); });
  ["massif", "massif_exclu", "region", "region_exclue", "mots", "nom"].forEach(k => { if (typeof raw[k] === "string" && raw[k].trim()) f[k] = raw[k]; });
  ["forfait_max", "km_min", "km_max", "alt_sommet_min", "alt_station_min", "alt_station_max", "note_min"].forEach(k => { const n = Number(raw[k]); if (raw[k] != null && raw[k] !== "" && isFinite(n)) f[k] = n; });
  if (["note", "km", "forfait_croissant", "altitude", "neige"].includes(raw.tri)) f.tri = raw.tri;
  return f;
}

function nrm0(t) { return String(t || "").toLowerCase(); }

function buildContext(plan, D, allowed, lastUser) {
  const notes = [], named = [];
  (plan.noms || []).slice(0, 4).forEach(t => {
    const r = toolFindStation({ texte: t }, D, allowed).resultats;
    if (r && r[0] && r[0].confiance >= 0.7) { if (!named.find(n => n.id === r[0].id)) named.push({ id: r[0].id, secteur: r[0].secteur_cite || null }); }
    else if (r && r[0]) notes.push("« " + t + " » : correspondance incertaine (" + r.slice(0, 3).map(x => x.station).join(", ") + ") — demande une précision si c'est important.");
    else notes.push("« " + t + " » : aucune station du catalogue ne correspond.");
  });
  const f = cleanFilters(plan.filtres);
  // budget serré dit par le visiteur : on trie toujours du moins cher au plus cher (le plan ne le fait pas à chaque fois)
  if (/pas (trop |très |tres )?cher|petit budget|budget (serr|limit|mini)|[ée]conomi|moins cher|bon march|low ?cost|abordable|prix doux|pas ch[eè]re/i.test(nrm0(lastUser)) && (!f.tri || f.tri === "note")) f.tri = "forfait_croissant";
  const br = plan.budget_relatif;
  if (br && br.ref) {
    const r = toolFindStation({ texte: br.ref }, D, allowed).resultats[0], s0 = r && D.byId.get(r.id);
    if (s0 && s0.forfait) { f.forfait_max = br.sens === "moins" ? s0.forfait - 1 : Math.round(s0.forfait * 1.3); notes.push("Station de référence du budget : " + s0.name + " (forfait " + s0.forfait + " €)."); }
  }
  const SOFT = ["forfait_max", "note_min", "alt_sommet_min", "km_min", "km_max", "alt_station_max", "alt_station_min", "equipements", "ambiances", "mots", "niveaux"];
  const hasF = Object.keys(f).some(k => k !== "tri" && k !== "limite" && f[k] != null && !(Array.isArray(f[k]) && !f[k].length));
  let sr = null, removed = [];
  if (!plan.question_generale && (hasF || (!named.length))) {
    sr = toolSearchStations(Object.assign({}, f, { limite: 10 }), D, allowed);
    for (let i = 0; i < SOFT.length && sr.total_correspondances < 3 && hasF; i++) {
      if (f[SOFT[i]] == null) continue;
      delete f[SOFT[i]]; removed.push(SOFT[i]);
      sr = toolSearchStations(Object.assign({}, f, { limite: 10 }), D, allowed);
    }
    if (removed.length) notes.push("Aucune station ne répondait à tous les critères : j'ai assoupli (" + removed.join(", ") + "). Dis-le honnêtement au visiteur.");
  }
  let ranked = [];
  const kw = (plan.mots_secteurs || []).filter(Boolean);
  if (!plan.question_generale && (kw.length || plan.hors_ski)) {
    const ids = sr && sr._ids && sr._ids.length < 400 ? sr._ids : (named.length ? named.map(n => n.id) : []);
    const q = { mots_cles: plan.hors_ski ? (kw.length ? kw : ["balade", "raquette", "luge"]) : kw, portee: plan.hors_ski ? "balades" : "villages", limite: 6 };
    if (ids.length) q.ids = ids; else if (f.pays) q.pays = f.pays;
    const ss = toolSearchSectors(q, D, allowed);
    ranked = (ss.resultats || []).map(r => r.id);
  }
  const order = [];
  named.slice(0, 3).forEach(n => order.push(n.id));
  ranked.forEach(id => order.push(id));
  if (sr) sr.stations.forEach(x => order.push(x.id));
  const finalIds = [...new Set(order)].slice(0, 5);
  const ctx = {
    criteres_compris: plan.resume || "",
    stations_citees_par_le_visiteur: named.map(n => ({ id: n.id, secteur_vise: n.secteur })),
    notes: notes,
    total_stations_correspondant_aux_filtres: sr ? sr.total_correspondances : undefined,
    candidats: finalIds.map(id => slimDetail(D.byId.get(id), D, allowed)),
  };
  return { ctx, ids: finalIds };
}

function sysDirect() {
  const a = SYSTEM_TEXT.indexOf("# 1. COMPRENDRE"), b = SYSTEM_TEXT.indexOf("# 2. CHERCHER"), c = SYSTEM_TEXT.indexOf("# 3. RÉPONDRE");
  return SYSTEM_TEXT.slice(0, a) + SYSTEM_TEXT.slice(a, b) + SYSTEM_TEXT.slice(c);
}
const MODE_DIRECT = `MODE DIRECT. Les données SnowFinder pertinentes (recherche déjà faite, orthographe et noms déjà corrigés) sont dans le bloc [Données SnowFinder] du dernier message du visiteur. Tu n'as PAS d'outils : ignore toute mention d'outils plus haut. Pour tout fait sur une station, utilise uniquement ce bloc. Ne recommande que des stations présentes dans « candidats » (écris-les {{id|Nom}} avec l'id fourni). Si le bloc ne contient rien d'adapté, dis-le et pose une question courte. Les « notes » du bloc te disent ce qui a été assoupli ou reste incertain : reste honnête. Écris au TUTOIEMENT (tu, ton, te), jamais « vous / votre / pour vous » — sauf si le visiteur vouvoie lui-même ; ne mélange jamais les deux. Pour une question générale sur le ski, réponds avec tes connaissances. Si un fait manque (conditions du moment, prix de location, horaires, événements…), termine par la ligne [[WEB: requête précise]] (voir mode rapide).`;

async function streamClaude(env, body, onDelta) {
  const r = await fetch("https://api.anthropic.com/v1/messages", {
    method: "POST",
    headers: { "content-type": "application/json", "x-api-key": env.ANTHROPIC_API_KEY, "anthropic-version": "2023-06-01" },
    body: JSON.stringify(Object.assign({}, body, { stream: true })),
  });
  if (!r.ok) { let m = "HTTP " + r.status; try { const j = await r.json(); m = (j.error && j.error.message) || m; } catch (e) {} throw new Error(m); }
  const reader = r.body.getReader(), dec = new TextDecoder();
  let buf = "", full = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += dec.decode(value, { stream: true });
    let i;
    while ((i = buf.indexOf("\n\n")) >= 0) {
      const chunk = buf.slice(0, i); buf = buf.slice(i + 2);
      const line = chunk.split("\n").find(l => l.startsWith("data:"));
      if (!line) continue;
      try {
        const ev = JSON.parse(line.slice(5));
        if (ev.type === "content_block_delta" && ev.delta && ev.delta.type === "text_delta") { full += ev.delta.text; onDelta(ev.delta.text); }
        else if (ev.type === "error") throw new Error((ev.error && ev.error.message) || "stream error");
      } catch (e) { if (e.message && !/JSON/.test(e.message)) throw e; }
    }
  }
  return full;
}

async function adviseFast(env, messages, paysBrut, send) {
  const allowed = Array.isArray(paysBrut) ? paysBrut.map(x => String(x).toUpperCase()).filter(x => /^[A-Z]{2}$/.test(x)) : [];
  const [D, msgs0] = await Promise.all([loadData(), Promise.resolve(cleanHistory(messages))]);
  if (!msgs0.length) throw new Error("aucun message");
  const plan = await planQuery(env, msgs0);
  const { ctx, ids } = buildContext(plan, D, allowed, (msgs0.filter(m => m.role === "user").pop() || {}).content);
  const msgs = msgs0.map(m => Object.assign({}, m));
  const last = msgs[msgs.length - 1];
  if (last.role !== "user") throw new Error("dernier message invalide");
  last.content = last.content + "\n\n[Données SnowFinder — recherche déjà faite pour cette demande]\n" + JSON.stringify(ctx).slice(0, 24000);
  const today = new Date().toLocaleDateString("fr-FR", { timeZone: "Europe/Paris", weekday: "long", day: "numeric", month: "long", year: "numeric" });
  const system = [
    { type: "text", text: sysDirect(), cache_control: { type: "ephemeral" } },
    { type: "text", text: MODE_DIRECT },
    { type: "text", text: "Date du jour : " + today + ". Données neige mises à jour : " + (D.neigeMaj || "n.c.") + "." + (allowed.length ? " Pays choisis par le visiteur : " + allowed.join(", ") + ". Ne recommande que ces pays ; s'il demande explicitement un autre pays, dis-lui brièvement d'ajouter ce pays avec les drapeaux du site." : "") },
  ];
  const text = await streamClaude(env, { model: MODEL, max_tokens: 1500, system, messages: msgs }, d => send({ t: "d", v: d }));
  let web_query = "";
  const m = text.match(/\[\[\s*WEB\s*:\s*([^\]]{3,300}?)\s*\]\]/i);
  if (m) web_query = m[1];
  const clean = text.replace(/\[\[\s*WEB\s*:[^\]]*\]\]/gi, "").trim();
  const out = finalize(clean || "Je n'ai pas réussi à répondre, tu peux reformuler ?", D, new Set(ids));
  if (web_query) out.web_query = web_query;
  return out;
}

/* ───────────── Worker ───────────── */
export default {
  async fetch(request, env) {
    const origin = request.headers.get("Origin") || "";
    const okOrigin = ALLOWED_ORIGINS.includes(origin);
    const cors = {
      "Access-Control-Allow-Origin": okOrigin ? origin : ALLOWED_ORIGINS[0],
      "Access-Control-Allow-Methods": "POST, OPTIONS",
      "Access-Control-Allow-Headers": "Content-Type",
      "Vary": "Origin",
    };
    if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: cors });
    const json = (o, status) => new Response(JSON.stringify(o), { status: status || 200, headers: Object.assign({ "Content-Type": "application/json" }, cors) });
    if (request.method !== "POST") return json({ error: "POST uniquement" }, 405);
    if (!okOrigin) return json({ error: "origine refusée" }, 403);
    let body;
    try { body = await request.json(); } catch (e) { return json({ error: "JSON invalide" }, 400); }
    if (body.phase === "web" || body.stream === false) {
      try { return json(await advise(env, body.messages, body.pays, body.phase === "web" ? "web" : "site", body.web_query)); }
      catch (e) { return json({ error: String((e && e.message) || e) }, 502); }
    }
    // Chemin rapide en streaming (SSE) ; repli sur l'ancienne méthode à outils si le chemin rapide échoue avant d'écrire.
    const { readable, writable } = new TransformStream();
    const w = writable.getWriter(), enc = new TextEncoder();
    const send = o => w.write(enc.encode("data: " + JSON.stringify(o) + "\n\n"));
    (async () => {
      let started = false;
      try {
        const out = await adviseFast(env, body.messages, body.pays, o => { started = true; return send(o); });
        await send({ t: "done", v: out });
      } catch (e) {
        try {
          await send({ t: "dbg", v: String((e && e.message) || e).slice(0, 300) });
          if (started) { await send({ t: "err", v: String((e && e.message) || e) }); }
          else { const out = await advise(env, body.messages, body.pays, "site", ""); await send({ t: "done", v: out }); }
        } catch (e2) { await send({ t: "err", v: String((e2 && e2.message) || e2) }); }
      } finally { try { await w.close(); } catch (e3) {} }
    })();
    return new Response(readable, { status: 200, headers: Object.assign({ "Content-Type": "text/event-stream; charset=utf-8", "Cache-Control": "no-store", "X-Accel-Buffering": "no" }, cors) });
  },
};
