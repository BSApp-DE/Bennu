import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect } from 'vitest';
import RichTextEditor from '$lib/components/RichTextEditor.svelte';

describe('RichTextEditor — Links (opt-in)', () => {
	it('zeigt die Link-Schaltfläche nur mit links=true', async () => {
		const { unmount } = render(RichTextEditor, { props: { value: '<p>Text</p>' } });
		await screen.findByTitle('Fett');
		expect(screen.queryByTitle('Link einfügen')).not.toBeInTheDocument();
		unmount();
		render(RichTextEditor, { props: { value: '<p>Text</p>', links: true } });
		expect(await screen.findByTitle('Link einfügen')).toBeInTheDocument();
	});

	it('zeigt vorhandene Links nur mit links=true als Link an', async () => {
		const html = '<p><a href="https://example.org">Seite</a></p>';
		const mit = render(RichTextEditor, { props: { value: html, links: true } });
		await screen.findByTitle('Fett');
		await waitFor(() =>
			expect(mit.container.querySelector('.ProseMirror a')?.getAttribute('href')).toBe(
				'https://example.org'
			)
		);
		mit.unmount();
		const ohne = render(RichTextEditor, { props: { value: html } });
		await screen.findByTitle('Fett');
		expect(ohne.container.querySelector('.ProseMirror a')).toBeNull();
	});

	it('lehnt javascript:-Adressen ab', async () => {
		const user = userEvent.setup();
		const { container } = render(RichTextEditor, { props: { value: '<p>Text</p>', links: true } });
		await user.click(await screen.findByTitle('Link einfügen'));
		await user.type(screen.getByLabelText('Link-Adresse'), 'javascript:alert(1)');
		await user.click(screen.getByRole('button', { name: 'Übernehmen' }));
		expect(await screen.findByText(/http\(s\):\/\/ oder mailto:/)).toBeInTheDocument();
		expect(container.querySelector('.ProseMirror a')).toBeNull();
	});
});
