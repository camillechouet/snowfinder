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
      "background:#12283d;color:#fff;border-radius:14px;padding:14px 16px;box-shadow:0 6px 24px rgba(0,0,0,.3);" +
      "font:500 13px/1.5 'DM Sans',system-ui,sans-serif}#sf-consent a{color:#bfe0ff}" +
      "#sf-consent div{display:flex;gap:8px;margin-top:10px}#sf-consent button{flex:1;padding:10px;border-radius:20px;" +
      "border:1px solid #fff;background:#fff;color:#12283d;font:700 13px 'DM Sans',system-ui,sans-serif;cursor:pointer}" +
      "@media(min-width:1024px){#sf-consent{bottom:16px}}</style>" +
      (en ? "SnowFinder would like to use Google Analytics to measure its audience. Nothing is measured without your consent. <a href='/en/mentions-legales.html'>Learn more</a>"
          : "SnowFinder souhaite utiliser Google Analytics pour mesurer son audience. Rien n'est mesuré sans ton accord. <a href='/mentions-legales.html'>En savoir plus</a>") +
      "<div><button type='button' data-v='refused'>" + (en ? "Decline" : "Refuser") + "</button>" +
      "<button type='button' data-v='accepted'>" + (en ? "Accept" : "Accepter") + "</button></div>";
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

  // L'ancien bandeau doit rester au-dessus de la bulle du Conseiller IA (sinon « Refuser » est masqué).
  var st = document.createElement("style");
  st.textContent = "#cookieBanner{z-index:100000!important}";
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
