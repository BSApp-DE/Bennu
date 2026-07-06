import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { readable } from 'svelte/store';
import DruckvorlageFormPage from '../../routes/verwaltung/druckvorlagen/[id]/+page.svelte';
import { goto } from '$app/navigation';
import type { DruckVorlage } from '$lib/api/druckvorlagen';

const mockAuth = vi.hoisted(() => ({
	initialized: true,
	accessToken: 'token',
	user: { id: 1, is_staff: false, username: 'u', email: 'u@b.de', groups: [], permissions: [] },
	hasPermission: vi.fn(() => true),
	hasGroup: vi.fn(() => false)
}));

let mockPageParams = { id: 'neu' };
let mockPageSearch = new URLSearchParams();

vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: { success: vi.fn(), error: vi.fn() },
	toastFromError: vi.fn()
}));
vi.mock('$app/stores', () => ({
	page: readable({
		get url() {
			return { searchParams: mockPageSearch } as unknown as URL;
		},
		get params() {
			return mockPageParams;
		},
		data: {},
		route: { id: null },
		status: 200,
		error: null,
		form: undefined,
		state: {}
	}),
	navigating: readable(null),
	updated: readable(false)
}));
vi.mock('$lib/components/PdfDesigner.svelte', async () => {
	const mod = await import('../components/FakePdfDesigner.svelte');
	return { default: mod.default };
});
vi.mock('$lib/api/druckvorlagen', () => ({
	druckvorlagenApi: {
		get: vi.fn(),
		create: vi.fn(),
		update: vi.fn(),
		duplizieren: vi.fn()
	}
}));

import { druckvorlagenApi } from '$lib/api/druckvorlagen';

const standardVorlage: DruckVorlage = {
	id: 5,
	name: 'Standard Rückennummern',
	dokument_typ: 'rueckennummern',
	sichtbarkeit: 'oeffentlich',
	owner_id: 99,
	template_json: { basePdf: 'x', schemas: [[]] },
	ist_standard: true,
	erstellt_am: '2026-01-01T00:00:00Z',
	aktualisiert_am: '2026-01-01T00:00:00Z'
};

const ownVorlage: DruckVorlage = { ...standardVorlage, id: 6, owner_id: 1, ist_standard: false };

describe('Druckvorlage Create/Edit', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockPageParams = { id: 'neu' };
		mockPageSearch = new URLSearchParams();
		mockAuth.hasPermission.mockReturnValue(true);
	});

	it('creates a new vorlage on save', async () => {
		const user = userEvent.setup();
		mockPageSearch = new URLSearchParams({ typ: 'urkunde' });
		(druckvorlagenApi.create as ReturnType<typeof vi.fn>).mockResolvedValue({
			...ownVorlage,
			id: 7
		});

		render(DruckvorlageFormPage);
		const nameInput = screen.getByLabelText(/name/i);
		await user.type(nameInput, 'Meine Urkunde');
		await user.click(screen.getByRole('button', { name: /speichern \(fake\)/i }));

		await waitFor(() =>
			expect(druckvorlagenApi.create).toHaveBeenCalledWith(
				'token',
				expect.objectContaining({ name: 'Meine Urkunde', dokument_typ: 'urkunde' })
			)
		);
		expect(goto).toHaveBeenCalledWith('/verwaltung/druckvorlagen/7');
	});

	it('shows read-only hint and no editor for ist_standard vorlagen', async () => {
		mockPageParams = { id: '5' };
		(druckvorlagenApi.get as ReturnType<typeof vi.fn>).mockResolvedValue(standardVorlage);

		render(DruckvorlageFormPage);
		await waitFor(() => expect(screen.getByText(/nicht direkt bearbeitet/i)).toBeInTheDocument());
		expect(screen.queryByRole('button', { name: /speichern \(fake\)/i })).not.toBeInTheDocument();
	});

	it('updates an existing vorlage on save', async () => {
		const user = userEvent.setup();
		mockPageParams = { id: '6' };
		(druckvorlagenApi.get as ReturnType<typeof vi.fn>).mockResolvedValue(ownVorlage);
		(druckvorlagenApi.update as ReturnType<typeof vi.fn>).mockResolvedValue(ownVorlage);

		render(DruckvorlageFormPage);
		await waitFor(() =>
			expect(screen.getByLabelText(/name/i)).toHaveValue('Standard Rückennummern')
		);
		await user.click(screen.getByRole('button', { name: /speichern \(fake\)/i }));

		await waitFor(() =>
			expect(druckvorlagenApi.update).toHaveBeenCalledWith(
				'token',
				6,
				expect.objectContaining({ name: 'Standard Rückennummern' })
			)
		);
	});

	it('redirects when user lacks permission', async () => {
		mockAuth.hasPermission.mockReturnValue(false);
		render(DruckvorlageFormPage);
		await waitFor(() => expect(goto).toHaveBeenCalledWith('/verwaltung/druckvorlagen'));
	});
});
