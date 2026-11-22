<script lang="ts">
	import { _, locale } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import DOMPurify from 'dompurify';
	import { publicApi, type PublicAboutEntry } from '$lib/api/public';
	import { toastFromError } from '$lib/stores/toast.svelte';
	import { Container, Spinner, Icon, Card, CardBody } from '@sveltestrap/sveltestrap';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';

	let entries = $state<PublicAboutEntry[]>([]);
	let loading = $state(true);

	onMount(async () => {
		try {
			entries = await publicApi.getAbout();
		} catch (e) {
			toastFromError(e);
		} finally {
			loading = false;
		}
	});

	// Granularität (Jahr / Monat + Jahr / Tag) legt das Backend je Eintrag fest.
	function label(e: PublicAboutEntry): string {
		const [y, m, d] = e.date.split('-').map(Number);
		const date = new Date(y, m - 1, d);
		const loc = $locale?.startsWith('en') ? 'en-GB' : 'de-DE';
		if (e.display === 'year') return String(y);
		if (e.display === 'month')
			return date.toLocaleDateString(loc, { month: 'long', year: 'numeric' });
		return date.toLocaleDateString(loc, { day: '2-digit', month: '2-digit', year: 'numeric' });
	}
</script>

<svelte:head>
	<title>{$_('about.title')} – BSApp - Bennu</title>
</svelte:head>

<Container xl class="py-4">
	<Breadcrumb
		items={[{ label: $_('about.startseite'), href: '/' }, { label: $_('about.title') }]}
	/>
	<h1 class="h3 mb-1">
		<Icon name="clock-history" class="me-2 text-primary" />{$_('about.title')}
	</h1>
	<p class="text-muted mb-4">{$_('about.intro')}</p>

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else if entries.length === 0}
		<p class="text-muted text-center py-4">{$_('about.leer')}</p>
	{:else}
		<ol class="timeline list-unstyled mb-0">
			{#each entries as entry (entry.id)}
				<li class="timeline-item d-md-flex gap-4 pb-4">
					<div class="timeline-date fw-semibold text-primary text-md-end mb-2 mb-md-0">
						{label(entry)}
					</div>
					<Card class="timeline-card border-0 shadow-sm flex-grow-1">
						<CardBody>
							<h2 class="h5">{entry.title}</h2>
							<div class="mb-0">{@html DOMPurify.sanitize(entry.text)}</div>
						</CardBody>
					</Card>
				</li>
			{/each}
		</ol>
	{/if}
</Container>

<style>
	.timeline-date {
		flex: 0 0 11rem;
	}
	@media (min-width: 768px) {
		.timeline {
			position: relative;
		}
		/* senkrechte Linie zwischen Datum und Karte */
		.timeline::before {
			content: '';
			position: absolute;
			top: 0.5rem;
			bottom: 0.5rem;
			left: calc(11rem + 0.75rem);
			width: 2px;
			background: var(--bs-border-color);
		}
		.timeline-item {
			position: relative;
		}
		.timeline-item::before {
			content: '';
			position: absolute;
			top: 0.4rem;
			left: calc(11rem + 0.75rem - 5px);
			width: 12px;
			height: 12px;
			border-radius: 50%;
			background: var(--bs-primary);
		}
		:global(.timeline-card) {
			margin-left: 1rem;
		}
	}
</style>
