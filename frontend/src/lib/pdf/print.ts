import { druckvorlagenApi, type DokumentTyp } from '$lib/api/druckvorlagen';
import { apiClient as client } from '$lib/api/client';

/** Wettkampftag-weite oder mannschafts-scoped Merge-Daten — beide Endpoints liefern dieselbe Form. */
export type DruckScope = { type: 'wettkampftag'; id: number } | { type: 'mannschaft'; id: number };

function druckdatenUrl(dokumentTyp: DokumentTyp, scope: DruckScope): string {
	const basePath = scope.type === 'wettkampftag' ? 'wettkampftage' : 'mannschaften';
	return `/${basePath}/${scope.id}/druckdaten/${dokumentTyp}`;
}

export async function fetchDruckdaten(
	dokumentTyp: DokumentTyp,
	scope: DruckScope,
	token: string
): Promise<Record<string, unknown>[]> {
	return client.get<Record<string, unknown>[]>(druckdatenUrl(dokumentTyp, scope), token);
}

/** Rendert ein pdfme-Template + Merge-Daten clientseitig zu PDF-Bytes (kein Download). */
export async function generatePdfBytes(
	template: Record<string, unknown>,
	inputs: Record<string, unknown>[]
): Promise<Uint8Array> {
	const [{ generate }, schemas] = await Promise.all([
		import('@pdfme/generator'),
		import('@pdfme/schemas')
	]);
	const plugins = {
		text: schemas.text,
		image: schemas.image,
		table: schemas.table,
		rectangle: schemas.rectangle,
		line: schemas.line,
		...schemas.barcodes
	};
	// eslint-disable-next-line @typescript-eslint/no-explicit-any
	return generate({ template: template as any, inputs, plugins });
}

export function downloadPdfBytes(bytes: Uint8Array, filename: string): void {
	// new Uint8Array(bytes) kopiert in einen frischen ArrayBuffer — generate() liefert einen
	// Uint8Array<ArrayBufferLike>, den TS' Blob-Constructor-Typing sonst ablehnt.
	const blob = new Blob([new Uint8Array(bytes)], { type: 'application/pdf' });
	const url = URL.createObjectURL(blob);
	const a = document.createElement('a');
	a.href = url;
	a.download = filename;
	a.click();
	URL.revokeObjectURL(url);
}

/**
 * Lädt Vorlage + Merge-Daten, rendert das PDF clientseitig und triggert den Browser-Download
 * ohne Vorschau. Für die interaktive Vorschau + Vorlagen-Wechsel siehe `DruckModal.svelte`,
 * das `fetchDruckdaten`/`generatePdfBytes`/`downloadPdfBytes` direkt komponiert.
 */
export async function generateAndDownload(
	dokumentTyp: DokumentTyp,
	scope: DruckScope,
	vorlageId: number,
	token: string,
	filename?: string
): Promise<void> {
	const [vorlage, inputs] = await Promise.all([
		druckvorlagenApi.get(token, vorlageId),
		fetchDruckdaten(dokumentTyp, scope, token)
	]);
	const bytes = await generatePdfBytes(vorlage.template_json, inputs);
	downloadPdfBytes(bytes, filename ?? `${dokumentTyp}.pdf`);
}
