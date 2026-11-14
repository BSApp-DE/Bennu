import { describe, it, expect } from 'vitest';
import { existsSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';

const root = resolve(__dirname, '../../..');
const manifest = JSON.parse(readFileSync(resolve(root, 'static/manifest.webmanifest'), 'utf-8'));
const appHtml = readFileSync(resolve(root, 'src/app.html'), 'utf-8');

describe('PWA-Manifest', () => {
	it('hat Name, Kurzname und Standalone-Modus', () => {
		expect(manifest.name).toBe('BSApp - Bennu');
		expect(manifest.short_name).toBe('Bennu');
		expect(manifest.display).toBe('standalone');
	});

	it('verweist nur auf vorhandene Icons (any + maskable)', () => {
		for (const icon of manifest.icons) {
			expect(existsSync(resolve(root, 'static', icon.src.replace(/^\//, '')))).toBe(true);
		}
		const purposes = manifest.icons.map((i: { purpose: string }) => i.purpose);
		expect(purposes).toContain('maskable');
		expect(purposes).toContain('any');
	});

	it('app.html bindet Manifest, Apple-Touch-Icon und Favicons ein', () => {
		for (const href of ['/manifest.webmanifest', '/apple-touch-icon.png', '/favicon.svg', '/favicon.ico']) {
			expect(appHtml).toContain(`href="${href}"`);
			expect(existsSync(resolve(root, 'static', href.replace(/^\//, '')))).toBe(true);
		}
	});
});
