import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import DruckModal from '$lib/components/DruckModal.svelte';
import type { DruckVorlage } from '$lib/api/druckvorlagen';

const mockAuth = vi.hoisted(() => ({ accessToken: 'token' }));

vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));
vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));
vi.mock('$lib/api/druckvorlagen', () => ({
	druckvorlagenApi: { list: vi.fn() }
}));
vi.mock('$lib/pdf/print', () => ({
	fetchDruckdaten: vi.fn(),
	generatePdfBytes: vi.fn(),
	downloadPdfBytes: vi.fn()
}));

import { druckvorlagenApi } from '$lib/api/druckvorlagen';
import { fetchDruckdaten, generatePdfBytes, downloadPdfBytes } from '$lib/pdf/print';

const standardVorlage: DruckVorlage = {
	id: 1,
	name: 'Standard',
	dokument_typ: 'rueckennummern',
	sichtbarkeit: 'oeffentlich',
	owner_id: 1,
	template_json: { basePdf: 'x', schemas: [[]] },
	ist_standard: true,
	erstellt_am: '2026-01-01T00:00:00Z',
	aktualisiert_am: '2026-01-01T00:00:00Z'
};

const eigeneVorlage: DruckVorlage = {
	...standardVorlage,
	id: 2,
	name: 'Eigene',
	ist_standard: false
};

beforeEach(() => {
	vi.clearAllMocks();
	// happy-dom versucht bei einem gerenderten <iframe> den src tatsächlich zu laden — mit
	// einer echten (gemockten) Blob-URL akkumuliert das über mehrere Tests hinweg und hängt
	// den Testlauf auf. Ein leerer String rendert kein iframe (Svelte-Guard `{#if pdfBlobUrl}`
	// bleibt aber testbar über die anderen State-Änderungen).
	global.URL.createObjectURL = vi.fn(() => '');
	global.URL.revokeObjectURL = vi.fn();
	(druckvorlagenApi.list as ReturnType<typeof vi.fn>).mockResolvedValue([standardVorlage]);
	(fetchDruckdaten as ReturnType<typeof vi.fn>).mockResolvedValue([{ feld1: 'Wert' }]);
	(generatePdfBytes as ReturnType<typeof vi.fn>).mockResolvedValue(new Uint8Array([1, 2, 3]));
});

describe('DruckModal', () => {
	it('does not load data when open=false', () => {
		render(DruckModal, {
			open: false,
			dokumentTyp: 'rueckennummern',
			scope: { type: 'wettkampftag', id: 1 },
			onClose: vi.fn()
		});
		expect(druckvorlagenApi.list).not.toHaveBeenCalled();
	});

	it('loads vorlagen + druckdaten, generates a PDF, allows download and shows dropdown only for >1 template', async () => {
		const onClose = vi.fn();
		const user = userEvent.setup();
		const { unmount } = render(DruckModal, {
			open: true,
			dokumentTyp: 'rueckennummern',
			scope: { type: 'wettkampftag', id: 1 },
			filename: 'test.pdf',
			onClose
		});

		await waitFor(() => expect(generatePdfBytes).toHaveBeenCalled());
		expect(druckvorlagenApi.list).toHaveBeenCalledWith('token', 'rueckennummern', {
			type: 'wettkampftag',
			id: 1
		});
		expect(fetchDruckdaten).toHaveBeenCalledWith(
			'rueckennummern',
			{ type: 'wettkampftag', id: 1 },
			'token'
		);
		// nur eine sichtbare Vorlage → kein Auswahl-Dropdown
		expect(screen.queryByLabelText(/vorlage/i)).not.toBeInTheDocument();

		await user.click(screen.getByRole('button', { name: /herunterladen/i }));
		expect(downloadPdfBytes).toHaveBeenCalledWith(expect.any(Uint8Array), 'test.pdf');

		await user.click(screen.getByRole('button', { name: /zurück/i }));
		expect(onClose).toHaveBeenCalled();

		unmount();
	});

	it('shows the template dropdown when more than one visible template exists', async () => {
		(druckvorlagenApi.list as ReturnType<typeof vi.fn>).mockResolvedValue([
			standardVorlage,
			eigeneVorlage
		]);
		const { unmount } = render(DruckModal, {
			open: true,
			dokumentTyp: 'rueckennummern',
			scope: { type: 'wettkampftag', id: 1 },
			onClose: vi.fn()
		});
		await waitFor(() => expect(generatePdfBytes).toHaveBeenCalled());
		expect(screen.getByLabelText(/vorlage/i)).toBeInTheDocument();
		unmount();
	});
});
