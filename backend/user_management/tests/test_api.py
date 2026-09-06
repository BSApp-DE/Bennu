"""Tests für UserController, GroupController, PermissionController."""
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission

from tests_base import BaseAPITestCase

User = get_user_model()

USERS_URL = '/api/users'
GROUPS_URL = '/api/groups'
PERMISSIONS_URL = '/api/permissions'


class UserListTests(BaseAPITestCase):

    def test_list_users_staff(self):
        staff = self.make_staff()
        self.make_user('alice')
        r = self.get(USERS_URL, user=staff)
        self.assertEqual(r.status_code, 200)
        usernames = [u['username'] for u in r.json()]
        self.assertIn('alice', usernames)

    def test_list_users_with_permission(self):
        viewer = self.make_user('viewer')
        viewer = self.grant(viewer, 'view_user')
        r = self.get(USERS_URL, user=viewer)
        self.assertEqual(r.status_code, 200)

    def test_list_users_forbidden(self):
        user = self.make_user('noright')
        r = self.get(USERS_URL, user=user)
        self.assertEqual(r.status_code, 403)

    def test_list_users_unauthenticated(self):
        r = self.get(USERS_URL)
        self.assertEqual(r.status_code, 401)

    def test_list_users_filter_by_group(self):
        staff = self.make_staff()
        g = Group.objects.create(name='Sportleiter')
        member = self.make_user('gm')
        member.groups.add(g)
        self.make_user('nonmember')
        r = self.get(USERS_URL, user=staff, group='Sportleiter')
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]['username'], 'gm')


class UserCreateTests(BaseAPITestCase):

    def test_create_user_staff(self):
        staff = self.make_staff()
        r = self.post_json(USERS_URL, {
            'username': 'newbie',
            'email': 'newbie@test.de',
            'password': 'ValidPass123!',
            'is_staff': False,
            'is_active': True,
            'groups': [],
        }, user=staff)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(User.objects.filter(username='newbie').exists())

    def test_create_user_duplicate_username(self):
        staff = self.make_staff()
        self.make_user('duplicate')
        r = self.post_json(USERS_URL, {
            'username': 'duplicate',
            'email': 'dup@test.de',
            'password': 'ValidPass123!',
            'is_staff': False,
            'is_active': True,
            'groups': [],
        }, user=staff)
        self.assertEqual(r.status_code, 400)

    def test_create_user_duplicate_username_case_insensitive(self):
        staff = self.make_staff()
        self.make_user('Duplicate')
        r = self.post_json(USERS_URL, {
            'username': 'duplicate',
            'email': 'dup2@test.de',
            'password': 'ValidPass123!',
            'is_staff': False,
            'is_active': True,
            'groups': [],
        }, user=staff)
        self.assertEqual(r.status_code, 400)

    def test_create_user_username_mit_leerzeichen_abgelehnt(self):
        staff = self.make_staff()
        r = self.post_json(USERS_URL, {
            'username': 'neuer benutzer',
            'email': 'space@test.de',
            'password': 'ValidPass123!',
            'is_staff': False,
            'is_active': True,
            'groups': [],
        }, user=staff)
        self.assertEqual(r.status_code, 422)
        self.assertFalse(User.objects.filter(username='neuer benutzer').exists())

    def test_create_user_forbidden(self):
        user = self.make_user('noright')
        r = self.post_json(USERS_URL, {
            'username': 'x',
            'email': 'x@x.de',
            'password': 'ValidPass123!',
            'is_staff': False,
            'is_active': True,
            'groups': [],
        }, user=user)
        self.assertEqual(r.status_code, 403)

    def test_create_user_with_groups(self):
        staff = self.make_staff()
        g = Group.objects.create(name='Ausrichter')
        r = self.post_json(USERS_URL, {
            'username': 'grouped',
            'email': 'grouped@test.de',
            'password': 'ValidPass123!',
            'is_staff': False,
            'is_active': True,
            'groups': [g.id],
        }, user=staff)
        self.assertEqual(r.status_code, 200)
        created = User.objects.get(username='grouped')
        self.assertIn(g, created.groups.all())

    def test_create_user_as_staff_by_nonstaff_forbidden(self):
        # Issue #28 (Nachtrag 2) — Nicht-Staff mit auth.add_user darf keinen Staff-Account anlegen.
        user = self.grant(self.make_user('creator1'), 'add_user')
        r = self.post_json(USERS_URL, {
            'username': 'sneaky_staff',
            'email': 'sneaky@test.de',
            'password': 'ValidPass123!',
            'is_staff': True,
            'is_active': True,
            'groups': [],
        }, user=user)
        self.assertEqual(r.status_code, 403)
        self.assertFalse(User.objects.filter(username='sneaky_staff').exists())

    def test_create_user_with_foreign_group_by_nonstaff_forbidden(self):
        user = self.grant(self.make_user('creator2'), 'add_user')
        admin_like = Group.objects.create(name='Admin-artig2')
        admin_like.permissions.add(Permission.objects.exclude(codename='add_user').first())
        r = self.post_json(USERS_URL, {
            'username': 'sneaky_group',
            'email': 'sneakygrp@test.de',
            'password': 'ValidPass123!',
            'is_staff': False,
            'is_active': True,
            'groups': [admin_like.id],
        }, user=user)
        self.assertEqual(r.status_code, 403)
        self.assertFalse(User.objects.filter(username='sneaky_group').exists())

    def test_create_user_with_own_permission_group_by_nonstaff_ok(self):
        user = self.grant(self.make_user('creator3'), 'add_user')
        harmless = Group.objects.create(name='Nur-add_user')
        harmless.permissions.add(Permission.objects.get(codename='add_user'))
        r = self.post_json(USERS_URL, {
            'username': 'ok_group',
            'email': 'okgrp@test.de',
            'password': 'ValidPass123!',
            'is_staff': False,
            'is_active': True,
            'groups': [harmless.id],
        }, user=user)
        self.assertEqual(r.status_code, 200)
        created = User.objects.get(username='ok_group')
        self.assertIn(harmless, created.groups.all())


