/* Gemeinsame Logik für alle Seiten: Theme-Umschalter, Sync, Toast. */
(function () {
  "use strict";

  var T = window.t || function (k) { return k; };
  var toastTimer;
  function toast(msg, kind) {
    var t = document.getElementById("toast");
    if (!t) { return; }
    t.textContent = msg;
    t.className = "toast show " + (kind || "");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { t.className = "toast"; }, 4500);
  }
  window.smhToast = toast;

  // JSON-Datenblock aus dem DOM holen (type=application/json, id=...).
  // Ersetzt die frueheren Inline-Script-Zuweisungen (window.__DATA__ = {...})
  // und erlaubt damit eine CSP ohne 'unsafe-inline' in script-src.
  window.smhJson = function (id, fallback) {
    var el = document.getElementById(id);
    if (!el) { return fallback; }
    try {
      return JSON.parse(el.textContent || "null");
    } catch (e) {
      return fallback;
    }
  };

  // Einheitlicher fetch: prueft res.ok und wirft sonst mit der API-Fehlermeldung
  // (detail) - sonst ware ein API-500 als {} geparst und die UI showed einen
  // leeren Inhalt oder einen irrefuehrenden Erfolgs-Toast.
  window.smhApi = function (url, opts) {
    return fetch(url, opts).then(function (r) {
      return r.json()
        .catch(function () { return {}; })
        .then(function (j) {
          if (!r.ok) {
            throw new Error((j && j.detail) || (T("common.failed") + " (" + r.status + ")"));
          }
          return j;
        });
    });
  };

  function initTheme() {
    var saved = localStorage.getItem("smh-theme") || "dark";
    document.documentElement.setAttribute("data-theme", saved);
    var btn = document.getElementById("themeBtn");
    if (!btn) { return; }
    btn.onclick = function () {
      var cur = document.documentElement.getAttribute("data-theme");
      var next = cur === "dark" ? "light" : "dark";
      document.documentElement.setAttribute("data-theme", next);
      localStorage.setItem("smh-theme", next);
    };
  }

  var pollTimer;
  var SPINNER = '<span class="spin" style="display:inline-block">&#8635;</span> ';
  function setLabel(txt, showSpinner) {
    var label = document.getElementById("syncLabel");
    if (!label) { return; }
    label.textContent = "";
    if (showSpinner) { label.innerHTML = SPINNER; }
    label.appendChild(document.createTextNode(txt));
  }
  function stopSync(resetText) {
    clearInterval(pollTimer);
    var btn = document.getElementById("syncBtn");
    if (btn) { btn.disabled = false; }
    setLabel(resetText || T("topbar.sync"));
  }
  function phaseText(s) {
    if (s.total && String(s.phase).indexOf("TMDb") !== -1) {
      return T("sync.matching").replace("{n}", s.processed).replace("{total}", s.total);
    }
    return s.phase || T("sync.reading");
  }
  function poll() {
    window.smhApi("/api/sync/status").then(function (s) {
      if (s.error) { stopSync(); toast(T("sync.sync_failed").replace("{error}", s.error), "err"); return; }
      if (!s.running) {
        clearInterval(pollTimer);
        var n = s.result ? s.result.count : 0;
        toast(T("sync.done").replace("{n}", n), "ok");
        setTimeout(function () { location.reload(); }, 900);
        return;
      }
      setLabel(phaseText(s), true);
    }).catch(function () { /* transienter Fehler - weiter pollen */ });
  }
  function doSync() {
    var btn = document.getElementById("syncBtn");
    btn.disabled = true;
    setLabel(T("sync.starting"), true);
    window.smhApi("/api/sync", { method: "POST" })
      .then(function () {
        clearInterval(pollTimer);
        pollTimer = setInterval(poll, 1500);
        poll();
      })
      .catch(function (e) { stopSync(); toast(T("sync.start_failed").replace("{error}", e.message), "err"); });
  }

  document.addEventListener("DOMContentLoaded", function () {
    initTheme();
    var s = document.getElementById("syncBtn");
    if (s) { s.onclick = doSync; }
  });
})();
