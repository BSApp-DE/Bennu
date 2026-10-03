<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { auth } from '$lib/stores/auth.svelte';
	import { adminApi, type AdminPermission, type AdminRole, type AdminUser } from '$lib/api/admin';
	import { toasts, toastFromError } from '$lib/stores/toast.svelte';
	import { isValidUsername } from '$lib/utils/username';
	import BenutzerHistorieModal from '$lib/components/BenutzerHistorieModal.svelte';
	import DataTable, { type Column } from '$lib/components/DataTable.svelte';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';
	import {
		Container,
		Nav,
		NavItem,
		NavLink,
		Badge,
		Button,
		Icon,
		Spinner,
		Modal,
		ModalHeader,
		ModalBody,
		ModalFooter,
		FormGroup,
		Label,
		Input
	} from '@sveltestrap/sveltestrap';

	// ── access guards ────────────────────────────────────────────────────────────

	const canAccess = $derived(
		!!(
			auth.user?.is_staff ||
			auth.hasPermission('auth.view_user') ||
			auth.hasPermission('auth.view_group')
		)
	);
	const canCreateUser = $derived(!!(auth.user?.is_staff || auth.hasPermission('auth.add_user')));
	const canEditUsers = $derived(!!(auth.user?.is_staff || auth.hasPermission('auth.change_user')));
	const canDeleteUser = $derived(!!(auth.user?.is_staff || auth.hasPermission('auth.delete_user')));
	const canManageRoles = $derived(
		!!(
			auth.user?.is_staff ||
			auth.hasPermission('auth.add_group') ||
			auth.hasPermission('auth.change_group')
		)
	);
	const canDeleteRole = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('auth.delete_group'))
	);

	$effect(() => {
		if (auth.initialized && !canAccess) goto('/');
	});

	// ── main data ────────────────────────────────────────────────────────────────

	let activeTab = $state<'users' | 'roles'>('users');
	let users = $state<AdminUser[]>([]);
	let roles = $state<AdminRole[]>([]);
	let loading = $state(true);

	onMount(async () => {
		if (!auth.initialized) return;
		await loadData();
	});

	$effect(() => {
		if (auth.initialized && canAccess && users.length === 0 && roles.length === 0) {
			loadData();
		}
	});

	async function loadData() {
		loading = true;
		try {
			[users, roles] = await Promise.all([
				adminApi.listUsers(auth.accessToken!),
				adminApi.listRoles(auth.accessToken!)
			]);
		} catch (e) {
			toastFromError(e);
		} finally {
			loading = false;
		}
	}

	// ── edit user modal ───────────────────────────────────────────────────────────

	let editOpen = $state(false);
	let editUser = $state<AdminUser | null>(null);
	let editIsStaff = $state(false);
	let editIsActive = $state(false);
	let editRoleIds = $state<number[]>([]);
	let saving = $state(false);

	function openEditUser(user: AdminUser) {
		editUser = user;
		editIsStaff = user.is_staff;
		editIsActive = user.is_active;
		editRoleIds = roles.filter((r) => user.groups.includes(r.name)).map((r) => r.id);
		editOpen = true;
	}

	function toggleEditRole(id: number) {
		editRoleIds = editRoleIds.includes(id)
			? editRoleIds.filter((r) => r !== id)
			: [...editRoleIds, id];
	}

	async function saveUser() {
		if (!editUser) return;
		saving = true;
		try {
			const updated = await adminApi.updateUser(auth.accessToken!, editUser.id, {
				is_staff: editIsStaff,
				is_active: editIsActive,
				groups: editRoleIds
			});
			users = users.map((u) => (u.id === updated.id ? updated : u));
			toasts.success($_('admin.user_saved'));
			editOpen = false;
		} catch (e) {
			toastFromError(e);
		} finally {
			saving = false;
		}
	}

	// ── create user modal ─────────────────────────────────────────────────────────

	let createUserOpen = $state(false);
	let newUsername = $state('');
	let newEmail = $state('');
	let newPassword = $state('');
	let newIsStaff = $state(false);
	let newIsActive = $state(true);
	let newRoleIds = $state<number[]>([]);
	let creatingUser = $state(false);

	function openCreateUser() {
		newUsername = '';
		newEmail = '';
		newPassword = '';
		newIsStaff = false;
		newIsActive = true;
		newRoleIds = [];
		createUserOpen = true;
	}

	function toggleNewRole(id: number) {
		newRoleIds = newRoleIds.includes(id) ? newRoleIds.filter((r) => r !== id) : [...newRoleIds, id];
	}

	async function createUser() {
		if (!isValidUsername(newUsername)) {
			toasts.error($_('common.username_invalid_chars'));
			return;
		}
		creatingUser = true;
		try {
			const created = await adminApi.createUser(auth.accessToken!, {
				username: newUsername,
				email: newEmail,
				password: newPassword,
				is_staff: newIsStaff,
				is_active: newIsActive,
				groups: newRoleIds
			});
			users = [...users, created].sort((a, b) => a.username.localeCompare(b.username));
			toasts.success($_('admin.user_created'));
			createUserOpen = false;
		} catch (e) {
			toastFromError(e);
		} finally {
			creatingUser = false;
		}
	}

	// ── role modal (create + edit) ────────────────────────────────────────────────

	// Zwei getrennte Modal-Instanzen statt einer wiederverwendeten (Issue #18):
	// Sveltestraps Modal setzt seine interne _isMounted-Flag beim outroend-Event
	// unbedingt zurück auf false, ohne zu prüfen ob isOpen inzwischen (durch
	// schnelles Wiederöffnen derselben Instanz) bereits wieder true ist. Bei
	// Anlegen->sofort-Bearbeiten derselben Modal-Instanz blieb der Dialog-Inhalt
	// dadurch dauerhaft unsichtbar, während der Backdrop sichtbar blieb.
	// Issue #78 — zwei getrennte Instanzen (allgemein / pro Benutzer), gleiche Begründung.
	let historieOpen = $state(false);
	let historieUserOpen = $state(false);
	let historieUser = $state<AdminUser | undefined>(undefined);
	function openHistorieUser(user: AdminUser) {
		historieUser = user;
		historieUserOpen = true;
	}

	let createRoleModalOpen = $state(false);
	let editRoleModalOpen = $state(false);
	let editingRole = $state<AdminRole | null>(null);
	let roleName = $state('');
	let rolePermIds = $state<number[]>([]);
	let permissions = $state<AdminPermission[]>([]);
	let loadingPerms = $state(false);
	let savingRole = $state(false);

	const permsByApp = $derived(
		permissions.reduce(
			(acc, p) => {
				(acc[p.app_label] ??= []).push(p);
				return acc;
			},
			{} as Record<string, AdminPermission[]>
		)
	);

	async function loadPermissionsIfNeeded() {
		if (permissions.length === 0) {
			loadingPerms = true;
			try {
				permissions = await adminApi.listPermissions(auth.accessToken!);
			} catch {
				// proceed without permissions list
			} finally {
				loadingPerms = false;
			}
		}
	}

	async function openCreateRoleModal() {
		editingRole = null;
		roleName = '';
		rolePermIds = [];
		await loadPermissionsIfNeeded();
		createRoleModalOpen = true;
	}

	async function openEditRoleModal(role: AdminRole) {
		editingRole = role;
		roleName = role.name;
		rolePermIds = role.permissions.map((p) => p.id);
		await loadPermissionsIfNeeded();
		editRoleModalOpen = true;
	}

	function togglePerm(id: number) {
		rolePermIds = rolePermIds.includes(id)
			? rolePermIds.filter((p) => p !== id)
			: [...rolePermIds, id];
	}

	async function saveRole() {
		savingRole = true;
		try {
			if (editingRole) {
				const updated = await adminApi.updateRole(auth.accessToken!, editingRole.id, {
					name: roleName,
					permissions: rolePermIds
				});
				roles = roles.map((r) => (r.id === updated.id ? updated : r));
			} else {
				const created = await adminApi.createRole(auth.accessToken!, {
					name: roleName,
					permissions: rolePermIds
				});
				roles = [...roles, created].sort((a, b) => a.name.localeCompare(b.name));
			}
			toasts.success($_('admin.role_saved'));
			createRoleModalOpen = false;
			editRoleModalOpen = false;
		} catch (e) {
			toastFromError(e);
		} finally {
			savingRole = false;
		}
	}

	// ── table columns ────────────────────────────────────────────────────────────

	const userColumns: Column[] = $derived([
		{ key: 'username', label: $_('admin.username') },
		{ key: 'email', label: $_('admin.email') },
		{
			key: 'groups',
			label: $_('admin.roles'),
			render: (val: unknown) => (val as string[]).join(', ')
		},
		{
			key: 'is_active',
			label: $_('admin.active'),
			render: (val: unknown) => (val ? '✓' : '✗'),
			headerClass: 'text-center'
		},
		{
			key: 'is_staff',
			label: $_('admin.staff'),
			render: (val: unknown) => (val ? '✓' : ''),
			headerClass: 'text-center'
		}
	]);

	const roleColumns: Column[] = $derived([
		{ key: 'name', label: $_('admin.role_name') },
		{
			key: 'permissions',
			label: $_('admin.permissions'),
			render: (val: unknown) => String((val as AdminPermission[]).length),
			sortable: false
		}
	]);

	// ── delete confirm modal ──────────────────────────────────────────────────────

	let deleteOpen = $state(false);
	let deleteTarget = $state<{ type: 'user' | 'role'; id: number; name: string } | null>(null);
	let deleting = $state(false);

	function openDelete(type: 'user' | 'role', id: number, name: string) {
		deleteTarget = { type, id, name };
		deleteOpen = true;
	}

	async function executeDelete() {
		if (!deleteTarget) return;
		deleting = true;
		try {
			if (deleteTarget.type === 'user') {
				await adminApi.deleteUser(auth.accessToken!, deleteTarget.id);
				users = users.filter((u) => u.id !== deleteTarget!.id);
			} else {
				await adminApi.deleteRole(auth.accessToken!, deleteTarget.id);
				roles = roles.filter((r) => r.id !== deleteTarget!.id);
			}
			deleteOpen = false;
			deleteTarget = null;
		} catch (e) {
			toastFromError(e);
		} finally {
			deleting = false;
		}
	}

	// ── TOTP-Reset ───────────────────────────────────────────────────────────────

	let totpResetUserId = $state<number | null>(null);

	async function resetTotp(userId: number) {
		totpResetUserId = userId;
		try {
			await adminApi.resetUserTotp(auth.accessToken!, userId);
			users = users.map((u) => (u.id === userId ? { ...u, totp_active: false } : u));
			toasts.success('TOTP wurde zurückgesetzt.');
		} catch (e) {
			toastFromError(e);
		} finally {
			totpResetUserId = null;
		}
	}
