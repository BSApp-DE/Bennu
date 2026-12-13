import { defineConfig, devices } from '@playwright/test';

const baseURL = process.env.PLAYWRIGHT_BASE_URL ?? 'http://localhost:5173';
const isCI = !!process.env.CI;
const withCoverage = !!process.env.E2E_COVERAGE;

export default defineConfig({
	testDir: './tests/e2e',
	fullyParallel: true,
	forbidOnly: isCI,
	retries: isCI ? 2 : 0,
	workers: isCI ? 1 : undefined,
	// CI-Runner sind spürbar langsamer als lokal (Aug 2026: homepage-verwaltung,
	// kernprozess, mannschaftsverwaltung liefen lokal reproduzierbar grün, scheiterten
	// in der Pipeline am globalen 30s-Test-Timeout / Default-Expect-Timeout). Kein
	// App-Bug gefunden — daher hier per isCI aufgeweitet statt Testcode anzufassen.
	// 60s reichte ebenfalls wiederholt nicht (16.08.2026: navigation.spec.ts scheiterte
	// am 60s-Timeout, lokal — auch gegen den Production-Build über eine per-se-insecure
	// LAN-IP, identisch zum CI-Hostnamen app.e2e ohne HTTPS — 5/5 reproduzierbar grün in
	// 3,4-3,5s, kein App-Bug im Netzwerk-Trace gefunden). Statt pro Test einzeln
	// hochzupatchen (siehe pdf-druck.spec.ts) globales Timeout systemisch angehoben.
	timeout: isCI ? 120_000 : 30_000,
	expect: { timeout: isCI ? 15_000 : 5_000 },
	reporter: [
		['html', { outputFolder: 'playwright-report', open: 'never' }],
		['junit', { outputFile: 'playwright-report/junit.xml' }],
		['list'],
		...(withCoverage
			? ([
					[
						'monocart-reporter',
						{
							name: 'E2E Coverage',
							outputFile: 'coverage-e2e/report/index.html',
							coverage: {
								outputDir: 'coverage-e2e/coverage',
								reports: ['v8', 'console-summary', 'lcovonly'],
								// Vite liefert Source-Maps nur mit Dateinamen ("+page.svelte") — den
								// Pfad aus der Modul-URL rekonstruieren, sonst kollidieren gleichnamige Dateien.
								entryFilter: (entry: { url: string }) => {
									const path = new URL(entry.url).pathname;
									return entry.url.startsWith(baseURL) && path.startsWith('/src/');
								},
								sourcePath: (filePath: string, info: { distFile?: string }) => {
									// nur reine Dateinamen ergänzen (Callback läuft teils mehrfach)
									if (filePath.includes('/') || !info?.distFile) return filePath;
									const dir = info.distFile.replace(/^[^/]+\//, '').replace(/\/[^/]*$/, '');
									return `${dir}/${filePath}`;
								},
								sourceFilter: (sourcePath: string) =>
									sourcePath.startsWith('src/') && !/\.(css|json|svg)(\?|$)/.test(sourcePath),
								all: {
									dir: ['./src'],
									filter: (filePath: string) =>
										/\.(svelte|ts)$/.test(filePath) && !/\.(test|spec)\./.test(filePath)
								}
							}
						}
					]
				] as const)
			: [])
	],
	use: {
		baseURL,
		trace: 'retain-on-failure',
		screenshot: 'only-on-failure',
		// App-Default-Locale ist EN (src/lib/i18n/index.ts liest navigator-Sprache) —
		// alle Selektoren in den Specs verwenden deutsche i18n-Strings, daher hier fix auf de-DE.
		locale: 'de-DE',
		timezoneId: 'Europe/Berlin'
	},
	projects: [
		{
			name: 'chromium',
			use: { ...devices['Desktop Chrome'] }
		},
		{
			name: 'firefox',
			use: { ...devices['Desktop Firefox'] }
		},
		{
			name: 'webkit',
			use: { ...devices['Desktop Safari'] }
		}
	]
});
