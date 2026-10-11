import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import ZugangPage from '../../routes/zugang-anfragen/+page.svelte';

// Tests für Issue #96: öffentliche Zugangsanfrage für Ligaleiter.

const mockToasts = vi.hoisted(() => ({ error: vi.fn(), success: vi.fn(), fromError: vi.fn() }));
const mockCaptcha = vi.hoisted(() => ({
	solution: vi.fn(),
	refresh: vi.fn(),
	dispose: vi.fn(),
	start: vi.fn()
}));
const SOLUTION = vi.hoisted(() => ({
	salt: 'abc',
	difficulty: 8,
	issued_at: 1,
	expires_at: 2,
	signature: 'sig',
	nonce: '7'
}));
const mockApi = vi.hoisted(() => ({
	listLigen: vi.fn(),
	getZugangCaptcha: vi.fn(),
	sendeZugangAnfrage: vi.fn()
}));

vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: mockToasts,
	toastFromError: mockToasts.fromError
}));
vi.mock('$lib/api/public', () => ({ publicApi: mockApi }));
vi.mock('$lib/captcha', () => ({
	CaptchaUnsupportedError: class CaptchaUnsupportedError extends Error {},
	startCaptcha: (options?: unknown) => {
		mockCaptcha.start(options);
		return mockCaptcha;
	}
}));
// RichTextEditor (Tiptap) braucht echtes DOM-Editing — hier durch ein Textarea ersetzt
vi.mock('$lib/components/RichTextEditor.svelte', async () => ({
	default: (await import('./RichTextEditorStub.svelte')).default
}));

import { CaptchaUnsupportedError } from '$lib/captcha';

const LIGEN = [
	{
		id: 4,
		name: 'Bundesliga',
		disziplin_name: 'Recurve',
		region_name: 'Deutschland',
		uebergeordnete_liga_id: null,
		logo_url: null
	}
];

async function fillForm(user: ReturnType<typeof userEvent.setup>) {
	await user.type(screen.getByLabelText(/^name$/i), '  Erika Muster  ');
	await user.type(screen.getByLabelText(/^e-mail$/i), 'erika@example.org');
	await user.type(screen.getByLabelText(/^region$/i), 'Bayern');
	await user.type(screen.getByLabelText('Text'), '<p>Hallo</p>');
}

const submitButton = () => screen.getByRole('button', { name: /anfrage senden/i });

