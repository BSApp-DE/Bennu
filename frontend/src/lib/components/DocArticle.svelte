<script lang="ts">
	import type { Component } from 'svelte';
	import { _ } from 'svelte-i18n';
	import { Spinner, Alert } from '@sveltestrap/sveltestrap';

	interface Props {
		// Bei dir='changelog' ignoriert (die Datei ist ein Einzelstück, kein
		// slug-adressierbarer Ordner) — daher optional.
		slug?: string;
		dir?: 'bereiche' | 'workflows' | 'changelog';
		// Erlaubt das Einbetten eines Artikels innerhalb eines anderen (Issue #50,
		// z.B. ein Arbeitsablauf, der mehrere Bereiche-Artikel zusammenfasst) —
		// ohne das würde jeder eingebettete Artikel erneut mit <h1> beginnen.
		headingTag?: 'h1' | 'h2' | 'h3';
	}

	let { slug = '', dir = 'bereiche', headingTag = 'h1' }: Props = $props();

	// Lazy — nur der tatsächlich aufgerufene Artikel wird nachgeladen, nicht der
	// gesamte Content-Ordner. Wird sowohl von den `/hilfe/[slug]`- und
	// `/hilfe/arbeitsablaeufe/[slug]`-Routen als auch vom `HelpModal` genutzt — daher
	// kein Vorwissen über den Aufrufkontext (z.B. kein Zugriff auf
	// SvelteKit-`load`/`error()` hier).
	// `import.meta.glob` braucht einen statischen String-Pfad (kein `dir`-Template) —
	// daher drei feste Globs, per `dir`-Prop ausgewählt (Issue #47/#54). `changelog.md`
	// liegt bewusst in einem eigenen Unterordner `/content/changelog/` (wie `bereiche/`
	// und `workflows/`, keine Einzeldatei direkt unter `/content/`) — eine Datei direkt
	// unter `/content/` wird im Dev-Server NICHT über Vites Glob-Import-Plugin aufgelöst,
	// sondern als normaler Datei-Request behandelt und von `server.fs.allow` blockiert
	// (404 "outside of Vite serving allow list", nur live reproduzierbar, nicht in
	// Vitest — dort läuft kein echter Dev-Server mit fs.allow-Check).
	type ArticleModule = { default: Component; metadata: { title?: string } };
	const bereicheModules = import.meta.glob<ArticleModule>('/content/bereiche/*.md');
	const workflowsModules = import.meta.glob<ArticleModule>('/content/workflows/*.md');
	const changelogModules = import.meta.glob<ArticleModule>('/content/changelog/*.md');
	const modules = $derived(
		dir === 'workflows' ? workflowsModules : dir === 'changelog' ? changelogModules : bereicheModules
	);

	let title = $state('');
	let ArticleComponent = $state<Component | null>(null);
	let notFound = $state(false);
	let loading = $state(true);

	$effect(() => {
		loading = true;
		notFound = false;
		ArticleComponent = null;

		const path = dir === 'changelog' ? '/content/changelog/changelog.md' : `/content/${dir}/${slug}.md`;
		const importer = modules[path];
		if (!importer) {
			notFound = true;
			loading = false;
			return;
		}

		importer()
			.then((mod) => {
				ArticleComponent = mod.default;
				title = mod.metadata.title ?? '';
			})
			.catch(() => {
				notFound = true;
			})
			.finally(() => {
				loading = false;
			});
	});
</script>

{#if loading}
	<div class="d-flex justify-content-center py-5">
		<Spinner color="primary" />
	</div>
{:else if notFound}
	<Alert color="warning">{$_('hilfe.nicht_gefunden')}</Alert>
{:else if ArticleComponent}
	<article>
		<svelte:element this={headingTag}>{title}</svelte:element>
		<ArticleComponent />
	</article>
{/if}
