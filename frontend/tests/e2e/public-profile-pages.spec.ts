import { test, expect } from './fixtures/coverage';
import { LigenPage } from './pages/LigenPage';
import { PublicVereinePage } from './pages/PublicVereinePage';
import { PublicMannschaftPage } from './pages/PublicMannschaftPage';
import { PublicSchuetzePage } from './pages/PublicSchuetzePage';
import { TESTLIGA, VEREIN_NAMEN, TEST_SCHUETZE_NAME } from './fixtures/test-data';

// Öffentliche Seiten — kein Login nötig (analog public-read-path.spec.ts aus Issue #21).
// Die einzigen tatsächlich verlinkten Navigationswege zu den Profilseiten sind:
//   (1) Vereine-Hub → Verein-Profil → Tabs (Vereinsinfo/Schützen)
//   (2) Liga-Hub → Tab "Statistiken"
// Mannschafts-/Schützennamen in Ergebnisliste, Tabelle-Tab und Match-Detail sind aktuell
// reiner Klartext ohne Link — dort daher keine Navigation testbar (siehe Issue #5).
test.describe('Öffentliche Profilseiten (Schütze, Mannschaft, Verein)', () => {
	test('Vereine-Hub → Verein-Profil → Mannschaft → Schütze und zurück', async ({ page }) => {
		const vereine = new PublicVereinePage(page);
		const mannschaft = new PublicMannschaftPage(page);
		const schuetze = new PublicSchuetzePage(page);

		// ── Vereine-Hub → Verein-Profil ─────────────────────────────────────
		await vereine.goto();
		await vereine.openVereinViaSuche(VEREIN_NAMEN[0]);
		await expect(page.getByRole('heading', { level: 1, name: VEREIN_NAMEN[0] })).toBeVisible();

		// ── Tab „Vereinsinfo" (Default) → Mannschafts-Link ──────────────────
		// Ein Verein kann über mehrere Saisons hinweg in derselben Liga stehen (eine Zeile
		// pro Saison) — laufende Saison steht laut Sortierung zuerst, daher .first().
		const mannschaftRow = vereine.rowByMannschaftLiga(TESTLIGA.name).first();
		await expect(mannschaftRow).toBeVisible();
		await mannschaftRow.getByRole('link').first().click();

		// ── Mannschafts-Profil ───────────────────────────────────────────────
		await expect(mannschaft.heading).toContainText(VEREIN_NAMEN[0]);
		const schuetzeRow = mannschaft.kaderRow(TEST_SCHUETZE_NAME);
		await expect(schuetzeRow).toBeVisible();
		await mannschaft.linkToSchuetze(TEST_SCHUETZE_NAME).click();

		// ── Schützen-Profil ──────────────────────────────────────────────────
		await expect(schuetze.heading).toContainText(TEST_SCHUETZE_NAME);
		// Schießt seit 2023 mit → mehrere Zeilen (eine pro Saison) in der Statistik-Tabelle.
		await expect(schuetze.statistikRows).not.toHaveCount(0);

		// ── Zurück zum Verein via Breadcrumb ─────────────────────────────────
		await schuetze.vereinBreadcrumbLink.click();
		await expect(page.getByRole('heading', { level: 1, name: VEREIN_NAMEN[0] })).toBeVisible();

		// ── Tab „Schützen" — Schnitt-Tabelle mit Link zurück zum Schützen ────
		await vereine.openTab('Schützen');
		await expect(vereine.linkToSchuetze(TEST_SCHUETZE_NAME)).toBeVisible();

		// ── Tab „Tabellenverlauf" — rendert ohne Absturz ─────────────────────
		await vereine.openTab('Tabellenverlauf');
		await expect(page.locator('.card, p.text-muted').first()).toBeVisible();
	});

	test('Liga-Hub → Statistiken-Tab → Schütze (zweiter Einstiegspunkt)', async ({ page }) => {
		const ligen = new LigenPage(page);
		const schuetze = new PublicSchuetzePage(page);

		await ligen.goto();
		await ligen.openLigaViaSuche(TESTLIGA.name);
		await ligen.openTab('Statistiken');

		// "Alle Vereine" wählen, damit Schützen aller Mannschaften (nicht nur der zufällig
		// zuerst geladenen) in der Tabelle stehen.
		await page.locator('#stat-ms-select').selectOption({ index: 0 });
		await page.getByRole('link', { name: TEST_SCHUETZE_NAME }).click();

		await expect(schuetze.heading).toContainText(TEST_SCHUETZE_NAME);
	});
});
