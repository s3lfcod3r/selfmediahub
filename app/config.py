"""Konfiguration aus Umgebungsvariablen. Keine Secrets im Code."""
import logging
import os

logger = logging.getLogger("selfmediahub.config")

APP_NAME = "SelfMediaHub"
VERSION = "0.7.5"

# GitHub-Repo fuer die Update-Pruefung (vergleicht mit dem neuesten Release).
GITHUB_REPO = os.environ.get("GITHUB_REPO", "s3lfcod3r/selfmediahub").strip()

# Notausgang: Authentifizierung komplett ueberbruecken (z.B. Passwort vergessen).
# Am Container setzen (SMH_DISABLE_AUTH=1), dann greift keine Login-Wand.
DISABLE_AUTH = os.environ.get("SMH_DISABLE_AUTH", "0").strip() in ("1", "true", "yes")

# Sitzungs-Cookie immer mit Secure ausliefern (nur HTTPS). Normalerweise wird das
# je Anfrage erkannt (Schema bzw. X-Forwarded-Proto); dieser Schalter erzwingt es.
COOKIE_SECURE = os.environ.get("SMH_COOKIE_SECURE", "0").strip() in ("1", "true", "yes")

# Adressen von Reverse Proxys, deren X-Forwarded-For geglaubt werden darf
# (kommagetrennt, z.B. SMH_TRUSTED_PROXIES=172.17.0.1). Ohne Eintrag zaehlt
# fuer die Anmelde-Bremse ausschliesslich die tatsaechliche Gegenstelle - sonst
# koennte sich jeder mit einem selbst gesetzten Header darum herummogeln.
TRUSTED_PROXIES = {p.strip() for p in os.environ.get("SMH_TRUSTED_PROXIES", "").split(",") if p.strip()}

# Eigene Daten - komplett getrennt von jedem Medienserver.
DATA_DIR = os.environ.get("DATA_DIR", "/data")
DB_PATH = os.environ.get("DB_PATH", os.path.join(DATA_DIR, "selfmediahub.db"))

# Defensives Parsen: ungueltige ENV-Werte (z.B. PORT=abc) duerfen den Import
# nicht crashen; statt dessen Default mit Warning.
def _int_env(name: str, default: int) -> int:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        logger.warning("%s=%r kein gueltiger Zahlwert -> Default %d", name, raw, default)
        return default

def _float_env(name: str, default: float) -> float:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        return float(raw)
    except ValueError:
        logger.warning("%s=%r kein gueltiger Zahlwert -> Default %r", name, raw, default)
        return default

PORT = _int_env("PORT", 8092)

# Log-Stufe (DEBUG/INFO/WARNING/ERROR/CRITICAL). Steuert eigene Logs UND uvicorn.
LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").strip().upper()

# --- Datenquellen (Emby/Jellyfin/Plex/lokal) ---------------------------
# Ab Phase 4a werden Quellen im UI angelegt und in der DB gespeichert
# (verschluesselt), nicht mehr ueber ENV-Variablen. Siehe services/sources.py.

# --- Externe Metadaten -------------------------------------------------
TMDB_API_KEY = os.environ.get("TMDB_API_KEY", "").strip()

# --- Verschluesselungsschluessel fuer gespeicherte Zugangsdaten -------------
# Bevorzugt AUSSERHALB des Daten-Volumes: wer nur die DB hat (Backup, Dump),
# soll damit weder Zugangsdaten entsuesseln noch Sitzungen faelschen koennen.
# 1. SMH_SECRET_FILE: Pfad zu einer Datei mit dem Fernet-Schluessel (z.B. per
#    Volume gemountet, 0600). 2. SMH_SECRET_KEY: der Schluessel selbst als ENV.
# Leer = Rueckfall auf den automatisch erzeugten Schluessel in der DB (wie bis
# v0.7.4) - damit bleiben bestehende Installationen mit ihren verschluesselten
# Tokens funktionsfaehig. Umsteigen: SMH_SECRET_KEY auf den in app_meta
# (sources_crypto_key) gespeicherten Wert setzen und neu starten.
SECRET_KEY_ENV = os.environ.get("SMH_SECRET_KEY", "").strip()
SECRET_KEY_FILE = os.environ.get("SMH_SECRET_FILE", "").strip()
# TheTVDB-Key: wird in den Einstellungen (Metadaten-Dienste) eingetragen und
# verschluesselt gespeichert. Diese ENV-Variable ist nur ein Rueckfall. Es wird
# bewusst KEIN Key mehr ins Image eingebaut - aus einem oeffentlichen Image
# kann ihn jeder auslesen.
TVDB_API_KEY = os.environ.get("TVDB_API_KEY", "").strip()

# --- Automatik & Benachrichtigung --------------------------------------
# Hintergrund-Scan alle N Stunden (0 = aus).
SCAN_INTERVAL_HOURS = _float_env("SCAN_INTERVAL_HOURS", 0.0)
# Generischer JSON-Webhook (z.B. Apprise, Discord, ntfy-Bridge). Leer = aus.
NOTIFY_WEBHOOK_URL = os.environ.get("NOTIFY_WEBHOOK_URL", "").strip()

# --- Ausnahme: aktives Zurückschreiben nach Emby (FSK) ----------------
# Standard AUS - SelfMediaHub ist read-only. Nur bewusst aktivieren.
ALLOW_EMBY_WRITE = os.environ.get("ALLOW_EMBY_WRITE", "0").strip() in ("1", "true", "yes")
