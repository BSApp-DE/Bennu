import type { Page } from '@playwright/test';
import { BasePage } from './BasePage';

/** Page Object für die öffentliche Schützen-Profilseite (`/schuetzen/[id]`). */
export class PublicSchuetzePage extends BasePage {
	constructor(page: Page) {
		super(page);
	}

	get heading() {
		return this.page.getByRole('heading', { level: 1 });
	}

	get statistikRows() {
		return this.page.locator('tbody tr');
	}

	get vereinBreadcrumbLink() {
		return this.page.locator('.breadcrumb-item a').first();
	}
}
