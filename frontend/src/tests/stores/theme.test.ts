import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { theme, THEME_STORAGE_KEY } from '$lib/stores/theme.svelte';

// Issue #108 — Theme-Store: Persistenz, System-Auflösung, Live-Wechsel, ungültige Werte.

type Listener = (e: MediaQueryListEvent) => void;

function mockMatchMedia(initialDark: boolean) {
	const listeners = new Set<Listener>();
	const mql = {
		matches: initialDark,
		addEventListener: vi.fn((_: string, l: Listener) => listeners.add(l)),
		removeEventListener: vi.fn((_: string, l: Listener) => listeners.delete(l))
	};
	window.matchMedia = vi.fn(() => mql as unknown as MediaQueryList);
	return {
		mql,
		listeners,
		emit(matches: boolean) {
			mql.matches = matches;
			listeners.forEach((l) => l({ matches } as MediaQueryListEvent));
		}
	};
}

const attr = () => document.documentElement.dataset.bsTheme;

describe('theme store', () => {
	const originalMatchMedia = window.matchMedia;

	beforeEach(() => {
		localStorage.clear();
		delete document.documentElement.dataset.bsTheme;
	});
	afterEach(() => {
		window.matchMedia = originalMatchMedia;
		vi.restoreAllMocks();
	});

	it('Default ist system und folgt einem hellen Betriebssystem', () => {
		mockMatchMedia(false);
		theme.init();
		expect(theme.mode).toBe('system');
		expect(theme.resolved).toBe('light');
		expect(attr()).toBe('light');
	});

	it('system löst bei dunklem Betriebssystem zu dark auf', () => {
		mockMatchMedia(true);
		theme.init();
		expect(theme.resolved).toBe('dark');
		expect(attr()).toBe('dark');
	});

	it('übernimmt eine gespeicherte Auswahl', () => {
		mockMatchMedia(false);
		localStorage.setItem(THEME_STORAGE_KEY, 'dark');
		theme.init();
		expect(theme.mode).toBe('dark');
		expect(attr()).toBe('dark');
	});

	it.each(['blau', '', 'DARK', '{"x":1}'])('ungültiger gespeicherter Wert %j → system', (wert) => {
		mockMatchMedia(true);
		localStorage.setItem(THEME_STORAGE_KEY, wert);
		theme.init();
		expect(theme.mode).toBe('system');
		expect(theme.resolved).toBe('dark');
	});

	it('setMode speichert die Auswahl und setzt data-bs-theme', () => {
		mockMatchMedia(false);
		theme.init();
		theme.setMode('dark');
		expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe('dark');
		expect(theme.resolved).toBe('dark');
		expect(attr()).toBe('dark');
		theme.setMode('light');
		expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe('light');
		expect(attr()).toBe('light');
	});

	it('setMode ignoriert ungültige Werte', () => {
		mockMatchMedia(false);
		theme.init();
		theme.setMode('light');
		theme.setMode('neon' as never);
		expect(theme.mode).toBe('light');
		expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe('light');
	});

	it('folgt im Modus system live dem Betriebssystem', () => {
		const media = mockMatchMedia(false);
		theme.init();
		expect(attr()).toBe('light');
		media.emit(true);
		expect(theme.resolved).toBe('dark');
		expect(attr()).toBe('dark');
		media.emit(false);
		expect(attr()).toBe('light');
	});

	it('ignoriert Betriebssystem-Wechsel bei fester Auswahl', () => {
		const media = mockMatchMedia(false);
		theme.init();
		theme.setMode('light');
		media.emit(true);
		expect(theme.resolved).toBe('light');
		expect(attr()).toBe('light');
	});

	it('ein erneutes init meldet den alten Listener ab (kein Leck)', () => {
		const media = mockMatchMedia(false);
		theme.init();
		theme.init();
		expect(media.listeners.size).toBe(1);
	});

	it('funktioniert, wenn localStorage wirft', () => {
		mockMatchMedia(true);
		vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
			throw new Error('blocked');
		});
		vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
			throw new Error('blocked');
		});
		expect(() => theme.init()).not.toThrow();
		expect(theme.mode).toBe('system');
		expect(() => theme.setMode('light')).not.toThrow();
		expect(theme.mode).toBe('light');
		expect(attr()).toBe('light');
	});

	it('funktioniert ohne matchMedia', () => {
		(window as { matchMedia?: unknown }).matchMedia = undefined;
		expect(() => theme.init()).not.toThrow();
		expect(theme.resolved).toBe('light');
	});
});
