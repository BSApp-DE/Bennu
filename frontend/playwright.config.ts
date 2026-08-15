import { defineConfig, devices } from '@playwright/test';

const baseURL = process.env.PLAYWRIGHT_BASE_URL ?? 'http://localhost:5173';
const isCI = !!process.env.CI;

export default defineConfig({
	testDir: './tests/e2e',
	fullyParallel: true,
	forbidOnly: isCI,
	retries: isCI ? 2 : 0,
	workers: isCI ? 1 : undefined,
	reporter: [
		['html', { outputFolder: 'playwright-report', open: 'never' }],
		['junit', { outputFile: 'playwright-report/junit.xml' }],
		['list']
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
