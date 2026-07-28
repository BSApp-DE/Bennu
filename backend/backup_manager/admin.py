import tempfile
import uuid
from pathlib import Path

from django import forms
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, HttpResponseNotAllowed
from django.shortcuts import redirect, render
from django.urls import path, reverse

from .conf import get_setting
from .models import BackupRecord
from .services import create_backup
from .storage import LocalStorageBackend, get_storage_backend
from .tasks import restore_backup_task


def _require_backup_permission(request):
    # admin_view() prüft bereits is_staff + MFA — zusätzlich Model-Permission,
    # damit nicht jeder Staff-User per Restore die komplette DB ersetzen kann (Issue #97).
    if not request.user.has_perm("backup_manager.change_backuprecord"):
        raise PermissionDenied


class RestoreUploadForm(forms.Form):
    backup_file = forms.FileField(label="Backup-Datei (.zip)")
    confirm = forms.BooleanField(
        label="Ich bestätige, dass bestehende Daten überschrieben werden",
        required=True,
    )

    def clean_backup_file(self):
        f = self.cleaned_data["backup_file"]
        max_bytes = get_setting("MAX_RESTORE_UPLOAD_MB", 2048) * 1024 * 1024
        if f.size > max_bytes:
            raise forms.ValidationError(
                f"Datei zu groß (max. {get_setting('MAX_RESTORE_UPLOAD_MB', 2048)} MB)."
            )
        return f


