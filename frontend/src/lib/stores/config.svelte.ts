import { API_URL } from '$lib/config';

class ConfigStore {
	allowRegistration = $state(false);
	impressumUrl = $state('');
	datenschutzUrl = $state('');
	telegramBotUsername = $state<string | null>(null);
	loaded = $state(false);

	async load() {
		try {
			const res = await fetch(`${API_URL}/config`);
			const data = await res.json();
			this.allowRegistration = data.allow_registration ?? false;
			this.impressumUrl = data.impressum_url ?? '';
			this.datenschutzUrl = data.datenschutz_url ?? '';
			this.telegramBotUsername = data.telegram_bot_username || null;
		} catch {
			this.allowRegistration = false;
		} finally {
			this.loaded = true;
		}
	}
}

export const appConfig = new ConfigStore();