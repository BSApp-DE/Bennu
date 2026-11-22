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
		/* Die Linie läuft vom ältesten Eintrag (Endpunkt, unten) nach oben und verläuft über dem
		   neuesten Eintrag ins Offene — die Geschichte geht weiter, sie endet nicht oben. */
		.timeline {
			position: relative;
			padding-top: 1.5rem;
			--dot-center: calc(0.4rem + 6px);
			--line-x: calc(11rem + 0.75rem);
		}
		.timeline::before {
			content: '';
			position: absolute;
			top: 0;
			left: var(--line-x);
			width: 2px;
			height: calc(1.5rem + var(--dot-center));
			background: linear-gradient(to top, var(--bs-border-color), transparent);
		}
		.timeline-item {
			position: relative;
		}
		/* Punkt je Eintrag */
		.timeline-item::before {
			content: '';
			position: absolute;
			top: 0.4rem;
			left: calc(var(--line-x) - 5px);
			width: 12px;
			height: 12px;
			border-radius: 50%;
			background: var(--bs-primary);
			z-index: 1;
		}
		/* Linienstück vom Punkt bis zum Punkt des nächsten (älteren) Eintrags */
		.timeline-item:not(:last-child)::after {
			content: '';
			position: absolute;
			top: var(--dot-center);
			bottom: calc(-1 * var(--dot-center));
			left: var(--line-x);
			width: 2px;
			background: var(--bs-border-color);
		}
		:global(.timeline-card) {
			margin-left: 1rem;
		}
	}
</style>
