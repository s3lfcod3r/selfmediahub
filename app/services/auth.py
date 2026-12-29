"""Ein-Konto-Authentifizierung (Single-User).

- Passwort: PBKDF2-HMAC-SHA256 (Standardbibliothek, keine Zusatz-Abhaengigkeit).
- Sitzung: signiertes Cookie (HMAC-SHA256 mit einem in app_meta erzeugten
  Server-Secret; das Passwort steckt NIE im Cookie). Pro Login wird zusaetzlich
  eine serverseitig registrierte Nonce ausgegeben, damit Logout und
  Vorfallreaktion (abgegriffenes Cookie) wirksam sind.
- Notausgang: ENV SMH_DISABLE_AUTH bruecken (siehe config.DISABLE_AUTH).

Die API-Key-Verschluesselung kommt spaeter (Phase 4), wenn Quellen-Zugangsdaten
in die DB wandern.
"""
import base64
import hashlib
import hmac
import secrets
import time
from datetime import datetime, timezone

from .. import config, db
from . import keystore

_PBKDF2_ITER = 240_000
_SESSION_MAX_AGE = 30 * 24 * 3600  # 30 Tage
SESSION_COOKIE = "smh_session"


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def _now_ts() -> int:
    return int(datetime.now(timezone.utc).timestamp())


# -- Sitzungen (Server-Seite) ----------------------------------------------
# Pro Login wird eine zufaellige Nonce erzeugt und in der Tabelle ``sessions``
# abgelegt. Der Token traegt diese Nonce; ``verify_session`` prueft Signatur
# UND ob die Nonce noch in der DB steht. Logout loescht die Zeile -> das Cookie
# ist sofort ungueltig, auch wenn es vorher abgegriffen wurde.
def issue_session_nonce(username: str) -> str:
    nonce = secrets.token_urlsafe(24)
    db.execute(
        "INSERT INTO sessions(nonce, username, created_ts) VALUES(?, ?, ?)",
        (nonce, username, _now_ts()),
    )
    return nonce


def session_nonce_exists(nonce: str) -> bool:
    if not nonce:
        return False
    return bool(db.query("SELECT 1 FROM sessions WHERE nonce=?", (nonce,)))


def revoke_session_nonce(nonce: str) -> None:
    if nonce:
        db.execute("DELETE FROM sessions WHERE nonce=?", (nonce,))


def revoke_all_sessions() -> None:
    db.execute("DELETE FROM sessions")


def _prune_old_sessions() -> None:
    """Abgelaufene Sitzungen loeschen (verhindert unendliches Wachstum)."""
    cutoff = _now_ts() - _SESSION_MAX_AGE
    db.execute("DELETE FROM sessions WHERE created_ts < ?", (cutoff,))


# -- Passwort ---------------------------------------------------------------
def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _PBKDF2_ITER)
    return f"pbkdf2_sha256${_PBKDF2_ITER}${_b64(salt)}${_b64(dk)}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        algo, iters, salt_b64, hash_b64 = encoded.split("$")
        if algo != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), _unb64(salt_b64), int(iters))
        return hmac.compare_digest(dk, _unb64(hash_b64))
    except (ValueError, TypeError):
        return False


# -- Konto ------------------------------------------------------------------
def _row():
    rows = db.query("SELECT * FROM account WHERE id=1")
    return dict(rows[0]) if rows else None


def account_exists() -> bool:
    return bool(db.query("SELECT 1 FROM account WHERE id=1"))


def get_account() -> dict:
    row = _row()
    return None if row is None else {
        "username": row["username"], "email": row["email"] or "",
        "auth_enabled": bool(row["auth_enabled"]),
    }


def create_account(username: str, password: str, email: str = "") -> None:
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    db.execute(
        "INSERT INTO account (id, username, pw_hash, email, auth_enabled, created_at) "
        "VALUES (1, ?, ?, ?, 1, ?)",
        (username, hash_password(password), email or "", now),
    )


def verify_login(username: str, password: str) -> bool:
    row = _row()
    return bool(row and username == row["username"] and verify_password(password, row["pw_hash"]))


def set_username(username: str) -> None:
    db.execute("UPDATE account SET username=? WHERE id=1", (username,))


def set_email(email: str) -> None:
    db.execute("UPDATE account SET email=? WHERE id=1", (email or "",))


def set_password(new_password: str) -> None:
    db.execute("UPDATE account SET pw_hash=? WHERE id=1", (hash_password(new_password),))


def set_auth_enabled(enabled: bool) -> None:
    db.execute("UPDATE account SET auth_enabled=? WHERE id=1", (1 if enabled else 0,))


def auth_enabled() -> bool:
    row = _row()
    return bool(row and row["auth_enabled"])


def auth_active() -> bool:
    """Ist eine Anmeldung noetig? (Konto vorhanden, Auth an, Notausgang nicht gesetzt)."""
    if config.DISABLE_AUTH:
        return False
    return account_exists() and auth_enabled()


