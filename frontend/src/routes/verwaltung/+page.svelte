<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { goto } from '$app/navigation';
	import { auth } from '$lib/stores/auth.svelte';
	import { Container, Card, CardBody, Icon } from '@sveltestrap/sveltestrap';

	const canSeeRegionen = $derived(!!(auth.user?.is_staff || auth.hasGroup('Ligaleiter')));
	const canSeeVereine = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('vereinsverwaltung.view_verein'))
	);
	const canSeeMitglieder = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('vereinsverwaltung.view_vereinsmitglied'))
	);
	// Positiver Check auf die Rollen, die diese Kachel tatsächlich brauchen (Sportleiter,
	// Ligaleiter, Admin) — statt eines negativen Ausrichter-Ausschlusses. Issue #33 wollte
	// reine Ausrichter ausschließen (die zwar wettkampf.view_mannschaft besitzen, die
	// Verwaltungsseite aber nicht brauchen); der ursprüngliche `!hasGroup('Ausrichter')`-Ansatz
	// schloss dabei fälschlich auch Doppelrollen-Nutzer (Sportleiter + Ausrichter) mit aus
	// (Issue #61).
	const canSeeMannschaften = $derived(
		!!(
			auth.user?.is_staff ||
			auth.hasPermission('vereinsverwaltung.manage_own_verein') || // Sportleiter
			auth.hasPermission('wettkampf.change_liga') // Ligaleiter
		)
	);
	const canSeeBenutzer = $derived(
		!!(
			auth.user?.is_staff ||
			auth.hasPermission('auth.view_user') ||
			auth.hasPermission('auth.view_group')
		)
	);
	const canSeeLigen = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('wettkampf.change_liga'))
	);
	const canSeeVeranstaltungen = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('wettkampf.change_liga'))
	);
	// Liga-Berichte (Issue #151): Admin und Ligaleiter (positiver Check, Admin hat alle Rechte).
	const canSeeBerichte = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('wettkampf.change_liga'))
	);
	// Verwaltungs-Kachel ist für Vorlagen-Verwaltung (Anlegen/Bearbeiten/Löschen) gedacht, nicht
	// für das reine Drucken (läuft unabhängig über DruckModal auf Verein-/Durchführungsseiten
	// mit view_druckvorlage) — daher change_druckvorlage statt view_druckvorlage, sonst sähen
	// Sportleiter/Ausrichter (nur view_druckvorlage) die Kachel, obwohl sie dort nichts
	// verwalten dürfen.
	const canSeeDruckvorlagen = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('wettkampf.change_druckvorlage'))
	);

	const isAdmin = $derived(!!auth.user?.is_staff);

	const canAccessAny = $derived(
		canSeeRegionen ||
			canSeeVereine ||
			canSeeMitglieder ||
			canSeeMannschaften ||
			canSeeBenutzer ||
			canSeeLigen ||
			canSeeVeranstaltungen ||
			canSeeBerichte ||
			canSeeDruckvorlagen ||
			isAdmin
	);

	$effect(() => {
		if (auth.initialized && !canAccessAny) goto('/');
	});

	interface Tile {
		title: string;
		desc: string;
		icon: string;
		href: string;
		visible: boolean;
	}

	interface Group {
		label: string;
		/** Bootstrap color token: success | primary | warning */
		color: string;
		tiles: Tile[];
	}

	const groups = $derived(
		(
			[
				{
					label: $_('verwaltung.group_vereinsverwaltung'),
					color: 'success',
					tiles: [
						{
							title: $_('verwaltung.regionen_title'),
							desc: $_('verwaltung.regionen_desc'),
							icon: 'geo-alt',
							href: '/verwaltung/regionen',
							visible: canSeeRegionen
						},
						{
							title: $_('verwaltung.vereine_title'),
							desc: $_('verwaltung.vereine_desc'),
							icon: 'building',
							href: '/verwaltung/vereine',
							visible: canSeeVereine
						},
						{
							title: $_('verwaltung.mitglieder_title'),
							desc: $_('verwaltung.mitglieder_desc'),
							icon: 'people',
							href: '/verwaltung/mitglieder',
							visible: canSeeMitglieder
						},
						{
							title: $_('verwaltung.mannschaften_title'),
							desc: $_('verwaltung.mannschaften_desc'),
							icon: 'people-fill',
							href: '/verwaltung/mannschaften',
							visible: canSeeMannschaften
						}
					]
				},
				{
					label: $_('verwaltung.group_wettkampf'),
					color: 'primary',
					tiles: [
						{
							title: $_('verwaltung.ligen_title'),
							desc: $_('verwaltung.ligen_desc'),
							icon: 'trophy',
							href: '/verwaltung/ligen',
							visible: canSeeLigen
						},
						{
							title: $_('verwaltung.veranstaltungen_title'),
							desc: $_('verwaltung.veranstaltungen_desc'),
							icon: 'calendar-event',
							href: '/verwaltung/veranstaltungen',
							visible: canSeeVeranstaltungen
						},
						{
							title: $_('verwaltung.berichte_title'),
							desc: $_('verwaltung.berichte_desc'),
							icon: 'journal-text',
							href: '/verwaltung/berichte',
							visible: canSeeBerichte
						},
						{
							title: $_('verwaltung.druckvorlagen_title'),
							desc: $_('verwaltung.druckvorlagen_desc'),
							icon: 'file-earmark-pdf',
							href: '/verwaltung/druckvorlagen',
							visible: canSeeDruckvorlagen
						}
					]
				},
				{
					label: $_('verwaltung.group_benutzerverwaltung'),
					color: 'warning',
					tiles: [
						{
							title: $_('verwaltung.benutzer_title'),
							desc: $_('verwaltung.benutzer_desc'),
							icon: 'shield-lock',
							href: '/verwaltung/benutzer',
							visible: canSeeBenutzer
						}
					]
				},
				{
					label: $_('verwaltung.group_system'),
					color: 'secondary',
					tiles: [
						{
							title: $_('verwaltung.einstellungen_title'),
							desc: $_('verwaltung.einstellungen_desc'),
							icon: 'gear-wide-connected',
							href: '/verwaltung/einstellungen',
							visible: isAdmin
						},
						{
							title: $_('homepage.admin_title'),
							desc: $_('homepage.admin_subtitle'),
							icon: 'house-gear',
							href: '/verwaltung/homepage',
							visible: isAdmin
						},
						{
							title: $_('verwaltung.news_title'),
							desc: $_('verwaltung.news_desc'),
							icon: 'newspaper',
							href: '/verwaltung/news',
							visible: isAdmin
						},
						{
							title: $_('verwaltung.about_title'),
							desc: $_('verwaltung.about_desc'),
							icon: 'clock-history',
							href: '/verwaltung/about',
							visible: isAdmin
						}
					]
				}
			] as Group[]
		)
			// Gruppen ohne sichtbare Kacheln ausblenden
			.filter((g) => g.tiles.some((t) => t.visible))
			.map((g) => ({ ...g, tiles: g.tiles.filter((t) => t.visible) }))
	);
