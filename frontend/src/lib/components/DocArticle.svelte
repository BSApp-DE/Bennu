<script lang="ts">
	import type { Component } from 'svelte';
	import { _ } from 'svelte-i18n';
	import { Spinner, Alert } from '@sveltestrap/sveltestrap';

	interface Props {
		slug: string;
	}

	let { slug }: Props = $props();

	// Lazy — nur der tatsächlich aufgerufene Artikel wird nachgeladen, nicht der
	// gesamte `content/bereiche/`-Ordner. Wird sowohl von der `/hilfe/[slug]`-Route
	// als auch (Folge-Issue) vom `HelpIcon`-Modal genutzt — daher kein Vorwissen über
	// den Aufrufkontext (z.B. kein Zugriff auf SvelteKit-`load`/`error()` hier).
	const modules = import.meta.glob<{ default: Component; metadata: { title?: string } }>(
		'/content/bereiche/*.md'
	);

	let title = $state('');
	let ArticleComponent = $state<Component | null>(null);
	let notFound = $state(false);
	let loading = $state(true);

	$effect(() => {
		loading = true;
		notFound = false;
		ArticleComponent = null;

		const importer = modules[`/content/bereiche/${slug}.md`];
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
		<h1>{title}</h1>
		<ArticleComponent />
	</article>
{/if}
