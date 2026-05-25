import { einstellungenApi } from '$lib/api/einstellungen';

class EinstellungenStore {
	aktuellesSportjahr = $state<number>(new Date().getFullYear());
	loaded = $state(false);

	async load(token: string) {
		try {
			const s = await einstellungenApi.get(token);
			this.aktuellesSportjahr = s.aktuelles_sportjahr;
		} catch {
			// Fallback auf Kalenderjahr — Store bleibt nutzbar
		} finally {
			this.loaded = true;
		}
	}
}

export const einstellungen = new EinstellungenStore();
