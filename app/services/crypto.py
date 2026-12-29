"""Symmetrische Verschluesselung fuer gespeicherte Zugangsdaten (Fernet).

Zugangsdaten von Datenquellen (API-Keys, Tokens) landen ab Phase 4 in der DB
und duerfen dort nicht im Klartext stehen.

Schluessel-Quellen (in dieser Reihenfolge):
1. ``SMH_SECRET_FILE`` - Pfad zu einer Datei mit dem Fernet-Schluessel.
2. ``SMH_SECRET_KEY``  - der Schluessel selbst als Umgebungsvariable.
3. Rueckfall: automatisch erzeugt und in ``app_meta`` (``sources_crypto_key``)
   abgelegt - wie bis v0.7.4. Damit bleiben Bestandsinstallationen mit ihren
   verschluesselten Tokens funktionsfaehig. Wer auf 1./2. umsteigt, setzt den
   Schluessel-Wert aus app_meta als SMH_SECRET_KEY (oder in die Datei) und
   startet neu - dieselben Tokens bleibenentschluesselbar.

Warum ausserhalb der DB: Liegen Schluessel und Ciphertext in derselben Datei
(ein DB-Dump), kann jeder mit diesem Dump alle Zugangsdaten entsuesseln.
"""
import logging

from cryptography.fernet import Fernet, InvalidToken

from .. import config, db
from . import keystore

logger = logging.getLogger("selfmediahub.crypto")

_META_KEY = "sources_crypto_key"


def _key_from_external() -> str | None:
    """Schluessel aus ENV/Datei holen. None = nicht konfiguriert/lesbar."""
    if config.SECRET_KEY_FILE:
        try:
            with open(config.SECRET_KEY_FILE, "r", encoding="ascii") as fh:
                key = fh.read().strip()
            if key:
                return key
            logger.warning("%s ist leer - falle auf den Rueckfall zurueck.",
                           config.SECRET_KEY_FILE)
        except OSError as exc:
            logger.error("%s nicht lesbar (%s) - falle auf den Rueckfall zurueck.",
                         config.SECRET_KEY_FILE, exc)
    if config.SECRET_KEY_ENV:
        return config.SECRET_KEY_ENV
    return None


def _valid_key(key: str) -> bool:
    """Ist der Wert ein gueltiger Fernet-Schluessel (32 Byte, url-safe base64)?"""
    try:
        Fernet(key.encode("ascii"))
        return True
    except (ValueError, TypeError):
        return False


def _fernet() -> Fernet:
    return Fernet(keystore.sources_key().encode("ascii"))


def _fernet_legacy() -> Fernet:
    key = _key_from_external()
    if key and not _valid_key(key):
        #ENV-Wert ist kein gueltiger Fernet-Schluessel (Verwechslung/Vertippfung).
        #Still in den DB-Fallback fallen wuerde ALLE gespeicherten Tokens 
        #unlesbar machen - besser laut scheitern als damage hidden.
        raise RuntimeError(
            "SMH_SECRET_KEY/SMH_SECRET_FILE enthaelt keinen gueltigen Fernet-Schluessel "
            "(erwartet: 32 Byte url-safe base64, z.B. aus 'python -c \"from cryptography.fernet import Fernet; "
            "print(Fernet.generate_key().decode())\"'). App bitte mit korrektem Wert starten.")
    if not key:
        # Rueckfall (Bestandsinstallationen): Schluessel in der DB, wie bisher.
        key = db.get_meta(_META_KEY)
        if not key:
            key = Fernet.generate_key().decode("ascii")
            db.set_meta(_META_KEY, key)
    return Fernet(key.encode("ascii"))


def encrypt(plaintext: str) -> str:
    """Klartext -> Token. Leerer Wert bleibt leer (kein Secret gesetzt)."""
    if not plaintext:
        return ""
    return _fernet().encrypt(plaintext.encode("utf-8")).decode("ascii")


def decrypt(token: str) -> str:
    """Token -> Klartext. Bei ungueltigem/leerem Token: leerer String."""
    if not token:
        return ""
    try:
        return _fernet().decrypt(token.encode("ascii")).decode("utf-8")
    except InvalidToken:
        return ""