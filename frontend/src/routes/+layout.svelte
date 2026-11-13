<script lang="ts">
	import 'bootstrap/dist/css/bootstrap.min.css';
	import 'bootstrap-icons/font/bootstrap-icons.css';
	import '../app.css';
	import { _, locale } from 'svelte-i18n';
	import { setLocale, languages } from '$lib/i18n';
	import logo from '$lib/assets/liga-logo.png';
	import { auth } from '$lib/stores/auth.svelte';
	import { theme, type ThemeMode } from '$lib/stores/theme.svelte';
	import { appConfig } from '$lib/stores/config.svelte';
	import { einstellungen } from '$lib/stores/einstellungen.svelte';
	import { nachrichtenApi } from '$lib/api/nachrichten';
	import { goto, afterNavigate } from '$app/navigation';
	import { page } from '$app/stores';
	import { resolve } from '$app/paths';
	import { onMount } from 'svelte';
	import {
		Navbar,
		NavbarBrand,
		NavbarToggler,
		Nav,
		NavItem,
		NavLink,
		Dropdown,
		DropdownToggle,
		DropdownMenu,
		DropdownItem,
		Button,
		Icon
	} from '@sveltestrap/sveltestrap';
	import ToastContainer from '$lib/components/ToastContainer.svelte';
	import HelpModal from '$lib/components/HelpModal.svelte';
	import RoleSwitch from '$lib/components/RoleSwitch.svelte';
	import { getHelpSlugForRoute } from '$lib/help/routeHelp';

	let { children } = $props();
	let isNavOpen = $state(false);
	let helpModalOpen = $state(false);
	const helpSlug = $derived(getHelpSlugForRoute($page.route.id));

	// In der aktiven Rolle Ausrichter gibt es keine Verwaltung: Schützen werden nur über die
	// Durchführung nachgemeldet; die Verwaltungsseiten (Vereine, Mitglieder) wären für ihn nur
	// Fehlerseiten. Die Sperre wirkt zusätzlich per Layout-Guard unter /verwaltung.
	const showVerwaltungLink = $derived(
		auth.activeRole !== 'AUSRICHTER' &&
			!!(
				auth.user?.is_staff ||
				auth.hasPermission('auth.view_user') ||
				auth.hasPermission('auth.view_group') ||
				auth.hasPermission('vereinsverwaltung.view_verein') ||
				auth.hasPermission('vereinsverwaltung.view_vereinsmitglied') ||
				auth.hasPermission('wettkampf.view_liga') ||
				auth.hasPermission('wettkampf.view_veranstaltung')
			)
	);

	const showDurchfuehrungLink = $derived(
		!!(
			auth.user?.is_staff ||
			auth.hasPermission('wettkampf.change_liga') ||
			auth.hasPermission('wettkampf.run_wettkampftag')
		)
	);

	let ungelesenAnzahl = $state(0);

	async function loadUngelesenAnzahl() {
		if (!auth.accessToken) return;
		try {
			const { anzahl } = await nachrichtenApi.ungelesenAnzahl(auth.accessToken);
			ungelesenAnzahl = anzahl;
		} catch {
			// Badge ist rein informativ — Fehler hier nicht dem Nutzer melden
		}
	}

	const themeOptions: { mode: ThemeMode; icon: string }[] = [
		{ mode: 'light', icon: 'sun' },
		{ mode: 'dark', icon: 'moon-stars' },
		{ mode: 'system', icon: 'circle-half' }
	];
	const themeIcon = $derived(
		themeOptions.find((o) => o.mode === theme.mode)?.icon ?? 'circle-half'
	);

	onMount(async () => {
		theme.init();
		await auth.init();
		appConfig.load();
		if (auth.accessToken) {
			einstellungen.load(auth.accessToken);
			loadUngelesenAnzahl();
		}
	});

	// Badge nach jeder Navigation neu laden (z.B. Rückkehr aus der Thread-Ansicht,
	// nachdem eine Nachricht als gelesen markiert wurde).
	afterNavigate(() => {
		if (auth.isAuthenticated) loadUngelesenAnzahl();
	});

	function logout() {
		isNavOpen = false;
		auth.logout();
		goto('/login');
	}

	function closeNav() {
		isNavOpen = false;
	}

	// Kontextsensitive Hilfe (Issue #43): hat die aktuelle Route einen Eintrag in
	// routeHelp.ts, öffnet der Klick das Modal mit dem passenden Artikel direkt
	// hier auf der Seite; ohne Eintrag Fallback auf die /hilfe-Übersicht.
	function openHelp() {
		closeNav();
		if (helpSlug) {
			helpModalOpen = true;
		} else {
			goto(resolve('/hilfe'));
		}
	}

	function closeHelp() {
		helpModalOpen = false;
	}
