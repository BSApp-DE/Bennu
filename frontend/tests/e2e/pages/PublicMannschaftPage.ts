import type { Page } from '@playwright/test';
import { BasePage } from './BasePage';

/**
 * Page Object für die öffentliche Mannschafts-Profilseite (`/mannschaften/[id]`).
 * Nicht zu verwechseln mit `MannschaftPage` (Admin-Fixture-Helper für DSGVO-Tests).
 */
export class PublicMannschaftPage extends BasePage {
	constructor(page: Page) {
		super(page);
	}

	get heading() {
		return this.page.getByRole('heading', { level: 1 });
	}

	kaderRow(name: string) {
		return this.page.locator('.kader-item', { hasText: name });
	}

	linkToSchuetze(name: string) {
		return this.page.getByRole('link', { name });
	}

	get vereinBreadcrumbLink() {
		return this.page.locator('.breadcrumb-item a').first();
	}
}
