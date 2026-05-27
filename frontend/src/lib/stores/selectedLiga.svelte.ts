import { publicApi } from '$lib/api/public';

const LS_KEY = 'tabelle_liga_id';

class SelectedLigaStore {
	id = $state<number | null>(null);
	name = $state<string | null>(null);

	async init() {
		const stored = localStorage.getItem(LS_KEY);
		if (!stored) return;
		const ligaId = Number(stored);
		this.id = ligaId;
		try {
			const liga = await publicApi.getLiga(ligaId);
			this.name = liga.name;
		} catch {
			this.clear();
		}
	}

	set(id: number, name: string) {
		this.id = id;
		this.name = name;
		localStorage.setItem(LS_KEY, String(id));
	}

	clear() {
		this.id = null;
		this.name = null;
		localStorage.removeItem(LS_KEY);
	}
}

export const selectedLiga = new SelectedLigaStore();
