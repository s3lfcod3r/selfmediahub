"""Schutzschicht vor allen Routen: Sicherheits-Header, Schutz gegen
seitenuebergreifende Anfragen (CSRF) und eine Obergrenze fuer Anfragen.

Bewusst ohne Token-Verwaltung: Browser verraten bei jeder Anfrage, von welcher
Seite sie kommt (``Sec-Fetch-Site``, sonst ``Origin``). Aendernde Anfragen, die
nicht von SelfMediaHub selbst stammen, werden abgelehnt - das schuetzt auch dann,
wenn die Anmeldung abgeschaltet ist (dort hilft das SameSite-Cookie nicht).
"""
from urllib.parse import urlsplit

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse, PlainTextResponse

# Aendernde Methoden - nur diese brauchen den Herkunfts-Check.
_UNSAFE = {"POST", "PUT", "PATCH", "DELETE"}

# Groesste erlaubte Anfrage (Einstellungen, Regeln, FSK-Listen sind klein).
MAX_BODY = 1024 * 1024

# Die Seiten laden Skripte/Styles nur von hier und Schriften von Google Fonts.
# 'unsafe-inline' wird noch fuer die eingebetteten Daten-Bloecke und
# onerror-Handler der Cover gebraucht; der Rest der Richtlinie (keine fremden
# Skripte, keine Einbettung in fremde Seiten, Formulare nur an sich selbst)
# greift trotzdem.
_CSP = "; ".join((
    "default-src 'self'",
    "script-src 'self' 'unsafe-inline'",
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
    "font-src 'self' data: https://fonts.gstatic.com",
    "img-src 'self' data: blob:",
    "connect-src 'self'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
))

_HEADERS = {
    "Content-Security-Policy": _CSP,
    "X-Frame-Options": "DENY",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}


def is_cross_site(request) -> bool:
    """Stammt die Anfrage von einer fremden Seite?

    1. ``Sec-Fetch-Site`` (alle aktuellen Browser): nur ``same-origin`` und
       ``none`` (direkt eingegeben/Lesezeichen) gelten als eigen.
    2. Sonst ``Origin`` gegen den Host vergleichen.
    3. Ohne beide Header (curl, Skripte, Monitoring) -> kein Browser, kein CSRF.
    """
    site = (request.headers.get("sec-fetch-site") or "").strip().lower()
    if site:
        return site not in ("same-origin", "none")
    origin = (request.headers.get("origin") or "").strip()
    if not origin:
        return False
    if origin == "null":
        return True
    host = (request.headers.get("x-forwarded-host") or request.headers.get("host") or "")
    host = host.split(",")[0].strip().lower()
    return urlsplit(origin).netloc.lower() != host


class SecurityMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        if request.method in _UNSAFE:
            length = request.headers.get("content-length")
            if length and length.isdigit() and int(length) > MAX_BODY:
                return PlainTextResponse("Anfrage zu gross", status_code=413)
            if is_cross_site(request):
                return JSONResponse({"detail": "Fremde Herkunft abgelehnt"}, status_code=403)
        response = await call_next(request)
        for name, value in _HEADERS.items():
            response.headers.setdefault(name, value)
        return response
