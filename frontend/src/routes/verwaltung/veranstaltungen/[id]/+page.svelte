<script lang="ts">
	import { _ } from 'svelte-i18n';
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { page } from '$app/stores';
	import { auth } from '$lib/stores/auth.svelte';
	import {
		wettkampfApi,
		type Veranstaltung,
		type Wettkampftag,
		type CreateWettkampftagData,
		type Mannschaft,
		type SpielplanTemplateRow,
		type VorjahresMannschaftenResponse,
		type EinsatzMitglied
	} from '$lib/api/wettkampf';
	import { vereineApi, type Verein } from '$lib/api/vereinsverwaltung';
	import { druckvorlagenApi, type DruckVorlage, type DokumentTyp } from '$lib/api/druckvorlagen';
	import { toasts, toastFromError } from '$lib/stores/toast.svelte';
	import {
		Container,
		Button,
		Spinner,
		Badge,
		Icon,
		Form,
		FormGroup,
		Label,
		Input,
		Card,
		CardBody,
		CardHeader
	} from '@sveltestrap/sveltestrap';
	import ConfirmModal from '$lib/components/ConfirmModal.svelte';
	import VorjahrModal from '$lib/components/VorjahrModal.svelte';
	import EinsatzuebersichtModal from '$lib/components/EinsatzuebersichtModal.svelte';
	import Breadcrumb from '$lib/components/Breadcrumb.svelte';
	import FormField from '$lib/components/FormField.svelte';
	import FormFooter from '$lib/components/FormFooter.svelte';
	import DruckModal from '$lib/components/DruckModal.svelte';

	const PHASE_COLORS: Record<number, string> = { 1: 'secondary', 2: 'primary', 3: 'success' };
	const GROESSE_OPTIONS = [4, 6, 8];
	// Alle PDFme-Dokumenttypen (Backend: _PDFME_DOKUMENTE) — für jeden kann der Ligaleiter hier
	// eine veranstaltungsbezogene Standardvorlage setzen, die für Sportleiter/Ausrichter greift
	// (Issue #95), statt der globalen ist_standard-Vorlage.
	const STANDARD_VORLAGE_TYPEN: DokumentTyp[] = [
		'rueckennummern',
		'lizenzen',
		'setzliste',
		'bogenkontrollliste',
		'meldezettel',
		'schusszettel',
		'urkunde',
		'mannschaftsschild',
		'aushang'
	];

	const isNew = $derived($page.params.id === 'neu');
	const veranstaltungId = $derived(isNew ? null : Number($page.params.id));

	const canEdit = $derived(
		!!(
			auth.user?.is_staff ||
			auth.hasPermission(isNew ? 'wettkampf.add_veranstaltung' : 'wettkampf.change_veranstaltung')
		)
	);

	// Einsatzübersicht ist eine Regelkonformitätsprüfung — nur dem Ligaleiter zugänglich (Issue #31)
	const canViewEinsatzuebersicht = $derived(
		!!(auth.user?.is_staff || auth.hasPermission('wettkampf.change_liga'))
	);

	$effect(() => {
		if (auth.initialized && !canEdit) goto('/verwaltung/veranstaltungen');
	});

	// ── form state ────────────────────────────────────────────────────────────

	let veranstaltung = $state<Veranstaltung | null>(null);
	let name = $state('');
	let sportjahr = $state<number>(new Date().getFullYear());
	// ── Saison-Anzeige unter dem Sportjahr-Feld (gleiches Label wie verwaltung/einstellungen) ──
	let saisonLabel = $derived(
		sportjahr && sportjahr >= 1900 && sportjahr <= 2100 ? `${sportjahr}/${sportjahr + 1}` : null
	);
	let ligaId = $state<number | null>(null);
	let meldedeadline = $state('');
	let groesse = $state<4 | 6 | 8>(8);
	let phase = $state<1 | 2 | 3>(1);
	let startgeld = $state<number>(0);
	let aufstiegsplaetze = $state<number>(0);
	let abstiegsplaetze = $state<number>(0);

	// ── Abrechnung (Startgeld-Druck, Issue #14) ──────────────────────────────
	let druckModalAbrechnungOpen = $state(false);

	// ── reference data ────────────────────────────────────────────────────────

	let ligen = $state<{ id: number; name: string; discipline_id: number }[]>([]);

	// ── wettkampftage ─────────────────────────────────────────────────────────

	let wettkampftage = $state<Wettkampftag[]>([]);
	let vereine = $state<Verein[]>([]);
	let showAddTag = $state(false);
	// veranstaltung_id wird beim Anlegen mitgeschickt (URL-Konflikt-Fix)
	const emptyTag = (): CreateWettkampftagData => ({
		event_id: veranstaltungId ?? 0,
		day_number: 1,
		date: '',
		street: '',
		postal_code: '',
		location_name: '',
		location_info: '',
		start_time: '',
		host_id: null,
		host_authorized: true
	});
	let newTag = $state<CreateWettkampftagData>(emptyTag());
	let editingTagId = $state<number | null>(null);
	let editTagData = $state<Partial<Wettkampftag>>({});
	let savingTag = $state(false);
	let deleteTagTarget = $state<Wettkampftag | null>(null);
	// Issue #82 — Bestätigung vor Phasenwechsel (eigene ConfirmModal-Instanz, Konvention Issue #18/#20)
	let phaseTarget = $state<1 | 2 | 3 | null>(null);
	let phaseChanging = $state(false);
	let deletingTag = $state(false);

	// ── Mannschaften ─────────────────────────────────────────────────────────
	/** In der Veranstaltung eingeschriebene Mannschaften */
	let mannschaften = $state<Mannschaft[]>([]);
	/** Pool-Mannschaften des gleichen Sportjahres (noch nicht eingeschrieben) */
	let poolMannschaften = $state<Mannschaft[]>([]);
	let selectedPoolId = $state<number | null>(null);
	let assigningId = $state<number | null>(null);
	let unassigningId = $state<number | null>(null);
	let addingPlatzhalter = $state(false);
	let showPoolSelect = $state(false);
	let editingNummerId = $state<number | null>(null);
	let editNummerValue = $state<number>(1);
	let savingNummer = $state(false);

	// ── Vorjahres-Übernahme ───────────────────────────────────────────────────
	let showVorjahrModal = $state(false);
	let vorjahresDaten = $state<VorjahresMannschaftenResponse | null>(null);
	let loadingVorjahr = $state(false);
	let uebernehmend = $state(false);
	let gleichesJahr = $state(false);

	// ── Einsatzübersicht ─────────────────────────────────────────────────────
	let showEinsatzModal = $state(false);
	let einsatzDaten = $state<EinsatzMitglied[] | null>(null);
	let loadingEinsatz = $state(false);

	// ── Standardvorlagen (Issue #95) ──────────────────────────────────────────

	let druckvorlagenByTyp = $state<Record<string, DruckVorlage[]>>({});
	let standardVorlageSelection = $state<Record<string, number | null>>({});
	let savingStandardVorlagen = $state(false);

	async function loadStandardVorlagen(va: Veranstaltung) {
		const lists = await Promise.all(
			STANDARD_VORLAGE_TYPEN.map((typ) => druckvorlagenApi.list(auth.accessToken!, typ))
		);
		druckvorlagenByTyp = Object.fromEntries(
			STANDARD_VORLAGE_TYPEN.map((typ, i) => [typ, lists[i]])
		);
		standardVorlageSelection = Object.fromEntries(
			STANDARD_VORLAGE_TYPEN.map((typ) => [
				typ,
				(va.default_templates ?? []).find((sv) => sv.document_type === typ)?.template_id ?? null
			])
		);
	}

	async function saveStandardVorlagen() {
		if (!veranstaltungId) return;
		savingStandardVorlagen = true;
		try {
			const updated = await wettkampfApi.updateVeranstaltung(auth.accessToken!, veranstaltungId, {
				default_templates: standardVorlageSelection
			});
			veranstaltung = updated;
			toasts.success($_('veranstaltungen.standardvorlagen_saved'));
		} catch (e) {
			toastFromError(e);
		} finally {
			savingStandardVorlagen = false;
		}
	}

	// ── Spielplan-Template ────────────────────────────────────────────────────

	let templateRows = $state<SpielplanTemplateRow[]>([]);
	let isCustomTemplate = $state(false);
	let loadingTemplate = $state(false);
	let savingTemplate = $state(false);
	let showTemplateEditor = $state(false);
	let resetTemplateConfirmOpen = $state(false);
	let resettingTemplate = $state(false);

	// Liga.Modus.KOSYSTEM = 2 (Backend: wettkampf/models.py) — gleiche Konvention wie in
	// durchfuehrung/[tag_id]/+page.svelte (wettkampftag.liga_modus === 2), kein eigenes
	// TS-Enum im Frontend vorhanden.
	const isKoVeranstaltung = $derived(veranstaltung?.league_mode === 2);

	function resetTemplateState() {
		templateRows = [];
		isCustomTemplate = false;
		showTemplateEditor = false;
		resetTemplateConfirmOpen = false;
	}

	// Wenn groesse geändert wird, Template-Editor schließen — sonst zeigt er
	// die falsche Runden-/Begegnungsstruktur für die neue Größe.
	$effect(() => {
		groesse;
		resetTemplateState();
	});

	// ── loading/saving ────────────────────────────────────────────────────────

	let loading = $state(true);
	let saving = $state(false);

	const isLocked = $derived(phase === 3);
	const canSave = $derived(!!(name && ligaId && meldedeadline && groesse));

	onMount(async () => {
		if (!auth.initialized) return;
		await loadAll();
	});

	$effect(() => {
		if (auth.initialized && canEdit) loadAll();
	});

	async function loadAll() {
		loading = true;
		resetTemplateState();
		try {
			const [l, v] = await Promise.all([
				wettkampfApi.listLigen(auth.accessToken!),
				vereineApi.listVereine(auth.accessToken!)
			]);
			ligen = l;
			vereine = v;

			if (!isNew && veranstaltungId) {
				const [va, tage] = await Promise.all([
					wettkampfApi.getVeranstaltung(auth.accessToken!, veranstaltungId),
					wettkampfApi.listWettkampftage(auth.accessToken!, veranstaltungId)
				]);
				veranstaltung = va;
				name = va.name;
				sportjahr = va.sport_year;
				ligaId = va.league_id;
				meldedeadline = va.registration_deadline;
				groesse = va.size as 4 | 6 | 8;
				phase = va.phase;
				startgeld = Number(va.entry_fee ?? 0);
				aufstiegsplaetze = va.promotion_places ?? 0;
				abstiegsplaetze = va.relegation_places ?? 0;
				wettkampftage = tage;
				newTag.day_number = tage.length + 1;
				// Spielplan-Template, Mannschaften und Standardvorlagen parallel laden
				const [tmpl] = await Promise.all([
					wettkampfApi.getSpielplanTemplate(auth.accessToken!, veranstaltungId).catch(() => null),
					loadMannschaften(va.sport_year),
					loadStandardVorlagen(va)
				]);
				if (tmpl) {
					templateRows = tmpl.rows;
					isCustomTemplate = tmpl.is_custom;
				}
			}
		} catch (e) {
			toastFromError(e);
		} finally {
			loading = false;
		}
	}

	async function save(e: Event) {
		e.preventDefault();
		if (!canSave) return;
		saving = true;
		try {
			const payload = {
				name,
				sport_year: sportjahr,
				league_id: ligaId!,
				registration_deadline: meldedeadline,
				size: groesse as 4 | 6 | 8,
				entry_fee: startgeld,
				promotion_places: Number(aufstiegsplaetze) || 0,
				relegation_places: Number(abstiegsplaetze) || 0
			};
			if (isNew) {
				await wettkampfApi.createVeranstaltung(auth.accessToken!, payload);
				goto('/verwaltung/veranstaltungen');
			} else {
				await wettkampfApi.updateVeranstaltung(auth.accessToken!, veranstaltungId!, payload);
				await loadAll();
			}
		} catch (e) {
			toastFromError(e);
		} finally {
			saving = false;
		}
	}

	async function setPhase(newPhase: 1 | 2 | 3): Promise<boolean> {
		if (!veranstaltungId) return false;
		try {
			await wettkampfApi.updateVeranstaltung(auth.accessToken!, veranstaltungId, {
				phase: newPhase
			});
			phase = newPhase;
			if (veranstaltung) veranstaltung = { ...veranstaltung, phase: newPhase };
			return true;
		} catch (e) {
			toastFromError(e);
			return false;
		}
	}

	// Issue #82 — Phasenwechsel nur nach Bestätigung. Nicht-Admins gehen nur einen Schritt
	// vorwärts (Backend erzwingt das, Issue #70); Admins dürfen auch zurück und springen.
	const isAdmin = $derived(!!auth.user?.is_staff);

	function phaseConfirmMessage(target: 1 | 2 | 3 | null): string {
		if (target === null) return '';
		const values = { name };
		if (target < phase) {
			return $_(`veranstaltungen.phase_confirm_zurueck_${target === 1 ? 'geplant' : 'laufend'}`, {
				values
			});
		}
		if (target === 3 && phase === 1) {
			return $_('veranstaltungen.phase_confirm_sprung_abgeschlossen', { values });
		}
		const base = $_(
			target === 2
				? 'veranstaltungen.phase_confirm_laufend'
				: 'veranstaltungen.phase_confirm_abgeschlossen',
			{ values }
		);
		// Nur Nicht-Admins bekommen den Hinweis auf die Endgültigkeit; dass Admins die Phase
		// zurücksetzen können, wird den Nutzern bewusst nicht erklärt.
		return isAdmin ? base : `${base} ${$_('veranstaltungen.phase_confirm_irreversible')}`;
	}

	async function confirmPhase() {
		const target = phaseTarget;
		if (target === null) return;
		phaseChanging = true;
		try {
			await setPhase(target);
		} finally {
			phaseChanging = false;
			phaseTarget = null;
		}
	}

	// ── Wettkampftage ────────────────────────────────────────────────────────

	async function addTag(e: Event) {
		e.preventDefault();
		if (!veranstaltungId || !newTag.date) return;
		savingTag = true;
		try {
			const created = await wettkampfApi.createWettkampftag(auth.accessToken!, {
				...newTag,
				// Ohne Ausrichter ist das Flag bedeutungslos — dann bleibt es beim Standard „berechtigt".
				host_authorized: newTag.host_id ? newTag.host_authorized !== false : true
			});
			wettkampftage = [...wettkampftage, created].sort((a, b) => a.day_number - b.day_number);
			showAddTag = false;
			newTag = { ...emptyTag(), day_number: wettkampftage.length + 1 };
		} catch (e) {
			toastFromError(e);
		} finally {
			savingTag = false;
		}
	}

	function startEditTag(w: Wettkampftag) {
		editingTagId = w.id;
		editTagData = { ...w };
	}

	async function saveTag() {
		if (!editingTagId) return;
		savingTag = true;
		try {
			const updated = await wettkampfApi.updateWettkampftag(auth.accessToken!, editingTagId, {
				day_number: editTagData.day_number,
				date: editTagData.date,
				street: editTagData.street,
				postal_code: editTagData.postal_code,
				location_name: editTagData.location_name,
				location_info: editTagData.location_info,
				start_time: editTagData.start_time,
				host_id: editTagData.host_id,
				host_authorized: editTagData.host_id ? editTagData.host_authorized !== false : true
			});
			wettkampftage = wettkampftage.map((w) => (w.id === updated.id ? updated : w));
			editingTagId = null;
		} catch (e) {
			toastFromError(e);
		} finally {
			savingTag = false;
		}
	}

	// ── Mannschaften-Funktionen ───────────────────────────────────────────────

	async function loadMannschaften(sj: number) {
		if (!veranstaltungId) return;
		try {
			const [assigned, pool] = await Promise.all([
				wettkampfApi.listMannschaften(auth.accessToken!, { event_id: veranstaltungId }),
				wettkampfApi.listMannschaften(auth.accessToken!, {
					sport_year: sj,
					pool: true,
					event_id: veranstaltungId ?? undefined
				})
			]);
			mannschaften = assigned;
			poolMannschaften = pool;
		} catch (e) {
			toastFromError(e);
		}
	}

	async function assignFromPool() {
		if (!selectedPoolId || !veranstaltungId) return;

		const candidate = poolMannschaften.find((x) => x.id === selectedPoolId);
		if (candidate) {
			const bereitsGemeldet = mannschaften.some((m) => m.club_name === candidate.club_name);
			if (bereitsGemeldet) {
				toasts.warning(
					`Hinweis: „${candidate.club_name}" ist bereits mit einer Mannschaft gemeldet. Die zweite Mannschaft wird trotzdem angemeldet.`
				);
			}
		}

		assigningId = selectedPoolId;
		try {
			const m = await wettkampfApi.assignMannschaft(auth.accessToken!, selectedPoolId, {
				event_id: veranstaltungId
			});
			poolMannschaften = poolMannschaften.filter((x) => x.id !== m.id);
			mannschaften = [...mannschaften, m];
			selectedPoolId = null;
			showPoolSelect = false;
		} catch (e) {
			toastFromError(e);
		} finally {
			assigningId = null;
		}
	}

	async function addPlatzhalter() {
		if (!veranstaltungId) return;
		addingPlatzhalter = true;
		try {
			const m = await wettkampfApi.addPlatzhalter(auth.accessToken!, veranstaltungId);
			mannschaften = [...mannschaften, m];
		} catch (e) {
			toastFromError(e);
		} finally {
			addingPlatzhalter = false;
		}
	}

	async function unassign(m: Mannschaft) {
		unassigningId = m.id;
		try {
			const updated = await wettkampfApi.unassignMannschaft(auth.accessToken!, m.id);
			mannschaften = mannschaften.filter((x) => x.id !== m.id);
			poolMannschaften = [...poolMannschaften, updated];
		} catch (e) {
			toastFromError(e);
		} finally {
			unassigningId = null;
		}
	}

	function startEditNummer(m: Mannschaft) {
		editingNummerId = m.id;
		editNummerValue = m.number;
	}

	async function saveNummer() {
		if (editingNummerId === null) return;
		savingNummer = true;
		try {
			const updated = await wettkampfApi.updateMannschaft(auth.accessToken!, editingNummerId, {
				number: editNummerValue
			});
			mannschaften = mannschaften.map((m) => (m.id === updated.id ? updated : m));
			editingNummerId = null;
			if (updated.number_duplicate) {
				toasts.info($_('mannschaften.nummer_doppelt_hinweis'));
			}
		} catch (e) {
			toastFromError(e);
		} finally {
			savingNummer = false;
		}
	}

	async function freigebenNummer(m: Mannschaft) {
		savingNummer = true;
		try {
			const updated = await wettkampfApi.updateMannschaft(auth.accessToken!, m.id, {
				number_pinned: false
			});
			mannschaften = mannschaften.map((x) => (x.id === updated.id ? updated : x));
		} catch (e) {
			toastFromError(e);
		} finally {
			savingNummer = false;
		}
	}

	async function openVorjahrModal() {
		if (!veranstaltungId) return;
		gleichesJahr = false;
		showVorjahrModal = true;
		await loadVorjahresDaten();
	}

	async function loadVorjahresDaten() {
		if (!veranstaltungId) return;
		loadingVorjahr = true;
		try {
			vorjahresDaten = await wettkampfApi.getVorjahresMannschaften(
				auth.accessToken!,
				veranstaltungId,
				gleichesJahr
			);
		} catch (e) {
			toastFromError(e);
			showVorjahrModal = false;
		} finally {
			loadingVorjahr = false;
		}
	}

	async function onToggleGleichesJahr(value: boolean) {
		gleichesJahr = value;
		await loadVorjahresDaten();
	}

	async function openEinsatzuebersicht() {
		if (!veranstaltungId) return;
		showEinsatzModal = true;
		loadingEinsatz = true;
		try {
			einsatzDaten = await wettkampfApi.getEinsatzuebersicht(auth.accessToken!, veranstaltungId);
		} catch (e) {
			toastFromError(e);
			showEinsatzModal = false;
		} finally {
			loadingEinsatz = false;
		}
	}

	async function uebernehmeMannschaften(mannschaftIds: number[], mitSchuetzen: boolean) {
		if (!veranstaltungId) return;
		uebernehmend = true;
		try {
			for (const prevId of mannschaftIds) {
				const vorjahr = vorjahresDaten!.own_league.teams
					.concat(vorjahresDaten!.league_above.teams)
					.concat(vorjahresDaten!.leagues_below.flatMap((l) => l.teams))
					.find((m) => m.team_id === prevId);
				if (!vorjahr) continue;

				// Vorhandene Pool-Mannschaft desselben Vereins für das aktuelle Sportjahr suchen
				const existing = poolMannschaften.find((p) => p.club_id === vorjahr.club_id);
				let mannschaftId: number;
				if (existing) {
					mannschaftId = existing.id;
				} else {
					const disziplinId = ligen.find((l) => l.id === veranstaltung?.league_id)?.discipline_id;
					if (!disziplinId) continue;
					const created = await wettkampfApi.createMannschaft(auth.accessToken!, {
						club_id: vorjahr.club_id,
						sport_year: sportjahr,
						discipline_id: disziplinId
					});
					mannschaftId = created.id;
				}
				await wettkampfApi.assignMannschaft(auth.accessToken!, mannschaftId, {
					event_id: veranstaltungId
				});
				if (mitSchuetzen) {
					await wettkampfApi.uebernehmeSchuetzen(auth.accessToken!, mannschaftId, vorjahr.team_id);
				}
			}
			toasts.success($_('mannschaften.vorjahr_success'));
			showVorjahrModal = false;
			await loadMannschaften(sportjahr);
		} catch (e) {
			toastFromError(e);
		} finally {
			uebernehmend = false;
		}
	}

	async function confirmDeleteTag() {
		if (!deleteTagTarget) return;
		deletingTag = true;
		try {
			await wettkampfApi.deleteWettkampftag(auth.accessToken!, deleteTagTarget.id);
			wettkampftage = wettkampftage.filter((x) => x.id !== deleteTagTarget!.id);
			deleteTagTarget = null;
		} catch (e) {
			toastFromError(e);
			deleteTagTarget = null;
		} finally {
			deletingTag = false;
		}
	}

	// ── Spielplan-Template ────────────────────────────────────────────────────

	function getTemplateRounds(rows: SpielplanTemplateRow[]) {
		const map = new Map<number, { nr: number; rows: SpielplanTemplateRow[] }>();
		for (const row of rows) {
			if (!map.has(row.number)) map.set(row.number, { nr: row.number, rows: [] });
			map.get(row.number)!.rows.push(row);
		}
		return [...map.values()].sort((a, b) => a.nr - b.nr);
	}

	function positionOptions(size: number) {
		return Array.from({ length: size }, (_, i) => i + 1);
	}

	// Begegnungsnummern der per parent_nr referenzierten Runde — Auswahloptionen für die
	// "Sieger/Verlierer aus Begegnung"-Selects der KO-Folgerunden. parent_nr kommt aus der
	// jeweiligen Zeile selbst (vom Backend-Default-Template bzw. vorher gespeicherten Custom-
	// Template) und NICHT einfach aus "eigene Runde minus 1": Bronze- und Gold-Finale
	// referenzieren beide dieselbe Halbfinal-Runde (_KO_SPIELPLAN_8: nr=3 und nr=4 haben
	// jeweils parent_nr=2), nicht ihre unmittelbare Vorgängerrunde.
	function parentBegegnungOptions(rows: SpielplanTemplateRow[], parentNr: number) {
		return rows.filter((r) => r.number === parentNr).map((r) => r.pair);
	}

	// Bronze-Finale = vorletzte Runde (Verlierer der Vorrunde spielen um Platz 3), Gold-Finale
	// = letzte Runde (Sieger der Vorrunde) — siehe _advance_bracket_round (scoring.py), das
	// diese Zuordnung rein anhand der Rundenposition trifft, nicht anhand der Template-Daten.
	// Für die Beschriftung der Parent-Auswahl in Folgerunden muss der Editor dieselbe Regel
	// spiegeln, sonst suggeriert das UI fälschlich "Sieger" für das Bronze-Finale.
	function isBronzeRound(rows: SpielplanTemplateRow[], roundNr: number): boolean {
		const maxRound = Math.max(...rows.map((r) => r.number));
		return roundNr === maxRound - 1 && maxRound >= 2;
	}

	// Bronze- und Gold-Finale speisen sich strukturell immer aus genau den zwei
	// Halbfinal-Begegnungen (Verlierer bzw. Sieger) — es gibt dort keine echte Paarungs-Wahl
	// wie z.B. beim Halbfinale selbst (das aus mehreren Viertelfinal-Begegnungen wählt, siehe
	// Issue #65). Für diese beiden letzten Runden zeigt der Editor die Begegnung daher nur
	// noch als Text an, nicht mehr als Dropdown — nur die Scheibenzuordnung bleibt editierbar.
	function isFinalsRound(rows: SpielplanTemplateRow[], roundNr: number): boolean {
		const maxRound = Math.max(...rows.map((r) => r.number));
		return roundNr >= maxRound - 1 && maxRound >= 2;
	}

	// Spiegelt die Backend-Regel aus #66 (_validate_ko_spielplan_template): Runde 1 muss jede
	// Startposition 1..groesse genau einmal vergeben — sofortiges Feedback statt Server-Roundtrip.
	function validateRound1Positions(): string | null {
		if (!isKoVeranstaltung) return null;
		const positions = templateRows.filter((r) => r.number === 1).flatMap((r) => [r.home, r.away]);
		const expected = positionOptions(groesse);
		const sorted = [...positions].sort((a, b) => a - b);
		const valid = sorted.length === expected.length && sorted.every((p, i) => p === expected[i]);
		return valid ? null : $_('spielplan_template.ko_positionen_ungueltig');
	}

	async function loadTemplate() {
		if (!veranstaltungId) return;
		loadingTemplate = true;
		try {
			const t = await wettkampfApi.getSpielplanTemplate(auth.accessToken!, veranstaltungId);
			templateRows = t.rows;
			isCustomTemplate = t.is_custom;
		} catch (e) {
			toastFromError(e);
		} finally {
			loadingTemplate = false;
		}
	}

	async function saveTemplate() {
		if (!veranstaltungId) return;
		const validationError = validateRound1Positions();
		if (validationError) {
			toasts.error(validationError);
			return;
		}
		savingTemplate = true;
		try {
			const t = await wettkampfApi.setSpielplanTemplate(
				auth.accessToken!,
				veranstaltungId,
				templateRows
			);
			templateRows = t.rows;
			isCustomTemplate = t.is_custom;
			if (veranstaltung) veranstaltung = { ...veranstaltung, has_custom_schedule: t.is_custom };
			toasts.success($_('spielplan_template.save_success'));
		} catch (e) {
			toastFromError(e);
		} finally {
			savingTemplate = false;
		}
	}

	async function resetTemplate() {
		if (!veranstaltungId) return;
		resettingTemplate = true;
		try {
			await wettkampfApi.resetSpielplanTemplate(auth.accessToken!, veranstaltungId);
			const t = await wettkampfApi.getSpielplanTemplate(auth.accessToken!, veranstaltungId);
			templateRows = t.rows;
			isCustomTemplate = t.is_custom;
			if (veranstaltung) veranstaltung = { ...veranstaltung, has_custom_schedule: false };
			resetTemplateConfirmOpen = false;
			toasts.success($_('spielplan_template.reset_success'));
		} catch (e) {
			toastFromError(e);
			resetTemplateConfirmOpen = false;
		} finally {
			resettingTemplate = false;
		}
	}

	function toggleTemplateEditor() {
		showTemplateEditor = !showTemplateEditor;
	}
