import { render, screen, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi } from 'vitest';
import HelpModal from '$lib/components/HelpModal.svelte';

describe('HelpModal', () => {
	it('zeigt keinen Artikel-Inhalt wenn geschlossen', () => {
		render(HelpModal, { open: false, slug: 'startbildschirm', onClose: vi.fn() });
		expect(screen.queryByRole('heading', { name: 'Der Startbildschirm' })).not.toBeInTheDocument();
	});

	it('lädt den Artikel des übergebenen Slugs wenn geöffnet', async () => {
		render(HelpModal, { open: true, slug: 'startbildschirm', onClose: vi.fn() });

		await waitFor(() => {
			expect(screen.getByRole('heading', { name: 'Der Startbildschirm' })).toBeInTheDocument();
		});
	});

	it('bietet einen Link zur vollständigen Hilfe-Übersicht', async () => {
		render(HelpModal, { open: true, slug: 'startbildschirm', onClose: vi.fn() });

		const link = screen.getByRole('link', { name: 'Zur vollständigen Hilfe' });
		expect(link).toHaveAttribute('href', '/hilfe');
	});

	it('ruft onClose auf, wenn der Schließen-Button geklickt wird', async () => {
		const onClose = vi.fn();
		render(HelpModal, { open: true, slug: 'startbildschirm', onClose });

		screen.getByRole('button', { name: /schließen|close/i }).click();
		expect(onClose).toHaveBeenCalled();
	});

	it('schließt das Modal, wenn ein Link im Artikel-Inhalt angeklickt wird', async () => {
		const onClose = vi.fn();
		render(HelpModal, { open: true, slug: 'startbildschirm', onClose });

		await waitFor(() => {
			expect(screen.getByRole('heading', { name: 'Der Startbildschirm' })).toBeInTheDocument();
		});

		// Querverweis im Artikel-Inhalt selbst — Klick soll das Modal schließen statt es
		// offen über der neuen Seite hängen zu lassen (Event-Delegation auf ModalBody).
		// Sveltestrap rendert das Modal via Portal an document.body, nicht in den
		// Render-Container — daher hier auf dem Dokument statt auf `container` suchen.
		const modalBody = document.querySelector('.modal-body')!;
		const link = document.createElement('a');
		link.href = '/hilfe/irgendwas';
		link.textContent = 'Querverweis';
		modalBody.appendChild(link);

		link.click();
		expect(onClose).toHaveBeenCalled();
	});
});
