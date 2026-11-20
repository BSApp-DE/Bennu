import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import ProfilePage from '../../routes/profile/+page.svelte';

const mockUser = vi.hoisted(() => ({
	username: 'testuser',
	email: 'test@example.com',
	groups: [] as string[],
	permissions: [] as string[],
	is_staff: false,
	notification_interval: 'SOFORT' as const,
	only_new_messages: false,
	notification_channels: ['MAIL'] as string[]
}));

const mockAuth = vi.hoisted(() => ({
	initialized: true,
	isAuthenticated: true,
	accessToken: 'token123',
	user: mockUser as Record<string, unknown>
}));

const mockConfig = vi.hoisted(() => ({ telegramBotUsername: 'liga_bot' as string | null }));

vi.mock('$lib/stores/auth.svelte', () => ({ auth: mockAuth }));
vi.mock('$lib/stores/config.svelte', () => ({ appConfig: mockConfig }));
vi.mock('$lib/api/auth', async () => {
	const actual = await vi.importActual('$lib/api/auth');
	return { ...actual, authApi: { totpStatus: vi.fn().mockResolvedValue({ is_active: false }) } };
});
vi.mock('$lib/api/profile', () => ({
	profileApi: { update: vi.fn(), changePassword: vi.fn() }
}));
vi.mock('$lib/api/telegram', () => ({
	telegramApi: { getStatus: vi.fn(), createLinkToken: vi.fn(), unlink: vi.fn() }
}));
vi.mock('$lib/stores/toast.svelte', () => ({
	toasts: { error: vi.fn(), success: vi.fn() },
	toastFromError: vi.fn()
}));

import { profileApi } from '$lib/api/profile';
import { telegramApi } from '$lib/api/telegram';

const fn = (f: unknown) => f as ReturnType<typeof vi.fn>;

