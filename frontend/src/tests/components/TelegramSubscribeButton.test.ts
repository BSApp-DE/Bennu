import { render, screen } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, beforeEach } from 'vitest';
import TelegramSubscribeButton from '$lib/components/TelegramSubscribeButton.svelte';
import { appConfig } from '$lib/stores/config.svelte';

describe('TelegramSubscribeButton', () => {
	beforeEach(() => {
		appConfig.telegramBotUsername = 'LigaBot';
	});

	it('ist ausgeblendet, wenn kein Bot-Username konfiguriert ist', () => {
		appConfig.telegramBotUsername = null;
		render(TelegramSubscribeButton, { kind: 'liga', id: 1 });
		expect(screen.queryByRole('button', { name: /Per Telegram abonnieren/ })).toBeNull();
	});

	it('zeigt den Button und öffnet vor dem Absprung den Datenschutz-Hinweis', async () => {
		render(TelegramSubscribeButton, { kind: 'liga', id: 1 });
		expect(screen.queryByText('Datenschutz')).toBeNull();
		await userEvent.click(screen.getByRole('button', { name: /Per Telegram abonnieren/ }));
		expect(await screen.findByText('Datenschutz')).toBeInTheDocument();
		expect(screen.getByText(/ausschließlich Deine Telegram-Chat-Kennung/)).toBeInTheDocument();
	});

	it.each([
		['liga', 7],
		['verein', 42]
	] as const)('verlinkt für %s auf den korrekten Deep-Link', async (kind, id) => {
		render(TelegramSubscribeButton, { kind, id });
		await userEvent.click(screen.getByRole('button', { name: /Per Telegram abonnieren/ }));
		const link = await screen.findByRole('link', { name: /Weiter zu Telegram/ });
		expect(link).toHaveAttribute('href', `https://t.me/LigaBot?start=${kind}_${id}`);
	});
});