class UserUpdateTests(BaseAPITestCase):

    def test_update_user_is_active(self):
        staff = self.make_staff()
        target = self.make_user('target')
        r = self.patch_json(f'{USERS_URL}/{target.id}', {'is_active': False}, user=staff)
        self.assertEqual(r.status_code, 200)
        target.refresh_from_db()
        self.assertFalse(target.is_active)

    def test_update_user_not_found(self):
        staff = self.make_staff()
        r = self.patch_json(f'{USERS_URL}/999999', {'is_active': False}, user=staff)
        self.assertEqual(r.status_code, 404)

    def test_update_user_groups(self):
        staff = self.make_staff()
        target = self.make_user('grpuser')
        g = Group.objects.create(name='Ligaleiter')
        r = self.patch_json(f'{USERS_URL}/{target.id}', {'groups': [g.id]}, user=staff)
        self.assertEqual(r.status_code, 200)
        target.refresh_from_db()
        self.assertIn(g, target.groups.all())

    def test_update_user_forbidden(self):
        user = self.make_user('noright')
        target = self.make_user('target2')
        r = self.patch_json(f'{USERS_URL}/{target.id}', {'is_active': False}, user=user)
        self.assertEqual(r.status_code, 403)

    def test_update_user_set_is_staff_by_nonstaff_forbidden(self):
        # Issue #28 — Nicht-Staff mit auth.change_user darf sich/andere nicht zu Staff machen.
        user = self.grant(self.make_user('usermgr'), 'change_user')
        target = self.make_user('target_staff_promote')
        r = self.patch_json(f'{USERS_URL}/{target.id}', {'is_staff': True}, user=user)
        self.assertEqual(r.status_code, 403)
        target.refresh_from_db()
        self.assertFalse(target.is_staff)

    def test_update_staff_target_by_nonstaff_forbidden(self):
        # Nicht-Staff darf auch sonstige Felder eines Staff-Ziels nicht ändern.
        user = self.grant(self.make_user('usermgr2'), 'change_user')
        target = self.make_staff('target_staff')
        r = self.patch_json(f'{USERS_URL}/{target.id}', {'is_active': False}, user=user)
        self.assertEqual(r.status_code, 403)
        target.refresh_from_db()
        self.assertTrue(target.is_active)

    def test_update_user_is_staff_by_staff_ok(self):
        staff = self.make_staff()
        target = self.make_user('target_promote_ok')
        r = self.patch_json(f'{USERS_URL}/{target.id}', {'is_staff': True}, user=staff)
        self.assertEqual(r.status_code, 200)
        target.refresh_from_db()
        self.assertTrue(target.is_staff)

    def test_update_user_assign_foreign_group_by_nonstaff_forbidden(self):
        # Issue #28 (Nachtrag) — Gruppen-Zuweisung in update_user war ungeschützt: ein
        # Nicht-Staff mit auth.change_user konnte einem User eine Gruppe mit Rechten
        # zuweisen, die er selbst nicht besitzt (z.B. die Admin-Gruppe).
        user = self.grant(self.make_user('usermgr4'), 'change_user')
        admin_like = Group.objects.create(name='Admin-artig')
        admin_like.permissions.add(Permission.objects.exclude(codename='change_user').first())
        target = self.make_user('target_group_escalation')
        r = self.patch_json(f'{USERS_URL}/{target.id}', {'groups': [admin_like.id]}, user=user)
        self.assertEqual(r.status_code, 403)
        target.refresh_from_db()
        self.assertNotIn(admin_like, target.groups.all())

    def test_update_user_assign_own_permission_group_by_nonstaff_ok(self):
        user = self.grant(self.make_user('usermgr5'), 'change_user')
        harmless = Group.objects.create(name='Nur-change_user')
        harmless.permissions.add(Permission.objects.get(codename='change_user'))
        target = self.make_user('target_group_ok')
        r = self.patch_json(f'{USERS_URL}/{target.id}', {'groups': [harmless.id]}, user=user)
        self.assertEqual(r.status_code, 200)
        target.refresh_from_db()
        self.assertIn(harmless, target.groups.all())


