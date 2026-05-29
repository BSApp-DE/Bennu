import { render, screen } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect } from 'vitest';
import FormField from '$lib/components/FormField.svelte';

describe('FormField', () => {
	it('renders label text', () => {
		render(FormField, { id: 'email', label: 'E-Mail' });
		expect(screen.getByText('E-Mail')).toBeInTheDocument();
	});

	it('renders an input with the given id', () => {
		render(FormField, { id: 'username', label: 'Benutzer' });
		expect(screen.getByLabelText('Benutzer')).toBeInTheDocument();
	});

	it('sets the correct input type', () => {
		render(FormField, { id: 'pw', label: 'Passwort', type: 'password' });
		expect(screen.getByLabelText('Passwort')).toHaveAttribute('type', 'password');
	});

	it('defaults to type="text"', () => {
		render(FormField, { id: 'field', label: 'Feld' });
		expect(screen.getByLabelText('Feld')).toHaveAttribute('type', 'text');
	});

	it('sets placeholder attribute', () => {
		render(FormField, { id: 'f', label: 'X', placeholder: 'Tipp hier...' });
		expect(screen.getByLabelText('X')).toHaveAttribute('placeholder', 'Tipp hier...');
	});

	it('sets required attribute', () => {
		render(FormField, { id: 'f', label: 'X', required: true });
		expect(screen.getByLabelText('X')).toBeRequired();
	});

	it('does not set required by default', () => {
		render(FormField, { id: 'f', label: 'X' });
		expect(screen.getByLabelText('X')).not.toBeRequired();
	});

	it('renders with icon when icon prop is set', () => {
		const { container } = render(FormField, { id: 'f', label: 'X', icon: 'person' });
		// With icon, an InputGroup wrapper is rendered
		expect(container.querySelector('.input-group')).toBeInTheDocument();
	});

	it('renders without input-group when no icon', () => {
		const { container } = render(FormField, { id: 'f', label: 'X' });
		expect(container.querySelector('.input-group')).not.toBeInTheDocument();
	});

	it('accepts user input', async () => {
		const user = userEvent.setup();
		render(FormField, { id: 'f', label: 'Name' });
		const input = screen.getByLabelText('Name');
		await user.type(input, 'Test');
		expect(input).toHaveValue('Test');
	});
});
