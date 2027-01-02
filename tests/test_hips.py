"""HIPS wiring with the real SDK and a mocked transport, without a paid API call."""
import json

import pytest

pytest.importorskip('openai._client')
pytest.importorskip('httpx._transports.mock')

import httpx
from openai import OpenAI

from videotrans import get_class, translator
from videotrans.configure._app_settings import AppSettings
from videotrans.configure._default_params import channel_default_params
from videotrans.configure.config import app_cfg, params, settings
from videotrans.translator import _openaicompat
from videotrans.translator._hips import HIPS
from videotrans.ui.menu_list import MENU_CFG_AGG


@pytest.fixture(autouse=True)
def isolated_config(monkeypatch):
    monkeypatch.setattr(params, 'hips_key', 'test-hips-key')
    monkeypatch.setattr(params, 'hips_max_token', 16384)
    monkeypatch.setattr(settings, 'aisendsrt', False)
    monkeypatch.setattr(settings, 'aitrans_temperature', 0.1)
    monkeypatch.setattr(app_cfg, 'exit_soft', False)
    monkeypatch.setattr(HIPS, '_set_proxy', lambda *a, **kw: None)
    monkeypatch.setattr(HIPS, 'signal', lambda *a, **kw: None)


@pytest.fixture
def requests(monkeypatch):
    seen = []
    clients = []

    def handle(request):
        seen.append(request)
        return httpx.Response(200, json={
            'id': 'chatcmpl-test', 'object': 'chat.completion', 'created': 1, 'model': 'test',
            'choices': [{'index': 0, 'finish_reason': 'stop',
                         'message': {'role': 'assistant', 'content': '<TRANSLATED_TEXT>[0] Hello</TRANSLATED_TEXT>'}}],
        })

    def make_client(**kwargs):
        client = OpenAI(**kwargs, max_retries=0,
                        http_client=httpx.Client(transport=httpx.MockTransport(handle)))
        clients.append(client)
        return client

    monkeypatch.setattr(_openaicompat, 'OpenAI', make_client)
    yield seen
    for client in clients:
        client.close()


def test_registration_and_defaults():
    channel = translator.ID_NAME_DICT[translator.HIPS_INDEX]
    assert get_class(translator.HIPS_INDEX, 'translator', translator.ID_NAME_DICT) is HIPS
    assert (channel.name, channel.key_name, channel.win) == ('HIPS', 'hips_key', 'hips')
    assert translator.HIPS_INDEX in translator.AI_TRANS_CHANNELS
    assert ('hips', 'HIPS', None) in MENU_CFG_AGG
    defaults = channel_default_params('hips')
    assert defaults == {'hips_key': '', 'hips_model': 'deepseek-v4.1-flash', 'hips_max_token': 16384}
    models = AppSettings._models_dict()['hips_model'].split(',')
    assert models[0] == 'deepseek-v4.1-flash' and len(models) == len(set(models))


@pytest.mark.parametrize('model, temperature', [
    ('deepseek-v4.1-flash', 0.1),
    ('claude-sonnet-5-5', None),
    ('deepseek-v4.1-flash-uncensored-fast', None),
])
def test_request(requests, monkeypatch, model, temperature):
    monkeypatch.setattr(params, 'hips_model', model)
    worker = HIPS(translate_type=translator.HIPS_INDEX, is_test=True,
                  source_code='Chinese', target_code='English', common_target_code='en')
    assert worker._item_task('[0] 你好') == '[0] Hello'
    request = requests[0]
    assert str(request.url) == 'https://ai.hips.com/v1/chat/completions'
    assert request.headers['authorization'] == 'Bearer test-hips-key'
    body = json.loads(request.content)
    assert body['model'] == model
    assert body.get('temperature') == temperature
    assert set(body) <= {'model', 'messages', 'max_tokens', 'temperature'}
