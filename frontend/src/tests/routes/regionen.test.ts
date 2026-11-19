import { render, screen, waitFor, within } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import RegionenPage from '../../routes/verwaltung/regionen/+page.svelte';
import type { Region } from '$lib/api/vereinsverwaltung';

const mockAuth = vi.hoisted(() => ({
	initialized: true,
	accessToken: 'token',
	user: { id: 1, is_staff: true, username: 'admin', email: 'a@b.de', groups: [], permissions: [] },
	hasPermission: vi.fn(() => true),
	hasGroup: vi.fn(() => false)
}));

vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: { success: vi.fn(), error: vi.fn() },
	toastFromError: vi.fn()
}));
vi.mock('$lib/api/vereinsverwaltung', () => ({
	vereineApi: {
		listRegionen: vi.fn(),
		createRegion: vi.fn(),
		updateRegion: vi.fn(),
		deleteRegion: vi.fn(),
		uploadRegionLogo: vi.fn(),
		deleteRegionLogo: vi.fn()
	}
}));

import { vereineApi } from '$lib/api/vereinsverwaltung';
import { toasts, toastFromError } from '$lib/stores/toast.svelte';

const mockRegionen: Region[] = [
	{
		id: 1,
		region_name: 'Deutschland',
		region_abbreviation: 'D',
		region_full_abbreviation: 'D',
		region_type: 'Bund',
		region_parent_id: null,
		logo_url: null
	},
	{
		id: 2,
		region_name: 'Bayern',
		region_abbreviation: 'BY',
		region_full_abbreviation: 'DBY',
		region_type: 'Landesverband',
		region_parent_id: 1,
		logo_url: null
	}
];

describe('Regionen-Verwaltung', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockAuth.user = {
			id: 1,
			is_staff: true,
			username: 'admin',
			email: 'a@b.de',
			groups: [],
			permissions: []
		};
		mockAuth.hasPermission.mockReturnValue(true);
		(vereineApi.listRegionen as ReturnType<typeof vi.fn>).mockResolvedValue(mockRegionen);
	});

	it('shows loading spinner initially', () => {
		render(RegionenPage);
		expect(screen.getByRole('status')).toBeInTheDocument();
	});

	it('lists regionen after loading', async () => {
		render(RegionenPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(screen.getByText('Deutschland')).toBeInTheDocument();
		expect(screen.getByText('Bayern')).toBeInTheDocument();
	});

	it('shows create/edit/delete controls for staff user', async () => {
		render(RegionenPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(screen.getByRole('button', { name: /neue region/i })).toBeInTheDocument();
		expect(document.getElementById('edit-region-1')).toBeInTheDocument();
		expect(document.getElementById('delete-region-1')).toBeInTheDocument();
	});

	it('hides create/edit/delete controls for non-staff user', async () => {
		mockAuth.user = {
			id: 2,
			is_staff: false,
			username: 'liga',
			email: 'l@b.de',
			groups: [],
			permissions: []
		};
		render(RegionenPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(screen.queryByRole('button', { name: /neue region/i })).not.toBeInTheDocument();
		expect(document.getElementById('edit-region-1')).not.toBeInTheDocument();
		expect(document.getElementById('delete-region-1')).not.toBeInTheDocument();
	});

	it('creates a new region', async () => {
		const user = userEvent.setup();
		const created: Region = {
			id: 3,
			region_name: 'Hessen',
			region_abbreviation: 'HE',
			region_full_abbreviation: 'HE',
			region_type: 'Landesverband',
			region_parent_id: null,
			logo_url: null
		};
		(vereineApi.createRegion as ReturnType<typeof vi.fn>).mockResolvedValue(created);

		render(RegionenPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());

		await user.click(screen.getByRole('button', { name: /neue region/i }));
		await user.type(screen.getByLabelText('Name'), 'Hessen');
		await user.type(screen.getByLabelText('Kürzel'), 'HE');
		await user.type(screen.getByLabelText('Typ'), 'Landesverband');
		await user.click(screen.getByRole('button', { name: /speichern/i }));

		await waitFor(() =>
			expect(vereineApi.createRegion).toHaveBeenCalledWith('token', {
				region_name: 'Hessen',
				region_abbreviation: 'HE',
				region_type: 'Landesverband',
				region_parent_id: null
			})
		);
		expect(toasts.success).toHaveBeenCalled();
		expect(screen.getByText('Hessen')).toBeInTheDocument();
	});

	it('edits an existing region', async () => {
		const user = userEvent.setup();
		const updated: Region = { ...mockRegionen[1], region_name: 'Freistaat Bayern' };
		(vereineApi.updateRegion as ReturnType<typeof vi.fn>).mockResolvedValue(updated);

		render(RegionenPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());

		await user.click(document.getElementById('edit-region-2')!);
		const nameInput = screen.getByLabelText('Name') as HTMLInputElement;
		expect(nameInput.value).toBe('Bayern');
		await user.clear(nameInput);
		await user.type(nameInput, 'Freistaat Bayern');
		await user.click(screen.getByRole('button', { name: /speichern/i }));

		await waitFor(() =>
			expect(vereineApi.updateRegion).toHaveBeenCalledWith('token', 2, {
				region_name: 'Freistaat Bayern',
				region_abbreviation: 'BY',
				region_type: 'Landesverband',
				region_parent_id: 1
			})
		);
		expect(screen.getByText('Freistaat Bayern')).toBeInTheDocument();
	});

	it('deletes a region on confirm', async () => {
		const user = userEvent.setup();
		(vereineApi.deleteRegion as ReturnType<typeof vi.fn>).mockResolvedValue(undefined);

		render(RegionenPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());

		await user.click(document.getElementById('delete-region-2')!);
		// Gescoped auf den Dialog: der auslösende Zeilen-Button trägt seit der title-Fallback-
		// Accessible-Name-Änderung (Tooltip → title, Issue #17) selbst ebenfalls den Namen
		// "Löschen" und bliebe sonst im DOM als zweiter Treffer bestehen.
		await user.click(within(screen.getByRole('dialog')).getByRole('button', { name: /^löschen$/i }));

		await waitFor(() => expect(vereineApi.deleteRegion).toHaveBeenCalledWith('token', 2));
		await waitFor(() => expect(screen.queryByText('Bayern')).not.toBeInTheDocument());
	});

	it('shows backend error and keeps region when delete is blocked by a dependency', async () => {
		const user = userEvent.setup();
		const { APIError } = await import('$lib/api/client');
		(vereineApi.deleteRegion as ReturnType<typeof vi.fn>).mockRejectedValue(
			new APIError(409, {
				detail: 'Region kann nicht gelöscht werden: es sind noch Ligen zugeordnet.'
			})
		);

		render(RegionenPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());

		await user.click(document.getElementById('delete-region-2')!);
		// Gescoped auf den Dialog: der auslösende Zeilen-Button trägt seit der title-Fallback-
		// Accessible-Name-Änderung (Tooltip → title, Issue #17) selbst ebenfalls den Namen
		// "Löschen" und bliebe sonst im DOM als zweiter Treffer bestehen.
		await user.click(within(screen.getByRole('dialog')).getByRole('button', { name: /^löschen$/i }));

		await waitFor(() => expect(toastFromError).toHaveBeenCalled());
		expect(screen.getByText('Bayern')).toBeInTheDocument();
	});
});
