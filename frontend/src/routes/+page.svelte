<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { auth } from '$lib/stores/auth.svelte';
	import { homepageApi, type HomepageConfig } from '$lib/api/homepage';
	import { toastFromError } from '$lib/stores/toast.svelte';
	import {
		Container,
		Spinner,
		Card,
		CardBody,
		CardHeader,
		Icon,
		Button
	} from '@sveltestrap/sveltestrap';
	import WidgetNaechsteWettkampftage from '$lib/components/homepage/WidgetNaechsteWettkampftage.svelte';
	import WidgetNews from '$lib/components/homepage/WidgetNews.svelte';
	import WidgetLigaBerichte from '$lib/components/homepage/WidgetLigaBerichte.svelte';
	import WidgetTextBlock from '$lib/components/homepage/WidgetTextBlock.svelte';

	let config = $state<HomepageConfig | null>(null);
	let loading = $state(true);

	const canDurchfuehrung = $derived(
		!!(
			auth.user?.is_staff ||
			auth.hasPermission('wettkampf.view_wettkampftag') ||
			auth.hasPermission('wettkampf.change_wettkampftag') ||
			auth.hasPermission('wettkampf.add_passe')
		)
	);
	const canVerwaltung = $derived(
		!!(
			auth.user?.is_staff ||
			auth.hasPermission('vereinsverwaltung.view_verein') ||
			auth.hasPermission('wettkampf.view_liga') ||
			auth.hasPermission('wettkampf.view_veranstaltung')
		)
	);

	onMount(async () => {
		try {
			config = await homepageApi.getConfig();
		} catch (e) {
			toastFromError(e);
			config = { widgets: [] };
		} finally {
			loading = false;
		}
	});
</script>

<svelte:head>
	<title>BSApp - Bennu</title>
</svelte:head>

<Container xl class="py-4">
	<!-- Schnellzugriff für eingeloggte User -->
	{#if auth.isAuthenticated}
		<Card class="mb-4 border-0 shadow-sm bg-primary-subtle">
			<CardBody class="d-flex align-items-center justify-content-between flex-wrap gap-3">
				<div>
					<h2 class="h5 mb-1 text-primary">
						<Icon name="person-circle" class="me-2" />{$_('home.welcome_user', {
							values: { username: auth.user?.username }
						})}
					</h2>
					<p class="text-muted small mb-0">{$_('homepage.schnellzugriff_hint')}</p>
				</div>
				<div class="d-flex gap-2 flex-wrap">
					{#if canVerwaltung}
						<Button color="primary" size="sm" href="/verwaltung">
							<Icon name="gear" class="me-1" />{$_('verwaltung.title')}
						</Button>
					{/if}
					{#if canDurchfuehrung}
						<Button color="outline-primary" size="sm" href="/durchfuehrung">
							<Icon name="play-circle" class="me-1" />{$_('durchfuehrung.nav')}
						</Button>
					{/if}
				</div>
			</CardBody>
		</Card>
	{/if}

	<!-- Widgets -->
	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else if config && config.widgets.length > 0}
		{#each config.widgets as widget (widget.id)}
			<div class="mb-4">
				{#if widget.type === 'naechste_wettkampftage'}
					<Card class="border-0 shadow-sm">
						<CardHeader class="bg-transparent fw-semibold">
							<Icon name="calendar-week" class="me-2 text-primary" />
							{$_('homepage.type_naechste_wettkampftage')}
						</CardHeader>
						<CardBody class="p-0">
							<WidgetNaechsteWettkampftage count={widget.count ?? 5} />
						</CardBody>
					</Card>
				{:else if widget.type === 'news'}
					<Card class="border-0 shadow-sm">
						<CardHeader class="bg-transparent fw-semibold">
							<Icon name="newspaper" class="me-2 text-primary" />
							{$_('homepage.type_news')}
						</CardHeader>
						<CardBody class="p-0">
							<WidgetNews anzahl={widget.count ?? 3} />
						</CardBody>
					</Card>
				{:else if widget.type === 'liga_berichte'}
					<Card class="border-0 shadow-sm">
						<CardHeader class="bg-transparent fw-semibold">
							<Icon name="journal-text" class="me-2 text-primary" />
							{$_('homepage.type_liga_berichte')}
						</CardHeader>
						<CardBody class="p-0">
							<WidgetLigaBerichte anzahl={widget.count ?? 3} />
						</CardBody>
					</Card>
				{:else if widget.type === 'text_block'}
					<Card class="border-0 shadow-sm">
						<CardBody>
							<WidgetTextBlock
								title={widget.title}
								content={widget.content}
								titelbildUrl={widget.cover_image_url}
							/>
						</CardBody>
					</Card>
				{/if}
			</div>
		{/each}
	{:else if !auth.isAuthenticated}
		<!-- Fallback für leere Konfiguration (nicht eingeloggt) -->
		<div class="text-center py-5">
			<Icon name="trophy" style="font-size:3rem" class="text-primary mb-3 d-block mx-auto" />
			<h1 class="h3 mb-2">{$_('home.welcome')}</h1>
			<p class="text-muted mb-4">
				{$_('home.login_hint_1')}
				<a href="/login" class="fw-semibold">{$_('nav.login')}</a>
				{$_('home.login_hint_2')}
			</p>
			<Button color="primary" href="/ligen">{$_('nav.ligen')}</Button>
		</div>
	{/if}
</Container>
