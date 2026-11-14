import { render, screen } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import VerwaltungPage from '../../routes/verwaltung/+page.svelte';

const mockAuth = vi.hoisted(() => ({
	initialized: true,
	user: null as null | {
		is_staff: boolean;
		username: string;
		email: string;
		groups: string[];
		permissions: string[];
	},
	hasPermission: vi.fn((_p: string) => false),
	hasGroup: vi.fn((_p: string) => false)
}));

vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));

describe('Verwaltung — Kachel Liga-Berichte (Issue #151)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockAuth.user = {
			is_staff: false,
			username: 'u',
			email: 'u@b.de',
			groups: [],
			permissions: []
		};
		mockAuth.hasPermission.mockReturnValue(false);
	});

	it('zeigt die Kachel für Admin', () => {
		mockAuth.user = { ...mockAuth.user!, is_staff: true };
		render(VerwaltungPage);
		expect(screen.getByRole('link', { name: /Liga-Berichte/ })).toHaveAttribute(
			'href',
			'/verwaltung/berichte'
		);
	});

	it('zeigt die Kachel für Ligaleiter (change_liga)', () => {
		mockAuth.hasPermission.mockImplementation((p: string) => p === 'wettkampf.change_liga');
		render(VerwaltungPage);
		expect(screen.getByRole('link', { name: /Liga-Berichte/ })).toBeInTheDocument();
	});

	it('blendet die Kachel für Sportleiter aus', () => {
		mockAuth.hasPermission.mockImplementation(
			(p: string) => p === 'vereinsverwaltung.manage_own_verein'
		);
		render(VerwaltungPage);
		expect(screen.queryByRole('link', { name: /Liga-Berichte/ })).not.toBeInTheDocument();
	});
});
