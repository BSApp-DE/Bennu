import { describe, it, expect } from 'vitest';
import { readFileSync } from 'node:fs';
import path from 'node:path';

// Issue #109 — Guard-Tests gegen Rückfälle beim Darkmode: harte Hellfarben dürfen nicht
// zurückkehren, und die theme-bewussten Overrides in app.css müssen vorhanden bleiben.
const root = path.resolve(__dirname, '../../..');
const read = (rel: string) => readFileSync(path.join(root, rel), 'utf-8');

describe('app.css — Darkmode-Overrides', () => {
	const css = read('src/app.css');

	it('Tabellenkopf (.table-light) folgt im Darkmode dem Theme', () => {
		expect(css).toMatch(
			/\[data-bs-theme='dark'\]\s+\.table-light\s*\{[^}]*--bs-table-bg:\s*var\(--bs-tertiary-bg\)/
		);
	});

	it('Logos bekommen im Darkmode eine weiße Fläche (.logo-surface)', () => {
		expect(css).toMatch(
			/\[data-bs-theme='dark'\]\s+\.logo-surface\s*\{[^}]*background-color:\s*#fff/
		);
	});

	it.each(['primary', 'secondary', 'success', 'danger', 'warning', 'info'])(
		'Kontextfarbe %s: text-*, btn-outline-* und table-* haben Dark-Varianten',
		(v) => {
			expect(css).toContain(`[data-bs-theme='dark'] .text-${v} {`);
			expect(css).toContain(`[data-bs-theme='dark'] .btn-outline-${v} {`);
			expect(css).toContain(`[data-bs-theme='dark'] .table-${v} {`);
		}
	);
});

describe('Seiten ohne feste Hellfarben', () => {
	it('Beamer-Seite nutzt keine Hex-Farben, sondern Theme-Variablen', () => {
		const beamer = read('src/routes/beamer/[veranstaltung_id]/+page.svelte');
		const style = beamer.slice(beamer.indexOf('<style>'));
		expect(style).not.toMatch(/#[0-9a-fA-F]{3,8}\b/);
		expect(style).toContain('var(--bs-body-bg)');
	});

	it('app.html setzt data-bs-theme vor der Hydration und nutzt kein festes bg-light', () => {
		const html = read('src/app.html');
		expect(html).toContain("setAttribute('data-bs-theme'");
		expect(html).not.toContain('bg-light');
	});

	it('Schusszettel-Hervorhebung nutzt die theme-bewusste Warn-Farbe', () => {
		const page = read('src/routes/durchfuehrung/[tag_id]/schusszettel/[match_id]/+page.svelte');
		expect(page).toContain('background-color: var(--bs-warning-bg-subtle)');
		expect(page).not.toContain('#fff3cd');
	});
});