</script>

<Container xl class="py-4">
	<div class="mb-5">
		<h1 class="h3 mb-1">{$_('verwaltung.title')}</h1>
		<p class="text-muted mb-0">{$_('verwaltung.subtitle')}</p>
	</div>

	{#each groups as group, i (group.label)}
		<!-- Abstand zwischen Gruppen, nicht vor der ersten -->
		<div class={i > 0 ? 'mt-5' : ''}>
			<!-- Gruppenüberschrift mit farbiger linker Linie -->
			<div class="d-flex align-items-center gap-3 mb-3">
				<span
					class="group-label border-start border-3 border-{group.color} ps-2 fw-semibold text-{group.color} text-uppercase small"
				>
					{group.label}
				</span>
				<hr class="flex-grow-1 my-0 opacity-25" />
			</div>

			<div class="row g-3">
				{#each group.tiles as tile (tile.href)}
					<div class="col-sm-6 col-lg-4">
						<a href={tile.href} class="text-decoration-none">
							<Card class="h-100 shadow-sm border-0 verwaltung-card">
								<CardBody class="d-flex align-items-start gap-3 p-4">
									<div
										class="verwaltung-icon rounded-3 p-3 bg-{group.color} bg-opacity-10 text-{group.color} flex-shrink-0"
									>
										<Icon name={tile.icon} style="font-size:1.5rem" />
									</div>
									<div>
										<h5 class="mb-1">{tile.title}</h5>
										<p class="text-muted small mb-0">{tile.desc}</p>
									</div>
								</CardBody>
							</Card>
						</a>
					</div>
				{/each}
			</div>
		</div>
	{/each}
</Container>

<style>
	:global(.verwaltung-card) {
		transition:
			box-shadow 0.15s ease,
			transform 0.15s ease;
	}
	:global(.verwaltung-card:hover) {
		box-shadow: 0 0.5rem 1rem rgba(0, 0, 0, 0.1) !important;
		transform: translateY(-2px);
	}
</style>
