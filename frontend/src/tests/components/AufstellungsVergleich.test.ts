import { render, screen, waitFor, fireEvent } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import AufstellungsVergleich from '$lib/components/AufstellungsVergleich.svelte';
import { wettkampfApi } from '$lib/api/wettkampf';
import { toastFromError } from '$lib/stores/toast.svelte';

vi.mock('$lib/stores/auth.svelte', () => ({ auth: { accessToken: 'token' } }));
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: { success: vi.fn(), error: vi.fn() },
	toastFromError: vi.fn()
}));
vi.mock('$lib/api/wettkampf', () => ({
	wettkampfApi: { listMannschaften: vi.fn(), compareLineups: vi.fn() }
}));

const members = [1, 2, 3, 4].map((id) => ({
	id,
	team_id: 1,
	member_id: id,
	member_name: `Schütze ${id}`,
	back_number: id
}));

const variant = (over = {}) => ({
	member_ids: [1, 2, 3],
	set_average: 48.5,
	set_std_dev: 3.2,
	data_basis: 'shooters',
	chances: { win: 60, draw: 10, loss: 30 },
	expected_set_points: { team: 4.5, opponent: 3.5 },
	...over
});

async function fillFirstVariant() {
	for (const [i, id] of [1, 2, 3].entries()) {
		const select = screen.getByLabelText(`Schütze ${i + 1}`);
		await userEvent.selectOptions(select, String(id));
	}
}

describe('AufstellungsVergleich', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		(wettkampfApi.listMannschaften as ReturnType<typeof vi.fn>).mockResolvedValue([
			{ id: 1, club_name: 'Eigen', number: 1 },
			{ id: 2, club_name: 'Gegner', number: 2 }
		]);
	});

	it('lists only other teams of the event as opponents and disables compare until complete', async () => {
		render(AufstellungsVergleich, { teamId: 1, eventId: 5, members });
		await waitFor(() => expect(screen.getByText('Gegner 2')).toBeInTheDocument());
		expect(screen.queryByText('Eigen 1')).not.toBeInTheDocument();
		expect(screen.getByRole('button', { name: /Vergleichen/ })).toBeDisabled();
		expect(screen.getByText(/Schätzung aus den bisherigen Pfeilwerten/)).toBeInTheDocument();
	});

	it('compares and shows mean, chances, expected set points and the best-variant badge', async () => {
		(wettkampfApi.compareLineups as ReturnType<typeof vi.fn>).mockResolvedValue({
			team_id: 1,
			opponent_id: null,
			variants: [variant(), variant({ chances: null, expected_set_points: null })],
			best_variant: 0,
			opponent_enough_data: null
		});
		render(AufstellungsVergleich, { teamId: 1, eventId: 5, members });
		await fillFirstVariant();
		await fireEvent.click(screen.getByRole('button', { name: /Variante hinzufügen/ }));
		const btn = screen.getByRole('button', { name: /Vergleichen/ });
		expect(btn).toBeDisabled();
		await fireEvent.click(screen.getAllByRole('button', { name: /Variante entfernen/ })[1]);
		await waitFor(() => expect(btn).not.toBeDisabled());
		await fireEvent.click(btn);
		await waitFor(() => expect(screen.getByText(/48,5 ± 3,2 Ringe/)).toBeInTheDocument());
		expect(wettkampfApi.compareLineups).toHaveBeenCalledWith('token', 1, {
			opponent_id: null,
			variants: [[1, 2, 3]]
		});
		expect(
			screen.getByText(/Sieg 60 % · Unentschieden 10 % · Niederlage 30 %/)
		).toBeInTheDocument();
		expect(screen.getByText(/4,5 : 3,5/)).toBeInTheDocument();
	});

	it('shows an info text when the opponent has too little data', async () => {
		(wettkampfApi.compareLineups as ReturnType<typeof vi.fn>).mockResolvedValue({
			team_id: 1,
			opponent_id: 2,
			variants: [variant({ chances: null, expected_set_points: null })],
			best_variant: 0,
			opponent_enough_data: false
		});
		render(AufstellungsVergleich, { teamId: 1, eventId: 5, members });
		await waitFor(() => expect(screen.getByText('Gegner 2')).toBeInTheDocument());
		await userEvent.selectOptions(screen.getByLabelText(/Gegner \(optional\)/), '2');
		await fillFirstVariant();
		await fireEvent.click(screen.getByRole('button', { name: /Vergleichen/ }));
		await waitFor(() => expect(screen.getByText(/zu wenige Sätze/)).toBeInTheDocument());
		expect(wettkampfApi.compareLineups).toHaveBeenCalledWith('token', 1, {
			opponent_id: 2,
			variants: [[1, 2, 3]]
		});
		expect(screen.queryByText(/Chancen \(Schätzung\)/)).not.toBeInTheDocument();
	});

	it('reports API errors via toastFromError', async () => {
		const err = new Error('403');
		(wettkampfApi.compareLineups as ReturnType<typeof vi.fn>).mockRejectedValue(err);
		render(AufstellungsVergleich, { teamId: 1, eventId: 5, members });
		await fillFirstVariant();
		await fireEvent.click(screen.getByRole('button', { name: /Vergleichen/ }));
		await waitFor(() => expect(toastFromError).toHaveBeenCalledWith(err));
	});

	it('does not offer the same shooter twice within a variant', async () => {
		render(AufstellungsVergleich, { teamId: 1, eventId: 5, members });
		await userEvent.selectOptions(screen.getByLabelText('Schütze 1'), '1');
		const second = screen.getByLabelText('Schütze 2') as HTMLSelectElement;
		expect([...second.options].map((o) => o.text)).not.toContain('Schütze 1');
	});
});
