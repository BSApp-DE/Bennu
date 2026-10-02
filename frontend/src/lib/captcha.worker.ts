// Issue #86 — löst die Captcha-Aufgabe im Hintergrund, ohne die Oberfläche zu blockieren.
import { findNonce } from './captchaSolver';

self.onmessage = async (event: MessageEvent<{ salt: string; difficulty: number }>) => {
	try {
		const { salt, difficulty } = event.data;
		const nonce = await findNonce(salt, difficulty);
		self.postMessage({ nonce });
	} catch (err) {
		self.postMessage({ error: err instanceof Error ? err.message : String(err) });
	}
};
