import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { readable } from 'svelte/store';
import NachrichtDetailPage from '../../routes/nachrichten/[id]/+page.svelte';
import type { NachrichtDetail } from '$lib/api/nachrichten';

// Route-Param [id] überschreiben (globaler Mock liefert params: {})
vi.mock('$app/stores', () => ({
	page: readable({ params: { id: '1' } }),
	navigating: readable(null),
	updated: readable(false)
}));

const mockAuth = vi.hoisted(() => ({
	initialized: true,
	isAuthenticated: true,
	accessToken: 'token',
	user: { id: 1, is_staff: false, username: 'u', email: 'u@b.de', groups: [], permissions: [] }
}));

vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: { success: vi.fn(), error: vi.fn() },
	toastFromError: vi.fn()
}));
vi.mock('$lib/api/nachrichten', () => ({
	nachrichtenApi: {
		get: vi.fn(),
		markiereGelesen: vi.fn(),
		create: vi.fn()
	}
}));
// DOMPurify ist in happy-dom nicht verfügbar (bestehende Test-Konvention, siehe liga-detail.test.ts)
vi.mock('dompurify', () => ({
	default: { sanitize: (html: string) => html }
}));

import { nachrichtenApi } from '$lib/api/nachrichten';

function makeDetail(overrides: Partial<NachrichtDetail> = {}): NachrichtDetail {
	const wurzel = {
		id: 1,
		sender_id: 2,
		sender_username: 'ligaleiter',
		empfaenger_id: 1,
		empfaenger_username: 'u',
		betreff: 'Frage zur Anmeldung',
		text: '<p>Hallo, wie melde ich an?</p>',
		parent_id: null,
		broadcast_gruppe: null,
		gelesen_am: null,
		erstellt_am: '2026-01-01T10:00:00Z'
	};
	return {
		...wurzel,
		thread: [wurzel],
		broadcast_anzahl: 0,
		...overrides
	};
}

describe('Nachrichten Thread-Ansicht', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		(nachrichtenApi.get as ReturnType<typeof vi.fn>).mockResolvedValue(makeDetail());
		(nachrichtenApi.markiereGelesen as ReturnType<typeof vi.fn>).mockResolvedValue({
			...makeDetail(),
			gelesen_am: '2026-01-02T00:00:00Z'
		});
	});

	it('zeigt den Thread chronologisch', async () => {
		const antwort = {
			id: 2,
			sender_id: 1,
			sender_username: 'u',
			empfaenger_id: 2,
			empfaenger_username: 'ligaleiter',
			betreff: 'Re: Frage zur Anmeldung',
			text: '<p>So geht das.</p>',
			parent_id: 1,
			broadcast_gruppe: null,
			gelesen_am: null,
			erstellt_am: '2026-01-01T11:00:00Z'
		};
		const wurzel = makeDetail().thread[0];
		(nachrichtenApi.get as ReturnType<typeof vi.fn>).mockResolvedValue(
			makeDetail({ thread: [wurzel, antwort] })
		);
		render(NachrichtDetailPage);
		await waitFor(() => expect(screen.getByText('Hallo, wie melde ich an?')).toBeInTheDocument());
		expect(screen.getByText('Re: Frage zur Anmeldung')).toBeInTheDocument();
	});

	it('markiert eine ungelesene empfangene Nachricht automatisch als gelesen', async () => {
		render(NachrichtDetailPage);
		await waitFor(() => expect(nachrichtenApi.markiereGelesen).toHaveBeenCalledWith('token', 1));
	});

	it('markiert eine gesendete Nachricht nicht als gelesen', async () => {
		(nachrichtenApi.get as ReturnType<typeof vi.fn>).mockResolvedValue(
			makeDetail({ sender_id: 1, empfaenger_id: 2 })
		);
		render(NachrichtDetailPage);
		await waitFor(() => expect(screen.getByText('Hallo, wie melde ich an?')).toBeInTheDocument());
		expect(nachrichtenApi.markiereGelesen).not.toHaveBeenCalled();
	});

	it('zeigt den Broadcast-Hinweis bei broadcast_anzahl > 0', async () => {
		(nachrichtenApi.get as ReturnType<typeof vi.fn>).mockResolvedValue(
			makeDetail({ broadcast_anzahl: 3 })
		);
		render(NachrichtDetailPage);
		await waitFor(() => expect(screen.getByText(/3 weitere Empfänger/i)).toBeInTheDocument());
	});

	it('zeigt keinen Broadcast-Hinweis ohne broadcast_gruppe', async () => {
		render(NachrichtDetailPage);
		await waitFor(() => expect(screen.getByText('Hallo, wie melde ich an?')).toBeInTheDocument());
		expect(screen.queryByText(/weitere Empfänger/i)).not.toBeInTheDocument();
	});

	it('sendet eine Antwort an den jeweils anderen Thread-Teilnehmer', async () => {
		const user = userEvent.setup();
		(nachrichtenApi.create as ReturnType<typeof vi.fn>).mockResolvedValue(makeDetail());
		render(NachrichtDetailPage);
		await waitFor(() => expect(screen.getByText('Hallo, wie melde ich an?')).toBeInTheDocument());

		const editor = document.querySelector('.ProseMirror') as HTMLElement;
		editor.focus();
		await user.type(editor, 'Meine Antwort');

		await user.click(screen.getByRole('button', { name: /antwort senden/i }));

		await waitFor(() =>
			expect(nachrichtenApi.create).toHaveBeenCalledWith(
				'token',
				expect.objectContaining({ empfaenger_id: 2, parent_id: 1 })
			)
		);
	});
});
