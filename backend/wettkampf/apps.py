from django.apps import AppConfig


class WettkampfConfig(AppConfig):
    name = 'wettkampf'

    def ready(self):
        # Pre-warm WeasyPrint's font cache so the first PDF request isn't slow.
        # This runs once at server startup (not during migrations).
        import sys
        if 'runserver' in sys.argv or 'gunicorn' in sys.modules:
            try:
                from weasyprint import HTML
                HTML(string='<html><body>x</body></html>', base_url='').write_pdf()
            except Exception:
                pass
