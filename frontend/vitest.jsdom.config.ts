import { defineConfig } from 'vitest/config';
import { svelte } from '@sveltejs/vite-plugin-svelte';
import path from 'node:path';

// DOMPurify >=3.4.8 (CVE-2026-47423-Fix) nutzt einen internen Script-Entfernungs-Mechanismus,
// den happy-dom nicht abbildet (in echten Browsern/jsdom sanitiert DOMPurify korrekt) —
// dieser eine Test läuft daher unter jsdom statt happy-dom, siehe vitest.config.ts.
export default defineConfig({
	plugins: [svelte()],
	resolve: {
		conditions: ['browser'],
		alias: {
			$lib: path.resolve('./src/lib'),
			'$app/navigation': path.resolve('./src/tests/mocks/navigation.ts'),
			'$app/environment': path.resolve('./src/tests/mocks/environment.ts'),
			'$app/stores': path.resolve('./src/tests/mocks/stores.ts')
		}
	},
	test: {
		include: ['src/tests/components/WidgetTextBlock.test.ts'],
		environment: 'jsdom',
		setupFiles: ['src/tests/setup.ts'],
		globals: true
	}
});
