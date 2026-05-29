import { render, screen } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, beforeEach, vi } from 'vitest';
import ToastContainer from '$lib/components/ToastContainer.svelte';

// Use real toast store
import { toasts } from '$lib/stores/toast.svelte';

describe('ToastContainer', () => {
	beforeEach(() => {
		// Dismiss all existing toasts before each test
		toasts.list.forEach((t) => toasts.dismiss(t.id));
	});

	it('renders no toasts initially', () => {
		render(ToastContainer);
		expect(screen.queryByRole('alert')).not.toBeInTheDocument();
	});

	it('renders a success toast', () => {
		toasts.success('Erfolgreich gespeichert');
		render(ToastContainer);
		expect(screen.getByRole('alert')).toBeInTheDocument();
		expect(screen.getByText('Erfolgreich gespeichert')).toBeInTheDocument();
	});

	it('renders an error toast', () => {
		toasts.error('Etwas ist schiefgelaufen');
		render(ToastContainer);
		expect(screen.getByText('Etwas ist schiefgelaufen')).toBeInTheDocument();
	});

	it('renders multiple toasts', () => {
		toasts.success('Toast 1');
		toasts.error('Toast 2');
		render(ToastContainer);
		expect(screen.getAllByRole('alert')).toHaveLength(2);
	});

	it('dismisses a toast on close button click', async () => {
		const user = userEvent.setup();
		toasts.success('Zum Schließen');
		render(ToastContainer);
		expect(screen.getByText('Zum Schließen')).toBeInTheDocument();
		const closeBtn = screen.getByLabelText('Schließen');
		await user.click(closeBtn);
		expect(screen.queryByText('Zum Schließen')).not.toBeInTheDocument();
	});
});
