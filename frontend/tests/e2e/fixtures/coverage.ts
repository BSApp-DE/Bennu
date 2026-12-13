import { test as base } from '@playwright/test';
import { addCoverageReport } from 'monocart-reporter';

/**
 * Sammelt V8-Coverage der Frontend-Dateien (nur Chromium, nur mit `E2E_COVERAGE=1`,
 * siehe `npm run test:e2e:coverage`). Ohne die Variable ist die Fixture ein No-Op.
 * Der Report entsteht über `monocart-reporter` (playwright.config.ts).
 *
 * Erfasst wird nur die Fixture-`page`; zusätzliche Seiten aus `context.newPage()`
 * (z.B. multi-tab-auth) fließen nicht ein.
 */
const enabled = !!process.env.E2E_COVERAGE;

export const test = base.extend<{ coverage: void }>({
	coverage: [
		async ({ page, browserName }, use, testInfo) => {
			if (!enabled || browserName !== 'chromium') {
				await use();
				return;
			}
			await page.coverage.startJSCoverage({ resetOnNavigation: false });
			await use();
			const coverage = await page.coverage.stopJSCoverage();
			if (coverage?.length) await addCoverageReport(coverage, testInfo);
		},
		{ auto: true }
	]
});

export { expect } from '@playwright/test';
