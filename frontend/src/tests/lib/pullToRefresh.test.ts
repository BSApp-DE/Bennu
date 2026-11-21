import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { attachPullToRefresh, isStandalone } from '$lib/utils/pullToRefresh';

function touch(type: string, y: number, target: EventTarget = window, count = 1) {
	const e = new Event(type, { bubbles: true });
	Object.defineProperty(e, 'touches', {
		value: type === 'touchend' ? [] : Array.from({ length: count }, () => ({ clientY: y }))
	});
	target.dispatchEvent(e);
}

describe('attachPullToRefresh', () => {
	let onProgress: ReturnType<typeof vi.fn<(distance: number, ready: boolean) => void>>;
	let onRefresh: ReturnType<typeof vi.fn<() => void>>;
	let enabled = true;
	let detach: () => void;

	beforeEach(() => {
		onProgress = vi.fn();
		onRefresh = vi.fn();
		enabled = true;
		Object.defineProperty(window, 'scrollY', { value: 0, configurable: true });
		detach = attachPullToRefresh({ onProgress, onRefresh, enabled: () => enabled });
	});
	afterEach(() => detach());

	it('lädt neu, wenn weit genug gezogen und losgelassen wird', () => {
		touch('touchstart', 100);
		touch('touchmove', 220);
		expect(onProgress).toHaveBeenLastCalledWith(expect.any(Number), true);
		touch('touchend', 220);
		expect(onRefresh).toHaveBeenCalledTimes(1);
	});

	it('lädt nicht neu bei zu kurzem Zug', () => {
		touch('touchstart', 100);
		touch('touchmove', 130);
		touch('touchend', 130);
		expect(onRefresh).not.toHaveBeenCalled();
		expect(onProgress).toHaveBeenLastCalledWith(0, false);
	});

	it('ignoriert Zug nach oben und mehrere Finger', () => {
		touch('touchstart', 200);
		touch('touchmove', 100);
		touch('touchend', 100);
		touch('touchstart', 100, window, 2);
		touch('touchmove', 300, window, 2);
		touch('touchend', 300);
		expect(onRefresh).not.toHaveBeenCalled();
	});

	it('ist nur aktiv, wenn enabled() wahr ist (nicht im normalen Browser)', () => {
		enabled = false;
		touch('touchstart', 100);
		touch('touchmove', 300);
		touch('touchend', 300);
		expect(onRefresh).not.toHaveBeenCalled();
		expect(onProgress).not.toHaveBeenCalled();
	});

	it('startet nicht, wenn die Seite nicht ganz oben steht', () => {
		Object.defineProperty(window, 'scrollY', { value: 50, configurable: true });
		touch('touchstart', 100);
		touch('touchmove', 300);
		touch('touchend', 300);
		expect(onRefresh).not.toHaveBeenCalled();
	});

	it('bricht ab, wenn während des Zugs gescrollt wird', () => {
		touch('touchstart', 100);
		Object.defineProperty(window, 'scrollY', { value: 10, configurable: true });
		touch('touchmove', 300);
		touch('touchend', 300);
		expect(onRefresh).not.toHaveBeenCalled();
	});

	it('ignoriert Zug in einem bereits gescrollten Container', () => {
		const box = document.createElement('div');
		box.style.overflowY = 'auto';
		Object.defineProperty(box, 'scrollHeight', { value: 500 });
		Object.defineProperty(box, 'clientHeight', { value: 100 });
		box.scrollTop = 30;
		document.body.appendChild(box);
		touch('touchstart', 100, box);
		touch('touchmove', 300);
		touch('touchend', 300);
		expect(onRefresh).not.toHaveBeenCalled();
		box.remove();
	});
});

describe('isStandalone', () => {
	const original = window.matchMedia;
	afterEach(() => {
		window.matchMedia = original;
		Object.defineProperty(window.navigator, 'standalone', { value: undefined, configurable: true });
	});

	it('erkennt iOS navigator.standalone', () => {
		Object.defineProperty(window.navigator, 'standalone', { value: true, configurable: true });
		expect(isStandalone()).toBe(true);
	});

	it('erkennt display-mode: standalone', () => {
		window.matchMedia = vi.fn(() => ({ matches: true })) as unknown as typeof window.matchMedia;
		expect(isStandalone()).toBe(true);
	});

	it('ist im normalen Browser falsch', () => {
		window.matchMedia = vi.fn(() => ({ matches: false })) as unknown as typeof window.matchMedia;
		expect(isStandalone()).toBe(false);
	});
});
