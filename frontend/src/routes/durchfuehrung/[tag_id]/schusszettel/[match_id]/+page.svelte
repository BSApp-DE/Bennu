<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount, untrack } from 'svelte';
	import { page } from '$app/stores';
	import { goto } from '$app/navigation';
	import { auth } from '$lib/stores/auth.svelte';
	import {
		wettkampfApi,
		type Begegnung,
		type Mannschaftsmitglied,
		type Wettkampftag,
		type WettkampfMatch,
		type PasseInput,
		type MatchInput
	} from '$lib/api/wettkampf';
	import { toasts, toastFromError } from '$lib/stores/toast.svelte';
	import {
		Container,
		Button,
		Spinner,
		Badge,
		Icon,
		Card,
		CardBody,
		CardHeader
	} from '@sveltestrap/sveltestrap';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';
	import SchuetzeAuswahlPanel from '$lib/components/SchuetzeAuswahlPanel.svelte';
	import ConfirmModal from '$lib/components/ConfirmModal.svelte';

	const wettkampftagId = $derived(Number($page.params.tag_id));
	const matchId = $derived(Number($page.params.match_id));

	// ── types ─────────────────────────────────────────────────────────────────

	interface CursorPos {
		side: 'heim' | 'gast';
		schuetzeIdx: number; // 0–2
		satzIdx: number; // 0–4
		pfeilIdx: number; // 0–1
	}

	// ── state ─────────────────────────────────────────────────────────────────

	let loading = $state(true);
	let saving = $state(false);
	let phase = $state<'auswahl' | 'eingabe'>('auswahl');
	let wettkampftag = $state<Wettkampftag | null>(null);
	let isDirty = $state(false);
	let spielplan = $state<Begegnung[]>([]);

	let heimMatchId = $state(0);
	let gastMatchId = $state(0);
	let heimMannschaftId = $state<number | null>(null);
	let gastMannschaftId = $state<number | null>(null);
	let heimMannschaftName = $state('');
	let gastMannschaftName = $state('');
	let heimScheibennummer = $state(0);
	let gastScheibennummer = $state(0);
	let heimBracketParentId = $state<number | null>(null);
	let gastBracketParentId = $state<number | null>(null);
	let vorteilHeim = $state<boolean | null>(null);
	let stechenAusstehend = $state(false);

	let heimMitglieder = $state<Mannschaftsmitglied[]>([]);
	let gastMitglieder = $state<Mannschaftsmitglied[]>([]);
	let heimSel = $state<Mannschaftsmitglied[]>([]);
	let gastSel = $state<Mannschaftsmitglied[]>([]);
	let origHeimSel = $state<Mannschaftsmitglied[]>([]);
	let origGastSel = $state<Mannschaftsmitglied[]>([]);

	// vals[schuetzeIdx][satzIdx][pfeilIdx] = number | null
	function emptyVals(): (number | null)[][][] {
		return Array.from({ length: 3 }, () => Array.from({ length: 5 }, () => [null, null]));
	}

	let heimVals = $state<(number | null)[][][]>(emptyVals());
	let gastVals = $state<(number | null)[][][]>(emptyVals());
	let heimStraf = $state<number[]>([0, 0, 0, 0, 0]);
	let gastStraf = $state<number[]>([0, 0, 0, 0, 0]);

	// Traverse order: Heim completely, then Gast.
	// Within a team: Satz-by-Satz — Satz1(S1P1→P2→S2P1→P2→S3P1→P2) → Satz2 → … → Satz5
	let cursor = $state<CursorPos>({ side: 'heim', schuetzeIdx: 0, satzIdx: 0, pfeilIdx: 0 });
	let allDone = $state(false);

	// ── computed ──────────────────────────────────────────────────────────────

	function calcSatzSumme(
		vals: (number | null)[][][],
		satzIdx: number,
		straf: number
	): number | null {
		let total = 0;
		for (let si = 0; si < 3; si++) {
			const p1 = vals[si][satzIdx][0];
			const p2 = vals[si][satzIdx][1];
			if (p1 === null || p2 === null) return null;
			total += p1 + p2;
		}
		return Math.max(0, total - straf);
	}

	const satzSummen = $derived(
		Array.from({ length: 5 }, (_, satzIdx) => ({
			heim: calcSatzSumme(heimVals, satzIdx, heimStraf[satzIdx]),
			gast: calcSatzSumme(gastVals, satzIdx, gastStraf[satzIdx])
		}))
	);

	const spHeim = $derived(
		satzSummen.reduce((acc, s) => {
			if (s.heim === null || s.gast === null) return acc;
			return acc + (s.heim > s.gast ? 2 : s.heim === s.gast && s.heim > 0 ? 1 : 0);
		}, 0)
	);
	const spGast = $derived(
		satzSummen.reduce((acc, s) => {
			if (s.heim === null || s.gast === null) return acc;
			return acc + (s.gast > s.heim ? 2 : s.gast === s.heim && s.gast > 0 ? 1 : 0);
		}, 0)
	);
	const mpHeim = $derived(
		spHeim >= 6 ? 2 : spGast >= 6 ? 0 : spHeim === 5 && spGast === 5 ? 1 : null
	);
	const mpGast = $derived(
		spGast >= 6 ? 2 : spHeim >= 6 ? 0 : spHeim === 5 && spGast === 5 ? 1 : null
	);
	const canWeiter = $derived(heimSel.length === 3 && gastSel.length === 3);
	const isKoModus = $derived(wettkampftag?.league_mode === 2);
	const needsVorteil = $derived(isKoModus && spHeim === 5 && spGast === 5);

	// ── Spielplan-Navigation ──────────────────────────────────────────────────
	const sortedBegegnungen = $derived(
		[...spielplan].sort((a, b) =>
			a.number !== b.number ? a.number - b.number : a.pairing - b.pairing
		)
	);
	const currentNavIndex = $derived(sortedBegegnungen.findIndex((b) => b.match_home.id === matchId));
	const prevMatchId = $derived(
		currentNavIndex > 0 ? sortedBegegnungen[currentNavIndex - 1].match_home.id : null
	);
	const nextMatchId = $derived(
		currentNavIndex >= 0 && currentNavIndex < sortedBegegnungen.length - 1
			? sortedBegegnungen[currentNavIndex + 1].match_home.id
			: null
	);

	// Progress: 3 Schützen × 5 Sätze × 2 Pfeile × 2 Teams = 60 total
	const progress = $derived(() => {
		if (allDone) return 60;
		const teamOffset = cursor.side === 'gast' ? 30 : 0;
		return teamOffset + cursor.satzIdx * 6 + cursor.schuetzeIdx * 2 + cursor.pfeilIdx;
	});

	// ── lifecycle ─────────────────────────────────────────────────────────────

	// Kein separates onMount(loadData) — der $effect unten deckt den initialen Load
	// bereits ab (feuert sofort, sobald auth.initialized && matchId zutreffen) und lief
	// bisher redundant parallel dazu (doppelter Request bei jedem Seitenaufruf).
	$effect(() => {
		if (auth.initialized && matchId) {
			// loadData() liest auth.accessToken vor dem ersten await -> ungetrackt lassen,
			// sonst re-triggert jeder Hintergrund-Token-Refresh einen Reload mitten in der
			// Schusszettel-Eingabe und setzt den Eingabe-State zurück (Issue #134, analog zum
			// DruckModal-$effect-Muster, siehe CLAUDE.md).
			untrack(() => loadData());
		}
	});

	// Ausrichter: Schreiben nur innerhalb ±1 Tag des Wettkampftags
	// Ligaleiter (change_wettkampftag) und Staff haben immer Zugriff
	const isAusrichterZeitfensterAktiv = $derived(() => {
		if (auth.user?.is_staff || auth.hasPermission('wettkampf.change_wettkampftag')) return true;
		if (!auth.hasPermission('wettkampf.run_wettkampftag')) return true;
		if (!wettkampftag?.date) return false;
		const tagDate = new Date(wettkampftag.date);
		const today = new Date();
		tagDate.setHours(0, 0, 0, 0);
		today.setHours(0, 0, 0, 0);
		return Math.abs(tagDate.getTime() - today.getTime()) / 86400000 <= 1;
	});

	// Keyboard input: 0–9, + for 10, Backspace to delete, - zum anderen Schusszettel (Heim<->Gast)
	onMount(() => {
		function handleKey(e: KeyboardEvent) {
			if (phase !== 'eingabe') return;
			if (e.target instanceof HTMLInputElement) return;
			if (!isAusrichterZeitfensterAktiv()) return;

			if (e.key >= '0' && e.key <= '9') {
				e.preventDefault();
				enterValue(Number(e.key));
			} else if (e.key === '+') {
				e.preventDefault();
				enterValue(10);
			} else if (e.key === 'Backspace' || e.key === 'Delete') {
				e.preventDefault();
				deleteValue();
			} else if (e.key === '-') {
				e.preventDefault();
				// Wechsel zum ersten Pfeil des ersten Schützen des jeweils ANDEREN Schusszettels
				// auf dieser Seite (Heim<->Gast) — beide Scheiben werden auf derselben Seite
				// nebeneinander eingegeben, siehe #137.
				cursor = {
					side: cursor.side === 'heim' ? 'gast' : 'heim',
					schuetzeIdx: 0,
					satzIdx: 0,
					pfeilIdx: 0
				};
			}
		}
		window.addEventListener('keydown', handleKey);
		return () => window.removeEventListener('keydown', handleKey);
	});

	async function loadData() {
		isDirty = false;
		loading = true;
		phase = 'auswahl';
		heimSel = [];
		gastSel = [];
		heimVals = emptyVals();
		gastVals = emptyVals();
		heimStraf = [0, 0, 0, 0, 0];
		gastStraf = [0, 0, 0, 0, 0];
		cursor = { side: 'heim', schuetzeIdx: 0, satzIdx: 0, pfeilIdx: 0 };
		allDone = false;
		heimBracketParentId = null;
		gastBracketParentId = null;
		vorteilHeim = null;
		stechenAusstehend = false;
		try {
			const [beg, sp, wtag] = await Promise.all([
				wettkampfApi.getSchusszettel(auth.accessToken!, matchId),
				wettkampfApi.getSpielplan(auth.accessToken!, wettkampftagId),
				wettkampfApi.getWettkampftag(auth.accessToken!, wettkampftagId)
			]);
			wettkampftag = wtag;
			spielplan = sp;
			heimMatchId = beg.match_home.id;
			gastMatchId = beg.match_away.id;
			heimMannschaftId = beg.match_home.team_id;
			gastMannschaftId = beg.match_away.team_id;
			heimMannschaftName = beg.match_home.team_name ?? '';
			gastMannschaftName = beg.match_away.team_name ?? '';
			heimScheibennummer = beg.match_home.target_number;
			gastScheibennummer = beg.match_away.target_number;
			heimBracketParentId = beg.match_home.bracket_parent_home_id;
			gastBracketParentId = beg.match_away.bracket_parent_away_id;
			vorteilHeim = beg.match_home.advantage_home;
			stechenAusstehend = beg.match_home.shoot_off_pending;

			const [hm, gm] = await Promise.all([
				beg.match_home.team_id
					? wettkampfApi.listMitglieder(auth.accessToken!, beg.match_home.team_id)
					: Promise.resolve([] as Mannschaftsmitglied[]),
				beg.match_away.team_id
					? wettkampfApi.listMitglieder(auth.accessToken!, beg.match_away.team_id)
					: Promise.resolve([] as Mannschaftsmitglied[])
			]);
			heimMitglieder = hm;
			gastMitglieder = gm;

			lastSnapshot = JSON.stringify([beg.match_home, beg.match_away]);
			initTeamState(beg.match_home, hm, 'heim');
			initTeamState(beg.match_away, gm, 'gast');
			origHeimSel = [...heimSel];
			origGastSel = [...gastSel];

			if (heimSel.length === 3 && gastSel.length === 3) {
				phase = 'eingabe';
			}
		} catch (e) {
			toastFromError(e);
		} finally {
			loading = false;
		}
	}

	// Ergebnisse können extern (SiaScore) korrigiert werden, während die Seite offen ist.
	// Stilles Nachladen bei Fokus-Rückkehr und im Intervall — nur wenn lokal nichts ungespeichert ist.
	let lastSnapshot = '';
	let refreshing = false;
	async function silentRefresh() {
		if (loading || saving || refreshing || isDirty || phase !== 'eingabe' || !auth.accessToken)
			return;
		refreshing = true;
		const idAtStart = matchId;
		try {
			const beg = await wettkampfApi.getSchusszettel(auth.accessToken, idAtStart);
			// Abbruch bei Seitenwechsel, zwischenzeitlicher Eingabe oder Speichern
			if (idAtStart !== matchId || isDirty || saving || loading) return;
			const snapshot = JSON.stringify([beg.match_home, beg.match_away]);
			if (snapshot === lastSnapshot) return;
			lastSnapshot = snapshot;
			initTeamState(beg.match_home, heimMitglieder, 'heim');
			initTeamState(beg.match_away, gastMitglieder, 'gast');
			vorteilHeim = beg.match_home.advantage_home;
			stechenAusstehend = beg.match_home.shoot_off_pending;
		} catch {
			// stilles Nachladen: Fehler ignorieren
		} finally {
			refreshing = false;
		}
	}

	onMount(() => {
		const onVisible = () => {
			if (document.visibilityState === 'visible') silentRefresh();
		};
		window.addEventListener('focus', onVisible);
		document.addEventListener('visibilitychange', onVisible);
		const timer = setInterval(silentRefresh, 10000);
		return () => {
			window.removeEventListener('focus', onVisible);
			document.removeEventListener('visibilitychange', onVisible);
			clearInterval(timer);
		};
	});

	function initTeamState(
		matchData: WettkampfMatch,
		mitglieder: Mannschaftsmitglied[],
		side: 'heim' | 'gast'
	) {
		if (matchData.volleys.length === 0) return;
		const seenIds: number[] = [];
		for (const p of matchData.volleys) {
			if (!seenIds.includes(p.team_member_id)) seenIds.push(p.team_member_id);
		}
		const sel = seenIds
			.map((id) => mitglieder.find((mm) => mm.id === id))
			.filter(Boolean) as Mannschaftsmitglied[];
		const vals = emptyVals();
		for (const p of matchData.volleys) {
			const si = seenIds.indexOf(p.team_member_id);
			if (si >= 0 && si < 3 && p.sequence_number >= 1 && p.sequence_number <= 5) {
				vals[si][p.sequence_number - 1][0] = p.ring_value_arrow1;
				vals[si][p.sequence_number - 1][1] = p.ring_value_arrow2;
			}
		}
		const straf = [
			matchData.penalty_points_set1,
			matchData.penalty_points_set2,
			matchData.penalty_points_set3,
			matchData.penalty_points_set4,
			matchData.penalty_points_set5
		];
		if (side === 'heim') {
			heimSel = sel;
			heimVals = vals;
			heimStraf = straf;
		} else {
			gastSel = sel;
			gastVals = vals;
			gastStraf = straf;
		}
	}

	// ── schützenauswahl ───────────────────────────────────────────────────────

	let heimNrInput = $state('');
	let gastNrInput = $state('');
	let schuetzenAendernModalOpen = $state(false);
	let schuetzenAendernLoeschenLoading = $state(false);

	function toggleHeim(mm: Mannschaftsmitglied) {
		const idx = heimSel.findIndex((s) => s.id === mm.id);
		if (idx >= 0) heimSel = heimSel.filter((s) => s.id !== mm.id);
		else if (heimSel.length < 3) heimSel = [...heimSel, mm];
	}

	function toggleGast(mm: Mannschaftsmitglied) {
		const idx = gastSel.findIndex((s) => s.id === mm.id);
		if (idx >= 0) gastSel = gastSel.filter((s) => s.id !== mm.id);
		else if (gastSel.length < 3) gastSel = [...gastSel, mm];
	}

	function swapHeim(i: number, j: number) {
		const arr = [...heimSel];
		[arr[i], arr[j]] = [arr[j], arr[i]];
		heimSel = arr;
	}

	function swapGast(i: number, j: number) {
		const arr = [...gastSel];
		[arr[i], arr[j]] = [arr[j], arr[i]];
		gastSel = arr;
	}

	function selectByNummer(input: string, side: 'heim' | 'gast') {
		const nr = parseInt(input, 10);
		if (isNaN(nr)) return;
		const mitglieder = side === 'heim' ? heimMitglieder : gastMitglieder;
		const mm = mitglieder.find((m) => m.back_number === nr);
		if (!mm) return;
		if (side === 'heim') {
			toggleHeim(mm);
			heimNrInput = '';
		} else {
			toggleGast(mm);
			gastNrInput = '';
		}
	}

	function selectionChanged(): boolean {
		// Frisches Match ohne jemals zugeordnete Schützen (beide Seiten ohne Passen geladen,
		// siehe initTeamState) ist keine "Änderung", sondern die Erstauswahl — es gibt nichts
		// zu verlieren, der Bestätigungsdialog (Issue #139) wäre hier nur Reibung ohne Nutzen.
		if (origHeimSel.length === 0 && origGastSel.length === 0) return false;
		if (heimSel.length !== origHeimSel.length || gastSel.length !== origGastSel.length) return true;
		const origHeimIds = new Set(origHeimSel.map((s) => s.id));
		const origGastIds = new Set(origGastSel.map((s) => s.id));
		return (
			heimSel.some((s) => !origHeimIds.has(s.id)) || gastSel.some((s) => !origGastIds.has(s.id))
		);
	}

	function proceedToEingabe() {
		cursor = { side: 'heim', schuetzeIdx: 0, satzIdx: 0, pfeilIdx: 0 };
		allDone = false;
		phase = 'eingabe';
	}

	function startEingabe() {
		if (selectionChanged()) {
			schuetzenAendernModalOpen = true;
			return;
		}
		proceedToEingabe();
	}

	// Option "Neu eingeben": bisheriges Auto-Löschen-Verhalten, jetzt hinter Rückfrage (Issue #139).
	async function onSchuetzenAendernLoeschen() {
		schuetzenAendernLoeschenLoading = true;
		heimVals = emptyVals();
		gastVals = emptyVals();
		heimStraf = [0, 0, 0, 0, 0];
		gastStraf = [0, 0, 0, 0, 0];
		try {
			await wettkampfApi.saveSchusszettel(auth.accessToken!, {
				match_home: buildMatchInput(heimMatchId, heimSel, emptyVals(), [0, 0, 0, 0, 0]),
				match_away: buildMatchInput(gastMatchId, gastSel, emptyVals(), [0, 0, 0, 0, 0])
			});
		} catch {
			// proceed even if backend clear fails
		}
		origHeimSel = [...heimSel];
		origGastSel = [...gastSel];
		schuetzenAendernLoeschenLoading = false;
		schuetzenAendernModalOpen = false;
		proceedToEingabe();
	}

	// Option "Übernehmen": heimVals/gastVals bleiben unverändert - sie sind bereits
	// positional (schuetzeIdx), nicht per Schützen-ID indiziert, daher landen die
	// vorhandenen Pfeilwerte beim Speichern automatisch beim jeweils neuen Schützen
	// derselben Position (Issue #139).
	function onSchuetzenAendernUebernehmen() {
		origHeimSel = [...heimSel];
		origGastSel = [...gastSel];
		schuetzenAendernModalOpen = false;
		proceedToEingabe();
	}

	function onSchuetzenAendernAbbrechen() {
		schuetzenAendernModalOpen = false;
	}

	// ── keyboard input ────────────────────────────────────────────────────────

	function setCurrentVal(val: number | null) {
		const { side, schuetzeIdx, satzIdx, pfeilIdx } = cursor;
		if (side === 'heim') heimVals[schuetzeIdx][satzIdx][pfeilIdx] = val;
		else gastVals[schuetzeIdx][satzIdx][pfeilIdx] = val;
	}

	function enterValue(val: number) {
		isDirty = true;
		setCurrentVal(val);
		advance();
	}

	function deleteValue() {
		isDirty = true;
		setCurrentVal(null);
		retreat();
	}

	// Traverse: Satz-by-Satz — within each Satz all 3 Schützen, then next Satz
	function advance() {
		const c = cursor;
		if (c.pfeilIdx === 0) {
			cursor = { ...c, pfeilIdx: 1 };
			return;
		}
		if (c.schuetzeIdx < 2) {
			cursor = { ...c, schuetzeIdx: c.schuetzeIdx + 1, pfeilIdx: 0 };
			return;
		}
		if (c.satzIdx < 4) {
			cursor = { ...c, satzIdx: c.satzIdx + 1, schuetzeIdx: 0, pfeilIdx: 0 };
			return;
		}
		if (c.side === 'heim') {
			cursor = { side: 'gast', schuetzeIdx: 0, satzIdx: 0, pfeilIdx: 0 };
			return;
		}
		allDone = true;
	}

	function retreat() {
		if (allDone) {
			allDone = false;
			cursor = { side: 'gast', schuetzeIdx: 2, satzIdx: 4, pfeilIdx: 1 };
			return;
		}
		const c = cursor;
		if (c.pfeilIdx === 1) {
			cursor = { ...c, pfeilIdx: 0 };
			return;
		}
		if (c.schuetzeIdx > 0) {
			cursor = { ...c, schuetzeIdx: c.schuetzeIdx - 1, pfeilIdx: 1 };
			return;
		}
		if (c.satzIdx > 0) {
			cursor = { ...c, satzIdx: c.satzIdx - 1, schuetzeIdx: 2, pfeilIdx: 1 };
			return;
		}
		if (c.side === 'gast') {
			cursor = { side: 'heim', schuetzeIdx: 2, satzIdx: 4, pfeilIdx: 1 };
		}
	}

	function clickCell(
		side: 'heim' | 'gast',
		schuetzeIdx: number,
		satzIdx: number,
		pfeilIdx: number
	) {
		cursor = { side, schuetzeIdx, satzIdx, pfeilIdx };
		allDone = false;
	}

	function isCursor(
		side: 'heim' | 'gast',
		schuetzeIdx: number,
		satzIdx: number,
		pfeilIdx: number
	): boolean {
		return (
			!allDone &&
			cursor.side === side &&
			cursor.schuetzeIdx === schuetzeIdx &&
			cursor.satzIdx === satzIdx &&
			cursor.pfeilIdx === pfeilIdx
		);
	}

	function displayVal(val: number | null): string {
		if (val === null) return '—';
		return String(val);
	}

	// Im KO-Modus: Mannschaft noch nicht zugewiesen → "Sieger aus Runde X, Begegnung Y" anzeigen
	function siegerPlaceholder(parentMatchId: number | null): string | null {
		if (!parentMatchId) return null;
		for (const b of spielplan) {
			if (b.match_home.id === parentMatchId || b.match_away.id === parentMatchId) {
				return $_('schusszettel.sieger_aus', { values: { nr: b.number, begegnung: b.pairing } });
			}
		}
		return null;
	}

	function satzSumClass(satzIdx: number, side: 'heim' | 'gast'): string {
		const sh = satzSummen[satzIdx].heim;
		const sg = satzSummen[satzIdx].gast;
		if (sh === null || sg === null) return 'text-muted';
		if (side === 'heim')
			return sh > sg
				? 'text-success fw-bold'
				: sh < sg
					? 'text-danger'
					: sh > 0
						? 'text-warning fw-bold'
						: '';
		return sg > sh
			? 'text-success fw-bold'
			: sg < sh
				? 'text-danger'
				: sg > 0
					? 'text-warning fw-bold'
					: '';
	}

	// ── save ──────────────────────────────────────────────────────────────────

	function buildMatchInput(
		id: number,
		sel: Mannschaftsmitglied[],
		vals: (number | null)[][][],
		straf: number[],
		vorteil: boolean | null = null
	): MatchInput {
		const passen: PasseInput[] = [];
		for (let si = 0; si < sel.length; si++) {
			for (let satz = 0; satz < 5; satz++) {
				passen.push({
					team_member_id: sel[si].id,
					sequence_number: satz + 1,
					ring_value_arrow1: vals[si][satz][0],
					ring_value_arrow2: vals[si][satz][1]
				});
			}
		}
		return {
			id,
			penalty_points_set1: straf[0],
			penalty_points_set2: straf[1],
			penalty_points_set3: straf[2],
			penalty_points_set4: straf[3],
			penalty_points_set5: straf[4],
			volleys: passen,
			advantage_home: vorteil
		};
	}

	async function save() {
		saving = true;
		try {
			await wettkampfApi.saveSchusszettel(auth.accessToken!, {
				match_home: buildMatchInput(heimMatchId, heimSel, heimVals, heimStraf, vorteilHeim),
				match_away: buildMatchInput(gastMatchId, gastSel, gastVals, gastStraf, vorteilHeim)
			});
			isDirty = false;
			toasts.success($_('schusszettel.saved'));
		} catch (e) {
			toastFromError(e);
		} finally {
			saving = false;
		}
	}

	function navigateToMatch(newMatchId: number) {
		if (isDirty && !window.confirm($_('schusszettel.nav_unsaved_warning'))) return;
		goto(`/durchfuehrung/${wettkampftagId}/schusszettel/${newMatchId}`);
	}

	const SAETZE = [0, 1, 2, 3, 4] as const;
	const SCHUETZEN = [0, 1, 2] as const;
