"""HTTP-Regressionstests für die Backup-Admin-Views (Issue #97, Punkte 1 + 3).

1. create_backup_view / restore_upload_view dürfen nur mit expliziter
   'backup_manager.change_backuprecord'-Permission nutzbar sein, nicht schon
   für jeden Staff-User (admin_view() prüft nur is_staff + MFA).
3. create_backup_view ist ein state-changing Vorgang und darf nur per POST
   (mit CSRF-Schutz) auslösbar sein, nicht per GET.
"""
import shutil
import tempfile

from django.contrib.auth.models import Permission
from django.test import override_settings

from tests_base import BaseAPITestCase

CREATE_URL = '/django-admin/backup_manager/backuprecord/create/'
RESTORE_UPLOAD_URL = '/django-admin/backup_manager/backuprecord/restore-upload/'


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class BackupAdminPermissionTests(BaseAPITestCase):

    def setUp(self):
        super().setUp()
        self.staff = self.make_staff('backupstaff')

        self.tmp_backup_dir = tempfile.mkdtemp()
        self.tmp_media_dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp_backup_dir, ignore_errors=True)
        self.addCleanup(shutil.rmtree, self.tmp_media_dir, ignore_errors=True)
        backup_override = override_settings(
            BACKUP_MANAGER={
                'STORAGE_BACKEND': 'local',
                'LOCAL_DIR': self.tmp_backup_dir,
                'DB_DUMP_METHOD': 'dumpdata',
                'INCLUDE_MEDIA': True,
                'DUMPDATA_EXCLUDE': ['contenttypes', 'auth.permission', 'admin.logentry', 'sessions.session'],
                'RETENTION_COUNT': 10,
                'RETENTION_DAYS': None,
            },
            MEDIA_ROOT=self.tmp_media_dir,
        )
        backup_override.enable()
        self.addCleanup(backup_override.disable)

    def _login_mfa_verified(self, user):
        self.client.force_login(user)
        session = self.client.session
        session['admin_mfa_verified'] = True
        session.save()

    def test_create_backup_forbidden_without_permission(self):
        self._login_mfa_verified(self.staff)
        r = self.client.post(CREATE_URL, data={'note': 'x'})
        self.assertEqual(r.status_code, 403)

    def test_restore_upload_forbidden_without_permission(self):
        self._login_mfa_verified(self.staff)
        r = self.client.get(RESTORE_UPLOAD_URL)
        self.assertEqual(r.status_code, 403)

    def test_create_backup_allowed_with_permission(self):
        perm = Permission.objects.get(codename='change_backuprecord')
        self.staff.user_permissions.add(perm)
        self._login_mfa_verified(self.staff)
        r = self.client.post(CREATE_URL, data={'note': 'ok'})
        self.assertEqual(r.status_code, 302)

    def test_create_backup_via_get_not_allowed(self):
        perm = Permission.objects.get(codename='change_backuprecord')
        self.staff.user_permissions.add(perm)
        self._login_mfa_verified(self.staff)
        r = self.client.get(CREATE_URL)
        self.assertEqual(r.status_code, 405)
