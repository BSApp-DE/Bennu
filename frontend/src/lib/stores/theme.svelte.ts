import { browser } from '$app/environment';

// Issue #108 — Hell/Dunkel/System. Der Default ist `system` (prefers-color-scheme); die Auswahl
// bleibt im Browser (localStorage) erhalten. Das Inline-Skript in app.html setzt `data-bs-theme`
// vor der Hydration (kein Aufblitzen), dieser Store übernimmt danach: Umschalten und Live-Folgen
// des Betriebssystem-Themes im Modus `system`.

export type ThemeMode = 'light' | 'dark' | 'system';
export type ResolvedTheme = 'light' | 'dark';

export const THEME_STORAGE_KEY = 'theme';
const MODES: readonly ThemeMode[] = ['light', 'dark', 'system'];
const DARK_QUERY = '(prefers-color-scheme: dark)';

function isMode(value: unknown): value is ThemeMode {
	return typeof value === 'string' && (MODES as readonly string[]).includes(value);
}

// localStorage kann fehlen oder werfen (Private Window, blockierte Site-Daten) — dann gilt `system`.
function readStoredMode(): ThemeMode {
	try {
		const stored = localStorage.getItem(THEME_STORAGE_KEY);
		return isMode(stored) ? stored : 'system';
	} catch {
		return 'system';
	}
}

class ThemeStore {
	mode = $state<ThemeMode>('system');
	private systemDark = $state(false);
	resolved = $derived<ResolvedTheme>(
		this.mode === 'system' ? (this.systemDark ? 'dark' : 'light') : this.mode
	);

	private mediaQuery: MediaQueryList | null = null;
	private onSystemChange = (e: MediaQueryListEvent) => {
		this.systemDark = e.matches;
		this.apply();
	};

	/** Liest die gespeicherte Auswahl, wendet sie an und folgt dem System-Theme. Idempotent. */
	init() {
		if (!browser) return;
		this.mediaQuery?.removeEventListener('change', this.onSystemChange);
		this.mediaQuery =
			typeof window.matchMedia === 'function' ? window.matchMedia(DARK_QUERY) : null;
		this.systemDark = this.mediaQuery?.matches ?? false;
		this.mediaQuery?.addEventListener('change', this.onSystemChange);
		this.mode = readStoredMode();
		this.apply();
	}

	setMode(mode: ThemeMode) {
		if (!isMode(mode)) return;
		this.mode = mode;
		try {
			localStorage.setItem(THEME_STORAGE_KEY, mode);
		} catch {
			// Auswahl gilt dann nur für diese Sitzung — kein Fehler für den Nutzer.
		}
		this.apply();
	}

	private apply() {
		if (!browser) return;
		document.documentElement.dataset.bsTheme = this.resolved;
	}
}

export const theme = new ThemeStore();
