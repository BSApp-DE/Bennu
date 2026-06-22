import { APIError } from '$lib/api/client';

export type ToastType = 'success' | 'danger' | 'warning' | 'info';

export interface Toast {
	id: number;
	type: ToastType;
	message: string;
}

let _toasts = $state<Toast[]>([]);
let _nextId = 0;

export const toasts = {
	get list() {
		return _toasts;
	},

	add(type: ToastType, message: string, durationMs = 10_000) {
		const id = ++_nextId;
		_toasts = [..._toasts, { id, type, message }];
		setTimeout(() => this.dismiss(id), durationMs);
	},

	dismiss(id: number) {
		_toasts = _toasts.filter((t) => t.id !== id);
	},

	success(message: string) {
		this.add('success', message);
	},

	error(message: string) {
		this.add('danger', message);
	},

	warning(message: string) {
		this.add('warning', message);
	},

	info(message: string) {
		this.add('info', message);
	}
};

export function toastFromError(e: unknown): void {
	if (e instanceof APIError) {
		const data = e.data as Record<string, unknown> | null;
		const detail = data?.detail;
		if (typeof detail === 'string' && detail.trim().length > 0) {
			toasts.error(detail);
			return;
		}
		const fallback: Record<number, string> = {
			400: 'Ungültige Eingabe. Bitte prüfe deine Angaben.',
			401: 'Du bist nicht eingeloggt.',
			403: 'Du hast keine Berechtigung für diese Aktion.',
			404: 'Der angeforderte Datensatz wurde nicht gefunden.',
			409: 'Konflikt: Der Datensatz existiert bereits oder kann nicht geändert werden.',
			422: 'Die Eingabe konnte nicht verarbeitet werden. Bitte prüfe alle Felder.',
			429: 'Zu viele Versuche. Bitte warte einen Moment.',
			500: 'Serverfehler. Bitte versuche es später erneut.'
		};
		toasts.error(fallback[e.status] ?? `Fehler ${e.status}. Bitte versuche es erneut.`);
		return;
	}
	if (e instanceof Error) {
		toasts.error(e.message);
		return;
	}
	toasts.error('Ein unbekannter Fehler ist aufgetreten.');
}
