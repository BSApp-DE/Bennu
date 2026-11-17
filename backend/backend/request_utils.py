"""Gemeinsame Hilfsfunktionen für Request-Metadaten (app-übergreifend, ohne Django-App-Bindung)."""
import ipaddress
import time

from django.conf import settings
from django.core.cache import caches
from django.http import JsonResponse


def get_client_ip(request) -> str:
    """
    Ermittelt die tatsächliche Client-IP für IP-basiertes Rate-Limiting.

    X-Forwarded-For wird vom Client selbst gesendet und von jedem bekannten
    Reverse-Proxy nur ANGEHÄNGT (nie ersetzt) — der einzig vertrauenswürdige
    Teil des Headers ist daher der von RECHTS gezählte Abschnitt, den die
    eigene(n) Proxy(s) angehängt haben. Der linkeste Wert ist frei vom Client
    wählbar und darf nicht als Rate-Limit-Schlüssel verwendet werden (Issue #108).

    TRUSTED_PROXY_HOPS muss der Anzahl eigener Reverse-Proxys vor Django
    entsprechen (Default 1: genau ein Proxy, z.B. Caddy/Nginx Proxy Manager).
    """
    forwarded = request.META.get('HTTP_X_FORWARDED_FOR')
    hops = settings.TRUSTED_PROXY_HOPS
    if forwarded and hops > 0:
        ips = [ip.strip() for ip in forwarded.split(',') if ip.strip()]
        if len(ips) >= hops:
            return ips[-hops]
    return request.META.get('REMOTE_ADDR', '0.0.0.0')


def ip_in_whitelist(ip: str, whitelist) -> bool:
    """True, wenn ``ip`` in einer der Einträge (Einzel-IP oder CIDR) der Whitelist liegt."""
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return False
    for eintrag in whitelist:
        try:
            if addr in ipaddress.ip_network(eintrag, strict=False):
                return True
        except ValueError:
            continue
    return False


def rate_limit_key_ip(ip: str) -> str:
    """IPv6-Clients rotieren innerhalb ihres /64 beliebig — daher als Präfix zählen, nicht je Adresse."""
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return ip
    if addr.version == 6:
        return str(ipaddress.ip_network(f'{addr}/64', strict=False))
    return ip


class PublicRateLimitMiddleware:
    """
    Rate-Limit für alle öffentlichen Endpunkte (``/api/public/*``), je Client-IP (Issue #122).

    Feste Zeitfenster über den eigenen Cache-Alias ``ratelimit`` — getrennt vom ``default``-Cache,
    damit die vielen Besucherzähler beim Cache-Culling nie Sicherheits-State (Login-/MFA-Zähler,
    MFA-Tokens) verdrängen (Issue #123). Bei mehreren Gunicorn-Workern muss ein gemeinsamer Cache
    (DB/Redis) konfiguriert sein, sonst zählt jeder Prozess für sich.
    IPs aus ``PUBLIC_RATE_LIMIT_WHITELIST`` sind ausgenommen.
    """

    PREFIX = '/api/public/'
    # Auch die öffentlich lesbaren Startseiten-/News-/Liga-Berichte-Endpoints (Security-Review M1, #158)
    EXTRA_PREFIXES = ('/api/homepage/',)

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        limit = settings.PUBLIC_RATE_LIMIT
        if limit > 0 and request.path.startswith((self.PREFIX, *self.EXTRA_PREFIXES)):
            ip = get_client_ip(request)
            if not ip_in_whitelist(ip, settings.PUBLIC_RATE_LIMIT_WHITELIST):
                window = settings.PUBLIC_RATE_LIMIT_WINDOW
                # Fensternummer im Key: festes Fenster unabhängig vom Ablaufverhalten des Cache-Backends.
                # Beim DatabaseCache setzt BaseCache.incr() den Timeout bei jedem Aufruf auf den Default
                # (300 s) zurück — ohne Fensternummer lief der Zähler bei Dauerlast nie ab (Issue #168).
                key = f'public_rl:{rate_limit_key_ip(ip)}:{int(time.time()) // window}'
                cache = caches['ratelimit']
                cache.add(key, 0, timeout=window)
                try:
                    count = cache.incr(key)
                except ValueError:
                    cache.set(key, 1, timeout=window)
                    count = 1
                if count > limit:
                    response = JsonResponse({'detail': 'Zu viele Anfragen. Bitte später erneut versuchen.'}, status=429)
                    response['Retry-After'] = str(window)
                    return response
        return self.get_response(request)
