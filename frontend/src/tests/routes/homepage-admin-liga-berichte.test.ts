import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import HomepageAdminPage from '../../routes/verwaltung/homepage/+page.svelte';

const mockAuth = vi.hoisted(() => ({
	initialized: true,
	accessToken: 'token',
	user: { id: 1, is_staff: true, username: 'admin', email: 'a@b.de', groups: [], permissions: [] }
}));

vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: { success: vi.fn(), error: vi.fn() },
	toastFromError: vi.fn()
}));
vi.mock('$lib/api/homepage', () => ({
	homepageApi: {
		getConfig: vi.fn(),
		updateConfig: vi.fn(),
		uploadWidgetTitelbild: vi.fn(),
		deleteWidgetTitelbild: vi.fn()
	}
}));

import { homepageApi } from '$lib/api/homepage';
import { toasts } from '$lib/stores/toast.svelte';

const updateConfig = homepageApi.updateConfig as ReturnType<typeof vi.fn>;

describe('Homepage-Admin — Widget liga_berichte (Issue #152)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		updateConfig.mockResolvedValue({ widgets: [] });
	});

	// Das Hinzufügen per <select> (bind:value) läuft in happy-dom nicht zuverlässig — daher
	// startet der Test mit einem bereits konfigurierten Widget und öffnet dessen Editor.
	async function open(anzahl?: number) {
		(homepageApi.getConfig as ReturnType<typeof vi.fn>).mockResolvedValue({
			widgets: [
				{ id: 'b1', type: 'liga_berichte', ...(anzahl === undefined ? {} : { count: anzahl }) }
			]
		});
		const user = userEvent.setup();
		render(HomepageAdminPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		await user.click(document.getElementById('widget-toggle-b1')!);
		return user;
	}

	const anzahlInput = () => screen.getByLabelText('Anzahl Beiträge') as HTMLInputElement;

	it('bietet den Widget-Typ „Liga-Berichte“ zum Hinzufügen an und beschriftet das Widget', async () => {
		await open();
		expect(screen.getByRole('option', { name: 'Liga-Berichte' })).toHaveValue('liga_berichte');
		expect(screen.getAllByText('Liga-Berichte').length).toBeGreaterThan(0);
	});

	it('zeigt ohne Anzahl den Default 3 und speichert ihn', async () => {
		const user = await open();
		expect(anzahlInput()).toHaveValue(3);
		await user.click(screen.getByRole('button', { name: /Speichern/ }));
		await waitFor(() => expect(updateConfig).toHaveBeenCalled());
		expect(updateConfig.mock.calls[0][1].widgets[0]).toMatchObject({
			type: 'liga_berichte',
			count: 3
		});
	});

	it('speichert eine geänderte Anzahl', async () => {
		const user = await open(7);
		expect(anzahlInput()).toHaveValue(7);
		await user.clear(anzahlInput());
		await user.type(anzahlInput(), '12');
		await user.click(screen.getByRole('button', { name: /Speichern/ }));
		await waitFor(() => expect(updateConfig).toHaveBeenCalled());
		expect(updateConfig.mock.calls[0][1].widgets[0].count).toBe(12);
	});

	it.each(['0', '21', '2.5'])('blockiert das Speichern bei ungültiger Anzahl %s', async (wert) => {
		const user = await open();
		await user.clear(anzahlInput());
		await user.type(anzahlInput(), wert);
		await user.click(screen.getByRole('button', { name: /Speichern/ }));
		expect(updateConfig).not.toHaveBeenCalled();
		expect(toasts.error).toHaveBeenCalledWith(expect.stringMatching(/1 bis 20/));
	});
});
