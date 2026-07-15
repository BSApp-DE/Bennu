import tempfile
from pathlib import Path

from django import forms
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, HttpResponseNotAllowed
from django.shortcuts import redirect, render
from django.urls import path, reverse

from .conf import get_setting
from .models import BackupRecord
from .services import create_backup, restore_backup
from .storage import get_storage_backend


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
                try:
                    restore_backup(uploaded_file=form.cleaned_data["backup_file"])
                    messages.success(request, "Backup wurde erfolgreich wiederhergestellt.")
                except Exception as exc:
                    messages.error(request, f"Wiederherstellung fehlgeschlagen: {exc}")
                return redirect("admin:backup_manager_backuprecord_changelist")
        else:
            form = RestoreUploadForm()
        return render(
            request,
            "backup_manager/restore_upload.html",
            {"form": form, "opts": self.model._meta, "title": "Backup hochladen & wiederherstellen"},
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
        try:
            restore_backup(filename=record.filename)
            self.message_user(request, f"Backup '{record.filename}' wurde wiederhergestellt.", level=messages.SUCCESS)
        except Exception as exc:
            self.message_user(request, f"Wiederherstellung fehlgeschlagen: {exc}", level=messages.ERROR)

    restore_selected_backup.short_description = "Ausgewähltes Backup wiederherstellen"

    def changelist_view(self, request, extra_context=None):
        extra_context = extra_context or {}
        extra_context["backup_create_url"] = reverse("admin:backup_manager_create")
        extra_context["backup_restore_upload_url"] = reverse("admin:backup_manager_restore_upload")
        return super().changelist_view(request, extra_context=extra_context)