</script>

<Container xl class="py-4">
	<Breadcrumb
		items={[
			{ label: $_('verwaltung.title'), href: '/verwaltung' },
			{ label: $_('verwaltung.benutzer_title') }
		]}
	/>
	<h4 class="mb-4">{$_('admin.title')}</h4>

	<Nav tabs class="mb-4">
		<NavItem>
			<NavLink active={activeTab === 'users'} onclick={() => (activeTab = 'users')} href="#">
				<Icon name="people" class="me-2" />{$_('admin.tab_users')}
				{#if !loading}
					<Badge color="secondary" class="ms-1">{users.length}</Badge>
				{/if}
			</NavLink>
		</NavItem>
		<NavItem>
			<NavLink active={activeTab === 'roles'} onclick={() => (activeTab = 'roles')} href="#">
				<Icon name="shield-lock" class="me-2" />{$_('admin.tab_roles')}
				{#if !loading}
					<Badge color="secondary" class="ms-1">{roles.length}</Badge>
				{/if}
			</NavLink>
		</NavItem>
	</Nav>

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else if activeTab === 'users'}
		{#if canCreateUser || auth.user?.is_staff}
			<div class="d-flex justify-content-end gap-2 mb-3">
				{#if auth.user?.is_staff}
					<Button
						id="historie-open"
						color="secondary"
						size="sm"
						onclick={() => (historieOpen = true)}
					>
						<Icon name="clock-history" class="me-1" />{$_('admin.historie.button')}
					</Button>
				{/if}
				{#if canCreateUser}
					<Button color="success" size="sm" onclick={openCreateUser}>
						<Icon name="person-plus" class="me-1" />{$_('admin.new_user')}
					</Button>
				{/if}
			</div>
		{/if}
		<DataTable data={users} columns={userColumns}>
			{#snippet cell(row, key)}
				{#if key === 'username'}
					<span class="fw-semibold">{row.username}</span>
				{:else if key === 'email'}
					<span class="text-muted">{row.email}</span>
				{:else if key === 'groups'}
					{#if row.groups.length}
						<div class="d-flex flex-wrap gap-1">
							{#each row.groups as role (role)}
								<Badge color="secondary" pill>{role}</Badge>
							{/each}
						</div>
					{:else}
						<span class="text-muted small">{$_('admin.no_roles')}</span>
					{/if}
				{:else if key === 'is_active'}
					<div class="text-center">
						{#if row.is_active}
							<Icon name="check-circle-fill" class="text-success" />
						{:else}
							<Icon name="x-circle-fill" class="text-danger" />
						{/if}
					</div>
				{:else if key === 'is_staff'}
					<div class="text-center">
						{#if row.is_staff}
							<Icon name="shield-fill-check" class="text-primary" />
						{:else}
							<span class="text-muted">—</span>
						{/if}
					</div>
				{/if}
			{/snippet}
			{#snippet actions(row)}
				<div class="d-flex gap-1 justify-content-end">
					{#if auth.user?.is_staff && row.totp_active}
						<Button
							id="totp-reset-{row.id}"
							color="outline-warning"
							size="sm"
							disabled={totpResetUserId === row.id}
							onclick={() => resetTotp(row.id)}
							title={$_('admin.totp_reset_title')}
						>
							{#if totpResetUserId === row.id}
								<Spinner size="sm" />
							{:else}
								<Icon name="shield-x" />
							{/if}
						</Button>
					{/if}
					{#if auth.user?.is_staff}
						<Button
							id="historie-user-{row.id}"
							color="outline-secondary"
							size="sm"
							onclick={() => openHistorieUser(row)}
							title={$_('admin.historie.button_row')}
						>
							<Icon name="clock-history" class="me-1" />{$_('admin.historie.button_row')}
						</Button>
					{/if}
					{#if canEditUsers}
						<Button color="outline-primary" size="sm" onclick={() => openEditUser(row)}>
							<Icon name="pencil" class="me-1" />{$_('admin.edit')}
						</Button>
					{/if}
					{#if canDeleteUser}
						<Button
							id="delete-user-{row.id}"
							color="outline-danger"
							size="sm"
							onclick={() => openDelete('user', row.id, row.username)}
							title={$_('admin.delete_user_title')}
						>
							<Icon name="trash" />
						</Button>
					{/if}
				</div>
			{/snippet}
		</DataTable>
	{:else}
		{#if canManageRoles}
			<div class="d-flex justify-content-end mb-3">
				<Button color="success" size="sm" onclick={openCreateRoleModal}>
					<Icon name="shield-plus" class="me-1" />{$_('admin.new_role')}
				</Button>
			</div>
		{/if}
		<DataTable data={roles} columns={roleColumns}>
			{#snippet cell(row, key)}
				{#if key === 'name'}
					<span class="fw-semibold">
						<Icon name="shield" class="me-2 text-secondary" />{row.name}
					</span>
				{:else if key === 'permissions'}
					{#if row.permissions.length}
						<span class="text-muted small"
							>{row.permissions.length}
							{$_('admin.permissions').toLowerCase()}</span
						>
					{:else}
						<span class="text-muted small">{$_('admin.no_permissions')}</span>
					{/if}
				{/if}
			{/snippet}
			{#snippet actions(row)}
				<div class="d-flex gap-1 justify-content-end">
					{#if canManageRoles}
						<Button color="outline-primary" size="sm" onclick={() => openEditRoleModal(row)}>
							<Icon name="pencil" class="me-1" />{$_('admin.edit')}
						</Button>
					{/if}
					{#if canDeleteRole}
						<Button
							id="delete-role-{row.id}"
							color="outline-danger"
							size="sm"
							onclick={() => openDelete('role', row.id, row.name)}
							title={$_('admin.delete_role_title')}
						>
							<Icon name="trash" />
						</Button>
					{/if}
				</div>
			{/snippet}
		</DataTable>
	{/if}
</Container>

<!-- Änderungshistorie (Issue #78) -->
{#if auth.user?.is_staff}
	<BenutzerHistorieModal isOpen={historieOpen} toggle={() => (historieOpen = false)} />
	<BenutzerHistorieModal
		isOpen={historieUserOpen}
		toggle={() => (historieUserOpen = false)}
		benutzer={historieUser}
	/>
{/if}

<!-- Edit User Modal -->
<Modal isOpen={editOpen} toggle={() => (editOpen = !editOpen)}>
	<ModalHeader toggle={() => (editOpen = false)}>
		{$_('admin.edit_user')}: <strong>{editUser?.username}</strong>
	</ModalHeader>
	<ModalBody>
		<FormGroup class="mb-3">
			<div class="form-check form-switch">
				<Input
					type="switch"
					id="edit-active"
					bind:checked={editIsActive}
					label={$_('admin.active')}
				/>
			</div>
		</FormGroup>
		<FormGroup class="mb-3">
			<div class="form-check form-switch">
				<Input type="switch" id="edit-staff" bind:checked={editIsStaff} label={$_('admin.staff')} />
			</div>
		</FormGroup>
		{#if roles.length}
			<FormGroup>
				<Label>{$_('admin.roles')}</Label>
				<div class="d-flex flex-wrap gap-2 mt-1">
					{#each roles as role (role.id)}
						<div class="form-check">
							<input
								class="form-check-input"
								type="checkbox"
								id="edit-role-{role.id}"
								checked={editRoleIds.includes(role.id)}
								onchange={() => toggleEditRole(role.id)}
							/>
							<label class="form-check-label" for="edit-role-{role.id}">{role.name}</label>
						</div>
					{/each}
				</div>
			</FormGroup>
		{/if}
	</ModalBody>
	<ModalFooter>
		<Button color="success" onclick={saveUser} disabled={saving}>
			{#if saving}
				<Spinner size="sm" class="me-2" />{$_('admin.saving')}
			{:else}
				{$_('admin.save')}
			{/if}
		</Button>
		<Button color="secondary" onclick={() => (editOpen = false)}>{$_('admin.cancel')}</Button>
	</ModalFooter>
</Modal>

<!-- Create User Modal -->
<Modal isOpen={createUserOpen} toggle={() => (createUserOpen = !createUserOpen)}>
	<ModalHeader toggle={() => (createUserOpen = false)}>
		{$_('admin.create_user')}
	</ModalHeader>
	<ModalBody>
		<FormGroup class="mb-3">
			<Label for="new-username">{$_('admin.username')}</Label>
			<Input id="new-username" bind:value={newUsername} required />
			<p class="form-text text-muted mb-0">{$_('common.username_invalid_chars')}</p>
		</FormGroup>
		<FormGroup class="mb-3">
			<Label for="new-email">{$_('admin.email')}</Label>
			<Input id="new-email" type="email" bind:value={newEmail} />
		</FormGroup>
		<FormGroup class="mb-3">
			<Label for="new-password">{$_('admin.password')}</Label>
			<Input id="new-password" type="password" bind:value={newPassword} required />
		</FormGroup>
		<FormGroup class="mb-3">
			<div class="form-check form-switch">
				<Input
					type="switch"
					id="new-active"
					bind:checked={newIsActive}
					label={$_('admin.active')}
				/>
			</div>
		</FormGroup>
		<FormGroup class="mb-3">
			<div class="form-check form-switch">
				<Input type="switch" id="new-staff" bind:checked={newIsStaff} label={$_('admin.staff')} />
			</div>
		</FormGroup>
		{#if roles.length}
			<FormGroup>
				<Label>{$_('admin.roles')}</Label>
				<div class="d-flex flex-wrap gap-2 mt-1">
					{#each roles as role (role.id)}
						<div class="form-check">
							<input
								class="form-check-input"
								type="checkbox"
								id="new-role-{role.id}"
								checked={newRoleIds.includes(role.id)}
								onchange={() => toggleNewRole(role.id)}
							/>
							<label class="form-check-label" for="new-role-{role.id}">{role.name}</label>
						</div>
					{/each}
				</div>
			</FormGroup>
		{/if}
	</ModalBody>
	<ModalFooter>
		<Button
			color="success"
			onclick={createUser}
			disabled={creatingUser || !newUsername || !newPassword}
		>
			{#if creatingUser}
				<Spinner size="sm" class="me-2" />{$_('admin.saving')}
			{:else}
				{$_('admin.create_user')}
			{/if}
		</Button>
		<Button color="secondary" onclick={() => (createUserOpen = false)}>{$_('admin.cancel')}</Button>
	</ModalFooter>
</Modal>

{#snippet roleFormBody()}
	<FormGroup class="mb-4">
		<Label for="role-name">{$_('admin.role_name')}</Label>
		<Input id="role-name" bind:value={roleName} required />
	</FormGroup>
	<FormGroup>
		<Label>{$_('admin.permissions')}</Label>
		{#if loadingPerms}
			<div class="text-center py-3"><Spinner size="sm" /></div>
		{:else if Object.keys(permsByApp).length === 0}
			<p class="text-muted small">{$_('admin.no_permissions')}</p>
		{:else}
			<div class="border rounded p-3" style="max-height: 320px; overflow-y: auto;">
				{#each Object.entries(permsByApp) as [appLabel, perms] (appLabel)}
					<div class="mb-3">
						<p class="text-muted text-uppercase small fw-semibold mb-1">{appLabel}</p>
						<div class="d-flex flex-wrap gap-x-3">
							{#each perms as perm (perm.id)}
								<div class="form-check w-100">
									<input
										class="form-check-input"
										type="checkbox"
										id="perm-{perm.id}"
										checked={rolePermIds.includes(perm.id)}
										onchange={() => togglePerm(perm.id)}
									/>
									<label class="form-check-label" for="perm-{perm.id}">{perm.name}</label>
								</div>
							{/each}
						</div>
					</div>
				{/each}
			</div>
		{/if}
	</FormGroup>
{/snippet}

{#snippet roleFormSaveButton()}
	<Button color="success" onclick={saveRole} disabled={savingRole || !roleName}>
		{#if savingRole}
			<Spinner size="sm" class="me-2" />{$_('admin.saving')}
		{:else}
			{$_('admin.save')}
		{/if}
	</Button>
{/snippet}

<!-- Create Role Modal -->
<Modal
	isOpen={createRoleModalOpen}
	toggle={() => (createRoleModalOpen = !createRoleModalOpen)}
	size="lg"
>
	<ModalHeader toggle={() => (createRoleModalOpen = false)}>
		{$_('admin.create_role')}
	</ModalHeader>
	<ModalBody>
		{@render roleFormBody()}
	</ModalBody>
	<ModalFooter>
		{@render roleFormSaveButton()}
		<Button color="secondary" onclick={() => (createRoleModalOpen = false)}
			>{$_('admin.cancel')}</Button
		>
	</ModalFooter>
</Modal>

<!-- Edit Role Modal -->
<Modal isOpen={editRoleModalOpen} toggle={() => (editRoleModalOpen = !editRoleModalOpen)} size="lg">
	<ModalHeader toggle={() => (editRoleModalOpen = false)}>
		{$_('admin.edit_role')}
		{#if editingRole}: <strong>{editingRole.name}</strong>{/if}
	</ModalHeader>
	<ModalBody>
		{@render roleFormBody()}
	</ModalBody>
	<ModalFooter>
		{@render roleFormSaveButton()}
		<Button color="secondary" onclick={() => (editRoleModalOpen = false)}
			>{$_('admin.cancel')}</Button
		>
	</ModalFooter>
</Modal>

<!-- Delete Confirm Modal -->
<Modal isOpen={deleteOpen} toggle={() => (deleteOpen = !deleteOpen)}>
	<ModalHeader toggle={() => (deleteOpen = false)}>
		{$_('admin.delete')}
	</ModalHeader>
	<ModalBody>
		<p>{$_('admin.confirm_delete', { values: { name: deleteTarget?.name ?? '' } })}</p>
	</ModalBody>
	<ModalFooter>
		<Button color="danger" onclick={executeDelete} disabled={deleting}>
			{#if deleting}
				<Spinner size="sm" class="me-2" />{$_('admin.deleting')}
			{:else}
				{$_('admin.delete')}
			{/if}
		</Button>
		<Button color="secondary" onclick={() => (deleteOpen = false)}>{$_('admin.cancel')}</Button>
	</ModalFooter>
</Modal>