</script>

<svelte:head>
	<link rel="icon" href={logo} type="image/png" />
</svelte:head>

<Navbar expand="md" class="bg-body border-bottom px-3 px-md-4 sticky-top">
	<NavbarBrand href="/" class="d-flex align-items-center gap-2">
		<img src={logo} alt="BSApp - Bennu Logo" height="38" class="logo-surface" />
		<span class="fw-semibold">BSApp - Bennu</span>
	</NavbarBrand>
	<NavbarToggler onclick={() => (isNavOpen = !isNavOpen)} />
	<div class="collapse navbar-collapse" class:show={isNavOpen}>
		<!-- Öffentliche Links — linke Seite -->
		<Nav class="me-auto align-items-md-center gap-md-1 py-2 py-md-0" navbar>
			<NavItem>
				<NavLink href="/ligen" onclick={closeNav}>
					<Icon name="diagram-3" class="me-1" />{$_('nav.ligen')}
				</NavLink>
			</NavItem>
			<NavItem>
				<NavLink href="/vereine" onclick={closeNav}>
					<Icon name="people" class="me-1" />{$_('nav.vereine')}
				</NavLink>
			</NavItem>
		</Nav>

		<!-- Eingeloggte Links + Sprachwechsler — rechte Seite -->
		<Nav class="align-items-md-center gap-md-2 py-2 py-md-0" navbar>
			{#if auth.isAuthenticated}
				{#if showVerwaltungLink}
					<NavItem>
						<NavLink href="/verwaltung" onclick={closeNav}>{$_('nav.verwaltung')}</NavLink>
					</NavItem>
				{/if}
				{#if showDurchfuehrungLink}
					<NavItem>
						<NavLink href="/durchfuehrung" onclick={closeNav}>{$_('nav.durchfuehrung')}</NavLink>
					</NavItem>
				{/if}
				{#if ungelesenAnzahl > 0}
					<NavItem>
						<NavLink
							id="nachrichten-neu-link"
							href="/nachrichten"
							onclick={closeNav}
							title={$_('nav.nachrichten')}
						>
							<Icon name="envelope-fill" class="text-primary" style="font-size:1.25rem" />
						</NavLink>
					</NavItem>
				{/if}
				<NavItem>
					<Dropdown>
						<DropdownToggle color="outline-secondary" size="sm" caret>
							<Icon name="person-circle" class="me-1" />{auth.user?.username ?? '…'}
						</DropdownToggle>
						<DropdownMenu end>
							<DropdownItem href="/profile" onclick={closeNav}>
								<Icon name="person-gear" class="me-2" />{$_('nav.profile')}
							</DropdownItem>
							<DropdownItem href="/nachrichten" onclick={closeNav}>
								<Icon name="envelope" class="me-2" />{$_('nav.nachrichten')}
								{#if ungelesenAnzahl > 0}
									<span class="badge rounded-pill bg-danger ms-2">{ungelesenAnzahl}</span>
								{/if}
							</DropdownItem>
							{#if showVerwaltungLink}
								<DropdownItem href="/verwaltung" onclick={closeNav}>
									<Icon name="gear" class="me-2" />{$_('nav.verwaltung')}
								</DropdownItem>
							{/if}
							{#if showDurchfuehrungLink}
								<DropdownItem href="/durchfuehrung" onclick={closeNav}>
									<Icon name="play-circle" class="me-2" />{$_('nav.durchfuehrung')}
								</DropdownItem>
							{/if}
							<DropdownItem href={resolve('/hilfe')} onclick={closeNav}>
								<Icon name="question-circle" class="me-2" />{$_('nav.hilfe_menu')}
							</DropdownItem>
							<li><hr class="dropdown-divider" /></li>
							<DropdownItem onclick={logout}>
								<Icon name="box-arrow-right" class="me-2" />{$_('nav.logout')}
							</DropdownItem>
						</DropdownMenu>
					</Dropdown>
				</NavItem>
			{:else}
				<NavItem>
					<NavLink href="/login" onclick={closeNav}>{$_('nav.login')}</NavLink>
				</NavItem>
				{#if appConfig.allowRegistration}
					<NavItem class="mb-1 mb-md-0">
						<!-- Bewusst ein Button statt NavLink: Bootstraps .nav-link setzt background:none und
							überschreibt .btn-primary — der weiße Text wäre auf der weißen Navbar unsichtbar,
							bis der Hover-Hintergrund greift. -->
						<Button
							href="/register"
							color="primary"
							size="sm"
							class="w-100 w-md-auto"
							onclick={closeNav}
						>
							{$_('nav.register')}
						</Button>
					</NavItem>
				{/if}
			{/if}
			<hr class="d-md-none my-2" />
			<RoleSwitch />
			<NavItem>
				<Dropdown>
					<DropdownToggle
						color="outline-secondary"
						size="sm"
						caret
						aria-label={$_('theme.title')}
						title={$_('theme.title')}
					>
						<Icon name={themeIcon} />
					</DropdownToggle>
					<DropdownMenu end>
						{#each themeOptions as option (option.mode)}
							<DropdownItem
								active={theme.mode === option.mode}
								onclick={() => {
									theme.setMode(option.mode);
									closeNav();
								}}
							>
								<Icon name={option.icon} class="me-2" />{$_(`theme.${option.mode}`)}
							</DropdownItem>
						{/each}
					</DropdownMenu>
				</Dropdown>
			</NavItem>
			<NavItem>
				<Dropdown>
					<DropdownToggle color="outline-secondary" size="sm" caret>
						<Icon name="globe2" class="me-1" />{($locale ?? 'en').toUpperCase().slice(0, 2)}
					</DropdownToggle>
					<DropdownMenu end>
						{#each languages as lang (lang.code)}
							<DropdownItem
								active={$locale === lang.code}
								onclick={() => {
									setLocale(lang.code);
									closeNav();
								}}
							>
								<Icon
									name="check2"
									class="me-2 {$locale === lang.code ? '' : 'invisible'}"
								/>{lang.label}
							</DropdownItem>
						{/each}
					</DropdownMenu>
				</Dropdown>
			</NavItem>
			<NavItem>
				<NavLink
					href={resolve('/hilfe')}
					onclick={(e) => {
						e.preventDefault();
						openHelp();
					}}
					aria-label={$_('nav.hilfe')}
					title={$_('nav.hilfe')}
				>
					<Icon name="question-circle-fill" class="text-warning" style="font-size:1.6rem" />
				</NavLink>
			</NavItem>
		</Nav>
	</div>
</Navbar>

<HelpModal open={helpModalOpen} slug={helpSlug} onClose={closeHelp} />

<main>
	{@render children()}
</main>

{#if appConfig.impressumUrl || appConfig.datenschutzUrl}
	<footer class="border-top mt-auto py-3 bg-body-tertiary">
		<div class="container d-flex gap-3 justify-content-center flex-wrap">
			{#if appConfig.impressumUrl}
				<a
					href={appConfig.impressumUrl}
					class="text-muted small"
					target="_blank"
					rel="noopener noreferrer"
				>
					{$_('footer.impressum')}
				</a>
			{/if}
			{#if appConfig.datenschutzUrl}
				<a
					href={appConfig.datenschutzUrl}
					class="text-muted small"
					target="_blank"
					rel="noopener noreferrer"
				>
					{$_('footer.datenschutz')}
				</a>
			{/if}
		</div>
	</footer>
{/if}

<ToastContainer />
