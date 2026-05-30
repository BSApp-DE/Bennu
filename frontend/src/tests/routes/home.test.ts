import { render, screen, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import HomePage from '../../routes/+page.svelte';

const mockAuth = vi.hoisted(() => ({
	initialized: true,
	isAuthenticated: false,
	user: null as null | { username: string; email: string; groups: string[]; permissions: string[]; is_staff: boolean },
	hasPermission: vi.fn((_p: string) => false)
}));

vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));
vi.mock('$lib/api/homepage', () => ({
	homepageApi: { getConfig: vi.fn() }
}));
vi.mock('$lib/stores/toast.svelte', () => ({ toastFromError: vi.fn() }));

import { homepageApi } from '$lib/api/homepage';

describe('Home Page', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockAuth.isAuthenticated = false;
		mockAuth.user = null;
		mockAuth.hasPermission.mockReturnValue(false);
		(homepageApi.getConfig as ReturnType<typeof vi.fn>).mockResolvedValue({ widgets: [] });
	});

	it('shows loading spinner initially', () => {
		render(HomePage);
		expect(screen.getByRole('status')).toBeInTheDocument();
	});

	it('shows welcome message and Ligaübersicht link for anonymous users', async () => {
		render(HomePage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(screen.getByRole('link', { name: /liga/i })).toBeInTheDocument();
	});

	it('shows quick access greeting for authenticated users', async () => {
		mockAuth.isAuthenticated = true;
		mockAuth.user = {
			username: 'user1',
			email: 'u@b.de',
			groups: [],
			permissions: [],
			is_staff: false
		};
		mockAuth.hasPermission.mockImplementation((p: string): boolean => p === 'wettkampf.view_liga');
		render(HomePage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(screen.getByText(/willkommen.*user1/i)).toBeInTheDocument();
	});

	it('renders text_block widget', async () => {
		(homepageApi.getConfig as ReturnType<typeof vi.fn>).mockResolvedValue({
			widgets: [{ id: 1, type: 'text_block', title: 'Info', content: '<p>Hallo Welt</p>', order: 1 }]
		});
		render(HomePage);
		await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument());
		expect(screen.getByText('Info')).toBeInTheDocument();
	});
});
