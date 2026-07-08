import { render, screen } from '@testing-library/svelte';
import { describe, it, expect } from 'vitest';
import WidgetTextBlock from '../../lib/components/homepage/WidgetTextBlock.svelte';

describe('WidgetTextBlock', () => {
	it('renders title and sanitized content without an image', () => {
		render(WidgetTextBlock, { title: 'Willkommen', content: '<p>Hallo Welt</p>' });
		expect(screen.getByText('Willkommen')).toBeInTheDocument();
		expect(screen.getByText('Hallo Welt')).toBeInTheDocument();
		expect(document.querySelector('img')).not.toBeInTheDocument();
	});

	it('strips disallowed markup from content', () => {
		render(WidgetTextBlock, { content: '<p>Hallo</p><script>alert(1)</script>' });
		expect(screen.getByText('Hallo')).toBeInTheDocument();
		expect(document.querySelector('script')).not.toBeInTheDocument();
	});

	it('renders the titelbild when provided', () => {
		render(WidgetTextBlock, {
			title: 'Mit Bild',
			content: '<p>Text</p>',
			titelbildUrl: '/media/homepage_widgets/bild.png'
		});
		const img = document.querySelector('img');
		expect(img).toHaveAttribute('src', '/media/homepage_widgets/bild.png');
		expect(screen.getByText('Mit Bild')).toBeInTheDocument();
		expect(screen.getByText('Text')).toBeInTheDocument();
	});

	it('does not render an image when titelbildUrl is null', () => {
		render(WidgetTextBlock, { title: 'Ohne Bild', content: '<p>Text</p>', titelbildUrl: null });
		expect(document.querySelector('img')).not.toBeInTheDocument();
	});
});
