import { error } from '@sveltejs/kit';
import type { PageLoad } from './$types';

// Nur die Keys werden benötigt (kein `eager`) — reicht, um die Existenz eines Slugs
// zu prüfen, ohne den Markdown-Inhalt selbst zu laden (das übernimmt `DocArticle`).
const modules = import.meta.glob('/content/workflows/*.md');

export const load: PageLoad = ({ params }) => {
	if (!(`/content/workflows/${params.slug}.md` in modules)) {
		error(404, 'Seite nicht gefunden');
	}
	return { slug: params.slug };
};
