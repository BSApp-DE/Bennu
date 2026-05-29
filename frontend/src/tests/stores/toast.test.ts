import { describe, it, expect, beforeEach, vi, afterEach } from 'vitest';
import { toasts, toastFromError } from '$lib/stores/toast.svelte';
import { APIError } from '$lib/api/client';

describe('Toast Store', () => {
	beforeEach(() => {
		// Clear all toasts
		[...toasts.list].forEach((t) => toasts.dismiss(t.id));
		vi.useFakeTimers();
	});

	afterEach(() => {
		vi.useRealTimers();
	});

	it('starts with an empty list', () => {
		expect(toasts.list).toHaveLength(0);
	});

	it('adds a success toast', () => {
		toasts.success('Gespeichert');
		expect(toasts.list).toHaveLength(1);
		expect(toasts.list[0]).toMatchObject({ type: 'success', message: 'Gespeichert' });
	});

	it('adds an error toast', () => {
		toasts.error('Fehler');
		expect(toasts.list).toHaveLength(1);
		expect(toasts.list[0]).toMatchObject({ type: 'danger', message: 'Fehler' });
	});

	it('adds a warning toast', () => {
		toasts.warning('Achtung');
		expect(toasts.list[0]).toMatchObject({ type: 'warning', message: 'Achtung' });
	});

	it('dismisses a toast by id', () => {
		toasts.success('Test');
		const id = toasts.list[0].id;
		toasts.dismiss(id);
		expect(toasts.list).toHaveLength(0);
	});

	it('auto-dismisses after duration', () => {
		toasts.add('info', 'Auto', 1000);
		expect(toasts.list).toHaveLength(1);
		vi.advanceTimersByTime(1001);
		expect(toasts.list).toHaveLength(0);
	});

	it('does not auto-dismiss before duration', () => {
		toasts.add('info', 'Still here', 5000);
		vi.advanceTimersByTime(3000);
		expect(toasts.list).toHaveLength(1);
	});
});

describe('toastFromError', () => {
	beforeEach(() => {
		[...toasts.list].forEach((t) => toasts.dismiss(t.id));
	});

	it('shows APIError detail message', () => {
		const err = new APIError(400, { detail: 'Ungültige Eingabe' });
		toastFromError(err);
		expect(toasts.list[0]).toMatchObject({ type: 'danger', message: 'Ungültige Eingabe' });
	});

	it('shows fallback message for 403 APIError without detail', () => {
		const err = new APIError(403, {});
		toastFromError(err);
		expect(toasts.list[0].message).toContain('Berechtigung');
	});

	it('shows fallback message for 404 APIError', () => {
		const err = new APIError(404, {});
		toastFromError(err);
		expect(toasts.list[0].message).toContain('gefunden');
	});

	it('shows Error.message for regular Error', () => {
		toastFromError(new Error('Verbindungsfehler'));
		expect(toasts.list[0]).toMatchObject({ type: 'danger', message: 'Verbindungsfehler' });
	});

	it('shows generic message for unknown error', () => {
		toastFromError('something went wrong');
		expect(toasts.list[0]).toMatchObject({ type: 'danger' });
	});
});
