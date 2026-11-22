/**
 * Pull-to-Refresh für die installierte App (iOS-Homescreen-App hat weder Reload-Button noch
 * die Browser-Geste). Nur im Standalone-Modus aktiv, nur wenn die Seite ganz oben steht und der
 * Zug nicht in einem selbst scrollenden Bereich beginnt.
 */

export const PULL_THRESHOLD = 80; // Zugweg in px, ab dem losgelassen neu lädt
const MAX_PULL = 140;
const RESISTANCE = 0.5; // Finger-Weg → angezeigter Weg

export function isStandalone(): boolean {
	if (typeof window === 'undefined') return false;
	const nav = window.navigator as Navigator & { standalone?: boolean };
	return (
		nav.standalone === true ||
		(typeof window.matchMedia === 'function' &&
			window.matchMedia('(display-mode: standalone)').matches)
	);
}

// Liegt das Ziel in einem eigenen, bereits gescrollten Bereich (Modal, Baumliste, Tabelle …)?
function insideScrolledContainer(target: EventTarget | null): boolean {
	let el = target instanceof Element ? target : null;
	while (el && el !== document.body && el !== document.documentElement) {
		const style = getComputedStyle(el);
		const scrollable = /(auto|scroll)/.test(style.overflowY) && el.scrollHeight > el.clientHeight;
		if (scrollable && el.scrollTop > 0) return true;
		el = el.parentElement;
	}
	return false;
}

export interface PullOptions {
	onProgress: (distance: number, ready: boolean) => void;
	onRefresh: () => void;
	enabled?: () => boolean;
}

/** Hängt die Touch-Listener an `window`; gibt die Aufräum-Funktion zurück. */
export function attachPullToRefresh(options: PullOptions): () => void {
	const enabled = options.enabled ?? isStandalone;
	let startY: number | null = null;
	let distance = 0;

	function reset() {
		startY = null;
		if (distance !== 0) options.onProgress(0, false);
		distance = 0;
	}

	function onStart(e: TouchEvent) {
		if (!enabled() || e.touches.length !== 1) return;
		if (window.scrollY > 0 || insideScrolledContainer(e.target)) return;
		startY = e.touches[0].clientY;
	}

	function onMove(e: TouchEvent) {
		if (startY === null) return;
		if (window.scrollY > 0 || e.touches.length !== 1) return reset();
		const delta = e.touches[0].clientY - startY;
		if (delta <= 0) return reset();
		distance = Math.min(delta * RESISTANCE, MAX_PULL);
		options.onProgress(distance, delta >= PULL_THRESHOLD);
	}

	function onEnd() {
		if (startY === null) return;
		const ready = distance >= PULL_THRESHOLD * RESISTANCE;
		const wasPulling = distance > 0;
		reset();
		if (wasPulling && ready) options.onRefresh();
	}

	window.addEventListener('touchstart', onStart, { passive: true });
	window.addEventListener('touchmove', onMove, { passive: true });
	window.addEventListener('touchend', onEnd, { passive: true });
	window.addEventListener('touchcancel', reset, { passive: true });
	return () => {
		window.removeEventListener('touchstart', onStart);
		window.removeEventListener('touchmove', onMove);
		window.removeEventListener('touchend', onEnd);
		window.removeEventListener('touchcancel', reset);
	};
}
