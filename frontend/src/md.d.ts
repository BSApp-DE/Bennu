// Ambient-Type für via mdsvex kompilierte `.md`-Dateien (siehe `svelte.config.js`).
// Ohne diese Deklaration kennt TypeScript weder den Default-Export (die kompilierte
// Svelte-Komponente) noch den `metadata`-Export (Frontmatter), den mdsvex zusätzlich
// bereitstellt — genutzt von `DocArticle.svelte` und der `/hilfe`-Übersichtsseite.
declare module '*.md' {
	import type { Component } from 'svelte';

	export default Component;
	export const metadata: Record<string, unknown>;
}
