import { publicApi } from '$lib/api/public';
import { generatePdfBytes, downloadPdfBytes } from './print';

/**
 * Generiert und lädt die öffentliche Ergebnisliste herunter — kein Login, keine
 * Vorlagen-Auswahl (Issue #80, WP7). Bewusst eine eigenständige Funktion statt
 * `generateAndDownload()` aus `print.ts` zu erweitern: die setzt eine `vorlageId` und den
 * authentifizierten Druckdaten-Pfad voraus, beides für anonyme Besucher nicht passend.
 */
export async function downloadErgebnislistePdf(wettkampftagId: number, tagNr: number): Promise<void> {
	const [vorlage, inputs] = await Promise.all([
		publicApi.getErgebnislisteVorlage(),
		publicApi.getErgebnislisteDruckdaten(wettkampftagId)
	]);
	const bytes = await generatePdfBytes(vorlage, inputs);
	downloadPdfBytes(bytes, `ergebnisliste_tag${tagNr}.pdf`);
}
