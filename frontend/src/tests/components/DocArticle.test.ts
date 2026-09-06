import { render, screen, waitFor } from '@testing-library/svelte';
import { describe, it, expect } from 'vitest';
import DocArticle from '$lib/components/DocArticle.svelte';

describe('DocArticle', () => {
	it('lädt Titel und Inhalt des Platzhalter-Artikels per Slug', async () => {
		render(DocArticle, { slug: 'beispiel' });

		await waitFor(() => {
			expect(
				screen.getByRole('heading', { level: 1, name: 'Beispiel-Bereich' })
			).toBeInTheDocument();
		});
		expect(screen.getByText(/Platzhalter-Artikel/)).toBeInTheDocument();
	});

	it('zeigt Hinweis statt Absturz bei unbekanntem Slug', async () => {
		render(DocArticle, { slug: 'nicht-vorhanden' });

		await waitFor(() => {
			expect(screen.getByText('Diese Hilfeseite gibt es nicht.')).toBeInTheDocument();
		});
	});
});
