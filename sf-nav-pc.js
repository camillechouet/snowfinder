/* SnowFinder — menu PC (écrans larges avec souris uniquement).
   Smartphone, tablette et appli : ce fichier ne change rien, la barre du bas reste telle quelle.
   PC (largeur ≥ 1024 px et souris) : les 5 liens de la barre du bas passent dans la barre du haut,
   la barre du bas disparaît et la barre du haut reste fixe (elle ne se masque plus au défilement).
   Les liens sont lus dans la barre du bas de chaque page : rien à maintenir en double. */
(function () {
  'use strict';
  /* Les accents et emojis des textes ci-dessous sont écrits en \uXXXX : indépendants de l'encodage du serveur. */
  var MQ = '(min-width:1024px) and (hover:hover) and (pointer:fine)';
  if (!window.matchMedia) return;
  var mq = window.matchMedia(MQ);

  var LABELS = {
    fr: { 'actus-bons-plans': 'Actus & bons plans', enneigement: 'M\u00E9t\u00E9o & neige', index: 'Recherche', tinder: 'Tinder', hebergement: 'H\u00E9bergement', aria: 'Navigation principale' },
    en: { 'actus-bons-plans': 'News & deals', enneigement: 'Weather & snow', index: 'Search', tinder: 'Tinder', hebergement: 'Stay', aria: 'Main navigation' }
  };
  /* Icônes dessinées (SVG, couleur = celle du texte) : plus nettes et identiques sur tous les ordinateurs que les emojis. */
  function svg(d) { return '<svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">' + d + '</svg>'; }
  var EMOJI = {
    'actus-bons-plans': svg('<path d="M5 4h11a1 1 0 0 1 1 1v14H6a2 2 0 0 1-2-2V5a1 1 0 0 1 1-1z"/><path d="M17 9h3v8a2 2 0 0 1-2 2"/><path d="M8 8h6M8 12h6M8 16h4"/>'),
    index: svg('<circle cx="11" cy="11" r="6.5"/><path d="M20 20l-4.2-4.2"/>'),
    enneigement: svg('<path d="M12 3v18M4.2 7.5l15.6 9M19.8 7.5l-15.6 9"/><path d="M9.6 4.6L12 6.6l2.4-2M9.6 19.4L12 17.4l2.4 2"/>'),
    tinder: svg('<path d="M12 20s-7.5-4.6-7.5-10.2A4.2 4.2 0 0 1 12 7.4a4.2 4.2 0 0 1 7.5 2.4C19.5 15.4 12 20 12 20z"/>'),
    hebergement: svg('<path d="M3 18V6M3 14h18v4M21 14v-2.5A2.5 2.5 0 0 0 18.5 9H11v5"/><circle cx="7" cy="11" r="1.6"/>')
  };
  var ORDER = ['index', 'actus-bons-plans', 'tinder', 'enneigement', 'hebergement'];

  function build() {
    if (document.getElementById('sfPcNav')) return;
    var bottom = document.querySelector('nav.sf-bottomnav');
    var bar = document.getElementById('sfTopbar');
    if (!bottom || !bar) return; // page sans barre du haut ou sans menu : on ne change rien

    var isEn = /^\/en(\/|$)/.test(location.pathname);
    var L = isEn ? LABELS.en : LABELS.fr;
    var here = location.pathname.replace(/\/+$/, '').split('/').pop() || 'index.html';
    if (here === 'en') here = 'index';
    if (here.indexOf('.') < 0) here += '.html';

    var found = {};
    var links = bottom.querySelectorAll('a.sf-bn-item');
    for (var i = 0; i < links.length; i++) {
      var href = links[i].getAttribute('href') || '';
      var key = (href.split('#')[0].split('?')[0].split('/').pop() || '').replace(/\.html$/, '');
      if (EMOJI[key]) found[key] = href;
    }

    var nav = document.createElement('nav');
    nav.id = 'sfPcNav';
    nav.className = 'sf-pcnav';
    nav.setAttribute('aria-label', L.aria);
    var count = 0;
    ORDER.forEach(function (key) {
      if (!found[key]) return;
      var a = document.createElement('a');
      a.href = found[key];
      a.className = 'sf-pcnav-link';
      if (here === key + '.html') { a.className += ' active'; a.setAttribute('aria-current', 'page'); }
      var em = document.createElement('span');
      em.className = 'sf-pcnav-em';
      em.setAttribute('aria-hidden', 'true');
      em.innerHTML = EMOJI[key];
      var t = document.createElement('span');
      t.textContent = L[key];
      a.appendChild(em);
      a.appendChild(t);
      nav.appendChild(a);
      count++;
    });
    if (!count) return;

    bar.insertBefore(nav, bar.querySelector('.sf-topbar-app') || bar.querySelector('.sf-topbar-right') || null);

    var css = document.createElement('style');
    css.id = 'sfPcNavCss';
    css.textContent =
      /* hors format PC (fenêtre rétrécie après coup) : le menu ajouté reste invisible */
      '.sf-pcnav{display:none}' +
      '@media ' + MQ + '{' +
      /* barre du bas masquée ; barre du haut toujours visible */
      '.sf-bottomnav{display:none!important}' +
      '.sf-topbar,.sf-topbar.sf-hide{transform:none!important}' +
      '.sf-topbar{display:flex!important;align-items:center;gap:14px;padding:0 24px!important}' +
      '.sf-topbar-logo img{width:46px!important;height:46px!important}' +
      '.sf-topbar-title{font-size:1.08rem!important}' +
      '.sf-topbar-slogan{font-size:.7rem!important;font-weight:700!important;opacity:1!important;letter-spacing:.06em!important}' +
      /* liens du menu */
      '.sf-pcnav{display:flex!important;align-items:center;gap:2px;margin-left:12px}' +
      '.sf-pcnav-link{position:relative;display:inline-flex;align-items:center;gap:8px;padding:10px 13px;border-radius:10px;text-decoration:none;font-family:"Inter","DM Sans",system-ui,sans-serif;font-size:.88rem;font-weight:500;letter-spacing:-.006em;color:#3d566e;white-space:nowrap;transition:color .15s,background .15s}' +
      '.sf-pcnav-link:hover{color:var(--blue-dark,#1a5a8a);background:rgba(58,125,184,.08)}' +
      '.sf-pcnav-link.active{color:var(--blue-dark,#1a5a8a);font-weight:600}' +
      '.sf-pcnav-link.active::after{content:"";position:absolute;left:13px;right:13px;bottom:2px;height:2.5px;border-radius:2px;background:var(--blue-mid,#3a7db8)}' +
      '.sf-pcnav-link:focus-visible{outline:2px solid var(--blue-mid,#3a7db8);outline-offset:2px}' +
      '.sf-pcnav-em{display:inline-flex;line-height:0;opacity:.9}' +
      /* « appli » poussé à droite ; on neutralise les décalages prévus pour le smartphone */
      '.sf-topbar-app{position:static!important;left:auto!important;margin-left:auto!important;font-size:.72rem!important;padding:6px 12px!important}' +
      '.sf-topbar-right .sf-topbar-fav{position:static!important;left:auto!important;margin-right:0!important}' +
      /* plus de barre du bas : marge réservée libérée, bouton de langue redescendu */
      '.page-wrap{padding-bottom:24px!important}' +
      '.sf-lang-switch{bottom:16px!important}' +
      '.sf-topbar .sf-lang-switch{position:static!important;display:inline-block!important;margin-right:8px;box-shadow:none;white-space:nowrap}' +
      '}' +
      /* fenêtre PC étroite : on resserre pour que tout tienne */
      '@media ' + MQ + ' and (max-width:1279px){' +
      '.sf-topbar-slogan{display:none!important}' +
      '.sf-topbar-app{display:none!important}' +
      '.sf-topbar-right{margin-left:auto!important}' +
      '.sf-pcnav-link{padding:8px 9px;font-size:.84rem;gap:6px}.sf-pcnav-link.active::after{left:9px;right:9px}' +
      '}';
    document.head.appendChild(css);
    /* PC : le bouton de langue quitte le coin bas gauche (il recouvrait les filtres) pour la barre du haut */
    var lang = document.querySelector('.sf-lang-switch');
    var droite = bar.querySelector('.sf-topbar-right');
    if (lang && droite) droite.insertBefore(lang, droite.firstChild);
    var fl = document.createElement('link'); fl.rel = 'stylesheet'; fl.href = 'https://fonts.googleapis.com/css2?family=Inter:wght@500;600&display=swap'; document.head.appendChild(fl);
  }

  function start() { if (mq.matches) build(); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
  // fenêtre agrandie après coup (passage au format PC) : on construit à ce moment-là
  if (mq.addEventListener) mq.addEventListener('change', start);
})();