</script>

<Container xl class="py-4">
	<Breadcrumb
		items={[
			{ label: $_('durchfuehrung.nav'), href: '/durchfuehrung' },
			{ label: $_('durchfuehrung.title'), href: `/durchfuehrung/${wettkampftagId}` },
			{ label: $_('schusszettel.title') }
		]}
	/>

	<div class="d-flex align-items-center gap-2 mb-4 flex-wrap">
		<h1 class="h4 mb-0">{$_('schusszettel.title')}</h1>
		{#if !loading && heimMannschaftName && gastMannschaftName}
			<span class="text-muted">— {heimMannschaftName} vs. {gastMannschaftName}</span>
		{/if}
		{#if sortedBegegnungen.length > 0 && currentNavIndex >= 0}
			<span class="badge bg-secondary-subtle text-secondary-emphasis ms-auto">
				{$_('schusszettel.nav_position', {
					values: { current: currentNavIndex + 1, total: sortedBegegnungen.length }
				})}
			</span>
		{/if}
	</div>

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else if phase === 'auswahl'}
		<!-- ── Phase 1: Schützenauswahl ───────────────────────────────────────── -->
		<div class="row g-4 mb-4">
			<div class="col-md-6">
				<SchuetzeAuswahlPanel
					scheibennummer={heimScheibennummer}
					mannschaftName={heimMannschaftName}
					mannschaftId={heimMannschaftId}
					mitglieder={heimMitglieder}
					selected={heimSel}
					bind:nrInput={heimNrInput}
					color="primary"
					inputId="heim-nr-input"
					siegerPlaceholderText={siegerPlaceholder(heimBracketParentId)}
					ontoggle={toggleHeim}
					onswap={swapHeim}
					onselectbynr={(nr) => selectByNummer(nr, 'heim')}
				/>
			</div>
			<div class="col-md-6">
				<SchuetzeAuswahlPanel
					scheibennummer={gastScheibennummer}
					mannschaftName={gastMannschaftName}
					mannschaftId={gastMannschaftId}
					mitglieder={gastMitglieder}
					selected={gastSel}
					bind:nrInput={gastNrInput}
					color="secondary"
					inputId="gast-nr-input"
					siegerPlaceholderText={siegerPlaceholder(gastBracketParentId)}
					ontoggle={toggleGast}
					onswap={swapGast}
					onselectbynr={(nr) => selectByNummer(nr, 'gast')}
				/>
			</div>
		</div>

		<div class="d-flex gap-2 flex-wrap">
			<Button color="outline-secondary" href="/durchfuehrung/{wettkampftagId}">
				<Icon name="arrow-left" class="me-1" />{$_('schusszettel.back')}
			</Button>
			<Button color="success" onclick={startEingabe} disabled={!canWeiter}>
				<Icon name="arrow-right" class="me-1" />{$_('schusszettel.auswahl_weiter')}
			</Button>
			<div class="ms-auto d-flex gap-2">
				<Button
					color="outline-primary"
					size="sm"
					disabled={!prevMatchId}
					onclick={() => prevMatchId && navigateToMatch(prevMatchId)}
				>
					<Icon name="chevron-left" class="me-1" />{$_('schusszettel.nav_prev')}
				</Button>
				<Button
					color="outline-primary"
					size="sm"
					disabled={!nextMatchId}
					onclick={() => nextMatchId && navigateToMatch(nextMatchId)}
				>
					{$_('schusszettel.nav_next')}<Icon name="chevron-right" class="ms-1" />
				</Button>
			</div>
		</div>
	{:else}
		<!-- ── Phase 2: Eingabe ───────────────────────────────────────────────── -->

		<div
			data-testid="cursor-status"
			class="mb-3 p-3 rounded border {allDone
				? 'border-success bg-success-subtle'
				: cursor.side === 'heim'
					? 'border-primary bg-primary-subtle'
					: 'border-secondary bg-secondary-subtle'}"
		>
			{#if allDone}
				<div class="d-flex align-items-center gap-2">
					<Icon name="check-circle-fill" class="text-success fs-5" />
					<span class="fw-semibold">Alle Pfeile eingegeben — Strafpunkte prüfen und speichern.</span
					>
				</div>
			{:else}
				<div class="d-flex align-items-center gap-3 flex-wrap">
					<div>
						<span class="badge {cursor.side === 'heim' ? 'bg-primary' : 'bg-secondary'} me-1">
							{cursor.side === 'heim'
								? $_('schusszettel.scheibe', { values: { nr: heimScheibennummer } })
								: $_('schusszettel.scheibe', { values: { nr: gastScheibennummer } })}
						</span>
						{#if (cursor.side === 'heim' ? heimSel : gastSel)[cursor.schuetzeIdx]?.back_number != null}
							<span class="fw-bold me-1 text-muted"
								>#{(cursor.side === 'heim' ? heimSel : gastSel)[cursor.schuetzeIdx]
									.back_number}</span
							>
						{/if}
						<span class="fw-semibold">
							{(cursor.side === 'heim' ? heimSel : gastSel)[cursor.schuetzeIdx]?.member_name ?? '—'}
						</span>
					</div>
					<div class="text-muted">
						Satz {cursor.satzIdx + 1} · Pfeil {cursor.pfeilIdx + 1}
					</div>
					<div class="ms-auto d-flex align-items-center gap-2" style="min-width:140px">
						<div class="progress flex-grow-1" style="height:6px">
							<div class="progress-bar" style="width:{(progress() / 60) * 100}%"></div>
						</div>
						<small class="text-muted text-nowrap">{progress()} / 60</small>
					</div>
				</div>
			{/if}
		</div>

		<p class="text-muted small mb-3">
			<Icon name="keyboard" class="me-1" />Numpad: <kbd>0</kbd>–<kbd>9</kbd> · <kbd>+</kbd> für 10 ·
			<kbd>Backspace</kbd> löschen · <kbd>-</kbd> zum anderen Schusszettel · Klick auf Zelle springt Cursor
		</p>

		<!-- Heim Tabelle -->
		<Card class="mb-3 shadow-sm border-0">
			<CardHeader class="bg-transparent fw-semibold d-flex align-items-center gap-2">
				<Badge color="primary"
					>{$_('schusszettel.scheibe', { values: { nr: heimScheibennummer } })}</Badge
				>
				{heimMannschaftName}
			</CardHeader>
			<CardBody class="p-0">
				<div class="table-responsive">
					<table class="table table-sm table-bordered align-middle mb-0">
						<thead class="table-light">
							<tr>
								<th class="ps-3" style="min-width:130px">{$_('schusszettel.schuetze')}</th>
								{#each SAETZE as satzIdx}
									<th class="text-center" colspan="2">Satz {satzIdx + 1}</th>
								{/each}
							</tr>
							<tr class="table-light">
								<th class="ps-3"></th>
								{#each SAETZE as _si}
									<th class="text-center small text-muted" style="min-width:38px">P1</th>
									<th class="text-center small text-muted" style="min-width:38px">P2</th>
								{/each}
							</tr>
						</thead>
						<tbody>
							{#each SCHUETZEN as si}
								<tr>
									<td class="ps-3 text-nowrap small">
										{#if heimSel[si]?.back_number !== null && heimSel[si]?.back_number !== undefined}
											<span class="badge bg-secondary me-1">{heimSel[si].back_number}</span>
										{/if}
										{heimSel[si]?.member_name ?? '—'}
									</td>
									{#each SAETZE as satzIdx}
										<td
											class="text-center p-1 {isCursor('heim', si, satzIdx, 0)
												? 'cell-active'
												: ''}"
											onclick={() => clickCell('heim', si, satzIdx, 0)}
											style="cursor:pointer"
										>
											{displayVal(heimVals[si][satzIdx][0])}
										</td>
										<td
											class="text-center p-1 {isCursor('heim', si, satzIdx, 1)
												? 'cell-active'
												: ''}"
											onclick={() => clickCell('heim', si, satzIdx, 1)}
											style="cursor:pointer"
										>
											{displayVal(heimVals[si][satzIdx][1])}
										</td>
									{/each}
								</tr>
							{/each}
							<!-- Strafpunkte -->
							<tr class="table-light">
								<td class="ps-3 small text-muted">{$_('schusszettel.strafpunkte')}</td>
								{#each SAETZE as satzIdx}
									<td colspan="2" class="text-center p-1">
										<input
											type="number"
											min="0"
											class="form-control form-control-sm text-center p-0"
											style="width:52px;margin:auto"
											bind:value={heimStraf[satzIdx]}
										/>
									</td>
								{/each}
							</tr>
							<!-- Satzsummen -->
							<tr class="fw-semibold">
								<td class="ps-3 small">Σ</td>
								{#each SAETZE as satzIdx}
									<td colspan="2" class="text-center {satzSumClass(satzIdx, 'heim')}">
										{satzSummen[satzIdx].heim !== null ? satzSummen[satzIdx].heim : '—'}
									</td>
								{/each}
							</tr>
						</tbody>
					</table>
				</div>
			</CardBody>
		</Card>

		<!-- Gast Tabelle -->
		<Card class="mb-3 shadow-sm border-0">
			<CardHeader class="bg-transparent fw-semibold d-flex align-items-center gap-2">
				<Badge color="secondary"
					>{$_('schusszettel.scheibe', { values: { nr: gastScheibennummer } })}</Badge
				>
				{gastMannschaftName}
			</CardHeader>
			<CardBody class="p-0">
				<div class="table-responsive">
					<table class="table table-sm table-bordered align-middle mb-0">
						<thead class="table-light">
							<tr>
								<th class="ps-3" style="min-width:130px">{$_('schusszettel.schuetze')}</th>
								{#each SAETZE as satzIdx}
									<th class="text-center" colspan="2">Satz {satzIdx + 1}</th>
								{/each}
							</tr>
							<tr class="table-light">
								<th class="ps-3"></th>
								{#each SAETZE as _si}
									<th class="text-center small text-muted" style="min-width:38px">P1</th>
									<th class="text-center small text-muted" style="min-width:38px">P2</th>
								{/each}
							</tr>
						</thead>
						<tbody>
							{#each SCHUETZEN as si}
								<tr>
									<td class="ps-3 text-nowrap small">
										{#if gastSel[si]?.back_number !== null && gastSel[si]?.back_number !== undefined}
											<span class="badge bg-secondary me-1">{gastSel[si].back_number}</span>
										{/if}
										{gastSel[si]?.member_name ?? '—'}
									</td>
									{#each SAETZE as satzIdx}
										<td
											class="text-center p-1 {isCursor('gast', si, satzIdx, 0)
												? 'cell-active'
												: ''}"
											onclick={() => clickCell('gast', si, satzIdx, 0)}
											style="cursor:pointer"
										>
											{displayVal(gastVals[si][satzIdx][0])}
										</td>
										<td
											class="text-center p-1 {isCursor('gast', si, satzIdx, 1)
												? 'cell-active'
												: ''}"
											onclick={() => clickCell('gast', si, satzIdx, 1)}
											style="cursor:pointer"
										>
											{displayVal(gastVals[si][satzIdx][1])}
										</td>
									{/each}
								</tr>
							{/each}
							<!-- Strafpunkte -->
							<tr class="table-light">
								<td class="ps-3 small text-muted">{$_('schusszettel.strafpunkte')}</td>
								{#each SAETZE as satzIdx}
									<td colspan="2" class="text-center p-1">
										<input
											type="number"
											min="0"
											class="form-control form-control-sm text-center p-0"
											style="width:52px;margin:auto"
											bind:value={gastStraf[satzIdx]}
										/>
									</td>
								{/each}
							</tr>
							<!-- Satzsummen -->
							<tr class="fw-semibold">
								<td class="ps-3 small">Σ</td>
								{#each SAETZE as satzIdx}
									<td colspan="2" class="text-center {satzSumClass(satzIdx, 'gast')}">
										{satzSummen[satzIdx].gast !== null ? satzSummen[satzIdx].gast : '—'}
									</td>
								{/each}
							</tr>
						</tbody>
					</table>
				</div>
			</CardBody>
		</Card>

		<!-- Ergebniszusammenfassung -->
		<Card class="mb-3 shadow-sm border-0">
			<CardBody>
				<div class="row text-center g-3 align-items-center">
					<div class="col-4">
						<div class="text-muted small mb-1">{heimMannschaftName}</div>
						<div class="display-6 fw-bold">{spHeim}</div>
						<div class="text-muted small">{$_('schusszettel.satzpunkte')}</div>
					</div>
					<div class="col-4">
						{#if mpHeim !== null && mpGast !== null}
							<!-- Je Seite ein eigenes Badge (wie im Spielplan): Sieger grün, Verlierer rot, sonst grau -->
							<div class="d-flex align-items-center justify-content-center gap-2 fs-3">
								<Badge
									data-testid="mp-heim"
									color={mpHeim === 2 ? 'success' : mpHeim === 0 ? 'danger' : 'secondary'}
									class="px-4 py-2"
								>
									{mpHeim}
								</Badge>
								<span class="text-muted">:</span>
								<Badge
									data-testid="mp-gast"
									color={mpGast === 2 ? 'success' : mpGast === 0 ? 'danger' : 'secondary'}
									class="px-4 py-2"
								>
									{mpGast}
								</Badge>
								<span class="text-muted fs-6">MP</span>
							</div>
						{:else}
							<span class="badge bg-body-tertiary text-muted border fs-4">— : — MP</span>
						{/if}
					</div>
					<div class="col-4">
						<div class="text-muted small mb-1">{gastMannschaftName}</div>
						<div class="display-6 fw-bold">{spGast}</div>
						<div class="text-muted small">{$_('schusszettel.satzpunkte')}</div>
					</div>
				</div>
			</CardBody>
		</Card>

		<!-- Stechen bei 5:5-Satzgleichstand (KO-Modus) -->
		{#if needsVorteil}
			<Card class="mb-3 shadow-sm {stechenAusstehend ? 'border-warning' : 'border-0'}">
				<CardBody>
					{#if stechenAusstehend}
						<div class="alert alert-warning py-2 px-3 mb-3 d-flex align-items-center gap-2">
							<Icon name="exclamation-triangle" />
							<span class="small">{$_('schusszettel.stechen_ausstehend_warning')}</span>
						</div>
					{/if}
					<p class="fw-semibold mb-1">{$_('schusszettel.stechen_title')}</p>
					<p class="text-muted small mb-3">{$_('schusszettel.stechen_hint')}</p>
					<div class="d-flex gap-2 flex-wrap">
						<Button
							color={vorteilHeim === true ? 'primary' : 'outline-primary'}
							onclick={() => {
								vorteilHeim = true;
								isDirty = true;
							}}
						>
							{heimMannschaftName}
							{$_('schusszettel.stechen_gewinner')}
						</Button>
						<Button
							color={vorteilHeim === false ? 'secondary' : 'outline-secondary'}
							onclick={() => {
								vorteilHeim = false;
								isDirty = true;
							}}
						>
							{gastMannschaftName}
							{$_('schusszettel.stechen_gewinner')}
						</Button>
					</div>
					{#if vorteilHeim === null}
						<p class="text-danger small mt-2 mb-0">{$_('schusszettel.stechen_required')}</p>
					{/if}
				</CardBody>
			</Card>
		{/if}

		<!-- Aktionen -->
		{#if auth.hasPermission('wettkampf.run_wettkampftag') && !isAusrichterZeitfensterAktiv()}
			<div class="alert alert-warning py-2 px-3 mb-3 d-flex align-items-center gap-2">
				<Icon name="clock" />
				<span class="small">Ergebnisse können nur am Wettkampftag (±1 Tag) gespeichert werden.</span
				>
			</div>
		{/if}
		<div class="d-flex gap-2 align-items-center flex-wrap">
			<Button color="outline-secondary" href="/durchfuehrung/{wettkampftagId}">
				<Icon name="arrow-left" class="me-1" />{$_('schusszettel.back')}
			</Button>
			<Button color="outline-secondary" onclick={() => (phase = 'auswahl')}>
				<Icon name="people" class="me-1" />{$_('schusszettel.zurueck_auswahl')}
			</Button>
			<Button
				color="success"
				onclick={save}
				disabled={saving ||
					!isAusrichterZeitfensterAktiv() ||
					(needsVorteil && vorteilHeim === null)}
			>
				{#if saving}
					<Spinner size="sm" class="me-1" />{$_('schusszettel.saving')}
				{:else}
					<Icon name="floppy" class="me-1" />{$_('schusszettel.save')}
				{/if}
			</Button>
			<div class="ms-auto d-flex gap-2">
				<Button
					color="outline-primary"
					size="sm"
					disabled={!prevMatchId}
					onclick={() => prevMatchId && navigateToMatch(prevMatchId)}
				>
					<Icon name="chevron-left" class="me-1" />{$_('schusszettel.nav_prev')}
				</Button>
				<Button
					color="outline-primary"
					size="sm"
					disabled={!nextMatchId}
					onclick={() => nextMatchId && navigateToMatch(nextMatchId)}
				>
					{$_('schusszettel.nav_next')}<Icon name="chevron-right" class="ms-1" />
				</Button>
			</div>
		</div>
	{/if}
</Container>

<ConfirmModal
	open={schuetzenAendernModalOpen}
	title={$_('schusszettel.schuetzen_aendern_title')}
	message={$_('schusszettel.schuetzen_aendern_message')}
	confirmLabel={$_('schusszettel.schuetzen_aendern_loeschen')}
	confirmColor="danger"
	secondaryLabel={$_('schusszettel.schuetzen_aendern_uebernehmen')}
	secondaryColor="primary"
	secondaryIcon="arrow-repeat"
	loading={schuetzenAendernLoeschenLoading}
	onConfirm={onSchuetzenAendernLoeschen}
	onSecondary={onSchuetzenAendernUebernehmen}
	onCancel={onSchuetzenAendernAbbrechen}
/>

<style>
	:global(.cell-active) {
		background-color: var(--bs-warning-bg-subtle) !important;
		outline: 2px solid #fd7e14 !important;
		outline-offset: -2px;
	}
</style>
