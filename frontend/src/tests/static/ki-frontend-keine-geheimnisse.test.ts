import { readFileSync } from 'node:fs';
import { describe, it, expect } from 'vitest';

// Der API-Key und die LLM-URL liegen ausschließlich im Backend (Issue #155).
const DATEIEN = [
	'src/lib/api/ki.ts',
	'src/lib/components/KiEntwurfModal.svelte',
	'src/routes/verwaltung/berichte/[id]/+page.svelte'
];

describe('KI-Entwurf: keine Geheimnisse im Frontend', () => {
	it.each(DATEIEN)('%s enthält weder Key-Variablen noch Anbieter-URLs', (datei) => {
		const quelle = readFileSync(datei, 'utf-8').toLowerCase();
		for (const verboten of [
			'ki_api_key',
			'ki_base_url',
			'openrouter',
			'api.openai.com',
			'authorization',
			'bearer sk-',
			'sk-or-'
		]) {
			expect(quelle).not.toContain(verboten);
		}
	});

	it('ki.ts spricht nur mit der eigenen API (/ki/...)', () => {
		const quelle = readFileSync('src/lib/api/ki.ts', 'utf-8');
		const endpoints = [...quelle.matchAll(/apiClient\.(?:get|post)\(\s*['"`]([^'"`]+)/g)].map(
			(m) => m[1]
		);
		expect(endpoints.length).toBeGreaterThan(0);
		for (const e of endpoints) expect(e.startsWith('/ki/')).toBe(true);
	});
});
