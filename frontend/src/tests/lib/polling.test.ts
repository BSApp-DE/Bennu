import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { startPolling } from '$lib/utils/polling';

function setVisibility(state: 'visible' | 'hidden') {
	Object.defineProperty(document, 'visibilityState', { value: state, configurable: true });
	document.dispatchEvent(new Event('visibilitychange'));
}

describe('startPolling', () => {
	beforeEach(() => {
		vi.useFakeTimers();
		Object.defineProperty(document, 'visibilityState', { value: 'visible', configurable: true });
	});
	afterEach(() => vi.useRealTimers());

	it('polls every interval, pauses in a hidden tab and refreshes when visible again', async () => {
		const load = vi.fn().mockResolvedValue(true);
		const stop = startPolling(load, 30_000);
		await vi.advanceTimersByTimeAsync(30_000);
		expect(load).toHaveBeenCalledTimes(1);
		setVisibility('hidden');
		await vi.advanceTimersByTimeAsync(120_000);
		expect(load).toHaveBeenCalledTimes(1);
		setVisibility('visible');
		await vi.advanceTimersByTimeAsync(0);
		expect(load).toHaveBeenCalledTimes(2);
		stop();
	});

	it('stops when load returns false', async () => {
		const load = vi.fn().mockResolvedValue(false);
		startPolling(load, 30_000);
		await vi.advanceTimersByTimeAsync(30_000);
		await vi.advanceTimersByTimeAsync(120_000);
		expect(load).toHaveBeenCalledTimes(1);
	});

	it('never overlaps requests', async () => {
		let resolve!: (v: boolean) => void;
		const load = vi.fn().mockReturnValue(new Promise<boolean>((r) => (resolve = r)));
		const stop = startPolling(load, 30_000);
		await vi.advanceTimersByTimeAsync(30_000);
		setVisibility('hidden');
		setVisibility('visible');
		await vi.advanceTimersByTimeAsync(60_000);
		expect(load).toHaveBeenCalledTimes(1);
		resolve(true);
		stop();
	});

	it('keeps polling after a failing load and stops on destroy', async () => {
		const load = vi.fn().mockRejectedValue(new Error('down'));
		const stop = startPolling(load, 30_000);
		await vi.advanceTimersByTimeAsync(60_000);
		expect(load).toHaveBeenCalledTimes(2);
		stop();
		await vi.advanceTimersByTimeAsync(120_000);
		expect(load).toHaveBeenCalledTimes(2);
	});
});
