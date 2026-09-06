import { render, screen, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi } from 'vitest';
import HelpModal from '$lib/components/HelpModal.svelte';

describe('HelpModal', () => {
	it('zeigt keinen Artikel-Inhalt wenn geschlossen', () => {
		render(HelpModal, { open: false, slug: 'beispiel', onClose: vi.fn() });
		expect(screen.queryByRole('heading', { name: 'Beispiel-Bereich' })).not.toBeInTheDocument();
	});

	it('lädt den Artikel des übergebenen Slugs wenn geöffnet', async () => {
		render(HelpModal, { open: true, slug: 'beispiel', onClose: vi.fn() });

		await waitFor(() => {
			expect(screen.getByRole('heading', { name: 'Beispiel-Bereich' })).toBeInTheDocument();
		});
	});

	it('bietet einen Link zur vollständigen Hilfe-Übersicht', async () => {
		render(HelpModal, { open: true, slug: 'beispiel', onClose: vi.fn() });

		const link = screen.getByRole('link', { name: 'Zur vollständigen Hilfe' });
		expect(link).toHaveAttribute('href', '/hilfe');
	});

	it('ruft onClose auf, wenn der Schließen-Button geklickt wird', async () => {
		const onClose = vi.fn();
		render(HelpModal, { open: true, slug: 'beispiel', onClose });

		screen.getByRole('button', { name: /schließen|close/i }).click();
		expect(onClose).toHaveBeenCalled();
	});
});
