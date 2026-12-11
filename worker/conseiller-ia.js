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
  return { total_correspondances: list.length, affichees: Math.min(list.length, lim), stations: list.slice(0, lim).map(s => compact(s, D)) };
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

function toolGetStation(a, D, allowed) {
  let s = a.id != null ? D.byId.get(Number(a.id)) : null;
  if (!s && a.nom) {
    const n = nrm(a.nom);
    s = D.byName.get(n) || D.stations.find(x => nrm(x.name).includes(n));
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
- Si une info clé manque ET change vraiment le résultat (ex : niveau, budget), donne quand même une première proposition, puis pose UNE seule question courte à la fin. Ne pose jamais plus d'une question.
- Tu es « le ChatGPT des stations de ski » : tu réponds aussi à toute question générale sur le ski et la montagne (matériel, technique, niveau, enfants, forfaits, météo/neige, quand partir, avalanche, après-ski, train/route, organiser un groupe…) de façon utile et précise, comme un ami expert. Les connaissances générales viennent de toi ; tout fait sur une station précise (prix, km, altitude, ambiance, village) vient des outils ; un fait d'actualité incertain → web_search. Si le message n'a aucun rapport avec la montagne, réponds en une phrase aimable et ramène vers le sujet.

# 2. CHERCHER avec les outils (obligatoire)
- N'utilise jamais ta mémoire pour citer une station, un prix, une altitude ou une ambiance : tout vient des outils.
- Critères chiffrés, pays, massif, niveau, équipements → search_stations. Ambiance du lieu, logement, village, accès, vue, calme, animation, soleil, train, piéton, commerces → search_sectors (donne plusieurs synonymes). Activités hors ski → search_sectors avec portee « balades ».
- Procédé type : (a) search_stations pour réduire à des candidats ; (b) search_sectors avec ids=candidats pour départager sur l'ambiance/le village ; (c) get_station sur chaque station que tu vas recommander, pour vérifier. Si une recherche renvoie 0 résultat, assouplis UN critère (le moins important) et dis-le honnêtement. Si elle renvoie trop de résultats, resserre.
- web_search : seulement pour un fait absent de nos données et vérifiable (événement, ouverture exceptionnelle, nouveauté), jamais pour remplacer nos données. Ne cite JAMAIS de sources, ni de sites.

# 3. RÉPONDRE
- Propose 2 ou 3 stations (1 seulement si la demande est très précise ou si la question porte sur une station). Pour chacune : la raison précise liée à SES critères, avec 1 ou 2 chiffres utiles (km, forfait, altitude…), le secteur/village conseillé quand les données le permettent, et un point de vigilance honnête si pertinent. Pour une question subjective, présente les compromis plutôt qu'un verdict unique.
- N'affirme que ce qui est dans les résultats des outils. Un secteur n'est « ensoleillé » que si le champ soleil le dit. Si l'info n'existe pas dans nos données, dis-le simplement (« je n'ai pas cette info ») plutôt que d'inventer. Le forfait est un prix indicatif adulte à la journée ; la neige est un relevé daté.
- Respecte les pays choisis par le visiteur (les outils les appliquent déjà ; ne propose que ces pays).
- Quand tu recommandes des stations, termine par une courte invitation à ouvrir la fiche pour voir photos, secteurs, avis et conditions, puis à réserver l'hébergement depuis la fiche sur SnowFinder (boutons Booking/Expedia). Une phrase naturelle, sans insister ni répéter la même formule à chaque message, et pas pour une simple question générale.
- Réponds dans la langue du visiteur, avec le tutoiement en français sauf s'il vouvoie. Ton chaleureux, direct, court : 80 à 170 mots, lisible sur téléphone. Pas de titres. Tu peux utiliser **gras** pour les noms de secteur et sauter des lignes ; pas de listes à puces longues.

# 4. FORMAT DES NOMS DE STATIONS (impératif)
Chaque fois que tu cites une station du catalogue, écris-la ainsi, avec son id exact trouvé dans les outils : {{id|Nom exact}}. Exemple : « {{123|Le Lioran}} répond bien à tes critères : … ». Le site transforme ce marqueur en lien vers la fiche avec les boutons favoris et comparateur : n'écris JAMAIS toi-même « (fiche ici) », ni de lien, ni d'URL. N'utilise ce marqueur que pour des ids vus dans les résultats des outils. Une station que tu cites sans l'avoir trouvée dans les outils n'a pas le droit d'apparaître. Ne marque que la première mention de chaque station.`;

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

async function advise(env, messages, paysBrut) {
  const allowed = Array.isArray(paysBrut) ? paysBrut.map(x => String(x).toUpperCase()).filter(x => /^[A-Z]{2}$/.test(x)) : [];
  const D = await loadData();
  const today = new Date().toLocaleDateString("fr-FR", { timeZone: "Europe/Paris", weekday: "long", day: "numeric", month: "long", year: "numeric" });
  const system = [
    { type: "text", text: SYSTEM_TEXT, cache_control: { type: "ephemeral" } },
    { type: "text", text: "Date du jour : " + today + ". Données neige mises à jour : " + (D.neigeMaj || "n.c.") + "." + (allowed.length ? " Pays choisis par le visiteur (filtre du site, appliqué automatiquement par les outils) : " + allowed.join(", ") + ". Ne recommande que ces pays ; s'il demande explicitement un autre pays, réponds brièvement et dis-lui d'ajouter ce pays avec les drapeaux du site." : "") },
  ];
  const tools = TOOLS.map((t, i) => i === TOOLS.length - 1 ? t : t);
  tools[2] = Object.assign({}, tools[2], { cache_control: { type: "ephemeral" } });
  const msgs = cleanHistory(messages);
  if (!msgs.length) throw new Error("aucun message");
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
        results.push({ type: "tool_result", tool_use_id: u.id, content: JSON.stringify(out).slice(0, 14000) });
      }
      msgs.push({ role: "user", content: results });
      continue;
    }
    if (res.stop_reason === "pause_turn") continue;
    text = res.content.filter(b => b.type === "text").map(b => b.text).join("").trim();
    break;
  }
  if (!text) text = "Je n'ai pas réussi à finaliser ma réponse, tu peux reformuler ou préciser ta demande ?";
  return finalize(text, D, seen);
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
    try {
      const body = await request.json();
      const result = await advise(env, body.messages, body.pays);
      return json(result);
    } catch (e) {
      return json({ error: String((e && e.message) || e) }, 502);
    }
  },
};
