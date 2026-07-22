import { render, screen, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { readable } from 'svelte/store';
import VeranstaltungenPage from '../../routes/verwaltung/veranstaltungen/+page.svelte';
import { reactiveAuthMock } from '../mocks/authReactive.svelte';

// Regression-Test für Issue #140: onMount brach ab, solange auth.initialized
// beim Mount noch false war (Access-Token nur im Memory, muss bei jedem Reload
// erst per Cookie-Refresh neu geholt werden) - loadSportjahre() lief dadurch nie,
// der $effect, der beim späteren Wechsel auf auth.initialized=true feuert, rief
// nur load() (Tabelle) auf. Fix: beide Loads laufen jetzt im selben $effect.

vi.mock('$lib/stores/auth.svelte', async () => {
	const { reactiveAuthMock } = await import('../mocks/authReactive.svelte');
	return { auth: reactiveAuthMock };
});
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: { success: vi.fn(), error: vi.fn() },
	toastFromError: vi.fn()
}));
vi.mock('$app/navigation', () => ({ goto: vi.fn() }));
vi.mock('$app/stores', () => ({
	page: readable({
		url: new URL('http://localhost/'),
		params: {},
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
vi.mock('$lib/api/wettkampf', () => ({
	wettkampfApi: {
		listVeranstaltungen: vi.fn(),
		listSportjahre: vi.fn(),
		deleteVeranstaltung: vi.fn()
	}
}));

import { wettkampfApi } from '$lib/api/wettkampf';

describe('Veranstaltungen-Liste — Auth-Init-Race beim Sportjahr-Dropdown (Issue #140)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		reactiveAuthMock.accessToken = 'token';
		reactiveAuthMock.initialized = false;
		(wettkampfApi.listVeranstaltungen as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(wettkampfApi.listSportjahre as ReturnType<typeof vi.fn>).mockResolvedValue([
			2026, 2025, 2024, 2023
		]);
	});

	it('zeigt alle Sportjahre im Dropdown, wenn auth.initialized erst NACH dem Mount auf true wechselt', async () => {
		render(VeranstaltungenPage);

		// auth.initialized ist beim Mount noch false - onMount (falls noch
		// vorhanden) würde hier bereits abbrechen, ohne loadSportjahre() je
		// aufzurufen.
		expect(wettkampfApi.listSportjahre).not.toHaveBeenCalled();

		reactiveAuthMock.initialized = true;
		await new Promise((resolve) => setTimeout(resolve, 0));

		await waitFor(() => expect(wettkampfApi.listSportjahre).toHaveBeenCalled());
		await waitFor(() => expect(screen.getByText('2023')).toBeInTheDocument());
		expect(screen.getByText('2024')).toBeInTheDocument();
		expect(screen.getByText('2025')).toBeInTheDocument();
		expect(screen.getByText('2026')).toBeInTheDocument();
	});

	it('lädt Sportjahre und Tabelle auch, wenn auth.initialized schon beim Mount true ist', async () => {
		reactiveAuthMock.initialized = true;
		render(VeranstaltungenPage);

		await waitFor(() => expect(wettkampfApi.listSportjahre).toHaveBeenCalled());
		await waitFor(() => expect(wettkampfApi.listVeranstaltungen).toHaveBeenCalled());
		await waitFor(() => expect(screen.getByText('2023')).toBeInTheDocument());
	});
});