</script>

<Container xl class="py-4">
	<Breadcrumb
		items={[
			{ label: $_('verwaltung.title'), href: '/verwaltung' },
			{ label: $_('veranstaltungen.title'), href: '/verwaltung/veranstaltungen' },
			{ label: isNew ? $_('veranstaltungen.create_title') : name || '…' }
		]}
	/>
	<div class="d-flex align-items-center gap-2 mb-4 flex-wrap">
		<h1 class="h4 mb-0">
			{isNew ? $_('veranstaltungen.create_title') : $_('veranstaltungen.edit_title')}
		</h1>
		{#if !isNew && veranstaltung}
			<Badge color={PHASE_COLORS[phase]}>{$_(`veranstaltungen.phase_${phase}`)}</Badge>
		{/if}
	</div>

	{#if loading}
		<div class="text-center py-5"><Spinner /></div>
	{:else}
		<!-- ── Stammdaten ─────────────────────────────────────────────────── -->
		<Card class="mb-4 shadow-sm border-0">
			<CardBody class="p-4">
				<Form onsubmit={save}>
					<FormGroup class="mb-3">
						<Label for="name">{$_('veranstaltungen.name')}</Label>
						<div class="input-group">
							<span class="input-group-text"><Icon name="calendar-event" /></span>
							<input
								id="name"
								class="form-control"
								bind:value={name}
								placeholder={$_('veranstaltungen.name_placeholder')}
								required
								disabled={isLocked}
							/>
						</div>
					</FormGroup>

					<div class="row g-3 mb-3">
						<div class="col-sm-6">
							<FormGroup>
								<Label for="liga">{$_('veranstaltungen.liga')}</Label>
								<select
									id="liga"
									class="form-select"
									bind:value={ligaId}
									required
									disabled={isLocked || phase === 2}
								>
									<option value={null} disabled>— Liga wählen —</option>
									{#each ligen as l (l.id)}
										<option value={l.id}>{l.name}</option>
									{/each}
								</select>
							</FormGroup>
						</div>
						<div class="col-sm-6">
							<FormGroup>
								<Label for="sportjahr">{$_('veranstaltungen.sportjahr')}</Label>
								<Input
									id="sportjahr"
									type="number"
									bind:value={sportjahr}
									min={2000}
									max={2100}
									required
									disabled={isLocked || phase === 2}
								/>
								{#if saisonLabel}
									<div class="form-text fw-semibold text-primary">
										<Icon name="calendar3" class="me-1" />Saison: {saisonLabel}
									</div>
								{/if}
							</FormGroup>
						</div>
					</div>

					<div class="row g-3 mb-3">
						<div class="col-sm-6">
							<FormGroup>
								<Label for="meldedeadline">{$_('veranstaltungen.meldedeadline')}</Label>
								<Input
									id="meldedeadline"
									type="date"
									bind:value={meldedeadline}
									required
									disabled={isLocked}
								/>
							</FormGroup>
						</div>
						<div class="col-sm-6">
							<FormGroup>
								<Label for="groesse">{$_('veranstaltungen.groesse')}</Label>
								<select
									id="groesse"
									class="form-select"
									bind:value={groesse}
									required
									disabled={isLocked || phase === 2}
								>
									{#each GROESSE_OPTIONS as g (g)}
										<option value={g}>{g} Teams</option>
									{/each}
								</select>
								<div class="form-text">{$_('veranstaltungen.groesse_hint')}</div>
							</FormGroup>
						</div>
					</div>

					<div class="row g-3 mb-3">
						<div class="col-sm-6">
							<FormGroup>
								<Label for="startgeld">{$_('veranstaltungen.startgeld')}</Label>
								<div class="input-group">
									<span class="input-group-text"><Icon name="cash-coin" /></span>
									<Input
										id="startgeld"
										type="number"
										bind:value={startgeld}
										min={0}
										step={0.01}
										disabled={isLocked}
									/>
								</div>
								<div class="form-text">{$_('veranstaltungen.startgeld_hint')}</div>
							</FormGroup>
						</div>
					</div>

					<div class="row g-3 mb-3">
						<div class="col-sm-6">
							<FormGroup>
								<Label for="aufstiegsplaetze">{$_('veranstaltungen.aufstiegsplaetze')}</Label>
								<div class="input-group">
									<span class="input-group-text"><Icon name="arrow-up-circle" /></span>
									<Input
										id="aufstiegsplaetze"
										type="number"
										bind:value={aufstiegsplaetze}
										min={0}
										max={groesse}
										step={1}
										disabled={isLocked}
									/>
								</div>
								<div class="form-text">{$_('veranstaltungen.aufstiegsplaetze_hint')}</div>
							</FormGroup>
						</div>
						<div class="col-sm-6">
							<FormGroup>
								<Label for="abstiegsplaetze">{$_('veranstaltungen.abstiegsplaetze')}</Label>
								<div class="input-group">
									<span class="input-group-text"><Icon name="arrow-down-circle" /></span>
									<Input
										id="abstiegsplaetze"
										type="number"
										bind:value={abstiegsplaetze}
										min={0}
										max={groesse}
										step={1}
										disabled={isLocked}
									/>
								</div>
								<div class="form-text">{$_('veranstaltungen.abstiegsplaetze_hint')}</div>
							</FormGroup>
						</div>
					</div>

					{#if !isNew}
						<FormGroup class="mb-4">
							<Label>{$_('veranstaltungen.ligaleiter')}</Label>
							<div>
								{#if veranstaltung?.league_managers?.length}
									{#each veranstaltung.league_managers as l (l.id)}
										<Badge color="secondary" class="me-1">{l.email}</Badge>
									{/each}
								{:else}
									<span class="text-muted small">{$_('veranstaltungen.ligaleiter_none')}</span>
								{/if}
							</div>
						</FormGroup>
					{/if}

					{#if !isLocked}
						<FormFooter
							{saving}
							disabled={!canSave}
							cancelHref="/verwaltung/veranstaltungen"
							saveLabel={$_('vereine.save')}
							cancelLabel={$_('vereine.cancel')}
						/>
					{/if}
				</Form>
			</CardBody>
		</Card>

		<!-- ── Phasen-Steuerung ───────────────────────────────────────────── -->
		{#if !isNew}
			<Card class="mb-4 shadow-sm border-0">
				<CardHeader class="bg-transparent fw-semibold">{$_('veranstaltungen.phase')}</CardHeader>
				<CardBody class="d-flex gap-2 flex-wrap">
					{#if isAdmin}
						<Button
							id="phase-btn-1"
							color={phase === 1 ? 'secondary' : 'outline-secondary'}
							size="sm"
							disabled={phase === 1}
							onclick={() => (phaseTarget = 1)}
						>
							{$_('veranstaltungen.phase_1')}
						</Button>
					{/if}
					<Button
						id="phase-btn-2"
						color={phase === 2 ? 'primary' : 'outline-primary'}
						size="sm"
						disabled={isAdmin ? phase === 2 : phase !== 1}
						onclick={() => (phaseTarget = 2)}
					>
						{$_('veranstaltungen.phase_2')}
					</Button>
					<Button
						id="phase-btn-3"
						color={phase === 3 ? 'success' : 'outline-success'}
						size="sm"
						disabled={isAdmin ? phase === 3 : phase !== 2}
						onclick={() => (phaseTarget = 3)}
					>
						{$_('veranstaltungen.phase_3')}
					</Button>
					<span class="text-muted small align-self-center ms-1">
						{$_(`veranstaltungen.phase_${phase}`)}
					</span>
				</CardBody>
			</Card>

			<!-- ── Abrechnung (Issue #14) — nur Ligaleiter (eigene Liga) + Admin ── -->
			{#if canViewEinsatzuebersicht}
				<Card class="mb-4 shadow-sm border-0">
					<CardHeader class="bg-transparent fw-semibold">
						{$_('veranstaltungen.abrechnung')}
					</CardHeader>
					<CardBody>
						<p class="text-muted small mb-3">{$_('veranstaltungen.abrechnung_hint')}</p>
						<Button color="primary" size="sm" onclick={() => (druckModalAbrechnungOpen = true)}>
							<Icon name="receipt" class="me-1" />
							{$_('veranstaltungen.abrechnung_drucken')}
						</Button>
					</CardBody>
				</Card>
			{/if}

			<!-- ── Standardvorlagen ──────────────────────────────────────── -->
			<Card class="mb-4 shadow-sm border-0">
				<CardHeader class="bg-transparent fw-semibold">
					{$_('veranstaltungen.standardvorlagen')}
				</CardHeader>
				<CardBody>
					<p class="text-muted small mb-3">{$_('veranstaltungen.standardvorlagen_hint')}</p>
					<div class="row g-3">
						{#each STANDARD_VORLAGE_TYPEN as typ (typ)}
							<div class="col-sm-6 col-lg-4">
								<FormGroup class="mb-0">
									<Label for="standardvorlage-{typ}">{$_(`durchfuehrung.dok_${typ}`)}</Label>
									<select
										id="standardvorlage-{typ}"
										class="form-select"
										bind:value={standardVorlageSelection[typ]}
									>
										<option value={null}>{$_('veranstaltungen.standardvorlagen_global')}</option>
										{#each druckvorlagenByTyp[typ] ?? [] as v (v.id)}
											<option value={v.id}>{v.name}</option>
										{/each}
									</select>
								</FormGroup>
							</div>
						{/each}
					</div>
					<div class="mt-3">
						<Button
							color="success"
							size="sm"
							disabled={savingStandardVorlagen}
							onclick={saveStandardVorlagen}
						>
							{#if savingStandardVorlagen}
								<Spinner size="sm" class="me-1" />
							{:else}
								<Icon name="floppy" class="me-1" />
							{/if}
							{$_('veranstaltungen.standardvorlagen_speichern')}
						</Button>
					</div>
				</CardBody>
			</Card>

			<!-- ── Wettkampftage ─────────────────────────────────────────── -->
			<Card class="shadow-sm border-0">
				<CardHeader class="bg-transparent d-flex justify-content-between align-items-center">
					<span class="fw-semibold">{$_('veranstaltungen.wettkampftage')}</span>
					{#if !isLocked}
						<Button color="success" size="sm" onclick={() => (showAddTag = !showAddTag)}>
							<Icon name="plus-lg" class="me-1" />{$_('veranstaltungen.wettkampftag_new')}
						</Button>
					{/if}
				</CardHeader>
				<CardBody class="p-0">
					<!-- Neues Tag Formular -->
					{#if showAddTag}
						<div class="p-3 border-bottom bg-body-tertiary">
							<Form onsubmit={addTag}>
								<div class="row g-2 align-items-end">
									<div class="col-6 col-sm-2">
										<Label class="small">{$_('veranstaltungen.wettkampftag_tag')}</Label>
										<Input type="number" bind:value={newTag.day_number} min={1} required />
									</div>
									<div class="col-6 col-sm-3">
										<Label class="small">{$_('veranstaltungen.wettkampftag_datum')}</Label>
										<Input type="date" bind:value={newTag.date} required />
									</div>
									<div class="col-sm-3">
										<Label class="small">{$_('veranstaltungen.wettkampftag_ortsname')}</Label>
										<Input bind:value={newTag.location_name} placeholder="Ort" />
									</div>
									<div class="col-6 col-sm-2">
										<Label class="small">{$_('veranstaltungen.wettkampftag_beginn')}</Label>
										<Input bind:value={newTag.start_time} placeholder="10:00" />
									</div>
									<div class="col-6 col-sm-2 d-flex gap-1">
										<Button
											id="add-tag-save"
											type="submit"
											color="success"
											size="sm"
											disabled={savingTag}
											title={$_('veranstaltungen.save')}
										>
											{#if savingTag}<Spinner size="sm" />{:else}<Icon name="check" />{/if}
										</Button>
										<Button
											id="add-tag-cancel"
											color="outline-secondary"
											size="sm"
											onclick={() => (showAddTag = false)}
											title={$_('veranstaltungen.cancel')}
										>
											<Icon name="x" />
										</Button>
									</div>
								</div>
								<!-- optional fields -->
								<div class="row g-2 mt-1">
									<div class="col-sm-4">
										<Label class="small">{$_('veranstaltungen.wettkampftag_strasse')}</Label>
										<Input bind:value={newTag.street} placeholder="Straße" />
									</div>
									<div class="col-3 col-sm-2">
										<Label class="small">{$_('veranstaltungen.wettkampftag_plz')}</Label>
										<Input bind:value={newTag.postal_code} placeholder="PLZ" />
									</div>
									<div class="col-sm-3">
										<Label class="small">{$_('veranstaltungen.wettkampftag_ortsinfo')}</Label>
										<Input bind:value={newTag.location_info} placeholder="Ortsinfo" />
									</div>
									<div class="col-sm-3">
										<Label class="small">{$_('veranstaltungen.wettkampftag_ausrichter')}</Label>
										<select class="form-select form-select-sm" bind:value={newTag.host_id}>
											<option value={null}>{$_('veranstaltungen.wettkampftag_none')}</option>
											{#each vereine as v (v.id)}
												<option value={v.id}>{v.name}</option>
											{/each}
										</select>
										<div class="form-check mt-1">
											<input
												class="form-check-input"
												type="checkbox"
												id="new-tag-ausrichter-berechtigt"
												checked={newTag.host_id ? newTag.host_authorized !== false : true}
												disabled={!newTag.host_id}
												onchange={(e) => (newTag.host_authorized = e.currentTarget.checked)}
											/>
											<label class="form-check-label small" for="new-tag-ausrichter-berechtigt">
												{$_('veranstaltungen.wettkampftag_ausrichter_berechtigt')}
											</label>
										</div>
										<div class="form-text">
											{$_('veranstaltungen.wettkampftag_ausrichter_berechtigt_hint')}
										</div>
									</div>
								</div>
							</Form>
						</div>
					{/if}

					<!-- Tabelle -->
					{#if wettkampftage.length === 0 && !showAddTag}
						<p class="text-muted text-center py-4 mb-0">{$_('datatable.empty')}</p>
					{:else}
						<div class="table-responsive">
							<table class="table table-striped table-hover align-middle mb-0">
								<thead class="table-light">
									<tr>
										<th>{$_('veranstaltungen.wettkampftag_tag')}</th>
										<th>{$_('veranstaltungen.wettkampftag_datum')}</th>
										<th>{$_('veranstaltungen.wettkampftag_ortsname')}</th>
										<th>{$_('veranstaltungen.wettkampftag_beginn')}</th>
										<th>{$_('veranstaltungen.wettkampftag_ausrichter')}</th>
										<th class="text-end">{$_('datatable.actions')}</th>
									</tr>
								</thead>
								<tbody>
									{#each wettkampftage as w (w.id)}
										{#if editingTagId === w.id}
											<!-- Zeile 1: Pflichtfelder -->
											<tr class="table-warning">
												<td
													><Input
														type="number"
														bind:value={editTagData.day_number}
														min={1}
														style="width:70px"
													/></td
												>
												<td
													><Input
														type="date"
														bind:value={editTagData.date}
														style="width:150px"
													/></td
												>
												<td><Input bind:value={editTagData.location_name} placeholder="Ort" /></td>
												<td
													><Input
														bind:value={editTagData.start_time}
														placeholder="10:00"
														style="width:90px"
													/></td
												>
												<td>
													<select
														class="form-select form-select-sm"
														bind:value={editTagData.host_id}
													>
														<option value={null}>{$_('veranstaltungen.wettkampftag_none')}</option>
														{#each vereine as v (v.id)}
															<option value={v.id}>{v.name}</option>
														{/each}
													</select>
													<div
														class="form-check mt-1"
														title={$_('veranstaltungen.wettkampftag_ausrichter_berechtigt_hint')}
													>
														<input
															class="form-check-input"
															type="checkbox"
															id="edit-tag-ausrichter-berechtigt-{w.id}"
															checked={editTagData.host_id
																? editTagData.host_authorized !== false
																: true}
															disabled={!editTagData.host_id}
															onchange={(e) =>
																(editTagData.host_authorized = e.currentTarget.checked)}
														/>
														<label
															class="form-check-label small"
															for="edit-tag-ausrichter-berechtigt-{w.id}"
														>
															{$_('veranstaltungen.wettkampftag_ausrichter_berechtigt')}
														</label>
													</div>
												</td>
												<td class="text-end">
													<Button
														id="edit-tag-save-{w.id}"
														color="success"
														size="sm"
														onclick={saveTag}
														disabled={savingTag}
														class="me-1"
														title={$_('veranstaltungen.save')}
													>
														{#if savingTag}<Spinner size="sm" />{:else}<Icon name="check" />{/if}
													</Button>
													<Button
														id="edit-tag-cancel-{w.id}"
														color="outline-secondary"
														size="sm"
														onclick={() => (editingTagId = null)}
														title={$_('veranstaltungen.cancel')}
													>
														<Icon name="x" />
													</Button>
												</td>
											</tr>
											<!-- Zeile 2: optionale Adressfelder -->
											<tr class="table-warning border-top-0">
												<td colspan="6" class="pt-0 pb-2">
													<div class="row g-2">
														<div class="col-sm-4">
															<Label class="small"
																>{$_('veranstaltungen.wettkampftag_strasse')}</Label
															>
															<Input
																bind:value={editTagData.street}
																placeholder="Straße"
																bsSize="sm"
															/>
														</div>
														<div class="col-3 col-sm-2">
															<Label class="small">{$_('veranstaltungen.wettkampftag_plz')}</Label>
															<Input
																bind:value={editTagData.postal_code}
																placeholder="PLZ"
																bsSize="sm"
															/>
														</div>
														<div class="col-sm-6">
															<Label class="small"
																>{$_('veranstaltungen.wettkampftag_ortsinfo')}</Label
															>
															<Input
																bind:value={editTagData.location_info}
																placeholder="Ortsinfo"
																bsSize="sm"
															/>
														</div>
													</div>
												</td>
											</tr>
										{:else}
											<tr>
												<td class="fw-semibold">Tag {w.day_number}</td>
												<td>{w.date}</td>
												<td>{w.location_name || '—'}</td>
												<td>{w.start_time || '—'}</td>
												<td class="text-muted small">
													{w.host_name || '—'}
													{#if w.host_id && w.host_authorized === false}
														<span class="badge bg-warning-subtle text-warning-emphasis ms-1">
															{$_('veranstaltungen.wettkampftag_durchfuehrung_ligaleiter')}
														</span>
													{/if}
												</td>
												<td class="text-end">
													{#if phase === 2}
														<Button
															color="primary"
															size="sm"
															href="/durchfuehrung/{w.id}"
															class="me-1"
														>
															<Icon name="play-fill" class="me-1" />Durchführen
														</Button>
													{/if}
													{#if !isLocked}
														<Button
															id="tag-edit-{w.id}"
															color="outline-primary"
															size="sm"
															onclick={() => startEditTag(w)}
															class="me-1"
															title={$_('veranstaltungen.tag_edit_title')}
														>
															<Icon name="pencil" />
														</Button>
														<Button
															id="tag-delete-{w.id}"
															color="outline-danger"
															size="sm"
															onclick={() => (deleteTagTarget = w)}
															title={$_('veranstaltungen.confirm_delete_tag_title')}
														>
															<Icon name="trash" />
														</Button>
													{/if}
												</td>
											</tr>
										{/if}
									{/each}
								</tbody>
							</table>
						</div>
					{/if}
				</CardBody>
			</Card>

			<!-- ── Gemeldete Mannschaften ──────────────────────────────── -->
			<Card class="mt-4 shadow-sm border-0">
				<CardHeader
					class="bg-transparent d-flex justify-content-between align-items-center flex-wrap gap-2"
				>
					<span class="fw-semibold">
						<Icon name="people-fill" class="me-1" />{$_('mannschaften.pool_section')}
						<!-- Kapazitätsanzeige: gemeldete Teams vs. Veranstaltungs-Limit -->
						<span class="text-muted fw-normal small ms-2">
							{$_('mannschaften.capacity_hint', {
								values: { count: mannschaften.length, max: groesse }
							})}
						</span>
					</span>
					<div class="d-flex gap-2 flex-wrap">
						{#if !isLocked}
							<Button
								color="outline-primary"
								size="sm"
								onclick={openVorjahrModal}
								disabled={mannschaften.length >= groesse || !ligaId}
								title={$_('mannschaften.vorjahr_btn')}
							>
								<Icon name="arrow-left-right" class="me-1" />{$_('mannschaften.vorjahr_btn')}
							</Button>
							<Button
								color="success"
								size="sm"
								onclick={() => (showPoolSelect = !showPoolSelect)}
								disabled={mannschaften.length >= groesse}
							>
								<Icon name="plus-lg" class="me-1" />{$_('mannschaften.assign_from_pool')}
							</Button>
							<Button
								color="outline-secondary"
								size="sm"
								onclick={addPlatzhalter}
								disabled={addingPlatzhalter || mannschaften.length >= groesse}
								title={$_('mannschaften.platzhalter_hint')}
							>
								{#if addingPlatzhalter}<Spinner size="sm" class="me-1" />{:else}<Icon
										name="person-dash"
										class="me-1"
									/>{/if}
								{$_('mannschaften.platzhalter_add')}
							</Button>
						{/if}
						{#if canViewEinsatzuebersicht}
							<Button color="primary" size="sm" onclick={openEinsatzuebersicht}>
								<Icon name="people" class="me-1" />{$_('einsatzuebersicht.btn')}
							</Button>
							{#if veranstaltungId}
								<Button
									color="outline-primary"
									size="sm"
									href={`/nachrichten/neu?modus=broadcast&veranstaltung_id=${veranstaltungId}`}
								>
									<Icon name="megaphone" class="me-1" />{$_(
										'nachrichten.broadcast_veranstaltung_btn'
									)}
								</Button>
							{/if}
						{/if}
					</div>
				</CardHeader>
				<CardBody class="p-0">
					<!-- Pool-Auswahl: zeigt ungemeldete Teams des gleichen Sportjahres -->
					{#if showPoolSelect && !isLocked}
						<div class="p-3 border-bottom bg-body-tertiary d-flex gap-2 align-items-end flex-wrap">
							<div class="flex-grow-1">
								<Label class="small" for="pool-select">{$_('mannschaften.select_pool_team')}</Label>
								<select
									id="pool-select"
									class="form-select form-select-sm"
									bind:value={selectedPoolId}
								>
									<option value={null} disabled>— {$_('mannschaften.select_pool_team')} —</option>
									{#each poolMannschaften as pm (pm.id)}
										<option value={pm.id}>{pm.club_name} {pm.number}</option>
									{/each}
								</select>
								{#if poolMannschaften.length === 0}
									<div class="form-text text-muted">{$_('mannschaften.keine_pool')}</div>
								{/if}
							</div>
							<Button
								id="pool-select-confirm"
								color="success"
								size="sm"
								disabled={!selectedPoolId || assigningId !== null}
								onclick={assignFromPool}
							>
								{#if assigningId}<Spinner size="sm" />{:else}<Icon name="check" />{/if}
								{$_('mannschaften.assign')}
							</Button>
							<Button
								id="pool-select-cancel"
								color="outline-secondary"
								size="sm"
								onclick={() => (showPoolSelect = false)}
								title={$_('veranstaltungen.cancel')}
							>
								<Icon name="x" />
							</Button>
						</div>
					{/if}

					{#if mannschaften.length === 0}
						<p class="text-muted text-center py-4 mb-0">{$_('mannschaften.keine')}</p>
					{:else}
						<div class="table-responsive">
							<table class="table table-striped table-hover align-middle mb-0">
								<thead class="table-light">
									<tr>
										<th>{$_('mannschaften.titel_kurz')}</th>
										<th>{$_('mannschaften.mitglieder')}</th>
										{#if !isLocked}<th class="text-end">{$_('mitglieder.actions')}</th>{/if}
									</tr>
								</thead>
								<tbody>
									{#each mannschaften as m (m.id)}
										<tr>
											<!-- Vereinsname + Nummer in einer Zelle: Nummer ist liga-hierarchie-basiert vergeben oder manuell fixiert und gehört inhaltlich zum Verein -->
											<td>
												<div class="d-flex align-items-center gap-2">
													<span>{m.club_name}</span>
													{#if editingNummerId === m.id}
														<Input
															type="number"
															bind:value={editNummerValue}
															min={1}
															style="width:70px"
															bsSize="sm"
														/>
														<Button
															id="nummer-save-{m.id}"
															color="success"
															size="sm"
															onclick={saveNummer}
															disabled={savingNummer}
															title={$_('veranstaltungen.save')}
														>
															{#if savingNummer}<Spinner size="sm" />{:else}<Icon
																	name="check"
																/>{/if}
														</Button>
														<Button
															id="nummer-cancel-{m.id}"
															color="outline-secondary"
															size="sm"
															onclick={() => (editingNummerId = null)}
															title={$_('veranstaltungen.cancel')}
														>
															<Icon name="x" />
														</Button>
													{:else}
														<span class="fw-semibold">{m.number}</span>
														{#if m.number_pinned}
															<Icon
																name="lock-fill"
																class="text-muted"
																title={$_('mannschaften.nummer_fixiert_hint')}
															/>
														{/if}
														{#if m.number_duplicate}
															<Icon
																name="info-circle-fill"
																class="text-warning"
																title={$_('mannschaften.nummer_doppelt_hinweis')}
															/>
														{/if}
													{/if}
												</div>
											</td>
											<td>{m.members_count}</td>
											{#if !isLocked}
												<td class="text-end">
													{#if phase === 1 && editingNummerId !== m.id}
														<Button
															id="nummer-edit-{m.id}"
															color="outline-primary"
															size="sm"
															onclick={() => startEditNummer(m)}
															class="me-1"
															title={$_('mannschaften.nummer_bearbeiten')}
														>
															<Icon name="pencil" />
														</Button>
														{#if m.number_pinned}
															<Button
																id="nummer-freigeben-{m.id}"
																color="outline-secondary"
																size="sm"
																onclick={() => freigebenNummer(m)}
																class="me-1"
																disabled={savingNummer}
																title={$_('mannschaften.nummer_freigeben')}
															>
																<Icon name="unlock" />
															</Button>
														{/if}
													{/if}
													<Button
														id="zur-mannschaft-{m.id}"
														color="outline-primary"
														size="sm"
														href="/verwaltung/mannschaften/{m.id}"
														class="me-1"
														title={$_('mannschaften.zur_mannschaft_title')}
													>
														<Icon name="people" />
													</Button>
													<!-- Abmelden → zurück in den Pool: nur in Phase GEPLANT möglich (Backend lehnt sonst mit 409 ab) -->
													{#if phase === 1}
														<Button
															id="abmelden-{m.id}"
															color="outline-danger"
															size="sm"
															disabled={unassigningId === m.id}
															onclick={() => unassign(m)}
															title={$_('mannschaften.abmelden_title')}
														>
															{#if unassigningId === m.id}<Spinner size="sm" />{:else}<Icon
																	name="x-circle"
																/>{/if}
														</Button>
													{/if}
												</td>
											{/if}
										</tr>
									{/each}
								</tbody>
							</table>
						</div>
					{/if}
				</CardBody>
			</Card>

			<!-- ── Abweichender Spielplan ────────────────────────────────── -->
			<Card class="mt-4 shadow-sm border-0">
				<CardHeader
					class="bg-transparent d-flex justify-content-between align-items-center flex-wrap gap-2"
				>
					<span class="fw-semibold">
						<Icon name="diagram-3" class="me-1" />{$_('spielplan_template.title')}
						{#if veranstaltung}
							<Badge
								color={veranstaltung.has_custom_schedule ? 'warning' : 'secondary'}
								class="ms-2"
							>
								{veranstaltung.has_custom_schedule
									? $_('spielplan_template.custom')
									: $_('spielplan_template.standard')}
							</Badge>
						{/if}
					</span>
					{#if !isLocked}
						<Button
							color={showTemplateEditor ? 'outline-secondary' : 'outline-primary'}
							size="sm"
							onclick={toggleTemplateEditor}
						>
							<Icon name={showTemplateEditor ? 'chevron-up' : 'pencil'} class="me-1" />
							{showTemplateEditor
								? $_('spielplan_template.collapse')
								: $_('spielplan_template.edit')}
						</Button>
					{/if}
				</CardHeader>
				{#if showTemplateEditor}
					<CardBody>
						{#if loadingTemplate}
							<div class="text-center py-3"><Spinner /></div>
						{:else if templateRows.length > 0}
							<div class="alert alert-warning small mb-3">
								<Icon name="exclamation-triangle" class="me-1" />{$_('spielplan_template.warning')}
							</div>
							{#each getTemplateRounds(templateRows) as round (round.nr)}
								<h6 class="mt-3 mb-2 text-muted">{$_('spielplan_template.runde')} {round.nr}</h6>
								<div class="table-responsive mb-1">
									{#if isKoVeranstaltung}
										<table class="table table-sm table-bordered align-middle mb-0">
											<thead class="table-light">
												<tr>
													<th style="width:100px">{$_('spielplan_template.begegnungsnummer')}</th>
													<th>
														{#if round.nr === 1}
															{$_('spielplan_template.heim')}
														{:else if isBronzeRound(templateRows, round.nr)}
															{$_('spielplan_template.verlierer_heim')}
														{:else}
															{$_('spielplan_template.sieger_heim')}
														{/if}
													</th>
													<th class="text-center" style="width:36px">vs</th>
													<th>
														{#if round.nr === 1}
															{$_('spielplan_template.gast')}
														{:else if isBronzeRound(templateRows, round.nr)}
															{$_('spielplan_template.verlierer_gast')}
														{:else}
															{$_('spielplan_template.sieger_gast')}
														{/if}
													</th>
													<th style="width:110px">{$_('spielplan_template.scheibe_heim')}</th>
													<th style="width:110px">{$_('spielplan_template.scheibe_gast')}</th>
												</tr>
											</thead>
											<tbody>
												{#each round.rows as row (row.pair)}
													{@const idx = templateRows.findIndex(
														(r) => r.number === row.number && r.pair === row.pair
													)}
													<tr>
														<td class="fw-semibold">{row.pair}</td>
														{#if round.nr === 1}
															<td>
																<select
																	class="form-select form-select-sm"
																	bind:value={templateRows[idx].home}
																>
																	{#each positionOptions(groesse) as pos (pos)}
																		<option value={pos}
																			>{$_('spielplan_template.position')} {pos}</option
																		>
																	{/each}
																</select>
															</td>
															<td class="text-center text-muted">vs</td>
															<td>
																<select
																	class="form-select form-select-sm"
																	bind:value={templateRows[idx].away}
																>
																	{#each positionOptions(groesse) as pos (pos)}
																		<option value={pos}
																			>{$_('spielplan_template.position')} {pos}</option
																		>
																	{/each}
																</select>
															</td>
														{:else if isFinalsRound(templateRows, round.nr)}
															<td class="text-muted">
																{$_('spielplan_template.begegnungsnummer')}
																{row.parent_home}
															</td>
															<td class="text-center text-muted">vs</td>
															<td class="text-muted">
																{$_('spielplan_template.begegnungsnummer')}
																{row.parent_away}
															</td>
														{:else}
															<td>
																<select
																	class="form-select form-select-sm"
																	bind:value={templateRows[idx].parent_home}
																>
																	{#each parentBegegnungOptions(templateRows, row.parent_number ?? 0) as beg (beg)}
																		<option value={beg}
																			>{$_('spielplan_template.begegnungsnummer')} {beg}</option
																		>
																	{/each}
																</select>
															</td>
															<td class="text-center text-muted">vs</td>
															<td>
																<select
																	class="form-select form-select-sm"
																	bind:value={templateRows[idx].parent_away}
																>
																	{#each parentBegegnungOptions(templateRows, row.parent_number ?? 0) as beg (beg)}
																		<option value={beg}
																			>{$_('spielplan_template.begegnungsnummer')} {beg}</option
																		>
																	{/each}
																</select>
															</td>
														{/if}
														<td>
															<input
																type="number"
																min="1"
																class="form-control form-control-sm"
																bind:value={templateRows[idx].target_home}
															/>
														</td>
														<td>
															<input
																type="number"
																min="1"
																class="form-control form-control-sm"
																bind:value={templateRows[idx].target_away}
															/>
														</td>
													</tr>
												{/each}
											</tbody>
										</table>
									{:else}
										<table class="table table-sm table-bordered align-middle mb-0">
											<thead class="table-light">
												<tr>
													<th style="width:100px">{$_('spielplan_template.begegnung')}</th>
													<th>{$_('spielplan_template.heim')}</th>
													<th class="text-center" style="width:36px">vs</th>
													<th>{$_('spielplan_template.gast')}</th>
												</tr>
											</thead>
											<tbody>
												{#each round.rows as row}
													{@const idx = templateRows.findIndex(
														(r) => r.number === row.number && r.pair === row.pair
													)}
													{@const scheibe1 = (row.pair - 1) * 2 + 1}
													{@const scheibe2 = (row.pair - 1) * 2 + 2}
													<tr>
														<td class="fw-semibold">{scheibe1}+{scheibe2}</td>
														<td>
															<select
																class="form-select form-select-sm"
																bind:value={templateRows[idx].home}
															>
																<option value={0}>— {$_('spielplan_template.freilos')} —</option>
																{#each positionOptions(groesse) as pos}
																	<option value={pos}
																		>{$_('spielplan_template.position')} {pos}</option
																	>
																{/each}
															</select>
														</td>
														<td class="text-center text-muted">vs</td>
														<td>
															<select
																class="form-select form-select-sm"
																bind:value={templateRows[idx].away}
															>
																<option value={0}>— {$_('spielplan_template.freilos')} —</option>
																{#each positionOptions(groesse) as pos}
																	<option value={pos}
																		>{$_('spielplan_template.position')} {pos}</option
																	>
																{/each}
															</select>
														</td>
													</tr>
												{/each}
											</tbody>
										</table>
									{/if}
								</div>
							{/each}
							<div class="d-flex gap-2 mt-3">
								<Button color="success" size="sm" disabled={savingTemplate} onclick={saveTemplate}>
									{#if savingTemplate}<Spinner size="sm" class="me-1" />{/if}
									<Icon name="floppy" class="me-1" />{$_('spielplan_template.save')}
								</Button>
								{#if isCustomTemplate}
									<Button
										color="outline-danger"
										size="sm"
										onclick={() => (resetTemplateConfirmOpen = true)}
									>
										<Icon name="arrow-counterclockwise" class="me-1" />{$_(
											'spielplan_template.reset'
										)}
									</Button>
								{/if}
							</div>
						{/if}
					</CardBody>
				{/if}
			</Card>
		{/if}
	{/if}
</Container>

<VorjahrModal
	open={showVorjahrModal}
	data={vorjahresDaten}
	loading={loadingVorjahr || uebernehmend}
	freePlaces={groesse - mannschaften.length}
	{gleichesJahr}
	onConfirm={uebernehmeMannschaften}
	onCancel={() => (showVorjahrModal = false)}
	{onToggleGleichesJahr}
/>

<EinsatzuebersichtModal
	open={showEinsatzModal}
	data={einsatzDaten}
	loading={loadingEinsatz}
	mannschaftsOptionen={mannschaften.map((m) => `${m.club_name} ${m.number}`)}
	onCancel={() => (showEinsatzModal = false)}
/>

{#if druckModalAbrechnungOpen && veranstaltungId}
	<DruckModal
		open={true}
		dokumentTyp="abrechnung"
		scope={{ type: 'veranstaltung', id: veranstaltungId }}
		filename="abrechnung.pdf"
		onClose={() => (druckModalAbrechnungOpen = false)}
	/>
{/if}

<ConfirmModal
	open={resetTemplateConfirmOpen}
	title={$_('spielplan_template.reset_confirm_title')}
	message={$_('spielplan_template.reset_confirm_msg')}
	loading={resettingTemplate}
	onConfirm={resetTemplate}
	onCancel={() => (resetTemplateConfirmOpen = false)}
/>

<ConfirmModal
	open={phaseTarget !== null}
	title={$_('veranstaltungen.phase_confirm_title')}
	message={phaseConfirmMessage(phaseTarget)}
	confirmLabel={$_('veranstaltungen.phase_confirm_label')}
	confirmColor={phaseTarget !== null && phaseTarget < phase
		? 'warning'
		: phaseTarget === 3
			? 'success'
			: 'primary'}
	confirmIcon={phaseTarget !== null && phaseTarget < phase
		? 'arrow-counterclockwise'
		: 'arrow-right-circle'}
	loading={phaseChanging}
	onConfirm={confirmPhase}
	onCancel={() => (phaseTarget = null)}
/>

<ConfirmModal
	open={deleteTagTarget !== null}
	title={$_('veranstaltungen.confirm_delete_tag_title')}
	message={$_('veranstaltungen.confirm_delete_tag', {
		values: { tag: deleteTagTarget?.day_number ?? '' }
	})}
	loading={deletingTag}
	onConfirm={confirmDeleteTag}
	onCancel={() => (deleteTagTarget = null)}
/>
