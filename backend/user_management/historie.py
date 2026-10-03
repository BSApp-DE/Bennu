"""Issue #77 — Protokollierung von Benutzer-Änderungen.

Aufrufer rufen `protokolliere` innerhalb derselben `transaction.atomic`-Klammer wie die
eigentliche Änderung auf und protokollieren nur bei tatsächlicher Änderung.
"""
from .models import BenutzerAenderung


def gruppen_schnappschuss(benutzer) -> str:
    return ', '.join(sorted(benutzer.groups.values_list('name', flat=True)))


def protokolliere(benutzer, akteur, aktion, verein=None, rolle='', details=None):
    return BenutzerAenderung.objects.create(
        benutzer=benutzer,
        benutzer_name=benutzer.username,
        akteur=akteur,
        akteur_name=akteur.username if akteur else '',
        aktion=aktion,
        verein=verein,
        verein_name=verein.name if verein else '',
        rolle=rolle,
        details=details or {},
    )


def protokolliere_gruppen_diff(benutzer, akteur, vorher: set[str], nachher: set[str]):
    for name in sorted(nachher - vorher):
        protokolliere(benutzer, akteur, BenutzerAenderung.Aktion.ROLLE_HINZUGEFUEGT, rolle=name)
    for name in sorted(vorher - nachher):
        protokolliere(benutzer, akteur, BenutzerAenderung.Aktion.ROLLE_ENTFERNT, rolle=name)
