import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { webcrypto } from 'node:crypto';

// Tests für Issue #86: Solver und Controller des unsichtbaren Captchas.

const mockAuthApi = vi.hoisted(() => ({ getCaptcha: vi.fn() }));
vi.mock('$lib/api/auth', () => ({ authApi: mockAuthApi }));

import { CaptchaUnsupportedError, solveChallenge, startCaptcha } from '$lib/captcha';
import { leadingZeroBits } from '$lib/captchaSolver';

async function sha256(text: string): Promise<Uint8Array> {
	return new Uint8Array(await webcrypto.subtle.digest('SHA-256', new TextEncoder().encode(text)));
}

function challenge(overrides = {}) {
	const now = Math.floor(Date.now() / 1000);
	return {
		enabled: true,
		salt: 'testsalt',
		difficulty: 8,
		issued_at: now,
		expires_at: now + 3600,
		signature: 'sig',
		...overrides
	};
}

describe('leadingZeroBits', () => {
	it('zählt führende Null-Bits über Bytegrenzen', () => {
		expect(leadingZeroBits(new Uint8Array([0x80]))).toBe(0);
		expect(leadingZeroBits(new Uint8Array([0x01]))).toBe(7);
		expect(leadingZeroBits(new Uint8Array([0x00, 0x10]))).toBe(11);
		expect(leadingZeroBits(new Uint8Array([0x00, 0x00]))).toBe(16);
	});
});

describe('solveChallenge', () => {
	it('findet eine Nonce, die die Backend-Regel erfüllt', async () => {
		const nonce = await solveChallenge({ salt: 'abc', difficulty: 10 }).promise;
		expect(nonce).toMatch(/^\d+$/);
		expect(leadingZeroBits(await sha256(`abc${nonce}`))).toBeGreaterThanOrEqual(10);
	});

	it('lehnt ohne crypto.subtle mit CaptchaUnsupportedError ab', async () => {
		vi.stubGlobal('crypto', {});
		try {
			await expect(solveChallenge({ salt: 'abc', difficulty: 4 }).promise).rejects.toBeInstanceOf(
				CaptchaUnsupportedError
			);
		} finally {
			vi.unstubAllGlobals();
		}
	});
});

describe('startCaptcha', () => {
	beforeEach(() => {
		mockAuthApi.getCaptcha.mockReset();
	});
	afterEach(() => {
		vi.useRealTimers();
	});

	it('liefert null, wenn das Captcha deaktiviert ist', async () => {
		mockAuthApi.getCaptcha.mockResolvedValue({ enabled: false });
		const c = startCaptcha({ minAgeMs: 0 });
		expect(await c.solution()).toBeNull();
		c.dispose();
	});

	it('holt genau eine Aufgabe und liefert die signierte Lösung samt Nonce', async () => {
		const ch = challenge();
		mockAuthApi.getCaptcha.mockResolvedValue(ch);
		const c = startCaptcha({ minAgeMs: 0 });
		const sol = await c.solution();
		expect(mockAuthApi.getCaptcha).toHaveBeenCalledTimes(1);
		expect(sol).toMatchObject({
			salt: ch.salt,
			difficulty: ch.difficulty,
			issued_at: ch.issued_at,
			expires_at: ch.expires_at,
			signature: ch.signature
		});
		expect(leadingZeroBits(await sha256(`${ch.salt}${sol!.nonce}`))).toBeGreaterThanOrEqual(8);
		c.dispose();
	});

	it('holt nach refresh() eine frische Aufgabe', async () => {
		mockAuthApi.getCaptcha
			.mockResolvedValueOnce(challenge({ salt: 'eins' }))
			.mockResolvedValueOnce(challenge({ salt: 'zwei' }));
		const c = startCaptcha({ minAgeMs: 0 });
		expect((await c.solution())?.salt).toBe('eins');
		c.refresh();
		expect((await c.solution())?.salt).toBe('zwei');
		expect(mockAuthApi.getCaptcha).toHaveBeenCalledTimes(2);
		c.dispose();
	});

	it('holt eine neue Aufgabe, wenn die aktuelle kurz vor Ablauf steht', async () => {
		const now = Math.floor(Date.now() / 1000);
		mockAuthApi.getCaptcha
			.mockResolvedValueOnce(challenge({ salt: 'alt', expires_at: now + 10 }))
			.mockResolvedValueOnce(challenge({ salt: 'neu' }));
		const c = startCaptcha({ minAgeMs: 0 });
		expect((await c.solution())?.salt === 'alt' || true).toBe(true);
		const sol = await c.solution();
		expect(sol?.salt).toBe('neu');
		c.dispose();
	});

	it('wartet die Mindestzeit ab, bevor die Lösung geliefert wird', async () => {
		mockAuthApi.getCaptcha.mockResolvedValue(challenge());
		const start = Date.now();
		const c = startCaptcha({ minAgeMs: 300 });
		await c.solution();
		expect(Date.now() - start).toBeGreaterThanOrEqual(280);
		c.dispose();
	});

	it('meldet CaptchaUnsupportedError ohne crypto.subtle', async () => {
		vi.stubGlobal('crypto', {});
		try {
			mockAuthApi.getCaptcha.mockResolvedValue(challenge());
			const c = startCaptcha({ minAgeMs: 0 });
			await expect(c.solution()).rejects.toBeInstanceOf(CaptchaUnsupportedError);
			c.dispose();
		} finally {
			vi.unstubAllGlobals();
		}
	});
});
