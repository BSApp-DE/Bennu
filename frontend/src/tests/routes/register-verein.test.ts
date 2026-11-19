import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import RegisterPage from '../../routes/register/+page.svelte';

// Tests für Issue #80: Registrierungsformular „Als Verein registrieren“.

const mockAuth = vi.hoisted(() => ({ loading: false, register: vi.fn() }));
const mockAppConfig = vi.hoisted(() => ({ allowRegistration: true, loaded: true }));
const mockToasts = vi.hoisted(() => ({ error: vi.fn(), success: vi.fn(), fromError: vi.fn() }));
const mockPublicApi = vi.hoisted(() => ({ getUntersteRegionen: vi.fn(), listRegionen: vi.fn() }));
const mockGoto = vi.hoisted(() => vi.fn());
const CAPTCHA_SOLUTION = vi.hoisted(() => ({
	salt: 'abc',
	difficulty: 8,
	issued_at: 1,
	expires_at: 2,
	signature: 'sig',
	nonce: '42'
}));

vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));
vi.mock('$lib/stores/config.svelte', () => ({ appConfig: mockAppConfig }));
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: mockToasts,
	toastFromError: mockToasts.fromError
}));
vi.mock('$lib/api/public', () => ({ publicApi: mockPublicApi }));
vi.mock('$app/navigation', () => ({ goto: mockGoto }));
// Issue #86 — die Seite startet beim Öffnen die Captcha-Aufgabe; hier mit fester Lösung ersetzt.
vi.mock('$lib/captcha', () => ({
	CaptchaUnsupportedError: class extends Error {},
	startCaptcha: () => ({
		solution: () => Promise.resolve(CAPTCHA_SOLUTION),
		refresh: () => {},
		dispose: () => {}
	})
}));

const REGIONEN = [
	{
		id: 2,
		name: 'Zollern',
		abbreviation: 'ZO',
		parent_id: 1,
		logo_url: null,
		full_abbreviation: 'DWTZO'
	},
	{
		id: 7,
		name: 'Stuttgart',
		abbreviation: 'ST',
		parent_id: 1,
		logo_url: null,
		full_abbreviation: 'DWTST'
	}
];

// Übergeordnete Regionen — nur zum Auflösen der Klammer-Beschriftung bei gleichnamigen Regionen.
const ALLE_REGIONEN = [
	{
		id: 1,
		name: 'Württemberg',
		abbreviation: 'WT',
		parent_id: null,
		logo_url: null,
		full_abbreviation: 'DWT'
	},
	{
		id: 9,
		name: 'Baden',
		abbreviation: 'BA',
		parent_id: null,
		logo_url: null,
		full_abbreviation: 'DBA'
	},
	...REGIONEN
];

async function fillUser(user: ReturnType<typeof userEvent.setup>) {
	await user.type(screen.getByLabelText(/benutzername/i), 'newuser');
	await user.type(screen.getByLabelText(/e-mail/i), 'a@b.de');
	await user.type(screen.getByLabelText(/^passwort$/i), 'secret123');
	await user.type(screen.getByLabelText(/passwort bestätigen/i), 'secret123');
}

async function waitForRegionen() {
	await screen.findByRole('option', { name: 'Stuttgart' });
}