class UserDeleteTests(BaseAPITestCase):

    def test_delete_user(self):
        staff = self.make_staff()
        target = self.make_user('deleteme')
        r = self.delete(f'{USERS_URL}/{target.id}', user=staff)
        self.assertEqual(r.status_code, 204)
        self.assertFalse(User.objects.filter(username='deleteme').exists())

    def test_delete_self_forbidden(self):
        staff = self.make_staff()
        r = self.delete(f'{USERS_URL}/{staff.id}', user=staff)
        self.assertEqual(r.status_code, 400)

    def test_delete_user_not_found(self):
        staff = self.make_staff()
        r = self.delete(f'{USERS_URL}/999999', user=staff)
        self.assertEqual(r.status_code, 404)

    def test_delete_user_forbidden(self):
        user = self.make_user('noright')
        target = self.make_user('target3')
        r = self.delete(f'{USERS_URL}/{target.id}', user=user)
        self.assertEqual(r.status_code, 403)

    def test_delete_staff_target_by_nonstaff_forbidden(self):
        user = self.grant(self.make_user('usermgr3'), 'delete_user')
        target = self.make_staff('target_staff_del')
        r = self.delete(f'{USERS_URL}/{target.id}', user=user)
        self.assertEqual(r.status_code, 403)
        self.assertTrue(User.objects.filter(pk=target.pk).exists())