# -- Sitzung (signiertes Cookie) --------------------------------------------
def _secret() -> bytes:
    return keystore.session_key()


def rotate_session_secret() -> None:
    """Neues Server-Secret: jede bisher ausgestellte Sitzung wird ungueltig.

    Wird beim Passwortwechsel aufgerufen - ein abgegriffenes Cookie wuerde sonst
    trotz neuem Passwort bis zu 30 Tage weiter gelten. Zusaetzlich werden alle
    serverseitigen Sitzungen (Nonce-Zeilen) entfernt."""
    keystore.rotate_session_key()
    revoke_all_sessions()


def _sign(payload: str) -> str:
    return hmac.new(_secret(), payload.encode("utf-8"), hashlib.sha256).hexdigest()


def make_session(username: str) -> str:
    """Erzeugt ein Sitzungs-Cookie mit serverseitig registrierter Nonce.

    Das Payload hat die Form ``username:timestamp:nonce``. Die Nonce wird in
    der Tabelle ``sessions`` abgelegt; ``verify_session`` prueft, ob sie noch
    dort steht. Beim Logout wird die Zeile geloescht."""
    nonce = issue_session_nonce(username)
    payload = f"{username}:{_now_ts()}:{nonce}"
    _prune_old_sessions()  # abgelaufene Sitzungen mitloeschen
    return _b64(payload.encode("utf-8")) + "." + _sign(payload)


def verify_session(token: str) -> bool:
    """Prueft Signatur, Ablauf und serverseitige Registrierung der Nonce.

    Alte Tokens (ohne Nonce) werden abgelehnt - ein Upgrade auf diese Version
    meldet damit alle bisher angemeldeten Browser einmal ab. Das ist gewollt."""
    if not token or "." not in token:
        return False
    try:
        payload_b64, sig = token.rsplit(".", 1)
        payload = _unb64(payload_b64).decode("utf-8")
    except (ValueError, TypeError):
        return False
    if not hmac.compare_digest(_sign(payload), sig):
        return False
    try:
        # Payload-Form: ``username:timestamp:nonce``. Der Username kann ein
        # ":" enthalten, daher rsplit von rechts: nonce ist immer das letzte,
        # issued das vorletzte Feld, der Rest ist der Username.
        parts = payload.rsplit(":", 2)
        if len(parts) != 3:
            return False
        _username, issued, nonce = parts
    except ValueError:
        return False
    try:
        issued_ts = int(issued)
    except (TypeError, ValueError):
        return False
    now = _now_ts()
    if issued_ts > now + 300 or now - issued_ts > _SESSION_MAX_AGE:
        return False
    # Serverseitige Registrierung pruefen: Nonce muss in der DB stehen.
    if not session_nonce_exists(nonce):
        return False
    # Single-User: gueltige Signatur + nicht abgelaufen + Nonce registriert +
    # Konto existiert = angemeldet.
    return account_exists()


# -- Anmeldeversuche bremsen -------------------------------------------------
# Ohne Bremse laesst sich unbegrenzt oft ein Passwort raten. Die 240.000
# PBKDF2-Runden verlangsamen das zwar, ersetzen aber kein Limit. Gezaehlt wird je
# Client-IP im Arbeitsspeicher (ein Container, kein Redis noetig): nach
# _MAX_FAILS Fehlversuchen innerhalb _FAIL_WINDOW ist diese IP fuer den Rest des
# Fensters gesperrt. Bewusst IP- statt kontobasiert, damit ein Fremder das
# einzige Konto nicht aussperren kann. Notausgang bleibt SMH_DISABLE_AUTH.
_MAX_FAILS = 5
_FAIL_WINDOW = 15 * 60
_failed_logins: dict = {}


def _recent_fails(ip: str, now: float) -> list:
    """Fehlversuche dieser IP innerhalb des Zeitfensters (aeltere verfallen)."""
    fails = [t for t in _failed_logins.get(ip, []) if now - t < _FAIL_WINDOW]
    if fails:
        _failed_logins[ip] = fails
    else:
        _failed_logins.pop(ip, None)
    return fails


def login_blocked_for(ip: str) -> int:
    """Verbleibende Sperrzeit dieser IP in Sekunden (0 = darf es versuchen)."""
    now = time.monotonic()
    fails = _recent_fails(ip, now)
    if len(fails) < _MAX_FAILS:
        return 0
    return max(1, int(_FAIL_WINDOW - (now - min(fails))))


def note_failed_login(ip: str) -> None:
    now = time.monotonic()
    fails = _recent_fails(ip, now)
    fails.append(now)
    _failed_logins[ip] = fails
    # Der Speicher darf nicht unbegrenzt wachsen (viele wechselnde IPs).
    if len(_failed_logins) > 5000:
        for k in [k for k, v in _failed_logins.items()
                  if not [t for t in v if now - t < _FAIL_WINDOW]]:
            _failed_logins.pop(k, None)


def reset_login_attempts(ip: str) -> None:
    """Nach erfolgreicher Anmeldung ist die IP wieder unbelastet."""
    _failed_logins.pop(ip, None)