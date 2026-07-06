import { defineConfig } from 'vitest/config';
import { svelte } from '@sveltejs/vite-plugin-svelte';
import path from 'node:path';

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
		include: ['src/**/*.{test,spec}.{js,ts}'],
		environment: 'happy-dom',
		// <iframe>-Elemente (z.B. DruckModal-PDF-Vorschau) sonst versucht happy-dom, den src
		// tatsächlich zu laden/parsen — mit gemocktem blob:-URL führt das zu Endlosrekursion/OOM.
		environmentOptions: {
			happyDOM: {
				settings: { disableIframePageLoading: true }
			}
		},
		setupFiles: ['src/tests/setup.ts'],
		globals: true,
		coverage: {
			provider: 'v8',
			reporter: ['text', 'json', 'html'],
			include: ['src/lib/**'],
			exclude: ['src/lib/i18n/**', 'src/lib/assets/**']
		}
	}
});
