import { render, screen } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi } from 'vitest';
import ConfirmModal from '$lib/components/ConfirmModal.svelte';

describe('ConfirmModal', () => {
	it('does not render modal body when open=false', () => {
		render(ConfirmModal, {
			open: false,
			title: 'Titel',
			message: 'Nachricht',
			onConfirm: vi.fn(),
			onCancel: vi.fn()
		});
		// Modal body is not rendered (not in DOM) when open=false
		expect(screen.queryByText('Nachricht')).not.toBeInTheDocument();
	});

	it('shows modal content when open=true', () => {
		render(ConfirmModal, {
			open: true,
			title: 'Achtung',
			message: 'Wirklich löschen?',
			onConfirm: vi.fn(),
			onCancel: vi.fn()
		});
		expect(screen.getByText('Achtung')).toBeInTheDocument();
		expect(screen.getByText('Wirklich löschen?')).toBeInTheDocument();
	});

	it('calls onConfirm when confirm button is clicked', async () => {
		const user = userEvent.setup();
		const onConfirm = vi.fn();
		render(ConfirmModal, {
			open: true,
			title: 'Löschen',
			message: 'Wirklich?',
			confirmLabel: 'Löschen',
			onConfirm,
			onCancel: vi.fn()
		});
		await user.click(screen.getByRole('button', { name: /Löschen/i }));
		expect(onConfirm).toHaveBeenCalledOnce();
	});

	it('calls onCancel when cancel button is clicked', async () => {
		const user = userEvent.setup();
		const onCancel = vi.fn();
		render(ConfirmModal, {
			open: true,
			title: 'Löschen',
			message: 'Wirklich?',
			onConfirm: vi.fn(),
			onCancel
		});
		await user.click(screen.getByRole('button', { name: /Abbrechen/i }));
		expect(onCancel).toHaveBeenCalledOnce();
	});

	it('disables action buttons when loading=true', () => {
		render(ConfirmModal, {
			open: true,
			title: 'Löschen',
			message: 'Wirklich?',
			loading: true,
			onConfirm: vi.fn(),
			onCancel: vi.fn()
		});
		// Both Abbrechen and the confirm button should be disabled
		expect(screen.getByRole('button', { name: /Abbrechen/i })).toBeDisabled();
		expect(screen.getByRole('button', { name: /Löschen/i })).toBeDisabled();
	});

	it('uses custom confirmLabel', () => {
		render(ConfirmModal, {
			open: true,
			title: 'Titel',
			message: 'Msg',
			confirmLabel: 'Entfernen',
			onConfirm: vi.fn(),
			onCancel: vi.fn()
		});
		expect(screen.getByRole('button', { name: /Entfernen/i })).toBeInTheDocument();
	});
});
