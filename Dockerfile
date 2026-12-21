FROM python:3.12-slim

# Debian-Basis aktuell halten: OS-Pakete mit bekannten CVEs (glibc, openssl, sqlite, util-linux ...) mit jedem Build einspielen. Lists werden im selben Layer wieder geloescht.
RUN apt-get update \
    && apt-get upgrade -y \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /srv

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ app/

ENV PORT=8092     DATA_DIR=/data     PYTHONUNBUFFERED=1     PUID=99     PGID=100

EXPOSE 8092

# Lebendmeldung fuer Docker/Unraid (offener Endpunkt, verraet ohne Sitzung nichts).
HEALTHCHECK --interval=60s --timeout=5s --start-period=30s --retries=3   CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/api/health' % os.environ.get('PORT','8092'), timeout=4)" || exit 1
VOLUME ["/data"]

# Startet als root, uebereignet /data an PUID:PGID und gibt die Rechte ab,
# BEVOR die Anwendung Anfragen annimmt (siehe app/entrypoint.py).
CMD ["python", "-m", "app.entrypoint"]
