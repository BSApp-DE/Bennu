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

describe('generateAndDownload', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		global.URL.createObjectURL = vi.fn(() => 'blob:mock');
		global.URL.revokeObjectURL = vi.fn();
	});

	it('loads template + merge-data, generates PDF and triggers a download', async () => {
		const template = { basePdf: 'x', schemas: [[]] };
		(druckvorlagenApi.get as ReturnType<typeof vi.fn>).mockResolvedValue({
			id: 1,
			template_json: template
		});
		(apiClient.get as ReturnType<typeof vi.fn>).mockResolvedValue([{ feld1: 'Wert' }]);
		(generate as ReturnType<typeof vi.fn>).mockResolvedValue(new Uint8Array([1, 2, 3]));

		const clickSpy = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});

		await generateAndDownload('rueckennummern', { type: 'wettkampftag', id: 42 }, 1, 'token');

		expect(druckvorlagenApi.get).toHaveBeenCalledWith('token', 1);
		expect(apiClient.get).toHaveBeenCalledWith(
			'/wettkampftage/42/druckdaten/rueckennummern',
			'token'
		);
		expect(generate).toHaveBeenCalledWith(
			expect.objectContaining({ template, inputs: [{ feld1: 'Wert' }] })
		);
		expect(clickSpy).toHaveBeenCalled();

		clickSpy.mockRestore();
	});

	it('uses the mannschaft-scoped merge-data URL when scope.type is mannschaft', async () => {
		(druckvorlagenApi.get as ReturnType<typeof vi.fn>).mockResolvedValue({
			id: 2,
			template_json: { basePdf: 'x', schemas: [[]] }
		});
		(apiClient.get as ReturnType<typeof vi.fn>).mockResolvedValue([]);
		(generate as ReturnType<typeof vi.fn>).mockResolvedValue(new Uint8Array([1]));
		vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});

		await generateAndDownload('rueckennummern', { type: 'mannschaft', id: 7 }, 2, 'token');

		expect(apiClient.get).toHaveBeenCalledWith(
			'/mannschaften/7/druckdaten/rueckennummern',
			'token'
		);
	});
});