describe('Register Page — Als Verein registrieren (Issue #80)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockAuth.loading = false;
		mockAuth.register.mockResolvedValue(undefined);
		mockAppConfig.allowRegistration = true;
		mockAppConfig.loaded = true;
		mockPublicApi.getUntersteRegionen.mockResolvedValue(REGIONEN);
		mockPublicApi.listRegionen.mockResolvedValue(ALLE_REGIONEN);
	});

	it('lädt die untersten Regionen und zeigt sie nach Name sortiert, ohne technisches Kürzel', async () => {
		render(RegisterPage);
		await waitForRegionen();
		expect(mockPublicApi.getUntersteRegionen).toHaveBeenCalledTimes(1);
		const select = screen.getByLabelText(/^region$/i);
		const optionen = Array.from(select.querySelectorAll('option'))
			.map((o) => o.textContent?.trim() ?? '')
			.filter((t) => t && !t.startsWith('—') && !t.startsWith('Regionen'));
		expect(optionen).toEqual(['Stuttgart', 'Zollern']);
		expect(screen.queryByText(/DWT/)).not.toBeInTheDocument();
	});

	it('zeigt den Seitentitel „Als Verein registrieren“', () => {
		render(RegisterPage);
		expect(screen.getByText('Als Verein registrieren')).toBeInTheDocument();
	});

	it('zeigt den technischen Regionskürzel-Präfix dem Endanwender nicht an', async () => {
		const user = userEvent.setup();
		render(RegisterPage);
		await waitForRegionen();
		await user.selectOptions(screen.getByLabelText(/^region$/i), '7');
		expect(screen.queryByText(/DWT/)).not.toBeInTheDocument();
		expect(screen.getByText('Die Vereinsnummer deines Landesverbandes.')).toBeInTheDocument();
	});

	it('begrenzt die Vereinsnummer so, dass die Kennung höchstens 20 Zeichen hat', async () => {
		const user = userEvent.setup();
		render(RegisterPage);
		await waitForRegionen();
		await user.selectOptions(screen.getByLabelText(/^region$/i), '7');
		const nummer = screen.getByLabelText(/vereinsnummer/i) as HTMLInputElement;
		expect(nummer.maxLength).toBe(15); // 20 − len('DWTST')
	});

	it('Absenden ist erst aktiv, wenn alle Pflichtfelder gesetzt sind', async () => {
		const user = userEvent.setup();
		render(RegisterPage);
		await waitForRegionen();
		const submit = screen.getByRole('button');
		expect(submit).toBeDisabled();

		await fillUser(user);
		expect(submit).toBeDisabled();

		await user.type(screen.getByLabelText(/vereinsname/i), 'TV Neu');
		expect(submit).toBeDisabled();

		await user.selectOptions(screen.getByLabelText(/^region$/i), '7');
		expect(submit).toBeDisabled();

		await user.type(screen.getByLabelText(/vereinsnummer/i), '001');
		expect(submit).toBeEnabled();
	});

	it('ruft auth.register mit allen sieben Parametern auf und leitet nach Erfolg auf /login', async () => {
		const user = userEvent.setup();
		render(RegisterPage);
		await waitForRegionen();
		await fillUser(user);
		await user.type(screen.getByLabelText(/vereinsname/i), '  TV Neu  ');
		await user.selectOptions(screen.getByLabelText(/^region$/i), '7');
		await user.type(screen.getByLabelText(/vereinsnummer/i), '001');

		vi.useFakeTimers({ shouldAdvanceTime: true });
		try {
			await user.click(screen.getByRole('button'));
			await waitFor(() =>
				expect(mockAuth.register).toHaveBeenCalledWith(
					'newuser',
					'a@b.de',
					'secret123',
					'secret123',
					'TV Neu',
					'001',
					7,
					CAPTCHA_SOLUTION,
					''
				)
			);
			expect(await screen.findByText(/konto erstellt/i)).toBeInTheDocument();
			expect(mockGoto).not.toHaveBeenCalledWith('/login');
			await vi.advanceTimersByTimeAsync(2100);
			expect(mockGoto).toHaveBeenCalledWith('/login');
		} finally {
			vi.useRealTimers();
		}
	});

	it('zeigt Backend-Fehler (z. B. 409) als Toast und bleibt auf dem Formular', async () => {
		const err = new Error('Ein Verein mit diesem Namen existiert in dieser Region bereits.');
		mockAuth.register.mockRejectedValue(err);
		const user = userEvent.setup();
		render(RegisterPage);
		await waitForRegionen();
		await fillUser(user);
		await user.type(screen.getByLabelText(/vereinsname/i), 'TV Neu');
		await user.selectOptions(screen.getByLabelText(/^region$/i), '7');
		await user.type(screen.getByLabelText(/vereinsnummer/i), '001');
		await user.click(screen.getByRole('button'));

		await waitFor(() => expect(mockToasts.fromError).toHaveBeenCalledWith(err));
		expect(screen.queryByText(/konto erstellt/i)).not.toBeInTheDocument();
		expect(screen.getByLabelText(/vereinsname/i)).toBeInTheDocument();
	});

	it('zeigt einen Toast, wenn die Regionen nicht geladen werden können', async () => {
		const err = new Error('Netzwerkfehler');
		mockPublicApi.getUntersteRegionen.mockRejectedValue(err);
		render(RegisterPage);
		await waitFor(() => expect(mockToasts.fromError).toHaveBeenCalledWith(err));
		expect(screen.getByLabelText(/^region$/i)).toBeInTheDocument();
	});

	it('ergänzt bei gleichnamigen Regionen die übergeordnete Region in Klammern', async () => {
		const gleichnamig = [
			REGIONEN[1],
			{
				id: 11,
				name: 'Stuttgart',
				abbreviation: 'ST',
				parent_id: 9,
				logo_url: null,
				full_abbreviation: 'DBAST'
			}
		];
		mockPublicApi.getUntersteRegionen.mockResolvedValue(gleichnamig);
		render(RegisterPage);
		expect(
			await screen.findByRole('option', { name: 'Stuttgart (Württemberg)' })
		).toBeInTheDocument();
		expect(screen.getByRole('option', { name: 'Stuttgart (Baden)' })).toBeInTheDocument();
		expect(screen.queryByRole('option', { name: 'Stuttgart' })).not.toBeInTheDocument();
	});

	it('lässt die Klammer bei eindeutigen Regionsnamen weg', async () => {
		render(RegisterPage);
		await waitForRegionen();
		expect(screen.getByRole('option', { name: 'Zollern' })).toBeInTheDocument();
		expect(screen.queryByRole('option', { name: /\(/ })).not.toBeInTheDocument();
	});

	it('zeigt auch ohne die vollständige Regionsliste die Namen und lädt weiter', async () => {
		const gleichnamig = [
			REGIONEN[1],
			{
				id: 11,
				name: 'Stuttgart',
				abbreviation: 'ST',
				parent_id: 9,
				logo_url: null,
				full_abbreviation: 'DBAST'
			}
		];
		mockPublicApi.getUntersteRegionen.mockResolvedValue(gleichnamig);
		mockPublicApi.listRegionen.mockRejectedValue(new Error('offline'));
		render(RegisterPage);
		await waitFor(() =>
			expect(screen.getAllByRole('option', { name: 'Stuttgart' })).toHaveLength(2)
		);
		expect(mockToasts.fromError).not.toHaveBeenCalled();
	});
});
