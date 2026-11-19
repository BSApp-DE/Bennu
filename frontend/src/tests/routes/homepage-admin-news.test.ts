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

describe('Homepage-Admin — Widget news', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		(homepageApi.getConfig as ReturnType<typeof vi.fn>).mockResolvedValue({ widgets: [] });
		updateConfig.mockResolvedValue({ widgets: [] });
	});

	// Das Hinzufügen per <select> (bind:value) läuft in happy-dom nicht zuverlässig — das
	// Auswählen/Hinzufügen des Typs deckt die E2E-Spec news.spec.ts ab. Hier startet der Test
	// mit einem bereits konfigurierten news-Widget und öffnet dessen Editor.
	async function openNews(anzahl?: number) {
		(homepageApi.getConfig as ReturnType<typeof vi.fn>).mockResolvedValue({
			widgets: [{ id: 'n1', type: 'news', ...(anzahl === undefined ? {} : { count: anzahl }) }]
		});
		const user = userEvent.setup();
		render(HomepageAdminPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		await user.click(document.getElementById('widget-toggle-n1')!);
		return user;
	}

	function anzahlInput() {
		return screen.getByLabelText('Anzahl Beiträge') as HTMLInputElement;
	}

	it('zeigt für ein news-Widget ohne Anzahl den Default 3 und speichert ihn', async () => {
		const user = await openNews();
		expect(anzahlInput()).toHaveValue(3);
		await user.click(screen.getByRole('button', { name: /Speichern/ }));
		await waitFor(() => expect(updateConfig).toHaveBeenCalled());
		const widgets = updateConfig.mock.calls[0][1].widgets;
		expect(widgets).toHaveLength(1);
		expect(widgets[0]).toMatchObject({ type: 'news', count: 3 });
	});

	it('speichert eine geänderte Anzahl', async () => {
		const user = await openNews();
		await user.clear(anzahlInput());
		await user.type(anzahlInput(), '12');
		await user.click(screen.getByRole('button', { name: /Speichern/ }));
		await waitFor(() => expect(updateConfig).toHaveBeenCalled());
		expect(updateConfig.mock.calls[0][1].widgets[0].count).toBe(12);
	});

	it.each(['0', '21', '2.5'])('blockiert das Speichern bei ungültiger Anzahl %s', async (wert) => {
		const user = await openNews();
		await user.clear(anzahlInput());
		await user.type(anzahlInput(), wert);
		await user.click(screen.getByRole('button', { name: /Speichern/ }));
		expect(updateConfig).not.toHaveBeenCalled();
		expect(toasts.error).toHaveBeenCalledWith(expect.stringMatching(/1 bis 20/));
	});

	it('blockiert das Speichern bei leerer Anzahl', async () => {
		const user = await openNews();
		await user.clear(anzahlInput());
		await user.click(screen.getByRole('button', { name: /Speichern/ }));
		expect(updateConfig).not.toHaveBeenCalled();
	});

	it('behält die Anzahl eines gespeicherten news-Widgets beim erneuten Laden', async () => {
		await openNews(7);
		expect(anzahlInput()).toHaveValue(7);
	});
});
