/// <reference lib="webworker" />

// Rendert PDFme-Templates in einem Web Worker statt auf dem Main-Thread. pdfme's generate() ist
// eine lang laufende, rein synchrone CPU-Operation (keine internen await-Yield-Punkte) — bei
// Dokumenten mit vielen Seiten (z.B. Schusszettel: eine Seite pro Begegnung, bei einer 8er-Liga
// im Satzsystem bis zu 28 Seiten) blockiert das den Main-Thread lange genug, dass der Browser
// "Seite reagiert nicht" anzeigt. generate() selbst braucht kein DOM (bestätigt: läuft
// problemlos in Node.js ohne document/window), daher funktioniert es unverändert in einem Worker.

self.onmessage = async (
	e: MessageEvent<{ template: Record<string, unknown>; inputs: Record<string, unknown>[] }>
) => {
	try {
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
		const bytes = await generate({ template: e.data.template as any, inputs: e.data.inputs, plugins });
		self.postMessage({ ok: true, bytes }, { transfer: [bytes.buffer] });
	} catch (err) {
		self.postMessage({ ok: false, error: err instanceof Error ? err.message : String(err) });
	}
};
