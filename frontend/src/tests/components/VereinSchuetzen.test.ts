import { render, screen, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi } from 'vitest';
import VereinSchuetzen from '$lib/components/VereinSchuetzen.svelte';

vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$lib/api/public', () => ({
	publicApi: {
		getVereinSchuetzenSchnitt: vi.fn()
	}
}));

import { publicApi } from '$lib/api/public';

describe('VereinSchuetzen — Bogenart-Badges (Issue #142)', () => {
	it('listet einen Schützen mit zwei Bogenarten als zwei Zeilen mit je einem Badge', async () => {
		vi.mocked(publicApi.getVereinSchuetzenSchnitt).mockResolvedValue({
			sportjahre: [2025],
			schuetzen: [
				{
					vereinsmitglied_id: 1,
					name: 'Anna Alpha',
					disziplin_name: 'Recurve',
					schnitte: { '2025': 9.0 }
				},
				{
					vereinsmitglied_id: 1,
					name: 'Anna Alpha',
					disziplin_name: 'Compound',
					schnitte: { '2025': 7.0 }
				}
			]
		} as never);

		render(VereinSchuetzen, { vereinId: 1 });

		await waitFor(() => expect(screen.getAllByText('Anna Alpha')).toHaveLength(2));
		expect(screen.getByText('Recurve')).toBeInTheDocument();
		expect(screen.getByText('Compound')).toBeInTheDocument();
	});

	it('zeigt das Bogenart-Badge auch bei nur einer Bogenart', async () => {
		vi.mocked(publicApi.getVereinSchuetzenSchnitt).mockResolvedValue({
			sportjahre: [2025],
			schuetzen: [
				{
					vereinsmitglied_id: 2,
					name: 'Bernd Beta',
					disziplin_name: 'Recurve',
					schnitte: { '2025': 8.0 }
				}
			]
		} as never);

		render(VereinSchuetzen, { vereinId: 2 });

		await waitFor(() => expect(screen.getByText('Bernd Beta')).toBeInTheDocument());
		expect(screen.getByText('Recurve')).toBeInTheDocument();
	});
});
