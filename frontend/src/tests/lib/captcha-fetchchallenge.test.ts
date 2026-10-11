import { describe, it, expect, vi } from 'vitest';

// Issue #96: startCaptcha kann eine eigene Challenge-Quelle nutzen (Zugangsanfrage),
// der Default bleibt der Registrierungs-Endpoint.

const mockAuthApi = vi.hoisted(() => ({ getCaptcha: vi.fn() }));
vi.mock('$lib/api/auth', () => ({ authApi: mockAuthApi }));

import { startCaptcha } from '$lib/captcha';

describe('startCaptcha — fetchChallenge', () => {
	it('nutzt eine übergebene Challenge-Quelle statt authApi.getCaptcha', async () => {
		const fetchChallenge = vi.fn().mockResolvedValue({ enabled: false });
		const c = startCaptcha({ fetchChallenge });
		expect(await c.solution()).toBeNull();
		expect(fetchChallenge).toHaveBeenCalled();
		expect(mockAuthApi.getCaptcha).not.toHaveBeenCalled();
		c.dispose();
	});

	it('Default: authApi.getCaptcha', async () => {
		mockAuthApi.getCaptcha.mockResolvedValue({ enabled: false });
		const c = startCaptcha();
		expect(await c.solution()).toBeNull();
		expect(mockAuthApi.getCaptcha).toHaveBeenCalled();
		c.dispose();
	});
});
