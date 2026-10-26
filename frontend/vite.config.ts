import { sveltekit } from '@sveltejs/kit/vite';
import { defineConfig } from 'vitest/config';

export default defineConfig({
	plugins: [sveltekit()],
	server: {
		proxy: {
			'/api': 'http://localhost:8000',
			'/media': 'http://localhost:8000'
		},
		fs: {
			// SvelteKits Vite-Plugin schränkt server.fs.allow standardmäßig auf src/,
			// .svelte-kit/ und node_modules/ ein. `frontend/content/**/*.md` liegt
			// außerhalb davon und wird zur Laufzeit per `import.meta.glob` dynamisch
			// nachgeladen (DocArticle.svelte) — ohne diese Freigabe liefert der Dev-
			// Server für jede Artikel-Datei, die nicht schon im .svelte-kit-Cache
			// "eingebrannt" ist (z.B. nach frischem Checkout oder für neu angelegte
			// Artikel), einen 404 ("outside of Vite serving allow list"), obwohl
			// `npm run build`/Vitest funktionieren (dort greift diese Prüfung nicht).
			allow: ['content']
		}
	},
	test: {
		include: ['src/**/*.{test,spec}.{js,ts}'],
		environment: 'happy-dom',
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
