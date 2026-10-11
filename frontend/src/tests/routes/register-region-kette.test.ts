import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import RegisterPage from '../../routes/register/+page.svelte';

// Die gewählte Region zeigt unter dem Dropdown immer ihre komplette Kette (Oberregionen).

const mockAppConfig = vi.hoisted(() => ({ allowRegistration: true, loaded: true }));
const mockPublicApi = vi.hoisted(() => ({ getUntersteRegionen: vi.fn(), listRegionen: vi.fn() }));

vi.mock('$lib/stores/auth.svelte', () => ({ auth: { loading: false, register: vi.fn() } }));
vi.mock('$lib/stores/config.svelte', () => ({ appConfig: mockAppConfig }));
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: { error: vi.fn(), success: vi.fn() },
	toastFromError: vi.fn()
}));
vi.mock('$lib/api/public', () => ({ publicApi: mockPublicApi }));
vi.mock('$app/navigation', () => ({ goto: vi.fn() }));
vi.mock('$lib/captcha', () => ({
	CaptchaUnsupportedError: class extends Error {},
	startCaptcha: () => ({ solution: vi.fn(), refresh: vi.fn(), dispose: vi.fn() })
}));

const r = (id: number, name: string, parent_id: number | null, kuerzel_volles: string) => ({
	id,
	name,
	kuerzel: name.slice(0, 2).toUpperCase(),
	parent_id,
	logo_url: null,
	kuerzel_volles
});

const DE = r(1, 'Deutschland', null, 'D');
const WT = r(2, 'Württemberg', 1, 'DWT');
const BA = r(3, 'Baden', 1, 'DBA');
const STUTTGART_WT = r(10, 'Stuttgart', 2, 'DWTST');
const STUTTGART_BA = r(11, 'Stuttgart', 3, 'DBAST');
const ZOLLERN = r(12, 'Zollern', 2, 'DWTZO');
const ALLE = [DE, WT, BA, STUTTGART_WT, STUTTGART_BA, ZOLLERN];

async function waitForRegionen() {
	await screen.findByRole('option', { name: 'Zollern' });
}

const kette = () => screen.queryByTestId('region-kette');

describe('Registrierung — Region-Kette', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockAppConfig.allowRegistration = true;
		mockAppConfig.loaded = true;
		mockPublicApi.getUntersteRegionen.mockResolvedValue([STUTTGART_WT, STUTTGART_BA, ZOLLERN]);
		mockPublicApi.listRegionen.mockResolvedValue(ALLE);
	});

	it('zeigt ohne Auswahl keine Kette', async () => {
		render(RegisterPage);
		await waitForRegionen();
		expect(kette()).not.toBeInTheDocument();
	});

	it('zeigt die komplette Kette der gewählten Region, auch bei eindeutigem Namen', async () => {
		const user = userEvent.setup();
		render(RegisterPage);
		await waitForRegionen();
		await user.selectOptions(screen.getByLabelText(/^region$/i), String(ZOLLERN.id));
		expect(kette()).toHaveTextContent('Einordnung: Deutschland › Württemberg › Zollern');
	});

	it('unterscheidet gleichnamige Regionen über ihre Kette', async () => {
		const user = userEvent.setup();
		render(RegisterPage);
		await waitForRegionen();
		const select = screen.getByLabelText(/^region$/i);
		await user.selectOptions(select, String(STUTTGART_WT.id));
		expect(kette()).toHaveTextContent('Deutschland › Württemberg › Stuttgart');
		await user.selectOptions(select, String(STUTTGART_BA.id));
		expect(kette()).toHaveTextContent('Deutschland › Baden › Stuttgart');
	});

	it('blendet die Kette wieder aus, wenn die Auswahl zurückgesetzt wird', async () => {
		const user = userEvent.setup();
		render(RegisterPage);
		await waitForRegionen();
		const select = screen.getByLabelText(/^region$/i);
		await user.selectOptions(select, String(ZOLLERN.id));
		expect(kette()).toBeInTheDocument();
		await user.selectOptions(select, '');
		expect(kette()).not.toBeInTheDocument();
	});

	it('zeigt keine Kette, wenn die vollständige Regionsliste nicht lädt', async () => {
		mockPublicApi.listRegionen.mockRejectedValue(new Error('offline'));
		const user = userEvent.setup();
		render(RegisterPage);
		await waitForRegionen();
		await user.selectOptions(screen.getByLabelText(/^region$/i), String(ZOLLERN.id));
		expect(kette()).not.toBeInTheDocument();
	});

	it('bricht bei einer zyklischen Hierarchie ab', async () => {
		const a = r(20, 'A', 21, 'XA');
		const b = r(21, 'B', 20, 'XB');
		mockPublicApi.getUntersteRegionen.mockResolvedValue([a]);
		mockPublicApi.listRegionen.mockResolvedValue([a, b]);
		const user = userEvent.setup();
		render(RegisterPage);
		await screen.findByRole('option', { name: 'A' });
		await user.selectOptions(screen.getByLabelText(/^region$/i), '20');
		await waitFor(() => expect(kette()).toHaveTextContent('B › A'));
	});
});
