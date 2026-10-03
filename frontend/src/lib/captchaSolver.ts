// Issue #86 — Proof-of-Work-Kern (SHA-256, Hashcash). Bewusst ohne Abhängigkeiten, damit er sowohl
// im Web Worker als auch im Hauptthread-Fallback genutzt werden kann.

export function leadingZeroBits(digest: Uint8Array): number {
	let bits = 0;
	for (const byte of digest) {
		if (byte === 0) {
			bits += 8;
			continue;
		}
		bits += Math.clz32(byte) - 24;
		break;
	}
	return bits;
}

/**
 * Sucht die kleinste nicht-negative Ganzzahl `nonce`, sodass SHA-256(`${salt}${nonce}`) mindestens
 * `difficulty` führende Null-Bits hat (gleiche Regel wie im Backend, accounts/captcha.py).
 * Gibt nach jeweils `batchSize` Versuchen den Thread frei; `isCancelled` bricht die Suche ab.
 */
export async function findNonce(
	salt: string,
	difficulty: number,
	isCancelled: () => boolean = () => false,
	batchSize = 2000
): Promise<string | null> {
	const encoder = new TextEncoder();
	for (let nonce = 0; ; nonce++) {
		if (nonce % batchSize === 0) {
			if (isCancelled()) return null;
			await new Promise((resolve) => setTimeout(resolve, 0));
		}
		const digest = new Uint8Array(
			await crypto.subtle.digest('SHA-256', encoder.encode(`${salt}${nonce}`))
		);
		if (leadingZeroBits(digest) >= difficulty) return String(nonce);
	}
}
