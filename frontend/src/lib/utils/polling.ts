/**
 * Ruhiges Polling für öffentliche Live-Seiten: eine Timeout-Kette (nie überlappende Requests),
 * pausiert im Hintergrund-Tab, lädt beim Zurückkehren sofort neu und stoppt, sobald `load`
 * `false` liefert (z. B. Match beendet) oder die zurückgegebene Stop-Funktion aufgerufen wird.
 * `load` ist selbst für Timeouts/Fehler zuständig (wirft nie).
 */
export function startPolling(load: () => Promise<boolean>, intervalMs = 30_000): () => void {
	let timer: ReturnType<typeof setTimeout> | null = null;
	let inFlight = false;
	let stopped = false;

	const visible = () => document.visibilityState !== 'hidden';
	const clearTimer = () => {
		if (timer) clearTimeout(timer);
		timer = null;
	};
	const schedule = () => {
		clearTimer();
		if (!stopped && visible()) timer = setTimeout(run, intervalMs);
	};

	async function run() {
		if (inFlight || stopped) return;
		clearTimer();
		inFlight = true;
		try {
			if (!(await load())) stopped = true;
		} catch {
			// weiter pollen
		} finally {
			inFlight = false;
			schedule();
		}
	}

	function onVisibility() {
		if (visible()) {
			if (!stopped) run();
		} else {
			clearTimer();
		}
	}

	document.addEventListener('visibilitychange', onVisibility);
	schedule();
	return () => {
		stopped = true;
		clearTimer();
		document.removeEventListener('visibilitychange', onVisibility);
	};
}

export function withTimeout<T>(promise: Promise<T>, ms: number): Promise<T> {
	return new Promise<T>((resolve, reject) => {
		const t = setTimeout(() => reject(new Error('timeout')), ms);
		promise.then(
			(v) => {
				clearTimeout(t);
				resolve(v);
			},
			(e) => {
				clearTimeout(t);
				reject(e);
			}
		);
	});
}
