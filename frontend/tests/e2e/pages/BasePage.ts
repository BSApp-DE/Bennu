import type { Page, Locator } from '@playwright/test';
import { expect } from '@playwright/test';

/** Gemeinsame Basisklasse für alle Page Objects. */
export class BasePage {
	constructor(protected readonly page: Page) {}

	/** Toast-Popup (ToastContainer.svelte, role="alert") mit passendem Text abwarten. */
	async expectToast(text: string | RegExp): Promise<Locator> {
		const toast = this.page.getByRole('alert').filter({ hasText: text });
		await expect(toast).toBeVisible();
		return toast;
	}
}
