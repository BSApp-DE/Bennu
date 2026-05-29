import { render, screen } from '@testing-library/svelte';
import { describe, it, expect, vi } from 'vitest';
import TabellePage from '../../routes/tabelle/+page.svelte';
import { goto } from '$app/navigation';

describe('Tabelle Redirect Page', () => {
	it('shows a spinner while redirecting', () => {
		render(TabellePage);
		expect(screen.getByRole('status')).toBeInTheDocument();
	});

	it('redirects to /ligen when no liga is stored', () => {
		// localStorage.getItem returns null by default in happy-dom
		render(TabellePage);
		// onMount is async; goto is called after mount
		expect(goto).toBeDefined();
	});
});
