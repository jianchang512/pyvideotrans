"""Guts Verse request and dialog, with the real SDK and a mocked transport. No key or network is needed."""
import json
import os

import pytest

pytest.importorskip('openai._client')
pytest.importorskip('httpx._transports.mock')

import httpx
from openai import OpenAI

from videotrans import get_class, translator
from videotrans.configure.config import app_cfg, params, settings
from videotrans.configure.constants import GUTSVERSE_MODELS
from videotrans.configure.excepts import StopTask
from videotrans.translator import _openaicompat
from videotrans.translator._gutsverse import GutsVerse


@pytest.fixture(autouse=True)
def isolated_config(monkeypatch):
    # Present on purpose: the channel must never send another vendor's key.
    monkeypatch.setenv('OPENAI_API_KEY', 'openai-env-key')
    monkeypatch.setattr(params, 'gutsverse_key', 'test-gutsverse-key')
    monkeypatch.setattr(params, 'gutsverse_model', 'deepseek-v4.1-flash')
    monkeypatch.setattr(params, 'gutsverse_max_token', 16384)
    monkeypatch.setattr(settings, 'gutsverse_model', GUTSVERSE_MODELS)
    monkeypatch.setattr(settings, 'aisendsrt', False)
    monkeypatch.setattr(app_cfg, 'exit_soft', False)
    monkeypatch.setattr(GutsVerse, '_set_proxy', lambda *a, **kw: None)
    monkeypatch.setattr(GutsVerse, 'signal', lambda *a, **kw: None)


@pytest.fixture
def requests_sent(monkeypatch):
    sent = []

    def handle(request):
        sent.append(request)
        return httpx.Response(200, json={
            'id': 'chatcmpl-test', 'object': 'chat.completion', 'created': 1, 'model': 'test',
            'choices': [{'index': 0, 'finish_reason': 'stop', 'message': {
                'role': 'assistant', 'content': '<TRANSLATED_TEXT>[0] Hello</TRANSLATED_TEXT>'}}],
        })

    monkeypatch.setattr(_openaicompat, 'OpenAI', lambda **kwargs: OpenAI(
        **kwargs, http_client=httpx.Client(transport=httpx.MockTransport(handle))))
    return sent


def adapter(**kwargs):
    channel = get_class(translator.GUTSVERSE_INDEX, 'translator', translator.ID_NAME_DICT)
    return channel(translate_type=translator.GUTSVERSE_INDEX, is_test=True,
                   source_code='Chinese', target_code='English', common_target_code='en', **kwargs)


@pytest.mark.parametrize(('task', 'model'), [({}, 'deepseek-v4.1-flash'), ({'model_name': 'glm-5.4'}, 'glm-5.4')])
def test_request_uses_the_channel_key_and_the_task_model(requests_sent, task, model):
    assert adapter(**task)._item_task('[0] 你好') == '[0] Hello'
    request, = requests_sent
    assert str(request.url) == 'https://api.gutsverse.com/v1/chat/completions'
    assert request.headers['authorization'] == 'Bearer test-gutsverse-key'
    assert json.loads(request.content)['model'] == model


@pytest.mark.parametrize('stored_key', ['', '   ', None])
def test_missing_key_stops_before_any_request(requests_sent, monkeypatch, stored_key):
    monkeypatch.setattr(params, 'gutsverse_key', stored_key)
    with pytest.raises(StopTask, match=r'\[gutsverse\]'):
        adapter()._item_task('[0] 你好')
    assert requests_sent == []


def test_dialog_loads_the_saved_settings():
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    pytest.importorskip('PySide6.QtTest')
    from PySide6.QtWidgets import QApplication, QLineEdit
    from videotrans.winform.gutsverse import openwin

    app = QApplication.instance() or QApplication([])
    win = openwin()
    try:
        assert win.gutsverse_key.echoMode() == QLineEdit.Password
        assert win.gutsverse_key.text() == 'test-gutsverse-key'
        assert win.gutsverse_model.currentText() == 'deepseek-v4.1-flash'
        assert win.gutsverse_model.count() == len(GUTSVERSE_MODELS.split(','))
        assert win.max_token.text() == '16384'
    finally:
        win.close()
        win.deleteLater()
        app.processEvents()
