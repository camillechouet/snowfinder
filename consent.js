/* SnowFinder — consentement cookies.
 * Google Analytics n'est chargé QU'APRÈS un clic sur « Accepter ».
 * Choix mémorisé dans localStorage (sf_cookie_consent = accepted | refused).
 * Pour revenir sur son choix : window.sfResetCookies() (bouton des mentions légales).
 * Branché sur les pages par _scripts/add_consent.py.
 */
(function () {
  "use strict";
  var ID = "G-S0C748Y0DX", KEY = "sf_cookie_consent", charge = false;

  window.dataLayer = window.dataLayer || [];
  window.gtag = window.gtag || function () { window.dataLayer.push(arguments); };

  function lire() { try { return localStorage.getItem(KEY); } catch (e) { return null; } }
  function ecrire(v) { try { v ? localStorage.setItem(KEY, v) : localStorage.removeItem(KEY); } catch (e) {} }

  function chargerGA() {
    window["ga-disable-" + ID] = false;
    if (charge) return;
    charge = true;
    window.dataLayer.length = 0;               // rien de ce qui précède l'accord n'est envoyé
    window.gtag("js", new Date());
    window.gtag("config", ID);
    var s = document.createElement("script");
    s.async = true;
    s.src = "https://www.googletagmanager.com/gtag/js?id=" + ID;
    document.head.appendChild(s);
  }

  function couperGA() {
    window["ga-disable-" + ID] = true;
    var hote = location.hostname.replace(/^www\./, "");
    document.cookie.split(";").forEach(function (c) {
      var n = c.split("=")[0].trim();
      if (n.indexOf("_ga") !== 0) return;
      ["", "; domain=" + hote, "; domain=." + hote].forEach(function (d) {
        document.cookie = n + "=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/" + d;
      });
    });
  }

  function choisir(v) {
    ecrire(v);
    if (v === "accepted") chargerGA(); else couperGA();
    var b = document.getElementById("sf-consent");
    if (b) b.parentNode.removeChild(b);
  }

  function bandeau() {
    if (document.getElementById("cookieBanner") || document.getElementById("sf-consent")) return;
    var en = (document.documentElement.lang || "fr").toLowerCase().indexOf("en") === 0;
    var d = document.createElement("div");
    d.id = "sf-consent";
    d.setAttribute("role", "dialog");
    d.setAttribute("aria-label", "Cookies");
    d.setAttribute("translate", "no");
    d.innerHTML =
      "<style>#sf-consent{position:fixed;left:8px;right:8px;bottom:76px;z-index:100000;max-width:640px;margin:0 auto;" +
      "background:#12283d;color:#fff;border-radius:14px;padding:42px 16px 14px;box-shadow:0 6px 24px rgba(0,0,0,.3);" +
      "font:500 13px/1.5 'DM Sans',system-ui,sans-serif}#sf-consent a{color:#bfe0ff}" +
      "#sf-consent button{display:block;cursor:pointer;font-family:'DM Sans',system-ui,sans-serif}" +
      "#sf-consent .sf-oui{width:100%;margin-top:12px;padding:13px;border-radius:24px;border:0;background:#e8b64f;color:#12283d;font-size:16px;font-weight:800}" +
      "#sf-consent .sf-non{position:absolute;top:8px;right:8px;padding:5px 8px;border:0;background:none;color:#fff;font-size:13px;font-weight:600;text-decoration:underline}" +
      "@media(min-width:1024px){#sf-consent{bottom:16px}}</style>" +
      (en ? "SnowFinder would like to use Google Analytics to measure its audience. Nothing is measured without your consent. <a href='/en/mentions-legales.html'>Learn more</a>"
          : "SnowFinder souhaite utiliser Google Analytics pour mesurer son audience. Rien n'est mesuré sans ton accord. <a href='/mentions-legales.html'>En savoir plus</a>") +
      "<button type='button' class='sf-non' data-v='refused'>" + (en ? "Continue without accepting" : "Continuer sans accepter") + "</button>" +
      "<button type='button' class='sf-oui' data-v='accepted'>" + (en ? "Accept" : "Accepter") + "</button>";
    d.addEventListener("click", function (e) {
      var v = e.target.getAttribute && e.target.getAttribute("data-v");
      if (v) choisir(v);
    });
    document.body.appendChild(d);
  }

  // Anciennes pages qui ont déjà leur propre bandeau (#cookieBanner) : on suit leurs boutons.
  document.addEventListener("click", function (e) {
    var t = e.target && e.target.closest ? e.target.closest(".cookie-btn-accept,.cookie-btn-refuse") : null;
    if (t) choisir(t.className.indexOf("cookie-btn-accept") !== -1 ? "accepted" : "refused");
  }, true);

  // L'ancien bandeau doit rester au-dessus de la bulle du Conseiller IA (sinon le refus est masqué).
  // Présentation : un bouton « Accepter » et un lien « Continuer sans accepter » (exemple CNIL), le refus reste en un clic.
  var st = document.createElement("style");
  st.textContent = "#cookieBanner{z-index:100000!important;padding-top:42px!important}" +
    "#cookieBanner .cookie-btns{width:100%;flex:1 1 100%}" +
    "#cookieBanner .cookie-btn-accept{flex:1;width:100%;padding:13px!important;border-radius:24px!important;border:0!important;background:#e8b64f!important;color:#12283d!important;font-size:16px!important;font-weight:800!important}" +
    "#cookieBanner .cookie-btn-refuse{position:absolute!important;top:8px;right:8px;width:auto!important;padding:5px 8px!important;border:0!important;background:none!important;color:#fff!important;font-size:13px!important;font-weight:600!important;text-decoration:underline}";
  document.head.appendChild(st);

  window.sfResetCookies = function () { ecrire(null); couperGA(); location.reload(); };

  var choix = lire();
  if (choix === "accepted") chargerGA();
  else {
    window["ga-disable-" + ID] = true;
    if (choix !== "refused") {
      if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", bandeau);
      else bandeau();
    }
  }
})();

/* Typographie : pas de dernier mot (ou « cm) ») seul sur sa ligne, titres équilibrés — sur toutes les pages qui chargent ce fichier. */
(function () {
  try {
    if (document.getElementById("sf-typo")) return;
    var s = document.createElement("style");
    s.id = "sf-typo";
    s.textContent = "html{text-wrap:pretty}h1,h2,h3,h4,.section-title,.hero-content h1{text-wrap:balance}";
    document.head.appendChild(s);
  } catch (e) {}
})();
