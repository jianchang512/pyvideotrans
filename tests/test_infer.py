"""Infer wiring and API-key handling with the real SDK and a mocked transport, without a paid API call."""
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
from videotrans.translator._infer import Infer
from videotrans.ui.menu_list import MENU_CFG_AGG


def completion(content):
    return {
        'id': 'chatcmpl-test', 'object': 'chat.completion', 'created': 1,
        'model': 'infer/gpt-6.2-sol:low-cost',
        'choices': [{'index': 0, 'finish_reason': 'stop',
                     'message': {'role': 'assistant', 'content': content}}],
    }


@pytest.fixture(autouse=True)
def isolated_config(monkeypatch):
    # Keys for other vendors are present on purpose: Infer must never send them.
    monkeypatch.setenv('OPENAI_API_KEY', 'sk-openai-env-key')
    monkeypatch.setattr(params, 'chatgpt_key', 'sk-chatgpt-key')
    monkeypatch.setattr(params, 'infer_key', 'test-infer-key')
    monkeypatch.setattr(params, 'infer_model', 'infer/gpt-6.2-sol:low-cost')
    monkeypatch.setattr(params, 'infer_max_token', 16384)
    monkeypatch.setattr(settings, 'aisendsrt', False)
    monkeypatch.setattr(settings, 'aitrans_temperature', 1.0)
    monkeypatch.setattr(app_cfg, 'exit_soft', False)
    monkeypatch.setattr(Infer, '_set_proxy', lambda *a, **kw: None)
    monkeypatch.setattr(Infer, 'signal', lambda *a, **kw: None)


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
    return Infer(translate_type=translator.INFER_INDEX, is_test=True,
                 source_code='Chinese', target_code='English', common_target_code='en')


def test_registration_and_defaults():
    channel = translator.ID_NAME_DICT[translator.INFER_INDEX]
    assert get_class(translator.INFER_INDEX, 'translator', translator.ID_NAME_DICT) is Infer
    assert channel.name == 'Infer'
    assert channel.key_name == 'infer_key'
    assert ('infer', 'Infer', None) in MENU_CFG_AGG
    defaults = channel_default_params('infer')
    assert defaults == {'infer_key': '', 'infer_model': 'infer/gpt-6.2-sol:low-cost', 'infer_max_token': 16384}
    assert defaults['infer_model'] in AppSettings._models_dict()['infer_model'].split(',')


def test_request_sends_only_the_infer_key(api):
    requests, responses = api
    responses.append((200, completion('<TRANSLATED_TEXT>[0] Hello</TRANSLATED_TEXT>')))
    assert adapter()._item_task('[0] 你好') == '[0] Hello'
    assert len(requests) == 1
    request = requests[0]
    assert str(request.url) == 'https://infer.flow7.org/v1/chat/completions'
    assert request.headers['authorization'] == 'Bearer test-infer-key'
    assert json.loads(request.content)['model'] == 'infer/gpt-6.2-sol:low-cost'


def test_task_model_choice_is_kept(api):
    requests, responses = api
    responses.append((200, completion('<TRANSLATED_TEXT>[0] Hello</TRANSLATED_TEXT>')))
    worker = Infer(translate_type=translator.INFER_INDEX, is_test=True, model_name='infer/claude-sonnet-5-5:low-cost',
                   source_code='Chinese', target_code='English', common_target_code='en')
    assert worker._item_task('[0] 你好') == '[0] Hello'
    assert json.loads(requests[0].content)['model'] == 'infer/claude-sonnet-5-5:low-cost'


@pytest.mark.parametrize('stored_key', ['', '   ', None])
def test_missing_key_stops_before_any_request(api, monkeypatch, stored_key):
    monkeypatch.setattr(params, 'infer_key', stored_key)
    worker = adapter()
    assert worker.api_key == ''
    with pytest.raises(StopTask, match=r'\[infer\]'):
        worker._item_task('[0] 你好')
    assert api[0] == []


@pytest.mark.parametrize('stored_key', ['', None])
def test_missing_key_asks_for_the_infer_key(monkeypatch, stored_key):
    monkeypatch.setattr(params, 'infer_key', stored_key)
    message = translator.is_allow_translate(translate_type=translator.INFER_INDEX, only_key=True, return_str=True)
    assert message == 'Please configure the SK or API information of the channel first.'


def test_rejected_key_stops_without_retry_or_key_leak(api):
    api[1].append((401, {'error': {'code': 'invalid_api_key', 'message': 'API key is invalid',
                                   'request_id': 'req_test'}}))
    with pytest.raises(StopTask) as error:
        adapter()._item_task('[0] 你好')
    assert 'API key is invalid' in str(error.value)
    assert 'test-infer-key' not in str(error.value)
    assert len(api[0]) == 1
