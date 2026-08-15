/**
 * Konstanten, die auf die Seed-Commands abgestimmt sind:
 *   - backend/accounts/management/commands/seed_e2e_user.py  (E2E_USER)
 *   - backend/accounts/management/commands/seed_testdata.py  (TESTLIGA, alle übrigen Werte)
 *
 * Diese Werte MÜSSEN mit den Seed-Commands übereinstimmen — Änderungen dort
 * (Namen, Rückennummern, Wettkampftag-Struktur) hier nachziehen.
 */

export const E2E_USER = {
	username: 'e2e_user',
	password: 'e2e-test-password'
};

// MFA-Test-User (Issue #1), angelegt von seed_e2e_user.py. Der aktuell gültige Code wird
// zur Laufzeit über GET /api/auth/mfa/debug-code geholt (siehe fixtures/mfa.ts) — kein
// Secret/Code hier hartcodiert, damit Test und Backend nie auseinanderlaufen können.
export const E2E_USER_TOTP = {
	username: 'e2e_user_totp',
	password: 'e2e-test-password'
};

export const E2E_USER_MAIL = {
	username: 'e2e_user_mail',
	password: 'e2e-test-password'
};

// Von seed_testdata per Default angelegter Ligaleiter/Superuser (--admin-username
// default 'admin') — dient in den Nachrichten-Tests als zweiter, garantiert
// vorhandener Empfänger für e2e_user (der als Staff alle User als Empfänger sieht).
export const ADMIN_USERNAME = 'admin';

export const TESTLIGA = {
	name: 'Testliga Recurve',
	// Laufende Saison (Phase=2) — einzige Saison mit unvollständigen/fehlenden Spielplänen,
	// daher Ziel für die Kernprozess-Journey (Spielplan generieren + Schusszettel eintragen).
	veranstaltungLaufendName: 'Testliga Recurve 2025',
	// Tag 4 hat laut seed_testdata rounds_done=0 → noch kein Spielplan erstellt.
	wettkampftagOhneSpielplanTag: 4,
	// Jede Mannschaft hat 5 Mannschaftsmitglieder mit Rückennummern 1–5.
	ersteDreiRueckennummern: [1, 2, 3]
};

// Für öffentliche Profilseiten-Tests (Issue #5): Rückennummer 1 von VEREIN_NAMEN[0],
// schießt in jeder Saison (2023/2024/2025) mit — liefert eine nicht-leere
// Statistiken-Tabelle auf der Schützen-Profilseite (/schuetzen/[id]).
export const TEST_SCHUETZE_NAME = 'Anna Müller';

export const VEREIN_NAMEN = [
	'SV Adler Testheim',
	'BSC Blauer Pfeil',
	'Schützenverein Eichwald',
	'SC Goldener Bogen',
	'TSV Haselbach',
	'ASV Münzenberg',
	'SV Schwarzwald-Bogner',
	'Bogensportclub Weißtal'
];
