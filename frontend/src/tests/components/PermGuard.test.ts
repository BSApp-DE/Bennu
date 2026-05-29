import { render, screen } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import PermGuardWrapper from './PermGuardWrapper.svelte';

const mockAuth = vi.hoisted(() => ({
	initialized: true,
	hasPermission: vi.fn(() => false),
	hasGroup: vi.fn(() => false)
}));

vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));

describe('PermGuard', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockAuth.initialized = true;
		mockAuth.hasPermission.mockReturnValue(false);
		mockAuth.hasGroup.mockReturnValue(false);
	});

	it('shows children when permission is granted', () => {
		mockAuth.hasPermission.mockReturnValue(true);
		render(PermGuardWrapper, { permission: 'app.view_something' });
		expect(screen.getByTestId('allowed-content')).toBeInTheDocument();
		expect(screen.queryByTestId('fallback-content')).not.toBeInTheDocument();
	});

	it('shows fallback when permission is denied', () => {
		mockAuth.hasPermission.mockReturnValue(false);
		render(PermGuardWrapper, { permission: 'app.view_something' });
		expect(screen.queryByTestId('allowed-content')).not.toBeInTheDocument();
		expect(screen.getByTestId('fallback-content')).toBeInTheDocument();
	});

	it('shows children when group matches', () => {
		mockAuth.hasGroup.mockReturnValue(true);
		render(PermGuardWrapper, { group: 'Ligaleiter' });
		expect(screen.getByTestId('allowed-content')).toBeInTheDocument();
	});

	it('shows fallback when group does not match', () => {
		mockAuth.hasGroup.mockReturnValue(false);
		render(PermGuardWrapper, { group: 'Admin' });
		expect(screen.queryByTestId('allowed-content')).not.toBeInTheDocument();
		expect(screen.getByTestId('fallback-content')).toBeInTheDocument();
	});

	it('hides content when auth is not initialized', () => {
		mockAuth.initialized = false;
		render(PermGuardWrapper, { permission: 'app.view_something' });
		expect(screen.queryByTestId('allowed-content')).not.toBeInTheDocument();
	});

	it('shows children when no permission or group is required', () => {
		render(PermGuardWrapper);
		expect(screen.getByTestId('allowed-content')).toBeInTheDocument();
	});
});
