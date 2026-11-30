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
  var EMOJI = { 'actus-bons-plans': '\uD83D\uDCF0', index: '\uD83D\uDD0D', enneigement: '\u2744\uFE0F', tinder: '\uD83D\uDC95', hebergement: '\uD83D\uDECF\uFE0F' };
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
      em.textContent = EMOJI[key];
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
      '.sf-topbar-slogan{font-size:.52rem!important}' +
      /* liens du menu */
      '.sf-pcnav{display:flex!important;align-items:center;gap:2px;margin-left:12px}' +
      '.sf-pcnav-link{display:inline-flex;align-items:center;gap:7px;padding:9px 14px;border-radius:12px;text-decoration:none;font-family:"DM Sans",sans-serif;font-size:.92rem;font-weight:600;color:var(--text-mid,#4a5d70);white-space:nowrap;transition:background .15s,color .15s}' +
      '.sf-pcnav-link:hover{background:var(--wood-pale,#f4ece0);color:var(--blue-dark,#1a5a8a)}' +
      '.sf-pcnav-link.active{background:var(--blue-light,#eaf4ff);color:var(--blue-dark,#1a5a8a)}' +
      '.sf-pcnav-link:focus-visible{outline:2px solid var(--blue-mid,#3a7db8);outline-offset:2px}' +
      '.sf-pcnav-em{font-size:1.05rem;line-height:1}' +
      /* « appli » poussé à droite ; on neutralise les décalages prévus pour le smartphone */
      '.sf-topbar-app{position:static!important;left:auto!important;margin-left:auto!important;font-size:.72rem!important;padding:6px 12px!important}' +
      '.sf-topbar-right .sf-topbar-fav{position:static!important;left:auto!important;margin-right:0!important}' +
      /* plus de barre du bas : marge réservée libérée, bouton de langue redescendu */
      '.page-wrap{padding-bottom:24px!important}' +
      '.sf-lang-switch{bottom:16px!important}' +
      '}' +
      /* fenêtre PC étroite : on resserre pour que tout tienne */
      '@media ' + MQ + ' and (max-width:1279px){' +
      '.sf-topbar-slogan{display:none!important}' +
      '.sf-topbar-app{display:none!important}' +
      '.sf-topbar-right{margin-left:auto!important}' +
      '.sf-pcnav-link{padding:8px 10px;font-size:.88rem}' +
      '}';
    document.head.appendChild(css);
  }

  function start() { if (mq.matches) build(); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
  // fenêtre agrandie après coup (passage au format PC) : on construit à ce moment-là
  if (mq.addEventListener) mq.addEventListener('change', start);
})();
