import { render, screen } from '@testing-library/svelte';
import { describe, it, expect } from 'vitest';
import Breadcrumb from '$lib/components/Breadcrumb.svelte';

describe('Breadcrumb', () => {
	it('renders the last item as active (no link)', () => {
		render(Breadcrumb, { items: [{ label: 'Home', href: '/' }, { label: 'Aktuell' }] });
		const active = screen.getByText('Aktuell');
		expect(active.closest('li')).toHaveClass('active');
		expect(active.tagName).not.toBe('A');
	});

	it('renders intermediate items as links', () => {
		render(Breadcrumb, { items: [{ label: 'Home', href: '/' }, { label: 'Seite' }] });
		const link = screen.getByRole('link', { name: 'Home' });
		expect(link).toHaveAttribute('href', '/');
	});

	it('renders a single item as active without link', () => {
		render(Breadcrumb, { items: [{ label: 'Nur ich' }] });
		expect(screen.getByText('Nur ich').closest('li')).toHaveClass('active');
	});

	it('renders multiple breadcrumbs correctly', () => {
		render(Breadcrumb, {
			items: [
				{ label: 'Start', href: '/' },
				{ label: 'Verwaltung', href: '/verwaltung' },
				{ label: 'Detail' }
			]
		});
		expect(screen.getByRole('link', { name: 'Start' })).toBeInTheDocument();
		expect(screen.getByRole('link', { name: 'Verwaltung' })).toBeInTheDocument();
		expect(screen.getByText('Detail').closest('li')).toHaveClass('active');
	});

	it('renders nav with aria-label breadcrumb', () => {
		render(Breadcrumb, { items: [{ label: 'x' }] });
		expect(screen.getByRole('navigation', { name: 'breadcrumb' })).toBeInTheDocument();
	});
});
