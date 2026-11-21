import type { PublicLiga } from '$lib/api/public';

export interface TreeRow {
	liga: PublicLiga;
	depth: number;
	hasChildren: boolean;
	expanded: boolean;
}

export function normalizeName(name: string): string {
	return name.trim().toLowerCase();
}

function byName(a: PublicLiga, b: PublicLiga): number {
	return a.name.localeCompare(b.name, 'de', { numeric: true, sensitivity: 'base' });
}

/** Kinder je Elternliga (Schlüssel `null` = Wurzeln), nach Name sortiert. */
export function buildChildrenIndex(ligen: PublicLiga[]): Map<number | null, PublicLiga[]> {
	const index = new Map<number | null, PublicLiga[]>();
	for (const l of ligen) {
		const list = index.get(l.parent_league_id);
		if (list) list.push(l);
		else index.set(l.parent_league_id, [l]);
	}
	for (const list of index.values()) list.sort(byName);
	return index;
}

/** Flache, sichtbare Zeilenliste (Tiefensuche über aufgeklappte Knoten). */
export function flattenTree(
	roots: PublicLiga[],
	children: Map<number | null, PublicLiga[]>,
	expanded: ReadonlySet<number>
): TreeRow[] {
	const rows: TreeRow[] = [];
	const visit = (liga: PublicLiga, depth: number, seen: Set<number>) => {
		const kids = children.get(liga.id) ?? [];
		const isOpen = kids.length > 0 && expanded.has(liga.id);
		rows.push({ liga, depth, hasChildren: kids.length > 0, expanded: isOpen });
		if (!isOpen || seen.has(liga.id)) return;
		const nextSeen = new Set(seen).add(liga.id);
		for (const kid of kids) visit(kid, depth + 1, nextSeen);
	};
	for (const root of roots) visit(root, 0, new Set());
	return rows;
}

/** Elternkette einer Liga, von der Wurzel bis zur Liga selbst (zyklenfest). */
export function ancestorChain(ligen: PublicLiga[], id: number): PublicLiga[] {
	const byId = new Map(ligen.map((l) => [l.id, l]));
	const chain: PublicLiga[] = [];
	const seen = new Set<number>();
	let current = byId.get(id);
	while (current && !seen.has(current.id)) {
		seen.add(current.id);
		chain.unshift(current);
		current = current.parent_league_id === null ? undefined : byId.get(current.parent_league_id);
	}
	return chain;
}
