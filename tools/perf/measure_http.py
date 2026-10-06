"""HTTP-Lastmessung gegen den ressourcenbegrenzten Gunicorn-Container (Issue #100).

Läuft auf dem HOST (nur Standardbibliothek) gegen http://127.0.0.1:8010:
    python3 tools/perf/measure_http.py

Pro Endpoint und Parallelität (1, 4, 8 gleichzeitige Verbindungen) werden N Requests gesendet.
Ausgegeben werden Durchsatz (req/s), Latenz p50/p95 und der Spitzen-RAM/-CPU der Container
(Sampling per `docker stats`). Nur lesende GET-Requests; nutzt perf-admin aus generate_data.py.
"""
import json
import statistics
import subprocess
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = 'http://127.0.0.1:8010'
REQUESTS_PRO_LAUF = 40
PARALLELITAET = (1, 4, 8)


def api(path: str, token: str | None = None):
    req = urllib.request.Request(BASE + path)
    if token:
        req.add_header('Authorization', f'Bearer {token}')
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read())


def login() -> str:
    req = urllib.request.Request(
        BASE + '/api/auth/login', method='POST',
        data=json.dumps({'username': 'perf-admin', 'password': 'perf-pass-123'}).encode(),
        headers={'Content-Type': 'application/json'},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read())['access']


class StatsSampler(threading.Thread):
    """Misst während eines Laufs den Spitzenverbrauch der Perf-Container."""

    def __init__(self):
        super().__init__(daemon=True)
        self.stop = threading.Event()
        self.peak_mem: dict[str, float] = {}
        self.peak_cpu: dict[str, float] = {}

    def run(self):
        while not self.stop.is_set():
            out = subprocess.run(
                ['docker', 'stats', '--no-stream', '--format', '{{.Name}};{{.CPUPerc}};{{.MemUsage}}'],
                capture_output=True, text=True,
            ).stdout
            for line in out.splitlines():
                name, cpu, mem = line.split(';')
                if 'bsapp-perf' not in name:
                    continue
                used = mem.split('/')[0].strip()
                mb = float(used[:-3]) * (1024 if used.endswith('GiB') else 1) if used[-3:] in ('MiB', 'GiB') else 0
                self.peak_mem[name] = max(self.peak_mem.get(name, 0), mb)
                self.peak_cpu[name] = max(self.peak_cpu.get(name, 0), float(cpu.rstrip('%')))


def lauf(path: str, token: str | None, parallel: int) -> dict:
    def einzel(_):
        t0 = time.perf_counter()
        try:
            req = urllib.request.Request(BASE + path)
            if token:
                req.add_header('Authorization', f'Bearer {token}')
            with urllib.request.urlopen(req, timeout=60) as resp:
                resp.read()
                ok = resp.status == 200
        except Exception:
            ok = False
        return (time.perf_counter() - t0) * 1000, ok

    sampler = StatsSampler()
    sampler.start()
    start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=parallel) as pool:
        ergebnis = list(pool.map(einzel, range(REQUESTS_PRO_LAUF)))
    dauer = time.perf_counter() - start
    sampler.stop.set()
    sampler.join(timeout=5)

    zeiten = sorted(z for z, _ in ergebnis)
    return {
        'parallel': parallel,
        'req_pro_s': round(REQUESTS_PRO_LAUF / dauer, 1),
        'p50_ms': round(statistics.median(zeiten), 1),
        'p95_ms': round(zeiten[int(len(zeiten) * 0.95) - 1], 1),
        'fehler': sum(1 for _, ok in ergebnis if not ok),
        'peak_cpu_pct': {k.replace('bsapp-perf-', ''): v for k, v in sampler.peak_cpu.items()},
        'peak_mem_mb': {k.replace('bsapp-perf-', ''): round(v) for k, v in sampler.peak_mem.items()},
    }


def main() -> None:
    token = login()
    ligen = api('/api/public/ligen')
    bundesliga = next(liga for liga in ligen if liga['name'] == 'Bundesliga')
    veranstaltungen = api(f"/api/public/veranstaltungen?liga_id={bundesliga['id']}")
    v = max(veranstaltungen, key=lambda x: x['sportjahr'])
    wtage = api(f"/api/public/wettkampftage?veranstaltung_id={v['id']}")
    mannschaften = api(f"/api/public/mannschaften?veranstaltung_id={v['id']}")
    verein_id = api('/api/public/vereine')[0]['id']

    ziele = [
        ('Tabelle (öffentlich)', f"/api/public/tabelle/{v['id']}", None),
        ('Statistik Schnitte alle', f"/api/public/statistik/schnitte/alle?veranstaltung_id={v['id']}", None),
        ('Ergebnisse (Tag 2)', f"/api/public/ergebnisse/{wtage[1]['id']}", None),
        ('Verein Tabellenverlauf', f'/api/public/vereine/{verein_id}/tabellenverlauf', None),
        ('Ligen-Liste (öffentlich)', '/api/public/ligen', None),
        ('Mannschaften-Liste (Admin)', '/api/mannschaften', token),
        ('Mitglieder-Liste (Admin)', '/api/mitglieder', token),
        ('Vereine-Liste (Admin)', '/api/vereine', token),
    ]
    _ = mannschaften  # nur zur Plausibilisierung der Testdaten abgerufen

    ergebnisse = []
    for name, pfad, tok in ziele:
        api(pfad, tok)  # Warm-up
        for p in PARALLELITAET:
            r = lauf(pfad, tok, p)
            ergebnisse.append({'name': name, 'pfad': pfad, **r})
            print(f"{name:30} c={p} {r['req_pro_s']:>6} req/s  p50={r['p50_ms']:>7}ms  "
                  f"p95={r['p95_ms']:>7}ms  err={r['fehler']}  app_cpu={r['peak_cpu_pct'].get('app-1')}%  "
                  f"app_mem={r['peak_mem_mb'].get('app-1')}MB", flush=True)

    with open('tools/perf/out/http.json', 'w') as fh:
        json.dump(ergebnisse, fh, indent=2, ensure_ascii=False)
    print('\nGespeichert: tools/perf/out/http.json')


if __name__ == '__main__':
    main()
