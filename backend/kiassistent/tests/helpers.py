import json

from django.test import override_settings

KI_ENV = dict(
    KI_BASE_URL='https://openrouter.ai/api/v1',
    KI_API_KEY='sk-test-geheim-123',
    KI_MODELL='test/modell',
    KI_PERIODE='monat',
    KI_BUDGET_EUR='1.00',
    KI_BUDGET_TOKENS='',
    KI_PREIS_INPUT_PRO_MIO='1',
    KI_PREIS_OUTPUT_PRO_MIO='2',
    KI_TIMEOUT='30',
    KI_REASONING='',
    KI_REASONING_FORMAT='auto',
    KI_MAX_TOKENS_PARAM='max_tokens',
    KI_REFERER='https://liga.example.org',
    KI_TITEL='BSApp - Bennu',
    KI_COOLDOWN_SECONDS='0',
)


def ki_settings(**overrides):
    return override_settings(**{**KI_ENV, **overrides})


class FakeResponse:
    def __init__(self, status=200, body=None, raw=None):
        self.status = status
        self.data = raw if raw is not None else json.dumps(body if body is not None else {}).encode()


def completion(text='TEASER: Kurz.\n\n## Titel\n\nText.', finish='stop', prompt=1000, completion_=500, usage=True):
    body = {'choices': [{'message': {'content': text}, 'finish_reason': finish}]}
    if usage:
        body['usage'] = {'prompt_tokens': prompt, 'completion_tokens': completion_}
    return body
