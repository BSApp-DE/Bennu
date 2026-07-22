import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { readable } from 'svelte/store';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import EinladungPage from '../../routes/einladung/[token]/+page.svelte';

vi.mock('$app/stores', () => ({
	page: readable({ params: { token: 'abc123' } }),
	navigating: readable(null),
	updated: readable(false)
}));

const mockVereineApi = vi.hoisted(() => ({
	getEinladung: vi.fn(),
	registerViaEinladung: vi.fn()
}));

vi.mock('$lib/api/vereinsverwaltung', () => ({ vereineApi: mockVereineApi }));

describe('Einladung Page', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockVereineApi.getEinladung.mockResolvedValue({
			email: 'a@b.de',
			verein_name: 'SV Test',
			rolle: 'Sportleiter'
		});
	});

	it('normalizes username input and shows a hint', async () => {
		const user = userEvent.setup();
		render(EinladungPage);

		const usernameInput = await waitFor(
			() => screen.getByLabelText(/benutzername/i) as HTMLInputElement
		);
		await user.type(usernameInput, 'Max Mustermann');

		expect(usernameInput.value).toBe('max.mustermann');
		expect(
			screen.getByText(/keine großbuchstaben oder leerzeichen im benutzernamen erlaubt/i)
		).toBeInTheDocument();
	});
});
