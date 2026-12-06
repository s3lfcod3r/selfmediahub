"""Start im Container: Rechte abgeben, dann die Anwendung starten.

Der Container startet als root - anders liesse sich ein ``/data``-Verzeichnis
aus einer aelteren Installation (das root gehoert) nicht mehr uebernehmen. Bevor
irgendetwas von aussen bedient wird, wechselt der Prozess aber auf einen
unprivilegierten Nutzer: laeuft die Anwendung als root und findet jemand eine
Luecke, gehoert ihm der ganze Container - und alles, was ins Volume geschrieben
wird, gehoert wieder root (genau das Muster, das auf Unraid-Shares regelmaessig
Rechteprobleme macht).

``PUID``/``PGID`` folgen der Unraid-Konvention (Standard 99:100 = nobody:users).
Schlaegt der Wechsel fehl, startet die Anwendung NICHT (sie liefe sonst still als
root). Wer das bewusst will, setzt ``SMH_ALLOW_ROOT=1``.

Neue Dateien (Datenbank samt Schluesseln) sind nur fuer den App-Nutzer lesbar
(umask 077).
"""
import logging
import os
import sys

logger = logging.getLogger("selfmediahub")


def _own_data_dir(path: str, uid: int, gid: int) -> None:
    """Datenverzeichnis dem Zielnutzer uebereignen (sonst kommt die Anwendung
    nach dem Wechsel nicht mehr an ihre Datenbank)."""
    if not os.path.isdir(path):
        return
    os.chown(path, uid, gid)
    for root, dirs, files in os.walk(path):
        for name in dirs + files:
            full = os.path.join(root, name)
            try:
                # Symlinks selbst umhaengen, nie ihr Ziel (sonst koennte ein Link
                # in /data eine beliebige Datei im Container uebereignen).
                os.chown(full, uid, gid, follow_symlinks=False)
                # Datenbank enthaelt Schluessel und Zugangsdaten -> nur Besitzer.
                if name.startswith("selfmediahub.db") and not os.path.islink(full):
                    os.chmod(full, 0o600)
            except OSError:
                pass


def _allow_root() -> bool:
    return os.environ.get("SMH_ALLOW_ROOT", "0").strip().lower() in ("1", "true", "yes")


def drop_privileges() -> None:
    if not hasattr(os, "setuid") or os.getuid() != 0:
        return  # kein POSIX oder schon unprivilegiert
    uid = int(os.environ.get("PUID", "99"))
    gid = int(os.environ.get("PGID", "100"))
    if uid == 0:
        if not _allow_root():
            logger.error("PUID=0 ist gesetzt. Als root startet SelfMediaHub nur mit SMH_ALLOW_ROOT=1.")
            sys.exit(1)
        logger.warning("PUID=0 und SMH_ALLOW_ROOT=1 - die Anwendung laeuft als root.")
        return
    try:
        _own_data_dir(os.environ.get("DATA_DIR", "/data"), uid, gid)
        os.setgroups([])
        os.setgid(gid)
        os.setuid(uid)
        logger.info("Rechte abgegeben: laufe als %s:%s.", uid, gid)
    except OSError:
        if _allow_root():
            logger.exception("Rechtewechsel auf %s:%s fehlgeschlagen - laufe als root weiter "
                             "(SMH_ALLOW_ROOT=1).", uid, gid)
            return
        logger.exception("Rechtewechsel auf %s:%s fehlgeschlagen - Start abgebrochen. "
                         "PUID/PGID pruefen oder notfalls SMH_ALLOW_ROOT=1 setzen.", uid, gid)
        sys.exit(1)


if __name__ == "__main__":
    from .main import main

    os.umask(0o077)
    drop_privileges()
    main()
