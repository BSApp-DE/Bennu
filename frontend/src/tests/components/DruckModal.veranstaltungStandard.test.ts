import { render, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import DruckModal from '$lib/components/DruckModal.svelte';
import type { DruckVorlage } from '$lib/api/druckvorlagen';

// Issue #116: Veranstaltungs-Standard (ist_veranstaltung_standard) hat beim initialen Auswählen
// Vorrang vor dem globalen ist_standard-Fallback, auch für Ligaleiter/Admin mit freier Auswahl.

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
import { fetchDruckdaten, generatePdfBytes } from '$lib/pdf/print';

const globalerStandard: DruckVorlage = {
	id: 1,
	name: 'Globaler Standard',
	dokument_typ: 'rueckennummern',
	sichtbarkeit: 'oeffentlich',
	owner_id: 1,
	template_json: { basePdf: 'global', schemas: [[]] },
	ist_standard: true,
	ist_veranstaltung_standard: false,
	erstellt_am: '2026-01-01T00:00:00Z',
	aktualisiert_am: '2026-01-01T00:00:00Z'
};

const veranstaltungsOverride: DruckVorlage = {
	...globalerStandard,
	id: 2,
	name: 'Veranstaltungs-Override',
	template_json: { basePdf: 'override', schemas: [[]] },
	ist_standard: false,
	ist_veranstaltung_standard: true
};

beforeEach(() => {
	vi.clearAllMocks();
	global.URL.createObjectURL = vi.fn(() => '');
	global.URL.revokeObjectURL = vi.fn();
	(fetchDruckdaten as ReturnType<typeof vi.fn>).mockResolvedValue([{ feld1: 'Wert' }]);
	(generatePdfBytes as ReturnType<typeof vi.fn>).mockResolvedValue(new Uint8Array([1, 2, 3]));
});

describe('DruckModal – Veranstaltungs-Standard-Vorauswahl', () => {
	it('preselects the veranstaltungs-standard vorlage over the global standard', async () => {
		(druckvorlagenApi.list as ReturnType<typeof vi.fn>).mockResolvedValue([
			globalerStandard,
			veranstaltungsOverride
		]);
		render(DruckModal, {
			open: true,
			dokumentTyp: 'rueckennummern',
			scope: { type: 'wettkampftag', id: 1 },
			onClose: vi.fn()
		});

		await waitFor(() => expect(generatePdfBytes).toHaveBeenCalled());
		expect(generatePdfBytes).toHaveBeenCalledWith(
			veranstaltungsOverride.template_json,
			expect.anything()
		);
	});

	it('falls back to the global standard when no veranstaltungs-standard is marked', async () => {
		(druckvorlagenApi.list as ReturnType<typeof vi.fn>).mockResolvedValue([
			globalerStandard,
			{ ...veranstaltungsOverride, ist_veranstaltung_standard: false }
		]);
		render(DruckModal, {
			open: true,
			dokumentTyp: 'rueckennummern',
			scope: { type: 'wettkampftag', id: 1 },
			onClose: vi.fn()
		});

		await waitFor(() => expect(generatePdfBytes).toHaveBeenCalled());
		expect(generatePdfBytes).toHaveBeenCalledWith(
			globalerStandard.template_json,
			expect.anything()
		);
	});
});
