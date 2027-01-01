# AGENTS.md — selfmediahub

Kurze Orientierung für KI-Assistenten. **Diese Datei zuerst lesen, nicht die große README.**
Zum Finden: `rg -n "BEGRIFF"`. Große Dateien nur zeilenweise lesen (`sed -n`).

## Was ist das?
Zeigt, was in der eigenen Mediathek (Emby, Jellyfin, Plex, Ordner) vorhanden ist, fehlt oder besser sein könnte. Liest nur, schreibt ab Werk nichts zurück. Ein Container, Port 8092. Kein Medienserver.

## Aufbau
- `app/connectors/`: Anbindung an Emby, Jellyfin, Plex und lokale Ordner.
- `app/services/`: Abgleich (`sync.py`), Auswertung, FSK, Regeln, Metadaten-Dienste, Schlüssel (`keystore.py`).
- `app/routes/` + `app/templates/` + `app/static/js/`: Seiten, kein Bau-Schritt fürs Frontend.
- `app/db.py`: SQLite mit Aktualisierung alter Bestände. Daten in `/data`, Schlüssel in `/data/keys/`.

## Ablauf bei jeder Änderung
1. Stand holen (`git fetch`, `git status -sb`). „behind“ heißt: erst nachholen, dann ändern.
2. Kleinste nötige Änderung, danach die Tests unten.
3. Neue Versionsnummer, überall gleich: `VERSION` in `app/config.py`, Badge in `README.md`. Oben in `CHANGELOG.md` eine Zeile 🇬🇧 und eine 🇩🇪.
4. Hochladen nur, wenn der Besitzer es ausdrücklich sagt. Das Container-Image baut GitHub nach dem Push auf `main`, nie lokal für den Betrieb.

## Testen
- `pip install -r requirements.txt pytest httpx && python -m pytest -q`. Die virtuelle Umgebung nicht auf einem Netzlaufwerk anlegen.
- **Nie gegen den echten Datenordner testen**, auch nicht im laufenden Container. Immer ein leerer oder kopierter Wegwerf-Ordner: Eine echte Datenbank wurde so schon einmal geleert.

## Regeln und Fallen
- Zurückschreiben gibt es nur für FSK, nur bei Emby und nur mit `ALLOW_EMBY_WRITE=1`. Ab Werk bleibt es aus.
- Liefert der Medienserver eine leere Liste, darf das nichts löschen.
- Ohne den Ordner `keys/` sind gespeicherte Zugänge unlesbar. Vor Änderungen an Schlüsseln oder Tabellen mit altem Bestand testen.
- `TemplateResponse(request, name, context)`: `request` steht vorn.
- Titel und Beschreibungen vom Server immer als fremden Text behandeln.
- Nie ins Repo: Passwörter, Schlüssel, Tokens, `.env`, Datenbanken, echte Nutzerdaten, private Adressen.
