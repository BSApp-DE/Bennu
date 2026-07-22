<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { publicApi, type VereinSchuetzenSchnittResponse } from '$lib/api/public';
	import { Spinner, Icon } from '@sveltestrap/sveltestrap';
	import { toastFromError } from '$lib/stores/toast.svelte';

	interface Props {
		vereinId: number;
	}
	let { vereinId }: Props = $props();

	let data = $state<VereinSchuetzenSchnittResponse | null>(null);
	let loading = $state(true);

	onMount(async () => {
		loading = true;
		try {
			data = await publicApi.getVereinSchuetzenSchnitt(vereinId);
		} catch (e) {
			toastFromError(e);
		} finally {
			loading = false;
		}
	});

	function fmt(schnitte: Record<string, number>, sj: number): string {
		const v = schnitte[String(sj)];
		return v !== undefined ? v.toFixed(2) : '–';
	}

	function gesamt(schnitte: Record<string, number>): string {
		const vals = Object.values(schnitte);
		if (!vals.length) return '–';
		const avg = vals.reduce((a, b) => a + b, 0) / vals.length;
		return avg.toFixed(2);
	}
</script>

{#if loading}
	<div class="text-center py-5"><Spinner /></div>
{:else if !data || data.schuetzen.length === 0}
	<p class="text-muted text-center py-4">{$_('verein.keine_schuetzen')}</p>
{:else}
	<div class="card">
		<div class="card-header fw-semibold">
			<Icon name="person-lines-fill" class="me-1" />{$_('verein.tab_schuetzen')}
		</div>
		<div class="card-body p-0">
			<div class="table-responsive">
				<table class="table table-striped table-hover mb-0">
					<thead>
						<tr>
							<th>{$_('verein.col_name')}</th>
							{#each data.sportjahre as sj (sj)}
								<th class="text-center">{sj}/{sj + 1}</th>
							{/each}
							<th class="text-center fw-bold">{$_('verein.col_gesamt')}</th>
						</tr>
					</thead>
					<tbody>
						{#each data.schuetzen as s (`${s.vereinsmitglied_id}-${s.disziplin_name}`)}
							<tr>
								<td class="fw-semibold">
									<a
										href="/schuetzen/{s.vereinsmitglied_id}"
										class="text-decoration-none text-body"
									>
										{s.name}
									</a>
									<span class="badge bg-secondary ms-1">{s.disziplin_name}</span>
								</td>
								{#each data.sportjahre as sj (sj)}
									<td class="text-center">{fmt(s.schnitte, sj)}</td>
								{/each}
								<td class="text-center fw-bold">{gesamt(s.schnitte)}</td>
							</tr>
						{/each}
					</tbody>
				</table>
			</div>
		</div>
	</div>
	<p class="text-muted small mt-2 mb-0">{$_('verein.schuetzen_hinweis')}</p>
{/if}