class RestoreFromStorageForm(forms.Form):
    filename = forms.ChoiceField(label="Backup-Datei")
    confirm = forms.BooleanField(
        label="Ich bestätige, dass bestehende Daten überschrieben werden",
        required=True,
    )

    def __init__(self, *args, available_files=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["filename"].choices = [(name, name) for name in available_files]


@admin.register(BackupRecord)
class BackupRecordAdmin(admin.ModelAdmin):
    list_display = ("filename", "created_at", "location", "status", "size_mb", "note")
    readonly_fields = [f.name for f in BackupRecord._meta.fields]
    actions = ["download_backup", "restore_selected_backup"]
    change_list_template = "admin/backup_manager/backuprecord/change_list.html"

    def has_add_permission(self, request):
        # Backups entstehen nur über den Button "Backup jetzt erstellen"
        return False

    def delete_model(self, request, obj):
        # Django-Admins Standard-Löschung entfernt nur die BackupRecord-Zeile.
        # Ohne diesen Override bliebe die zugehörige Datei im Storage liegen.
        get_storage_backend().delete(obj.filename)
        super().delete_model(request, obj)

    def delete_queryset(self, request, queryset):
        # Wird bei der Bulk-Aktion "Ausgewählte Backups löschen" verwendet.
        backend = get_storage_backend()
        for obj in queryset:
            backend.delete(obj.filename)
        super().delete_queryset(request, queryset)

    def get_urls(self):
        urls = [
            path(
                "create/",
                self.admin_site.admin_view(self.create_backup_view),
                name="backup_manager_create",
            ),
            path(
                "restore-upload/",
                self.admin_site.admin_view(self.restore_upload_view),
                name="backup_manager_restore_upload",
            ),
            path(
                "restore-storage/",
                self.admin_site.admin_view(self.restore_storage_view),
                name="backup_manager_restore_storage",
            ),
        ]
        return urls + super().get_urls()

    def create_backup_view(self, request):
        _require_backup_permission(request)
        if request.method != "POST":
            return HttpResponseNotAllowed(["POST"])
        try:
            record = create_backup(note=request.POST.get("note", ""))
            messages.success(request, f"Backup '{record.filename}' wurde erstellt.")
        except Exception as exc:
            messages.error(request, f"Backup fehlgeschlagen: {exc}")
        return redirect("admin:backup_manager_backuprecord_changelist")

    def restore_upload_view(self, request):
        _require_backup_permission(request)
        if request.method == "POST":
            form = RestoreUploadForm(request.POST, request.FILES)
            if form.is_valid():
                # Upload wird auf dem Backup-Volume zwischengelagert (von app
                # UND worker gemountet, siehe docker-compose.yml), damit der
                # Huey-Worker unabhängig vom HTTP-Request-Lebenszyklus darauf
                # zugreifen kann. Der lange loaddata-Lauf passiert dann dort,
                # nicht mehr im Gunicorn-Worker (Timeout-Vorfall Juli 2026).
                staging_dir = LocalStorageBackend().base_dir / "_restore_staging"
                staging_dir.mkdir(parents=True, exist_ok=True)
                staged_path = staging_dir / f"{uuid.uuid4().hex}.zip"
                uploaded = form.cleaned_data["backup_file"]
                with open(staged_path, "wb") as fh:
                    for chunk in uploaded.chunks():
                        fh.write(chunk)
                restore_backup_task(staged_path=str(staged_path))
                messages.info(
                    request,
                    "Wiederherstellung wurde in die Warteschlange gestellt und läuft im "
                    "Hintergrund. Ergebnis in den Worker-Logs prüfen.",
                )
                return redirect("admin:backup_manager_backuprecord_changelist")
        else:
            form = RestoreUploadForm()
        return render(
            request,
            "backup_manager/restore_upload.html",
            {"form": form, "opts": self.model._meta, "title": "Backup hochladen & wiederherstellen"},
        )

    def restore_storage_view(self, request):
        _require_backup_permission(request)
        available = get_storage_backend().list()
        if request.method == "POST":
            form = RestoreFromStorageForm(request.POST, available_files=available)
            if form.is_valid():
                filename = form.cleaned_data["filename"]
                restore_backup_task(filename=filename)
                messages.info(
                    request,
                    f"Wiederherstellung von '{filename}' wurde in die Warteschlange gestellt "
                    "und läuft im Hintergrund. Ergebnis in den Worker-Logs prüfen.",
                )
                return redirect("admin:backup_manager_backuprecord_changelist")
        else:
            form = RestoreFromStorageForm(available_files=available)
        return render(
            request,
            "backup_manager/restore_storage.html",
            {
                "form": form,
                "available": available,
                "opts": self.model._meta,
                "title": "Aus Storage wiederherstellen",
            },
        )

    def download_backup(self, request, queryset):
        if queryset.count() != 1:
            self.message_user(request, "Bitte genau ein Backup zum Download auswählen.", level=messages.WARNING)
            return
        record = queryset.first()
        backend = get_storage_backend()
        tmp_dir = tempfile.mkdtemp()
        local_path = Path(tmp_dir) / record.filename
        backend.download(record.filename, local_path)
        return FileResponse(open(local_path, "rb"), as_attachment=True, filename=record.filename)

    download_backup.short_description = "Ausgewähltes Backup herunterladen"

    def restore_selected_backup(self, request, queryset):
        if queryset.count() != 1:
            self.message_user(
                request, "Bitte genau ein Backup zur Wiederherstellung auswählen.", level=messages.WARNING
            )
            return
        record = queryset.first()
        restore_backup_task(filename=record.filename)
        self.message_user(
            request,
            f"Wiederherstellung von '{record.filename}' wurde in die Warteschlange gestellt "
            "und läuft im Hintergrund. Ergebnis in den Worker-Logs prüfen.",
            level=messages.INFO,
        )

    restore_selected_backup.short_description = "Ausgewähltes Backup wiederherstellen"

    def changelist_view(self, request, extra_context=None):
        extra_context = extra_context or {}
        extra_context["backup_create_url"] = reverse("admin:backup_manager_create")
        extra_context["backup_restore_upload_url"] = reverse("admin:backup_manager_restore_upload")
        extra_context["backup_restore_storage_url"] = reverse("admin:backup_manager_restore_storage")
        return super().changelist_view(request, extra_context=extra_context)
