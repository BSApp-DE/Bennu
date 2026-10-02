import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import RegisterPage from '../../routes/register/+page.svelte';

// Tests für Issue #80: Registrierungsformular „Als Verein registrieren“.

const mockAuth = vi.hoisted(() => ({ loading: false, register: vi.fn() }));
const mockAppConfig = vi.hoisted(() => ({ allowRegistration: true, loaded: true }));
const mockToasts = vi.hoisted(() => ({ error: vi.fn(), success: vi.fn(), fromError: vi.fn() }));
const mockPublicApi = vi.hoisted(() => ({ getUntersteRegionen: vi.fn() }));
const mockGoto = vi.hoisted(() => vi.fn());

vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));
vi.mock('$lib/stores/config.svelte', () => ({ appConfig: mockAppConfig }));
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: mockToasts,
	toastFromError: mockToasts.fromError
}));
vi.mock('$lib/api/public', () => ({ publicApi: mockPublicApi }));
vi.mock('$app/navigation', () => ({ goto: mockGoto }));

const REGIONEN = [
	{ id: 2, name: 'Zollern', kuerzel: 'ZO', parent_id: 1, logo_url: null, kuerzel_volles: 'DWTZO' },
	{ id: 7, name: 'Stuttgart', kuerzel: 'ST', parent_id: 1, logo_url: null, kuerzel_volles: 'DWTST' }
];

async function fillUser(user: ReturnType<typeof userEvent.setup>) {
	await user.type(screen.getByLabelText(/benutzername/i), 'newuser');
	await user.type(screen.getByLabelText(/e-mail/i), 'a@b.de');
	await user.type(screen.getByLabelText(/^passwort$/i), 'secret123');
	await user.type(screen.getByLabelText(/passwort bestätigen/i), 'secret123');
}

async function waitForRegionen() {
	await screen.findByRole('option', { name: /DWTST — Stuttgart/ });
}

describe('Register Page — Als Verein registrieren (Issue #80)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockAuth.loading = false;
		mockAuth.register.mockResolvedValue(undefined);
		mockAppConfig.allowRegistration = true;
		mockAppConfig.loaded = true;
		mockPublicApi.getUntersteRegionen.mockResolvedValue(REGIONEN);
	});

	it('lädt die untersten Regionen und zeigt sie nach Name sortiert mit vollem Kürzel', async () => {
		render(RegisterPage);
		await waitForRegionen();
		expect(mockPublicApi.getUntersteRegionen).toHaveBeenCalledTimes(1);
		const optionen = screen
			.getAllByRole('option')
			.map((o) => o.textContent?.trim() ?? '')
			.filter((t) => t.startsWith('DW'));
		expect(optionen).toEqual(['DWTST — Stuttgart', 'DWTZO — Zollern']);
	});

	it('zeigt den Seitentitel „Als Verein registrieren“', () => {
		render(RegisterPage);
		expect(screen.getByText('Als Verein registrieren')).toBeInTheDocument();
	});

	it('zeigt den Regionskürzel-Präfix der gewählten Region live vor der Vereinsnummer', async () => {
		const user = userEvent.setup();
		render(RegisterPage);
		await waitForRegionen();
		expect(screen.queryByText('DWTST')).not.toBeInTheDocument();

		await user.selectOptions(screen.getByLabelText(/^region$/i), '7');
		expect(screen.getByText('DWTST')).toBeInTheDocument();

		await user.selectOptions(screen.getByLabelText(/^region$/i), '2');
		expect(screen.getByText('DWTZO')).toBeInTheDocument();
		expect(screen.queryByText('DWTST')).not.toBeInTheDocument();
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
					7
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
});
