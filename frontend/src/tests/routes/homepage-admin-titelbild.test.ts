import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import HomepageAdminPage from '../../routes/verwaltung/homepage/+page.svelte';
import type { HomepageConfig, WidgetTitelbild } from '$lib/api/homepage';

const mockAuth = vi.hoisted(() => ({
	initialized: true,
	accessToken: 'token',
	user: { id: 1, is_staff: true, username: 'admin', email: 'a@b.de', groups: [], permissions: [] }
}));

vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: { success: vi.fn(), error: vi.fn() },
	toastFromError: vi.fn()
}));
vi.mock('$lib/api/homepage', () => ({
	homepageApi: {
		getConfig: vi.fn(),
		updateConfig: vi.fn(),
		uploadWidgetTitelbild: vi.fn(),
		deleteWidgetTitelbild: vi.fn()
	}
}));

import { homepageApi } from '$lib/api/homepage';

const baseConfig: HomepageConfig = {
	widgets: [{ id: 'widget-1', type: 'text_block', title: 'Info', content: '<p>Hallo</p>' }]
};

describe('Homepage-Admin — Titelbild', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockAuth.user = {
			id: 1,
			is_staff: true,
			username: 'admin',
			email: 'a@b.de',
			groups: [],
			permissions: []
		};
		(homepageApi.getConfig as ReturnType<typeof vi.fn>).mockResolvedValue(baseConfig);
	});

	async function openWidgetEditor() {
		const user = userEvent.setup();
		render(HomepageAdminPage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		await user.click(document.getElementById('widget-toggle-widget-1')!);
		return user;
	}

	it('uploads a titelbild and shows the preview', async () => {
		const user = await openWidgetEditor();
		const result: WidgetTitelbild = {
			widget_id: 'widget-1',
			cover_image_url: '/media/homepage_widgets/bild.png'
		};
		(homepageApi.uploadWidgetTitelbild as ReturnType<typeof vi.fn>).mockResolvedValue(result);

		const file = new File(['x'], 'bild.png', { type: 'image/png' });
		const input = document.querySelector('input[type="file"]') as HTMLInputElement;
		await user.upload(input, file);

		await waitFor(() =>
			expect(homepageApi.uploadWidgetTitelbild).toHaveBeenCalledWith('token', 'widget-1', file)
		);
		await waitFor(() => {
			const img = screen.getByAltText('') as HTMLImageElement;
			expect(img.src).toContain('/media/homepage_widgets/bild.png');
		});
	});

	it('removes a titelbild on delete', async () => {
		(homepageApi.getConfig as ReturnType<typeof vi.fn>).mockResolvedValue({
			widgets: [
				{
					id: 'widget-1',
					type: 'text_block',
					title: 'Info',
					content: '<p>Hallo</p>',
					cover_image_url: '/media/homepage_widgets/bild.png'
				}
			]
		});
		(homepageApi.deleteWidgetTitelbild as ReturnType<typeof vi.fn>).mockResolvedValue(undefined);
		const user = await openWidgetEditor();

		expect(screen.getByAltText('')).toBeInTheDocument();
		await user.click(screen.getByRole('button', { name: /bild entfernen/i }));

		await waitFor(() =>
			expect(homepageApi.deleteWidgetTitelbild).toHaveBeenCalledWith('token', 'widget-1')
		);
		await waitFor(() => expect(screen.queryByAltText('')).not.toBeInTheDocument());
	});
});
