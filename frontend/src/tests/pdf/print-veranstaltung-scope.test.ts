import { describe, it, expect, vi, beforeEach } from 'vitest';

vi.mock('$lib/api/druckvorlagen', () => ({
	druckvorlagenApi: { get: vi.fn() }
}));
vi.mock('$lib/api/client', () => ({
	apiClient: { get: vi.fn() }
}));
vi.mock('@pdfme/generator', () => ({
	generate: vi.fn()
}));
vi.mock('@pdfme/schemas', () => ({
	text: {},
	image: {},
	table: {},
	rectangle: {},
	line: {},
	barcodes: { qrcode: {} }
}));

import { generateAndDownload } from '$lib/pdf/print';
import { druckvorlagenApi } from '$lib/api/druckvorlagen';
import { apiClient } from '$lib/api/client';
import { generate } from '@pdfme/generator';

describe('generateAndDownload — veranstaltung scope', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		global.URL.createObjectURL = vi.fn(() => 'blob:mock');
		global.URL.revokeObjectURL = vi.fn();
	});

	it('uses the veranstaltung-scoped merge-data URL when scope.type is veranstaltung', async () => {
		(druckvorlagenApi.get as ReturnType<typeof vi.fn>).mockResolvedValue({
			id: 3,
			template_json: { basePdf: 'x', schemas: [[]] }
		});
		(apiClient.get as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(generate as ReturnType<typeof vi.fn>).mockResolvedValue(new Uint8Array([1]));
		vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});

		await generateAndDownload('rueckennummern', { type: 'veranstaltung', id: 9 }, 3, 'token');

		expect(apiClient.get).toHaveBeenCalledWith(
			'/veranstaltungen/9/druckdaten/rueckennummern',
			'token'
		);
	});
});
