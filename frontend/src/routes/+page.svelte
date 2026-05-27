<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { auth } from '$lib/stores/auth.svelte';
	import { Container } from '@sveltestrap/sveltestrap';

	const LS_LIGA = 'tabelle_liga_id';

	let ready = $state(false);

	onMount(() => {
		const storedLiga = localStorage.getItem(LS_LIGA);
		if (storedLiga) {
			goto(`/ligen/${storedLiga}`, { replaceState: true });
		} else {
			ready = true;
		}
	});
</script>

{#if ready}
	<div class="home-page">
		<Container class="text-center">
			{#if auth.isAuthenticated}
				<h1 class="display-5 mb-2">
					{$_('home.welcome_user', { values: { username: auth.user?.username } })}
				</h1>
				<p class="lead text-muted">{$_('home.logged_in')}</p>
			{:else}
				<h1 class="display-5 mb-2">{$_('home.welcome')}</h1>
				<p class="lead text-muted">
					{$_('home.login_hint_1')}
					<a href="/login" class="text-decoration-none fw-semibold">{$_('nav.login')}</a>
					{$_('home.login_hint_2')}
				</p>
				<a href="/ligen" class="btn btn-primary mt-3">{$_('nav.ligen')}</a>
			{/if}
		</Container>
	</div>
{/if}

<style>
	.home-page {
		display: flex;
		align-items: center;
		min-height: calc(100vh - 56px);
		background: #f8fafc;
	}
</style>
