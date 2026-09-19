import { render, screen, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import PublicFinalBaum from '$lib/components/PublicFinalBaum.svelte';

// Tests für Issue #68: Bei einem abweichenden (Custom-)Turnierbaum (Issue #66/#67) kann die
// tatsächliche Verkettung (bracket_parent_home_id/bracket_parent_away_id) von der rein
// positionell gezeichneten Verbinderlinie abweichen — die Linien werden dann komplett
// ausgeblendet statt eine falsche Paarung zu suggerieren, stattdessen erscheint ein Hinweis.

vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$lib/api/public', () => ({
	publicApi: {
		getBracket: vi.fn(),
		listVeranstaltungen: vi.fn()
	}
}));

import { publicApi } from '$lib/api/public';

const mockVeranstaltungen = [{ id: 10, sportjahr: 2025, phase: 2 }];

const emptyTeam = (placeholder: string) => ({
	mannschaft_id: null,
	mannschaft_name: null,
	placeholder,
	satzpunkte: null,
	matchpunkte: null,
	ist_sieger: false
});

const team = (id: number, name: string) => ({
	mannschaft_id: id,
	mannschaft_name: name,
	placeholder: null,
	satzpunkte: null,
	matchpunkte: null,
	ist_sieger: false
});

function qfMatch(matchId: number, beg: number) {
	return {
		match_id: matchId,
		nr: 1,
		begegnung: beg,
		heim: team(matchId, `Team ${matchId}`),
		gast: team(matchId + 100, `Team ${matchId + 100}`),
		stechen_ausstehend: false,
		bracket_parent_home_id: null,
		bracket_parent_away_id: null
	};
}

// Standard-Turnierbaum (8er): QF-Begegnung 1+2 → HF-Begegnung 1, QF-Begegnung 3+4 → HF-Begegnung 2
// — genau die positionelle Annahme, die die Verbinderlinien zeichnen.
const mockBracketStandard8 = {
	liga_id: 1,
	veranstaltung_id: 10,
	groesse: 8,
	runden: [
		{
			nr: 1,
			label: 'Viertelfinale',
			ist_f3_runde: false,
			matches: [qfMatch(201, 1), qfMatch(202, 2), qfMatch(203, 3), qfMatch(204, 4)]
		},
		{
			nr: 2,
			label: 'Halbfinale',
			ist_f3_runde: false,
			matches: [
				{
					match_id: 301,
					nr: 2,
					begegnung: 1,
					heim: emptyTeam('Sieger aus Viertelfinale 1'),
					gast: emptyTeam('Sieger aus Viertelfinale 2'),
					stechen_ausstehend: false,
					bracket_parent_home_id: 201,
					bracket_parent_away_id: 202
				},
				{
					match_id: 302,
					nr: 2,
					begegnung: 2,
					heim: emptyTeam('Sieger aus Viertelfinale 3'),
					gast: emptyTeam('Sieger aus Viertelfinale 4'),
					stechen_ausstehend: false,
					bracket_parent_home_id: 203,
					bracket_parent_away_id: 204
				}
			]
		}
	]
};

// Abweichender Custom-Turnierbaum: HF-Begegnung 1 kombiniert QF-Begegnung 1+3 (Kreuz-Setzung)
// statt der positionell erwarteten QF-Begegnung 1+2.
const mockBracketCustom8 = {
	...mockBracketStandard8,
	runden: [
		mockBracketStandard8.runden[0],
		{
			...mockBracketStandard8.runden[1],
			matches: [
				{ ...mockBracketStandard8.runden[1].matches[0], bracket_parent_away_id: 203 },
				{ ...mockBracketStandard8.runden[1].matches[1], bracket_parent_away_id: 202 }
			]
		}
	]
};

describe('PublicFinalBaum — abweichender Turnierbaum (Issue #68)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		(publicApi.listVeranstaltungen as ReturnType<typeof vi.fn>).mockResolvedValue(
			mockVeranstaltungen
		);
		localStorage.clear();
	});

	it('zeigt bei Standard-Verkettung keinen Hinweis und rendert die Verbinderlinien', async () => {
		(publicApi.getBracket as ReturnType<typeof vi.fn>).mockResolvedValue(mockBracketStandard8);
		const { container } = render(PublicFinalBaum, { ligaId: 1 });
		await waitFor(() => expect(screen.getByText('Viertelfinale')).toBeInTheDocument());

		expect(screen.queryByText(/abweichender Turnierbaum/i)).not.toBeInTheDocument();
		expect(container.querySelectorAll('.bracket-connector-line').length).toBeGreaterThan(0);
	});

	it('zeigt bei abweichender Verkettung einen Hinweis und keine Verbinderlinien', async () => {
		(publicApi.getBracket as ReturnType<typeof vi.fn>).mockResolvedValue(mockBracketCustom8);
		const { container } = render(PublicFinalBaum, { ligaId: 1 });
		await waitFor(() => expect(screen.getByText('Viertelfinale')).toBeInTheDocument());

		expect(screen.getByText(/abweichender Turnierbaum/i)).toBeInTheDocument();
		expect(container.querySelectorAll('.bracket-connector-line').length).toBe(0);
	});
});