describe('Zugangsanfrage-Seite (Issue #96)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockApi.listLigen.mockResolvedValue(LIGEN);
		mockApi.sendeZugangAnfrage.mockResolvedValue(undefined);
		mockCaptcha.solution.mockResolvedValue(SOLUTION);
	});

	it('rendert alle Felder ohne Login', async () => {
		render(ZugangPage);
		expect(screen.getByRole('heading', { name: /zugang als ligaleiter anfragen/i })).toBeVisible();
		for (const label of [/^name$/i, /^e-mail$/i, /telefon/i, /^region$/i, /übergeordnete liga/i]) {
			expect(screen.getByLabelText(label)).toBeInTheDocument();
		}
		expect(screen.getByText('Nachricht')).toBeInTheDocument();
		await screen.findByRole('option', { name: /Bundesliga/ });
	});

	it('Dropdown hat die Standardoption „Keine übergeordnete Liga" und die Ligen', async () => {
		render(ZugangPage);
		const select = screen.getByLabelText(/übergeordnete liga/i) as HTMLSelectElement;
		expect(select.value).toBe('');
		expect(screen.getByRole('option', { name: 'Keine übergeordnete Liga' })).toBeInTheDocument();
		expect(
			await screen.findByRole('option', { name: 'Bundesliga (Deutschland)' })
		).toBeInTheDocument();
	});

	it('startet das Captcha mit dem eigenen Endpoint und beendet es beim Verlassen', async () => {
		const { unmount } = render(ZugangPage);
		await waitFor(() => expect(mockCaptcha.start).toHaveBeenCalledTimes(1));
		const options = mockCaptcha.start.mock.calls[0][0] as { fetchChallenge: () => unknown };
		options.fetchChallenge();
		expect(mockApi.getZugangCaptcha).toHaveBeenCalled();
		unmount();
		expect(mockCaptcha.dispose).toHaveBeenCalled();
	});

	it('enthält ein verstecktes, nicht fokussierbares Honeypot-Feld', () => {
		const { container } = render(ZugangPage);
		const input = container.querySelector('input[name="website"]') as HTMLInputElement;
		expect(input).toBeInTheDocument();
		expect(input).toHaveAttribute('tabindex', '-1');
		expect(input).toHaveAttribute('autocomplete', 'off');
		expect(input.closest('[aria-hidden="true"]')).not.toBeNull();
		expect(input.closest('.d-none')).toBeNull();
	});

	it('sperrt „Anfrage senden", bis alle Pflichtfelder gefüllt sind', async () => {
		const user = userEvent.setup();
		render(ZugangPage);
		expect(submitButton()).toBeDisabled();
		await user.type(screen.getByLabelText(/^name$/i), 'Erika');
		await user.type(screen.getByLabelText(/^e-mail$/i), 'e@x.de');
		await user.type(screen.getByLabelText(/^region$/i), 'Bayern');
		expect(submitButton()).toBeDisabled(); // Nachricht fehlt
		await user.type(screen.getByLabelText('Text'), '<p>x</p>');
		expect(submitButton()).toBeEnabled();
	});

	it('Telefon ist optional', async () => {
		const user = userEvent.setup();
		render(ZugangPage);
		await fillForm(user);
		await user.click(submitButton());
		await waitFor(() => expect(mockApi.sendeZugangAnfrage).toHaveBeenCalled());
		expect(mockApi.sendeZugangAnfrage.mock.calls[0][0].telefon).toBeNull();
	});

	it('sendet getrimmte Werte, Lösung und Honeypot und zeigt Erfolg + leert das Formular', async () => {
		const user = userEvent.setup();
		const { container } = render(ZugangPage);
		await screen.findByRole('option', { name: /Bundesliga/ });
		await fillForm(user);
		await user.type(screen.getByLabelText(/telefon/i), '+49 170 / 123-456');
		await user.selectOptions(screen.getByLabelText(/übergeordnete liga/i), '4');
		await user.click(submitButton());

		await waitFor(() => expect(mockApi.sendeZugangAnfrage).toHaveBeenCalledTimes(1));
		expect(mockApi.sendeZugangAnfrage).toHaveBeenCalledWith({
			name: 'Erika Muster',
			email: 'erika@example.org',
			telefon: '+49 170 / 123-456',
			region: 'Bayern',
			uebergeordnete_liga_id: 4,
			nachricht: '<p>Hallo</p>',
			captcha: SOLUTION,
			website: ''
		});
		expect(
			await screen.findByText(/deine anfrage wurde an die administratoren gesendet/i)
		).toBeVisible();
		expect((screen.getByLabelText(/^name$/i) as HTMLInputElement).value).toBe('');
		expect((screen.getByLabelText(/^region$/i) as HTMLInputElement).value).toBe('');
		expect((screen.getByLabelText('Text') as HTMLTextAreaElement).value).toBe('');
		expect(container.querySelector('.alert-success')).not.toBeNull();
		await waitFor(() => expect(mockCaptcha.refresh).toHaveBeenCalled());
	});

	it('übermittelt einen befüllten Honeypot-Wert (das Backend lehnt ab)', async () => {
		const user = userEvent.setup();
		const { container } = render(ZugangPage);
		await fillForm(user);
		await user.type(container.querySelector('input[name="website"]') as HTMLInputElement, 'spam');
		await user.click(submitButton());
		await waitFor(() => expect(mockApi.sendeZugangAnfrage).toHaveBeenCalled());
		expect(mockApi.sendeZugangAnfrage.mock.calls[0][0].website).toBe('spam');
	});

	it.each([
		['400', { status: 400 }],
		['404', { status: 404 }],
		['429', { status: 429 }]
	])('zeigt Backend-Fehler %s, kein Erfolg, Formular bleibt, neue Aufgabe', async (_n, err) => {
		mockApi.sendeZugangAnfrage.mockRejectedValue(err);
		const user = userEvent.setup();
		render(ZugangPage);
		await fillForm(user);
		await user.click(submitButton());
		await waitFor(() => expect(mockToasts.fromError).toHaveBeenCalledWith(err));
		expect(screen.queryByText(/deine anfrage wurde/i)).not.toBeInTheDocument();
		expect((screen.getByLabelText(/^region$/i) as HTMLInputElement).value).toBe('Bayern');
		expect(mockCaptcha.refresh).toHaveBeenCalled();
	});

	it('weist ein ungültiges Telefonformat clientseitig ab', async () => {
		const user = userEvent.setup();
		render(ZugangPage);
		await fillForm(user);
		await user.type(screen.getByLabelText(/telefon/i), 'abc');
		await user.click(submitButton());
		expect(mockToasts.error).toHaveBeenCalledWith(expect.stringMatching(/Telefonnummer/));
		expect(mockApi.sendeZugangAnfrage).not.toHaveBeenCalled();
	});

	it('weist zu lange Nachrichten clientseitig ab und zeigt den Zähler', async () => {
		const user = userEvent.setup();
		render(ZugangPage);
		await user.type(screen.getByLabelText(/^name$/i), 'E');
		await user.type(screen.getByLabelText(/^e-mail$/i), 'e@x.de');
		await user.type(screen.getByLabelText(/^region$/i), 'B');
		const editor = screen.getByLabelText('Text') as HTMLTextAreaElement;
		await user.click(editor);
		await user.paste('a'.repeat(2001));
		expect(screen.getByTestId('nachricht-zaehler')).toHaveTextContent('2001 / 2000');
		await user.click(submitButton());
		expect(mockToasts.error).toHaveBeenCalledWith(expect.stringMatching(/2000 Zeichen/));
		expect(mockApi.sendeZugangAnfrage).not.toHaveBeenCalled();
	});

	it('Tags zählen nicht zur Nachrichtenlänge', async () => {
		const user = userEvent.setup();
		render(ZugangPage);
		await user.click(screen.getByLabelText('Text'));
		await user.paste('<p><strong>abc</strong></p>');
		expect(screen.getByTestId('nachricht-zaehler')).toHaveTextContent('3 / 2000');
	});

	it('zeigt Hinweis und sendet nichts, wenn die Sicherheitsprüfung nicht unterstützt wird', async () => {
		mockCaptcha.solution.mockRejectedValue(new CaptchaUnsupportedError());
		const user = userEvent.setup();
		render(ZugangPage);
		await fillForm(user);
		await user.click(submitButton());
		await waitFor(() =>
			expect(mockToasts.error).toHaveBeenCalledWith(expect.stringMatching(/aktuellen Browser/))
		);
		expect(mockApi.sendeZugangAnfrage).not.toHaveBeenCalled();
	});

	it('zeigt einen allgemeinen Fehler, wenn die Sicherheitsprüfung scheitert', async () => {
		mockCaptcha.solution.mockRejectedValue(new Error('boom'));
		const user = userEvent.setup();
		render(ZugangPage);
		await fillForm(user);
		await user.click(submitButton());
		await waitFor(() =>
			expect(mockToasts.error).toHaveBeenCalledWith(expect.stringMatching(/Sicherheitsprüfung/))
		);
		expect(mockApi.sendeZugangAnfrage).not.toHaveBeenCalled();
	});

	it('ohne aktives Captcha (Lösung null) wird trotzdem gesendet', async () => {
		mockCaptcha.solution.mockResolvedValue(null);
		const user = userEvent.setup();
		render(ZugangPage);
		await fillForm(user);
		await user.click(submitButton());
		await waitFor(() => expect(mockApi.sendeZugangAnfrage).toHaveBeenCalled());
		expect(mockApi.sendeZugangAnfrage.mock.calls[0][0].captcha).toBeNull();
	});

	it('bleibt bedienbar, wenn die Ligenliste nicht lädt', async () => {
		mockApi.listLigen.mockRejectedValue(new Error('x'));
		render(ZugangPage);
		await waitFor(() => expect(mockToasts.fromError).toHaveBeenCalled());
		expect(screen.getByRole('option', { name: 'Keine übergeordnete Liga' })).toBeInTheDocument();
	});
});
