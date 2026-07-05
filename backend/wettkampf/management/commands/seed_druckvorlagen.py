"""Management-Command: python manage.py seed_druckvorlagen

Seedet System-Standard-Druckvorlagen (ist_standard=True, sichtbarkeit=oeffentlich, owner=None).
Idempotent: kann beliebig oft ausgeführt werden.

Jedes WP (#75-#82) ergänzt einen Eintrag `dokument_typ -> Callable[[], dict]`, der das
pdfme-Template-JSON für die jeweilige Standard-Vorlage konstruiert.
"""
from typing import Callable

from django.core.management.base import BaseCommand

from wettkampf.models import DruckVorlage

# Identisch zu @pdfme/common's BLANK_PDF/CUSTOM_A4_PDF — ein leeres A4-Blatt als PDF-Grundlage,
# damit selbst erstellte und geseedete Standard-Vorlagen im Designer gleich aussehen.
_BASE_A4_PDF = (
    'data:application/pdf;base64,JVBERi0xLjcKJeLjz9MKNSAwIG9iago8PAovRmlsdGVyIC9GbGF0ZURlY29kZQ'
    'ovTGVuZ3RoIDM4Cj4+CnN0cmVhbQp4nCvkMlAwUDC1NNUzMVGwMDHUszRSKErlCtfiyuMK5AIAXQ8GCgplbmRzdHJlYW1'
    'lbmRvYmoKNCAwIG9iago8PAovVHlwZSAvUGFnZQovTWVkaWFCb3ggWzAgMCA1OTUuNDQgODQxLjkyXQovUmVzb3VyY2V'
    'zIDw8Cj4+Ci9Db250ZW50cyA1IDAgUgovUGFyZW50IDIgMCBSCj4+CmVuZG9iagoyIDAgb2JqCjw8Ci9UeXBlIC9QYWd'
    'lcwovS2lkcyBbNCAwIFJdCi9Db3VudCAxCj4+CmVuZG9iagoxIDAgb2JqCjw8Ci9UeXBlIC9DYXRhbG9nCi9QYWdlcyA'
    'yIDAgUgo+PgplbmRvYmoKMyAwIG9iago8PAovdHJhcHBlZCAoZmFsc2UpCi9DcmVhdG9yIChTZXJpZiBBZmZpbml0eSB'
    'EZXNpZ25lciAxLjEwLjQpCi9UaXRsZSAoVW50aXRsZWQucGRmKQovQ3JlYXRpb25EYXRlIChEOjIwMjIwMTA2MTQwODU'
    '4KzA5JzAwJykKL1Byb2R1Y2VyIChpTG92ZVBERikKL01vZERhdGUgKEQ6MjAyMjAxMDYwNTA5MDlaKQo+PgplbmRvYmo'
    'KNiAwIG9iago8PAovU2l6ZSA3Ci9Sb290IDEgMCBSCi9JbmZvIDMgMCBSCi9JRCBbPDI4OEIzRUQ1MDI4RTQwNzI0REE'
    '3M0I5QTQ3OTg5QTBBPiA8RjVGQkY2ODg2RURENkFBQ0E0NEI0RkNGMEFENTFEOUM+XQovVHlwZSAvWFJlZgovVyBbMSA'
    'yIDJdCi9JbmRleCBbMCA3XQovTGVuZ3RoIDM2Cj4+CnN0cmVhbQp4nGNgYPj/n5FRmYGBkeEVkGAMAbFqQAQ/kGASYWA'
    'AAGVHBAkKZW5kc3RyZWFtCmVuZG9iagpzdGFydHhyZWYKNTMyCiUlRU9GCg=='
)


def _rueckennummern_template() -> dict:
    """Vorlage für die Rückennummer-Karte: Liga-Logo/Name/Saison, große Rückennummer,
    Schützenname, Verein. Bewusst kein Pixel-perfektes Abbild der alten WeasyPrint-Karte —
    inhaltlich gleichwertig, kann von Ligaleitern über den Designer weiter verfeinert werden."""
    return {
        'basePdf': _BASE_A4_PDF,
        'schemas': [[
            {
                'name': 'liga_logo_b64', 'type': 'image',
                'position': {'x': 15, 'y': 15}, 'width': 25, 'height': 25,
            },
            {
                'name': 'liga_name', 'type': 'text', 'content': 'Liganame',
                'position': {'x': 45, 'y': 18}, 'width': 100, 'height': 10,
                'fontSize': 16,
            },
            {
                'name': 'saison', 'type': 'text', 'content': '2025/2026',
                'position': {'x': 150, 'y': 18}, 'width': 45, 'height': 8,
                'fontSize': 11, 'alignment': 'right',
            },
            {
                'name': 'rueckennummer', 'type': 'text', 'content': '00',
                'position': {'x': 55, 'y': 100}, 'width': 100, 'height': 60,
                'fontSize': 72, 'alignment': 'center', 'verticalAlignment': 'middle',
            },
            {
                'name': 'vorname', 'type': 'text', 'content': 'Vorname',
                'position': {'x': 20, 'y': 180}, 'width': 85, 'height': 10,
                'fontSize': 14, 'alignment': 'center',
            },
            {
                'name': 'nachname', 'type': 'text', 'content': 'Nachname',
                'position': {'x': 105, 'y': 180}, 'width': 85, 'height': 10,
                'fontSize': 14, 'alignment': 'center',
            },
            {
                'name': 'verein_name', 'type': 'text', 'content': 'Verein',
                'position': {'x': 20, 'y': 195}, 'width': 170, 'height': 8,
                'fontSize': 11, 'alignment': 'center', 'fontColor': '#666666',
            },
        ]],
    }


DOKUMENTE: dict[str, Callable[[], dict]] = {
    'rueckennummern': _rueckennummern_template,
}


class Command(BaseCommand):
    help = 'Seed System-Standard-Druckvorlagen (idempotent).'

    def handle(self, *args, **kwargs):
        created = 0
        for dokument_typ, build_template in DOKUMENTE.items():
            _, was_created = DruckVorlage.objects.get_or_create(
                dokument_typ=dokument_typ,
                ist_standard=True,
                defaults={
                    'name': f'Standard-{dokument_typ}',
                    'sichtbarkeit': DruckVorlage.Sichtbarkeit.OEFFENTLICH,
                    'template_json': build_template(),
                },
            )
            if was_created:
                created += 1
        self.stdout.write(
            self.style.SUCCESS(f'{created} Standard-Druckvorlagen angelegt, {len(DOKUMENTE) - created} bereits vorhanden.')
        )
