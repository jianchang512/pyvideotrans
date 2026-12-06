"""CAMB full-SRT translation through the public runner, without API calls."""
import sys
import types

import pytest
from tenacity import stop_after_attempt, wait_none

from videotrans import translator
from videotrans.configure.config import app_cfg, settings
from videotrans.translator import _camb


@pytest.fixture(autouse=True)
def isolated_config(monkeypatch):
    original_post_init = _camb.CambTranslator.__post_init__

    def post_init_without_wait(instance):
        original_post_init(instance)
        instance.wait_sec = 0

    monkeypatch.setattr(settings, 'translation_wait', 0)
    monkeypatch.setattr(app_cfg, 'exit_soft', False)
    monkeypatch.setattr(_camb.CambTranslator, '_set_proxy', lambda *args, **kwargs: None)
    monkeypatch.setattr(_camb.CambTranslator, 'signal', lambda *args, **kwargs: None)
    monkeypatch.setattr(_camb.CambTranslator, '__post_init__', post_init_without_wait)
    monkeypatch.setattr(_camb.CambTranslator._item_task.retry, 'wait', wait_none())
    monkeypatch.setattr(_camb.CambTranslator._item_task.retry, 'stop', stop_after_attempt(2))


def test_full_srt_translation_accepts_batch_context(monkeypatch):
    calls = []

    class Translation:
        def translation_stream(self, *, source_language, target_language, text):
            calls.append((source_language, target_language, text))
            return (text.replace('一', 'One').replace('二', 'Two')
                    .replace('三', 'Three').replace('四', 'Four'))

    class CambAI:
        def __init__(self, **kwargs):
            self.translation = Translation()

    class ApiError(Exception):
        pass

    camb = types.ModuleType('camb')
    camb.__path__ = []
    camb_client = types.ModuleType('camb.client')
    camb_client.CambAI = CambAI
    camb_core = types.ModuleType('camb.core')
    camb_core.__path__ = []
    camb_api_error = types.ModuleType('camb.core.api_error')
    camb_api_error.ApiError = ApiError
    monkeypatch.setitem(sys.modules, 'camb', camb)
    monkeypatch.setitem(sys.modules, 'camb.client', camb_client)
    monkeypatch.setitem(sys.modules, 'camb.core', camb_core)
    monkeypatch.setitem(sys.modules, 'camb.core.api_error', camb_api_error)

    language_ids = {'Simplified Chinese': 1, 'English': 2}
    monkeypatch.setattr(_camb, '_get_camb_lang_id', language_ids.__getitem__)
    monkeypatch.setattr(settings, 'aisendsrt', True)
    monkeypatch.setattr(settings, 'aitrans_thread', 2)

    result = translator.run(
        translate_type=translator.CAMB_INDEX,
        source_code='zh-cn',
        target_code='en',
        is_test=True,
        text_list=[
            {'text': '一', 'line': 1, 'time': '00:00:01,000 --> 00:00:02,000'},
            {'text': '二', 'line': 2, 'time': '00:00:03,000 --> 00:00:04,000'},
            {'text': '三', 'line': 3, 'time': '00:00:05,000 --> 00:00:06,000'},
            {'text': '四', 'line': 4, 'time': '00:00:07,000 --> 00:00:08,000'},
        ],
    )

    assert [item['text'] for item in result] == ['One', 'Two', 'Three', 'Four']
    assert len(calls) == 2
    assert [call[:2] for call in calls] == [(1, 2), (1, 2)]