describe('Profile — Kanäle E-Mail/Telegram (Issue #215)', () => {
	beforeEach(() => {
		vi.clearAllMocks();
		mockConfig.telegramBotUsername = 'liga_bot';
		mockAuth.user = { ...mockUser, notification_channels: ['MAIL'] };
		fn(telegramApi.getStatus).mockResolvedValue({ linked: false, bot_username: 'liga_bot' });
	});

	it('ist ausgeblendet, wenn Telegram nicht aktiviert ist', () => {
		mockConfig.telegramBotUsername = null;
		render(ProfilePage);
		expect(screen.queryByTestId('channels-card')).toBeNull();
		expect(telegramApi.getStatus).not.toHaveBeenCalled();
	});

	it('zeigt ungebunden: Verbinden-Button, Telegram-Schalter gesperrt, Mail-Schalter gesperrt (letzter Kanal)', async () => {
		render(ProfilePage);
		await screen.findByRole('button', { name: /mit telegram verbinden/i });
		expect(
			(screen.getByLabelText(/per telegram benachrichtigen/i) as HTMLInputElement).disabled
		).toBe(true);
		expect(
			(screen.getByLabelText(/per e-mail benachrichtigen/i) as HTMLInputElement).disabled
		).toBe(true);
	});

	it('Verbinden zeigt Deep-Link und Ablaufhinweis', async () => {
		const user = userEvent.setup();
		fn(telegramApi.createLinkToken).mockResolvedValue({
			token: 'abc',
			deep_link: 'https://t.me/liga_bot?start=link_abc',
			expires_at: new Date(Date.now() + 600000).toISOString()
		});
		render(ProfilePage);
		await screen.findByRole('button', { name: /mit telegram verbinden/i });
		await user.type(document.getElementById('connect-password')!, 'geheim');
		await user.click(await screen.findByRole('button', { name: /mit telegram verbinden/i }));
		expect(fn(telegramApi.createLinkToken).mock.calls[0][1]).toBe('geheim');
		const link = await screen.findByRole('link', { name: /telegram öffnen/i });
		expect(link.getAttribute('href')).toBe('https://t.me/liga_bot?start=link_abc');
		expect(screen.getByText(/10 minuten gültig/i)).toBeTruthy();
	});

	it('schaltet Telegram zusätzlich zu Mail an', async () => {
		const user = userEvent.setup();
		fn(telegramApi.getStatus).mockResolvedValue({ linked: true, bot_username: 'liga_bot' });
		fn(profileApi.update).mockResolvedValue({
			...mockUser,
			notification_channels: ['MAIL', 'TELEGRAM']
		});
		render(ProfilePage);
		const tg = (await screen.findByLabelText(/per telegram benachrichtigen/i)) as HTMLInputElement;
		await waitFor(() => expect(tg.disabled).toBe(false));
		await user.click(tg);
		await waitFor(() =>
			expect(profileApi.update).toHaveBeenCalledWith('token123', {
				notification_channels: ['MAIL', 'TELEGRAM']
			})
		);
	});

	it('erlaubt Mail abzuschalten, wenn Telegram aktiv ist', async () => {
		const user = userEvent.setup();
		mockAuth.user = { ...mockUser, notification_channels: ['MAIL', 'TELEGRAM'] };
		fn(telegramApi.getStatus).mockResolvedValue({ linked: true, bot_username: 'liga_bot' });
		fn(profileApi.update).mockResolvedValue({ ...mockUser, notification_channels: ['TELEGRAM'] });
		render(ProfilePage);
		const mail = screen.getByLabelText(/per e-mail benachrichtigen/i) as HTMLInputElement;
		await user.click(mail);
		await waitFor(() =>
			expect(profileApi.update).toHaveBeenCalledWith('token123', {
				notification_channels: ['TELEGRAM']
			})
		);
	});

	it('trennt die Verbindung nach Bestätigung', async () => {
		const user = userEvent.setup();
		mockAuth.user = { ...mockUser, notification_channels: ['MAIL', 'TELEGRAM'] };
		fn(telegramApi.getStatus).mockResolvedValue({ linked: true, bot_username: 'liga_bot' });
		fn(telegramApi.unlink).mockResolvedValue(undefined);
		render(ProfilePage);
		await user.click(await screen.findByRole('button', { name: /verbindung trennen/i }));
		expect(telegramApi.unlink).not.toHaveBeenCalled();
		await user.click(await screen.findByRole('button', { name: /^trennen$/i }));
		await waitFor(() => expect(telegramApi.unlink).toHaveBeenCalledWith('token123'));
		await screen.findByRole('button', { name: /mit telegram verbinden/i });
	});

	it('speichert den Login-Code-Kanal nur mit Passwort', async () => {
		const user = userEvent.setup();
		fn(telegramApi.getStatus).mockResolvedValue({ linked: true, bot_username: 'liga_bot' });
		fn(profileApi.update).mockResolvedValue({ ...mockUser, mfa_channel: 'TELEGRAM' });
		render(ProfilePage);
		const radio = (await screen.findByLabelText(/per telegram$/i)) as HTMLInputElement;
		await waitFor(() => expect(radio.disabled).toBe(false));
		await user.click(radio);
		const apply = screen.getByRole('button', { name: /login-code-kanal übernehmen/i });
		expect((apply as HTMLButtonElement).disabled).toBe(true);
		await user.type(screen.getByLabelText(/aktuelles passwort \(zur bestätigung\)/i), 'geheim');
		await user.click(apply);
		await waitFor(() =>
			expect(profileApi.update).toHaveBeenCalledWith('token123', {
				mfa_channel: 'TELEGRAM',
				current_password: 'geheim'
			})
		);
	});

	it('Login-Code per Telegram ist ohne Verknüpfung gesperrt', async () => {
		render(ProfilePage);
		await screen.findByRole('button', { name: /mit telegram verbinden/i });
		expect((screen.getByLabelText(/per telegram$/i) as HTMLInputElement).disabled).toBe(true);
	});
});