class GroupTests(BaseAPITestCase):

    def test_list_groups_staff(self):
        staff = self.make_staff()
        Group.objects.create(name='TestRolle')
        r = self.get(GROUPS_URL, user=staff)
        self.assertEqual(r.status_code, 200)
        names = [g['name'] for g in r.json()]
        self.assertIn('TestRolle', names)

    def test_create_group(self):
        staff = self.make_staff()
        r = self.post_json(GROUPS_URL, {'name': 'Neue Rolle', 'permissions': []}, user=staff)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(Group.objects.filter(name='Neue Rolle').exists())

    def test_create_group_duplicate(self):
        staff = self.make_staff()
        Group.objects.create(name='DupRolle')
        r = self.post_json(GROUPS_URL, {'name': 'DupRolle', 'permissions': []}, user=staff)
        self.assertEqual(r.status_code, 400)

    def test_update_group(self):
        staff = self.make_staff()
        g = Group.objects.create(name='OldName')
        r = self.patch_json(f'{GROUPS_URL}/{g.id}', {'name': 'NewName'}, user=staff)
        self.assertEqual(r.status_code, 200)
        g.refresh_from_db()
        self.assertEqual(g.name, 'NewName')

    def test_update_group_not_found(self):
        staff = self.make_staff()
        r = self.patch_json(f'{GROUPS_URL}/999999', {'name': 'X'}, user=staff)
        self.assertEqual(r.status_code, 404)

    def test_delete_group(self):
        staff = self.make_staff()
        g = Group.objects.create(name='ToDelete')
        r = self.delete(f'{GROUPS_URL}/{g.id}', user=staff)
        self.assertEqual(r.status_code, 204)
        self.assertFalse(Group.objects.filter(name='ToDelete').exists())

    def test_delete_group_not_found(self):
        staff = self.make_staff()
        r = self.delete(f'{GROUPS_URL}/999999', user=staff)
        self.assertEqual(r.status_code, 404)

    def test_groups_forbidden_without_permission(self):
        user = self.make_user('noright')
        r = self.get(GROUPS_URL, user=user)
        self.assertEqual(r.status_code, 403)

    def test_create_group_with_foreign_permission_by_nonstaff_forbidden(self):
        # Issue #28 — Nicht-Staff mit auth.add_group darf keine Permission vergeben,
        # die er selbst nicht besitzt (Eskalations-Schutz).
        user = self.grant(self.make_user('groupmgr'), 'add_group')
        foreign_perm = Permission.objects.exclude(codename='add_group').first()
        r = self.post_json(
            GROUPS_URL, {'name': 'Eskalations-Rolle', 'permissions': [foreign_perm.id]}, user=user,
        )
        self.assertEqual(r.status_code, 403)
        self.assertFalse(Group.objects.filter(name='Eskalations-Rolle').exists())

    def test_create_group_with_own_permission_by_nonstaff_ok(self):
        user = self.grant(self.make_user('groupmgr2'), 'add_group')
        own_perm = Permission.objects.get(codename='add_group')
        r = self.post_json(
            GROUPS_URL, {'name': 'Eigene-Rechte-Rolle', 'permissions': [own_perm.id]}, user=user,
        )
        self.assertEqual(r.status_code, 200)
        g = Group.objects.get(name='Eigene-Rechte-Rolle')
        self.assertIn(own_perm, g.permissions.all())

    def test_update_group_with_foreign_permission_by_nonstaff_forbidden(self):
        user = self.grant(self.make_user('groupmgr3'), 'change_group')
        g = Group.objects.create(name='ZuErweiternde-Rolle')
        foreign_perm = Permission.objects.exclude(codename='change_group').first()
        r = self.patch_json(
            f'{GROUPS_URL}/{g.id}', {'permissions': [foreign_perm.id]}, user=user,
        )
        self.assertEqual(r.status_code, 403)
        self.assertNotIn(foreign_perm, g.permissions.all())


class PermissionListTests(BaseAPITestCase):

    def test_list_permissions_staff(self):
        staff = self.make_staff()
        r = self.get(PERMISSIONS_URL, user=staff)
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertIsInstance(data, list)
        # Interne Apps müssen gefiltert sein
        app_labels = {p['app_label'] for p in data}
        self.assertNotIn('admin', app_labels)
        self.assertNotIn('contenttypes', app_labels)
        self.assertNotIn('sessions', app_labels)

    def test_list_permissions_forbidden(self):
        user = self.make_user('noright')
        r = self.get(PERMISSIONS_URL, user=user)
        self.assertEqual(r.status_code, 403)
