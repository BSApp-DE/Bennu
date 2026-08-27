from pathlib import Path

from django.conf import settings
from django.contrib import admin
from django.http import FileResponse, Http404, HttpResponse
from django.urls import path, re_path
from django.views.static import serve as media_serve

from accounts.admin_views import admin_mfa_verify
from backend.api import api


def spa_index(request):
    index_file = settings.FRONTEND_BUILD_DIR / 'index.html'
    if index_file.exists():
        return FileResponse(open(index_file, 'rb'), content_type='text/html')
    return HttpResponse('Frontend not built. Run: cd frontend && npm run build', status=503)


_SAFE_MEDIA_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp', '.gif', '.pdf'}


def _guarded_media_serve(request, path, document_root=None):
    """
    Blockiert den konfigurierten (relativen) Backup-Ordner unter /media/,
    unabhängig davon ob BACKUP_MANAGER.LOCAL_DIR relativ oder absolut gesetzt
    ist. Ein relativer LOCAL_DIR resolved unter MEDIA_ROOT (siehe
    backup_manager/storage.py) und wäre sonst ohne Auth abrufbar — DB-Dumps
    inkl. Passwort-Hashes/TOTP-Secrets (Issue #97, Punkt 3). Absolute Pfade
    liegen ohnehin außerhalb MEDIA_ROOT und sind über diese Route nie erreichbar.

    Zusätzlich (Issue #25, Defense-in-Depth): nur Dateien mit einer Endung aus einer
    festen Allowlist werden überhaupt ausgeliefert — alles andere 404, unabhängig vom
    von Django/mimetypes geratenen Content-Type. Verhindert, dass eine (z.B. vor diesem
    Fix) unter falscher Endung gespeicherte Datei (etwa .html) inline als text/html
    ausgeliefert wird und so Stored-XSS auf der Haupt-Origin ermöglicht. Alle Upload-
    Pfade (Logos, Liga-Dateien, Fotos, Homepage-Widget-Bilder) normalisieren die Endung
    seit diesem Fix ohnehin serverseitig auf eine dieser Endungen.
    """
    from backup_manager.conf import get_setting

    local_dir = Path(get_setting('LOCAL_DIR', 'backups'))
    if not local_dir.is_absolute():
        guarded_prefix = local_dir.as_posix().strip('/') + '/'
        if path == guarded_prefix.rstrip('/') or path.startswith(guarded_prefix):
            raise Http404()
    if Path(path).suffix.lower() not in _SAFE_MEDIA_EXTENSIONS:
        raise Http404()
    return media_serve(request, path, document_root=document_root)


urlpatterns = [
    path('django-admin/mfa-verify/', admin_mfa_verify, name='admin_mfa_verify'),
    path('django-admin/', admin.site.urls),
    path('api/', api.urls),
    re_path(r'^media/(?P<path>.+)$', _guarded_media_serve, {'document_root': settings.MEDIA_ROOT}),
    re_path(r'^.*$', spa_index),
]
