import { render, screen } from '@testing-library/svelte';
import { describe, it, expect } from 'vitest';
import AuthCardWrapper from './AuthCardWrapper.svelte';

describe('AuthCard', () => {
	it('renders the given title', () => {
		render(AuthCardWrapper, { title: 'Anmelden' });
		expect(screen.getByText('Anmelden')).toBeInTheDocument();
	});

	it('has a card element wrapping the content', () => {
		const { container } = render(AuthCardWrapper, { title: 'Test Titel' });
		expect(container.querySelector('.card')).toBeInTheDocument();
	});

	it('renders children content', () => {
		render(AuthCardWrapper, { title: 'Titel' });
		expect(screen.getByTestId('card-content')).toBeInTheDocument();
	});
});
