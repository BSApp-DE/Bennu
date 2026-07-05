import { druckvorlagenApi, type DokumentTyp } from '$lib/api/druckvorlagen';
import { apiClient as client } from '$lib/api/client';

/**
 * Lädt Vorlage + Merge-Daten, rendert das PDF clientseitig via @pdfme/generator
 * und triggert den Browser-Download. Einziger Treiber für alle Dokumenttypen —
 * WP2-WP9 rufen diese Funktion auf, statt die Generierung selbst zu duplizieren.
 */
export async function generateAndDownload(
	dokumentTyp: DokumentTyp,
	wettkampftagId: number,
	vorlageId: number,
	token: string
): Promise<void> {
	const [vorlage, inputs] = await Promise.all([
		druckvorlagenApi.get(token, vorlageId),
		client.get<Record<string, unknown>[]>(
			`/wettkampftage/${wettkampftagId}/druckdaten/${dokumentTyp}`,
			token
		)
	]);

	const [{ generate }, schemas] = await Promise.all([
		import('@pdfme/generator'),
		import('@pdfme/schemas')
	]);
	const plugins = { text: schemas.text, image: schemas.image, ...schemas.barcodes };

	const pdfBytes = await generate({
		// eslint-disable-next-line @typescript-eslint/no-explicit-any
		template: vorlage.template_json as any,
		inputs,
		plugins
	});

	const blob = new Blob([pdfBytes], { type: 'application/pdf' });
	const url = URL.createObjectURL(blob);
	const a = document.createElement('a');
	a.href = url;
	a.download = `${dokumentTyp}.pdf`;
	a.click();
	URL.revokeObjectURL(url);
}
