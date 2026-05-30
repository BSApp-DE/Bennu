import { render, screen } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import VerwaltungPage from '../../routes/verwaltung/+page.svelte';

const mockAuth = vi.hoisted(() => ({
	initialized: true,
	user: null as null | { is_staff: boolean; username: string; email: string; groups: string[]; permissions: string[] },
	hasPermission: vi.fn((_p: string) => false),
	hasGroup: vi.fn((_p: string) => false)
}));

vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));

describe('Verwaltung Overview Page', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockAuth.user = { is_staff: true, username: 'admin', email: 'a@b.de', groups: [], permissions: [] };
		mockAuth.hasPermission.mockReturnValue(false);
		mockAuth.hasGroup.mockReturnValue(false);
	});

	it('renders the page heading', () => {
		render(VerwaltungPage);
		expect(screen.getByRole('heading', { level: 1 })).toBeInTheDocument();
	});

	it('shows Ligen tile for staff user', () => {
		render(VerwaltungPage);
		// Staff can see all tiles; Ligen tile links to /verwaltung/ligen
		expect(screen.getByRole('link', { name: /ligen/i })).toBeInTheDocument();
	});

	it('shows Vereine tile when user has view_verein permission', () => {
		mockAuth.user = { is_staff: false, username: 'u', email: 'u@b.de', groups: [], permissions: [] };
		mockAuth.hasPermission.mockImplementation((p: string): boolean => p === 'vereinsverwaltung.view_verein');
		render(VerwaltungPage);
		expect(screen.getByRole('link', { name: /vereine/i })).toBeInTheDocument();
	});

	it('shows Benutzer tile when user has view_user permission', () => {
		mockAuth.user = { is_staff: false, username: 'u', email: 'u@b.de', groups: [], permissions: [] };
		mockAuth.hasPermission.mockImplementation((p: string): boolean => p === 'auth.view_user');
		render(VerwaltungPage);
		expect(screen.getByRole('link', { name: /benutzer/i })).toBeInTheDocument();
	});
});
