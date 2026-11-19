import { render, screen } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi } from 'vitest';
import MannschaftenTable from '$lib/components/MannschaftenTable.svelte';
import type { Mannschaft } from '$lib/api/wettkampf';

function mannschaft(overrides: Partial<Mannschaft> = {}): Mannschaft {
	return {
		id: 1,
		club_id: 1,
		club_name: 'TV Test',
		sport_year: 2025,
		number: 1,
		event_id: 1,
		event_name: 'Testveranstaltung',
		event_phase: 2,
		league_id: 1,
		league_name: 'Testliga',
		discipline_id: 1,
		discipline_name: 'Recurve',
		members_count: 3,
		number_pinned: false,
		number_duplicate: false,
		start_position: null,
		description: '',
		photo_url: null,
		...overrides
	};
}

describe('MannschaftenTable', () => {
	it('zeigt Ladeindikator während loading=true', () => {
		const { container } = render(MannschaftenTable, {
			mannschaften: [],
			loading: true,
			canManage: false,
			canDownloadPdf: false,
			onDownloadLizenzen: vi.fn(),
			onDownloadRueckennummern: vi.fn(),
			onDelete: vi.fn()
		});
		expect(container.querySelector('.spinner-border')).toBeInTheDocument();
	});

	it('zeigt Empty-State wenn keine Mannschaften vorhanden sind', () => {
		render(MannschaftenTable, {
			mannschaften: [],
			loading: false,
			canManage: false,
			canDownloadPdf: false,
			onDownloadLizenzen: vi.fn(),
			onDownloadRueckennummern: vi.fn(),
			onDelete: vi.fn()
		});
		expect(screen.getByText('Keine Mannschaften für dieses Sportjahr')).toBeInTheDocument();
	});

	it('rendert Zeilen mit Nummer, Veranstaltung/Liga-Badge und Mitgliederzahl', () => {
		render(MannschaftenTable, {
			mannschaften: [mannschaft()],
			loading: false,
			canManage: false,
			canDownloadPdf: false,
			onDownloadLizenzen: vi.fn(),
			onDownloadRueckennummern: vi.fn(),
			onDelete: vi.fn()
		});
		expect(screen.getByText('Testliga')).toBeInTheDocument();
		expect(screen.getByText('Testveranstaltung')).toBeInTheDocument();
		expect(screen.getByText('3')).toBeInTheDocument();
	});

	it('zeigt Pool-Badge wenn keiner Veranstaltung zugeordnet', () => {
		render(MannschaftenTable, {
			mannschaften: [mannschaft({ event_id: null, event_name: null })],
			loading: false,
			canManage: false,
			canDownloadPdf: false,
			onDownloadLizenzen: vi.fn(),
			onDownloadRueckennummern: vi.fn(),
			onDelete: vi.fn()
		});
		expect(screen.getByText('Pool (nicht gemeldet)')).toBeInTheDocument();
	});

	it('blendet Verein-Spalte standardmäßig aus, zeigt sie bei showVerein=true', () => {
		const { rerender } = render(MannschaftenTable, {
			mannschaften: [mannschaft()],
			loading: false,
			showVerein: false,
			canManage: false,
			canDownloadPdf: false,
			onDownloadLizenzen: vi.fn(),
			onDownloadRueckennummern: vi.fn(),
			onDelete: vi.fn()
		});
		expect(screen.queryByText('Vereine')).not.toBeInTheDocument();

		rerender({
			mannschaften: [mannschaft()],
			loading: false,
			showVerein: true,
			canManage: false,
			canDownloadPdf: false,
			onDownloadLizenzen: vi.fn(),
			onDownloadRueckennummern: vi.fn(),
			onDelete: vi.fn()
		});
		expect(screen.getByText('Vereine')).toBeInTheDocument();
		expect(screen.getByText('TV Test')).toBeInTheDocument();
	});

	it('zeigt Download-/Löschen-Buttons nur bei entsprechenden Rechten und feuert Callbacks', async () => {
		const user = userEvent.setup();
		const onDownloadLizenzen = vi.fn();
		const onDownloadRueckennummern = vi.fn();
		const onDelete = vi.fn();
		render(MannschaftenTable, {
			mannschaften: [mannschaft()],
			loading: false,
			canManage: true,
			canDownloadPdf: true,
			onDownloadLizenzen,
			onDownloadRueckennummern,
			onDelete
		});

		await user.click(screen.getByTitle('Lizenzen'));
		expect(onDownloadLizenzen).toHaveBeenCalledWith(expect.objectContaining({ id: 1 }));

		await user.click(screen.getByTitle('Rückennummern'));
		expect(onDownloadRueckennummern).toHaveBeenCalledWith(expect.objectContaining({ id: 1 }));

		await user.click(screen.getByTitle('Mannschaft löschen'));
		expect(onDelete).toHaveBeenCalledWith(expect.objectContaining({ id: 1 }));
	});

	it('blendet Download-/Löschen-Buttons ohne Berechtigung aus', () => {
		render(MannschaftenTable, {
			mannschaften: [mannschaft()],
			loading: false,
			canManage: false,
			canDownloadPdf: false,
			onDownloadLizenzen: vi.fn(),
			onDownloadRueckennummern: vi.fn(),
			onDelete: vi.fn()
		});
		expect(screen.queryByTitle('Lizenzen')).not.toBeInTheDocument();
		expect(screen.queryByTitle('Rückennummern')).not.toBeInTheDocument();
		expect(screen.queryByTitle('Mannschaft löschen')).not.toBeInTheDocument();
	});

	it('paginiert bei mehr als 10 Einträgen (DataTable-Default)', () => {
		const viele = Array.from({ length: 15 }, (_, i) => mannschaft({ id: i + 1, number: i + 1 }));
		render(MannschaftenTable, {
			mannschaften: viele,
			loading: false,
			canManage: false,
			canDownloadPdf: false,
			onDownloadLizenzen: vi.fn(),
			onDownloadRueckennummern: vi.fn(),
			onDelete: vi.fn()
		});
		// DataTable zeigt "1 / 2" als Seitenindikator bei 15 Einträgen und pageSize=10
		expect(screen.getByText('1 / 2')).toBeInTheDocument();
	});
});
