"""Schluesseldateien ausserhalb der SQLite-Datenbank."""
import os
import secrets
from pathlib import Path

from cryptography.fernet import Fernet

from .. import config, db


class KeyStoreError(RuntimeError):
    pass


def _paths():
    root = Path(config.DATA_DIR) / "keys"
    return root / "sources.key", root / "sessions.key"


def _read(path):
    try:
        value = path.read_text(encoding="ascii").strip()
    except FileNotFoundError:
        return None
    if not value:
        raise KeyStoreError(f"Leere Schluesseldatei: {path}")
    return value


def _write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return
    with os.fdopen(fd, "w", encoding="ascii") as handle:
        handle.write(value + "\n")


def sources_key():
    path, _ = _paths()
    value = None
    if config.SECRET_KEY_FILE:
        value = _read(Path(config.SECRET_KEY_FILE))
        if value is None and config.SECRET_KEY_ENV:
            value = config.SECRET_KEY_ENV
    elif config.SECRET_KEY_ENV:
        value = config.SECRET_KEY_ENV
    if value:
        try:
            Fernet(value.encode("ascii"))
        except (ValueError, TypeError) as exc:
            raise KeyStoreError("Ungueltiger Quellen-Schluessel") from exc
        return value
    value = _read(path)
    if value:
        return value
    value = db.get_meta("sources_crypto_key")
    if value:
        try:
            Fernet(value.encode("ascii"))
        except (ValueError, TypeError) as exc:
            raise KeyStoreError("Ungueltiger Quellen-Schluessel") from exc
        return value
    # Frische Installation ohne Lifespan: den einmal erzeugten Schluessel in
    # keys/sources.key ablegen. _write legt nur bei fehlender Datei an; bei
    # parallelem Zweitstart gewinnt die vorhandene Datei (erneut lesen).
    value = Fernet.generate_key().decode("ascii")
    _write(path, value)
    return _read(path) or value


def session_key():
    _, path = _paths()
    # SMH_SESSION_KEY hat Vorrang vor der Dateia blage. Sonst wuerde nach
    # ensure_external_keys() auf frischer Installation der zufaellige
    # Dateischluessel gewinnen, obwohl ein fester externer Schluessel gesetzt ist.
    value = os.environ.get("SMH_SESSION_KEY", "").strip() or _read(path)
    if value:
        if len(value.encode("utf-8")) < 32:
            raise KeyStoreError("Sitzungs-Schluessel zu kurz")
        return value.encode("utf-8")
    value = db.get_meta("session_secret")
    if value:
        return value.encode("ascii")
    # Frische Installation ohne Lifespan: ebenso einmal erzeugen und ablegen,
    # damit Signieren und Pruefen immer denselben Schluessel nutzen.
    value = secrets.token_hex(32)
    _write(path, value)
    return (_read(path) or value).encode("utf-8")


def ensure_external_keys():
    sources_path, sessions_path = _paths()
    external_source = None
    if config.SECRET_KEY_FILE:
        external_source = _read(Path(config.SECRET_KEY_FILE))
        if external_source is None and config.SECRET_KEY_ENV:
            external_source = config.SECRET_KEY_ENV
    elif config.SECRET_KEY_ENV:
        external_source = config.SECRET_KEY_ENV
    if external_source:
        _write(sources_path, external_source)
    for path, meta, generator in (
        (sources_path, "sources_crypto_key", lambda: Fernet.generate_key().decode("ascii")),
        (sessions_path, "session_secret", lambda: secrets.token_hex(32)),
    ):
        if _read(path):
            db.execute("DELETE FROM app_meta WHERE key=?", (meta,))
            continue
        value = db.get_meta(meta)
        if not value:
            value = generator()
        _write(path, value)
        db.execute("DELETE FROM app_meta WHERE key=?", (meta,))


def rotate_session_key():
    _sources, path = _paths()
    if os.environ.get("SMH_SESSION_KEY", "").strip():
        # Fester ENV-Schluessel: der Schluessel selbst bleibt. Ein Passwortwechsel
        # beendet trotzdem alle alten Server-Sitzungen (Nonces geloescht); ein
        # neuer Login signiert mit dem festen Schluessel eine neue Sitzung.
        db.execute("DELETE FROM app_meta WHERE key='session_secret'")
        db.execute("DELETE FROM sessions")
        return
    value = secrets.token_hex(32)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(value + "\n", encoding="ascii")
    os.chmod(temporary, 0o600)
    os.replace(temporary, path)
    db.execute("DELETE FROM app_meta WHERE key='session_secret'")
    db.execute("DELETE FROM sessions")
