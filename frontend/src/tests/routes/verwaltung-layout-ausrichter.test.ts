import { render, screen, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { goto } from '$app/navigation';
import VerwaltungLayoutWrapper from './VerwaltungLayoutWrapper.svelte';

// Ein Ausrichter hat zwar view_verein/view_vereinsmitglied (die Durchführung braucht sie), die
// Verwaltungsseiten liefern ihm aber nur Fehler. In der aktiven Rolle Ausrichter ist die
// komplette Verwaltung gesperrt — auch bei direktem Aufruf der URL.
const mockAuth = vi.hoisted(() => ({
	initialized: true,
	activeRole: null as string | null
}));

vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));

describe('verwaltung/+layout.svelte — Sperre für die Rolle Ausrichter', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockAuth.initialized = true;
		mockAuth.activeRole = null;
	});

	it('leitet in der Rolle Ausrichter auf die Startseite um und rendert nichts', async () => {
		mockAuth.activeRole = 'AUSRICHTER';
		render(VerwaltungLayoutWrapper);
		await waitFor(() => expect(goto).toHaveBeenCalledWith('/'));
		expect(screen.queryByTestId('verwaltung-inhalt')).not.toBeInTheDocument();
	});

	it.each(['SPORTLEITER', 'LIGALEITER', 'ADMIN', null])(
		'zeigt den Inhalt in der Rolle %s',
		async (rolle) => {
			mockAuth.activeRole = rolle;
			render(VerwaltungLayoutWrapper);
			expect(await screen.findByTestId('verwaltung-inhalt')).toBeInTheDocument();
			expect(goto).not.toHaveBeenCalled();
		}
	);

	it('rendert vor der Auth-Initialisierung nichts und leitet noch nicht um', () => {
		mockAuth.initialized = false;
		mockAuth.activeRole = 'AUSRICHTER';
		render(VerwaltungLayoutWrapper);
		expect(screen.queryByTestId('verwaltung-inhalt')).not.toBeInTheDocument();
		expect(goto).not.toHaveBeenCalled();
	});
});
