"""Gemeinsame Hilfsfunktionen für Request-Metadaten (app-übergreifend, ohne Django-App-Bindung)."""
from django.conf import settings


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
