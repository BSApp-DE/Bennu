import type { Page } from '@playwright/test';

/**
 * Darkmode-Scanner (Issue #109): findet im gerenderten DOM
 * - `light`: große, hell hinterlegte Flächen (Luminanz > 0,75, ≥ 3000 px²) — Hinweis auf harte
 *   Hellfarben (`bg-light`, `table-light`, `#fff` …), die im Darkmode „kaputt" wirken;
 * - `contrast`: Text unter WCAG AA (4,5:1, große Schrift 3:1).
 * Logos (`.logo-surface`), Grafiken (img/svg/canvas) und `[data-audit-ignore]` sind ausgenommen.
 */
export interface DarkScanResult {
	light: { el: string; w: number; h: number; bg: string }[];
	contrast: { el: string; txt: string; cr: number; need: number; fg: string; bg: string }[];
	theme: string | undefined;
}

export function scanDarkSurfaces(page: Page): Promise<DarkScanResult> {
	return page.evaluate(() => {
		type RGBA = { r: number; g: number; b: number; a: number };
		const parse = (c: string): RGBA | null => {
			const m = c.match(/rgba?\(([^)]+)\)/);
			if (!m) return null;
			const p = m[1]
				.split(/[ ,/]+/)
				.filter(Boolean)
				.map(Number);
			return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 };
		};
		const lum = ({ r, g, b }: RGBA) => {
			const f = (v: number) => {
				v /= 255;
				return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
			};
			return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
		};
		const over = (top: RGBA, bottom: RGBA): RGBA => {
			const a = top.a + bottom.a * (1 - top.a);
			if (a === 0) return { r: 0, g: 0, b: 0, a: 0 };
			const mix = (x: number, y: number) => (x * top.a + y * bottom.a * (1 - top.a)) / a;
			return { r: mix(top.r, bottom.r), g: mix(top.g, bottom.g), b: mix(top.b, bottom.b), a };
		};
		const visible = (el: Element) => {
			const r = el.getBoundingClientRect();
			if (r.width < 2 || r.height < 2) return false;
			const cs = getComputedStyle(el);
			return cs.visibility !== 'hidden' && cs.display !== 'none' && +cs.opacity > 0.05;
		};
		const inHidden = (el: Element) => {
			for (let e: Element | null = el; e; e = e.parentElement) {
				const cs = getComputedStyle(e);
				if (cs.display === 'none' || cs.visibility === 'hidden' || +cs.opacity === 0) return true;
			}
			return false;
		};
		const effBg = (el: Element): RGBA => {
			let acc: RGBA = { r: 0, g: 0, b: 0, a: 0 };
			const chain: Element[] = [];
			for (let e: Element | null = el; e; e = e.parentElement) chain.push(e);
			for (const e of chain) {
				const c = parse(getComputedStyle(e).backgroundColor);
				if (c && c.a > 0) {
					acc = acc.a === 0 ? c : over(acc, c);
				}
				if (acc.a >= 0.999) break;
			}
			if (acc.a < 0.999)
				acc = over(
					acc,
					parse(getComputedStyle(document.documentElement).backgroundColor) ?? {
						r: 255,
						g: 255,
						b: 255,
						a: 1
					}
				);
			if (acc.a < 0.999) acc = over(acc, { r: 255, g: 255, b: 255, a: 1 });
			return acc;
		};
		const sel = (el: Element) =>
			el.tagName.toLowerCase() +
			(el.id ? '#' + el.id : '') +
			(typeof el.className === 'string' && el.className.trim()
				? '.' + el.className.trim().split(/\s+/).slice(0, 4).join('.')
				: '');
		const light = [],
			contrast = [];
		const seenL = new Set(),
			seenC = new Set();
		for (const el of document.body.querySelectorAll('*')) {
			if (
				['IMG', 'SVG', 'CANVAS', 'INPUT', 'IFRAME', 'SCRIPT', 'STYLE', 'PATH', 'OPTION'].includes(
					el.tagName.toUpperCase()
				)
			)
				continue;
			if (el.closest('.logo-surface, svg, canvas, .modal-backdrop, [data-audit-ignore]')) continue;
			if (!visible(el) || inHidden(el)) continue;
			const r = el.getBoundingClientRect();
			const area = r.width * r.height;
			const bgc = parse(getComputedStyle(el).backgroundColor);
			if (bgc && bgc.a > 0.5 && area >= 3000 && lum(bgc) > 0.75) {
				const k = sel(el);
				if (!seenL.has(k)) {
					seenL.add(k);
					light.push({
						el: k,
						w: Math.round(r.width),
						h: Math.round(r.height),
						bg: getComputedStyle(el).backgroundColor
					});
				}
			}
			const hasText = [...el.childNodes].some(
				(n) => n.nodeType === 3 && (n.textContent ?? '').trim().length > 0
			);
			if (!hasText) continue;
			if ((el as HTMLButtonElement).disabled || el.closest('[disabled], .disabled, :disabled'))
				continue;
			const cs = getComputedStyle(el);
			const fg0 = parse(cs.color);
			if (!fg0) continue;
			const bg = effBg(el);
			const fg = over({ ...fg0, a: fg0.a * (+cs.opacity || 1) }, bg);
			const l1 = lum(fg),
				l2 = lum(bg);
			const cr = (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
			const px = parseFloat(cs.fontSize),
				bold = parseInt(cs.fontWeight) >= 700;
			const need = px >= 24 || (px >= 18.66 && bold) ? 3 : 4.5;
			if (cr < need) {
				const txt = [...el.childNodes]
					.filter((n) => n.nodeType === 3)
					.map((n) => (n.textContent ?? '').trim())
					.join(' ')
					.slice(0, 40);
				const k = sel(el) + '|' + txt;
				if (!seenC.has(k)) {
					seenC.add(k);
					contrast.push({
						el: sel(el),
						txt,
						cr: +cr.toFixed(2),
						need,
						fg: cs.color,
						bg: `rgb(${Math.round(bg.r)},${Math.round(bg.g)},${Math.round(bg.b)})`
					});
				}
			}
		}
		return { light, contrast, theme: document.documentElement.dataset.bsTheme };
	});
}
