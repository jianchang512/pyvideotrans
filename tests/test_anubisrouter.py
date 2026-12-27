"""Anubis Router wiring and API-key handling with the real SDK and a mocked transport, without a paid API call."""
import json

import pytest

pytest.importorskip('openai._client')
pytest.importorskip('httpx._transports.mock')

import httpx
from openai import OpenAI

from videotrans import get_class, translator
from videotrans.configure.config import app_cfg, params, settings
from videotrans.configure._app_settings import AppSettings
from videotrans.configure._default_params import channel_default_params
from videotrans.configure.excepts import StopTask
from videotrans.translator import _openaicompat
from videotrans.translator._anubisrouter import AnubisRouter
from videotrans.ui.menu_list import MENU_CFG_AGG


def completion(content):
    return {
        'id': 'chatcmpl-test', 'object': 'chat.completion', 'created': 1,
        'model': 'deepseek/deepseek-v4.1-flash',
        'choices': [{'index': 0, 'finish_reason': 'stop',
                     'message': {'role': 'assistant', 'content': content}}],
    }


@pytest.fixture(autouse=True)
def isolated_config(monkeypatch):
    # Keys for other vendors are present on purpose: Anubis Router must never send them.
    monkeypatch.setenv('OPENAI_API_KEY', 'sk-openai-env-key')
    monkeypatch.setattr(params, 'chatgpt_key', 'sk-chatgpt-key')
    monkeypatch.setattr(params, 'anubisrouter_key', 'test-anubisrouter-key')
    monkeypatch.setattr(params, 'anubisrouter_model', 'deepseek/deepseek-v4.1-flash')
    monkeypatch.setattr(params, 'anubisrouter_max_token', 16384)
    monkeypatch.setattr(settings, 'aisendsrt', False)
    monkeypatch.setattr(settings, 'aitrans_temperature', 1.0)
    monkeypatch.setattr(app_cfg, 'exit_soft', False)
    monkeypatch.setattr(AnubisRouter, '_set_proxy', lambda *a, **kw: None)
    monkeypatch.setattr(AnubisRouter, 'signal', lambda *a, **kw: None)


@pytest.fixture
def api(monkeypatch):
    requests = []
    responses = []
    clients = []

    def handle(request):
        requests.append(request)
        status, body = responses.pop(0)
        return httpx.Response(status, json=body)

    def make_client(**kwargs):
        client = OpenAI(**kwargs, max_retries=0,
                        http_client=httpx.Client(transport=httpx.MockTransport(handle)))
        clients.append(client)
        return client

    monkeypatch.setattr(_openaicompat, 'OpenAI', make_client)
    yield requests, responses
    for client in clients:
        client.close()


def adapter():
    return AnubisRouter(translate_type=translator.ANUBISROUTER_INDEX, is_test=True,
                 source_code='Chinese', target_code='English', common_target_code='en')


def test_registration_and_defaults():
    channel = translator.ID_NAME_DICT[translator.ANUBISROUTER_INDEX]
    assert get_class(translator.ANUBISROUTER_INDEX, 'translator', translator.ID_NAME_DICT) is AnubisRouter
    assert channel.name == 'Anubis Router'
    assert channel.key_name == 'anubisrouter_key'
    assert ('anubisrouter', 'Anubis Router', None) in MENU_CFG_AGG
    defaults = channel_default_params('anubisrouter')
    assert defaults == {'anubisrouter_key': '', 'anubisrouter_model': 'deepseek/deepseek-v4.1-flash', 'anubisrouter_max_token': 16384}
    assert defaults['anubisrouter_model'] in AppSettings._models_dict()['anubisrouter_model'].split(',')


def test_request_sends_only_the_anubisrouter_key(api):
    requests, responses = api
    responses.append((200, completion('<TRANSLATED_TEXT>[0] Hello</TRANSLATED_TEXT>')))
    assert adapter()._item_task('[0] 你好') == '[0] Hello'
    assert len(requests) == 1
    request = requests[0]
    assert str(request.url) == 'https://api.anubisrouter.com/v1/chat/completions'
    assert request.headers['authorization'] == 'Bearer test-anubisrouter-key'
    assert json.loads(request.content)['model'] == 'deepseek/deepseek-v4.1-flash'


def test_task_model_choice_is_kept(api):
    requests, responses = api
    responses.append((200, completion('<TRANSLATED_TEXT>[0] Hello</TRANSLATED_TEXT>')))
    worker = AnubisRouter(translate_type=translator.ANUBISROUTER_INDEX, is_test=True, model_name='z-ai/glm-5.3-flash',
                   source_code='Chinese', target_code='English', common_target_code='en')
    assert worker._item_task('[0] 你好') == '[0] Hello'
    assert json.loads(requests[0].content)['model'] == 'z-ai/glm-5.3-flash'


@pytest.mark.parametrize('stored_key', ['', '   ', None])
def test_missing_key_stops_before_any_request(api, monkeypatch, stored_key):
    monkeypatch.setattr(params, 'anubisrouter_key', stored_key)
    worker = adapter()
    assert worker.api_key == ''
    with pytest.raises(StopTask, match=r'\[anubisrouter\]'):
        worker._item_task('[0] 你好')
    assert api[0] == []


@pytest.mark.parametrize('stored_key', ['', None])
def test_missing_key_asks_for_the_anubisrouter_key(monkeypatch, stored_key):
    monkeypatch.setattr(params, 'anubisrouter_key', stored_key)
    message = translator.is_allow_translate(translate_type=translator.ANUBISROUTER_INDEX, only_key=True, return_str=True)
    assert message == 'Please configure the SK or API information of the channel first.'


def test_rejected_key_stops_without_retry_or_key_leak(api):
    api[1].append((401, {'error': {'code': 'invalid_api_key', 'message': 'API key is invalid',
                                   'request_id': 'req_test'}}))
    with pytest.raises(StopTask) as error:
        adapter()._item_task('[0] 你好')
    assert 'API key is invalid' in str(error.value)
    assert 'test-anubisrouter-key' not in str(error.value)
    assert len(api[0]) == 1
