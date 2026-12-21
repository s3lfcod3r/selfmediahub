/* i18n-Bridge: macht window.t() und window.__T__/__LANG__ verfuegbar.
   Ersetzt den frueheren Inline-Script-Block in base.html - die CSP soll
   kein 'unsafe-inline' in script-src benoetigen. Die Daten kommen aus
   data-lang am <html> und einem <script type="application/json">-Block
   (id="i18n-data"), den base.html einbettet. */
(function () {
  "use strict";

  var langEl = document.documentElement;
  window.__LANG__ = langEl.getAttribute("data-lang") || "de";

  var catalog = {};
  var dataEl = document.getElementById("i18n-data");
  if (dataEl) {
    try {
      catalog = JSON.parse(dataEl.textContent || "{}");
    } catch (e) {
      catalog = {};
    }
  }
  window.__T__ = catalog;

  window.t = function (k) {
    return (window.__T__ && window.__T__[k] !== undefined) ? window.__T__[k] : k;
  };
})();