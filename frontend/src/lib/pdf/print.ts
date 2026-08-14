import { druckvorlagenApi, type DokumentTyp } from '$lib/api/druckvorlagen';
import { apiClient as client } from '$lib/api/client';

/** Wettkampftag-weite, mannschafts- oder veranstaltungs-scoped Merge-Daten — alle Endpoints liefern dieselbe Form. */
export type DruckScope =
	| { type: 'wettkampftag'; id: number }
	| { type: 'mannschaft'; id: number }
	| { type: 'veranstaltung'; id: number };

const DRUCKDATEN_BASE_PATHS: Record<DruckScope['type'], string> = {
	wettkampftag: 'wettkampftage',
	mannschaft: 'mannschaften',
	veranstaltung: 'veranstaltungen'
};

function druckdatenUrl(dokumentTyp: DokumentTyp, scope: DruckScope): string {
	return `/${DRUCKDATEN_BASE_PATHS[scope.type]}/${scope.id}/druckdaten/${dokumentTyp}`;
}

export async function fetchDruckdaten(
	dokumentTyp: DokumentTyp,
	scope: DruckScope,
	token: string
): Promise<Record<string, unknown>[]> {
	return client.get<Record<string, unknown>[]>(druckdatenUrl(dokumentTyp, scope), token);
}

async function generatePdfBytesDirekt(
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

/**
 * Rendert ein pdfme-Template + Merge-Daten zu PDF-Bytes (kein Download) — läuft in einem Web
 * Worker statt auf dem Main-Thread. pdfme's generate() ist eine lang laufende, rein synchrone
 * CPU-Operation ohne interne await-Yield-Punkte; bei Dokumenten mit vielen Seiten (z.B.
 * Schusszettel: eine Seite pro Begegnung, bis zu 28 bei einer 8er-Liga) blockiert das den
 * Main-Thread lange genug, dass der Browser "Seite reagiert nicht" anzeigt. generate() braucht
 * kein DOM, läuft daher unverändert im Worker (siehe `generate.worker.ts`).
 *
 * Fällt auf einen direkten Aufruf zurück, wenn `Worker` nicht verfügbar ist (Testumgebungen wie
 * happy-dom, SSR) — funktional identisch, nur ohne die Main-Thread-Entlastung.
 */
export async function generatePdfBytes(
	template: Record<string, unknown>,
	inputs: Record<string, unknown>[]
): Promise<Uint8Array> {
	if (typeof Worker === 'undefined') {
		return generatePdfBytesDirekt(template, inputs);
	}
	const worker = new Worker(new URL('./generate.worker.ts', import.meta.url), { type: 'module' });
	try {
		return await new Promise<Uint8Array>((resolve, reject) => {
			worker.onmessage = (e: MessageEvent<{ ok: boolean; bytes?: Uint8Array; error?: string }>) => {
				if (e.data.ok && e.data.bytes) {
					resolve(e.data.bytes);
				} else {
					reject(new Error(e.data.error ?? 'PDF-Generierung fehlgeschlagen'));
				}
			};
			worker.onerror = (e) => reject(new Error(e.message));
			worker.postMessage({ template, inputs });
		});
	} finally {
		worker.terminate();
	}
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
