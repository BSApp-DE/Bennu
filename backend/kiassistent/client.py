"""OpenAI-kompatibler Chat-Completions-Client (Issue #154), Defaults für OpenRouter.

Bewusst über das ohnehin gepinnte `urllib3` statt einer weiteren HTTP-Bibliothek. Das Modul ist
die einzige Stelle, die mit dem Anbieter spricht (in Tests per `mock.patch` ersetzt). Der API-Key
wird nur im Authorization-Header gesendet und nie geloggt oder weitergegeben."""
import json
import logging
from dataclasses import dataclass

import urllib3

from backend.zeitlimit import ZeitlimitUeberschritten, zeitlimit

from .config import KiConfig

logger = logging.getLogger('kiassistent')

_http = urllib3.PoolManager(retries=False)

# Antworten größer als das werden verworfen (Security-Review N4, Issue #164)
MAX_ANTWORT_BYTES = 1_000_000


class KiFehler(Exception):
    """Fehler beim Anbieter. `status` ist der HTTP-Status, den die App zurückgibt (502/504);
    `detail` ist eine bewusst allgemeine Meldung ohne Anbieter-Interna.

    Abrechnung (Security-Review M3, Issue #160): `input_tokens`/`output_tokens` sind der vom
    Anbieter gemeldete Verbrauch (zählt zum Budget). `unsicher` heißt: Der Anbieter hat die Anfrage
    vermutlich bearbeitet, meldet aber keinen Verbrauch (z. B. Lese-Timeout) → die Schätzung bleibt
    gebucht. Beides leer: sicher nicht abgerechnet (Verbindungsfehler, HTTP ≠ 200) → Freigabe."""

    def __init__(self, status: int, detail: str, input_tokens: int | None = None,
                 output_tokens: int | None = None, unsicher: bool = False):
        super().__init__(detail)
        self.status = status
        self.detail = detail
        self.input_tokens = input_tokens
        self.output_tokens = output_tokens
        self.unsicher = unsicher


@dataclass(frozen=True)
class ChatErgebnis:
    text: str
    input_tokens: int
    output_tokens: int


def _reasoning_felder(cfg: KiConfig) -> dict:
    if not cfg.reasoning:
        return {}  # nichts senden — manche Anbieter lehnen unbekannte Parameter ab
    if cfg.reasoning_format == 'openrouter':
        return {'reasoning': {'effort': cfg.reasoning}}
    return {'reasoning_effort': cfg.reasoning}


def baue_payload(cfg: KiConfig, messages: list[dict], max_tokens: int) -> dict:
    payload = {'model': cfg.modell, 'messages': messages, cfg.max_tokens_param: max_tokens}
    payload.update(_reasoning_felder(cfg))
    return payload


def _headers(cfg: KiConfig) -> dict:
    headers = {
        'Authorization': f'Bearer {cfg.api_key}',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
    }
    if cfg.referer:
        headers['HTTP-Referer'] = cfg.referer  # OpenRouter: App-Zuordnung, sonst ignoriert
    if cfg.titel:
        headers['X-Title'] = cfg.titel
    return headers


def _zahl(data, feld: str) -> int | None:
    try:
        return max(int(data['usage'][feld]), 0)
    except (KeyError, TypeError, ValueError):
        return None


class _AntwortZuGross(Exception):
    pass


def _lese_body(resp) -> bytes:
    """Liest den Antwort-Body begrenzt (höchstens MAX_ANTWORT_BYTES). Echte urllib3-Antworten
    werden gestreamt gelesen; einfache Objekte mit `.data` (Tests) bleiben unterstützt."""
    if hasattr(resp, 'read'):
        try:
            daten = resp.read(MAX_ANTWORT_BYTES + 1)
        finally:
            if hasattr(resp, 'release_conn'):
                resp.release_conn()
    else:
        daten = resp.data
    if len(daten) > MAX_ANTWORT_BYTES:
        raise _AntwortZuGross()
    return daten


def _usage_text(data) -> str:
    """Verbrauchsangaben für das Log (nur Zahlen, nie Inhalte oder Key); hilft zu erkennen, ob
    Reasoning-Tokens das Limit aufgebraucht haben."""
    try:
        usage = data['usage']
        details = usage.get('completion_tokens_details') or {}
        return (f"completion_tokens={usage.get('completion_tokens')}, "
                f"reasoning_tokens={details.get('reasoning_tokens')}, "
                f"prompt_tokens={usage.get('prompt_tokens')}")
    except (KeyError, TypeError, AttributeError):
        return 'usage=unbekannt'


def _schaetze_tokens(text: str) -> int:
    return max(1, len(text) // 3)


def chat_completion(cfg: KiConfig, messages: list[dict], max_tokens: int) -> ChatErgebnis:
    url = f'{cfg.base_url}/chat/completions'
    body = json.dumps(baue_payload(cfg, messages, max_tokens)).encode('utf-8')
    try:
        # `Timeout(total=…)` begrenzt die Einzelschritte; `zeitlimit` ist die harte Gesamtfrist für
        # den kompletten Aufruf (inkl. langsam tröpfelnder Antworten) — Security-Review M2 (#159)
        with zeitlimit(cfg.timeout + 2):
            resp = _http.request(
                'POST', url, body=body, headers=_headers(cfg),
                timeout=urllib3.Timeout(total=cfg.timeout, connect=min(10.0, cfg.timeout)),
                redirect=False,
                preload_content=False,
            )
    except ZeitlimitUeberschritten:
        logger.warning('KI-Anbieter: Gesamtfrist von %s s überschritten', cfg.timeout)
        raise KiFehler(504, 'Die KI hat nicht rechtzeitig geantwortet. Bitte versuche es später erneut.',
                       unsicher=True)
    except urllib3.exceptions.TimeoutError as e:
        logger.warning('KI-Anbieter: Timeout (%s)', type(e).__name__)
        # Lese-Timeout: Die Anfrage wurde gesendet und evtl. bereits abgerechnet; Verbindungs-Timeout
        # dagegen sicher nicht.
        raise KiFehler(
            504, 'Die KI hat nicht rechtzeitig geantwortet. Bitte versuche es später erneut.',
            unsicher=isinstance(e, urllib3.exceptions.ReadTimeoutError),
        )
    except urllib3.exceptions.HTTPError as e:
        logger.warning('KI-Anbieter nicht erreichbar: %s', type(e).__name__)
        raise KiFehler(
            502, 'Die KI ist aktuell nicht erreichbar. Bitte versuche es später erneut.',
            unsicher=isinstance(e, urllib3.exceptions.ProtocolError),  # Abbruch mitten in der Antwort
        )

    if resp.status != 200:
        logger.warning('KI-Anbieter antwortete mit HTTP %s', resp.status)
        raise KiFehler(502, 'Die KI hat die Anfrage nicht verarbeitet. Bitte versuche es später erneut.')
    try:
        rohdaten = _lese_body(resp)
        data = json.loads(rohdaten.decode('utf-8'))
    except _AntwortZuGross:
        logger.warning('KI-Anbieter: Antwort größer als %s Bytes verworfen', MAX_ANTWORT_BYTES)
        raise KiFehler(502, 'Die Antwort der KI war zu groß. Bitte versuche es erneut.', unsicher=True)
    except ValueError:
        logger.warning('KI-Anbieter: Antwort ist kein JSON')
        raise KiFehler(502, 'Die Antwort der KI war nicht verwertbar. Bitte versuche es erneut.',
                       unsicher=True)

    # Jede 200-Antwort mit Verbrauchsangabe wird abgerechnet, auch wenn der Text unbrauchbar ist
    tokens_in, tokens_out = _zahl(data, 'prompt_tokens'), _zahl(data, 'completion_tokens')

    def _abgerechnet(detail: str) -> KiFehler:
        return KiFehler(502, detail, input_tokens=tokens_in, output_tokens=tokens_out,
                        unsicher=tokens_in is None or tokens_out is None)

    try:
        choice = data['choices'][0]
        text = choice['message']['content'] or ''
        finish = choice.get('finish_reason')
    except (KeyError, IndexError, TypeError, AttributeError):
        logger.warning('KI-Anbieter: unerwartetes Antwortformat')
        raise _abgerechnet('Die Antwort der KI war nicht verwertbar. Bitte versuche es erneut.')
    if finish == 'length':
        logger.warning(
            'KI-Antwort abgeschnitten (finish_reason=length): %s, Limit=%s, Ausgabe-Zeichen=%s',
            _usage_text(data), max_tokens, len(text),
        )
        raise _abgerechnet('Die Antwort der KI wurde abgeschnitten. Bitte versuche es mit kürzerem '
                           'Umfang oder einem anderen Modell erneut.')
    if not isinstance(text, str) or not text.strip():
        logger.warning('KI-Antwort ohne Text (finish_reason=%s): %s', finish, _usage_text(data))
        raise _abgerechnet('Die KI hat keinen Text geliefert. Bitte versuche es erneut.')

    usage = data.get('usage') if isinstance(data, dict) else None
    try:
        input_tokens = int(usage['prompt_tokens'])
        output_tokens = int(usage['completion_tokens'])
    except (KeyError, TypeError, ValueError):
        # Ohne Verbrauchsangabe darf das Budget nicht umgangen werden → grob schätzen
        logger.warning('KI-Anbieter lieferte kein usage — Tokens werden geschätzt')
        input_tokens = _schaetze_tokens(' '.join(str(m.get('content', '')) for m in messages))
        output_tokens = _schaetze_tokens(text)
    return ChatErgebnis(text=text, input_tokens=max(input_tokens, 0), output_tokens=max(output_tokens, 0))
