"""Offline subtitle translation via the shared OpenAI client."""
import json
import traceback

import pytest

pytest.importorskip('openai._client')
pytest.importorskip('httpx._transports.mock')

import httpx
from openai import OpenAI

from videotrans import get_class, translator
from videotrans.configure._default_params import channel_default_params
from videotrans.configure._redact import redact
from videotrans.configure.config import params, settings
from videotrans.configure.excepts import StopTask, TranslateSrtError
from videotrans.translator import BF16_INDEX, _base, _constants, _openaicompat
from videotrans.translator._bf16 import BF16
from videotrans.ui.menu_list import MENU_CFG_AGG
from videotrans.util import help_misc


KEY = 'fictional-bf16-key'
CUES = [
    {'line': 7, 'time': '00:00:01,080 --> 00:00:02,310', 'text': 'When Nori'},
    {'line': 8, 'time': '00:00:02,320 --> 00:00:03,800', 'text': 'arrives…'},
    {'line': 9, 'time': '00:00:04,000 --> 00:00:04,800', 'text': '出発！'},
]
FIRST = '7\n00:00:01,080 --> 00:00:02,310\n等诺里…\n\n8\n00:00:02,320 --> 00:00:03,800\n…到了，'
LAST = '9\n00:00:04,000 --> 00:00:04,800\n就出发！'


@pytest.fixture
def api(monkeypatch, tmp_path):
    monkeypatch.delenv('OPENAI_CUSTOM_HEADERS', raising=False)
    monkeypatch.setenv('OPENAI_API_KEY', 'unrelated-test-key')
    monkeypatch.setattr(params, 'bf16_key', KEY)
    monkeypatch.setattr(params, 'bf16_model', 'bf16/auto')
    monkeypatch.setattr(settings, 'aisendsrt', True)
    monkeypatch.setattr(settings, 'aitrans_thread', 2)
    monkeypatch.setattr(settings, 'trans_thread', 2)
    monkeypatch.setattr(_base, 'TEMP_ROOT', str(tmp_path))
    monkeypatch.setattr(BF16, 'signal', lambda *args, **kwargs: None)
    monkeypatch.setattr(BF16, '_set_proxy', lambda *args, **kwargs: None)
    requests, replies = [], []

    def respond(request):
        requests.append(request)
        reply = replies.pop(0)
        if isinstance(reply, int):
            return httpx.Response(reply, json={'error': {'message': 'Invalid key: ' + KEY}})
        reason = 'stop'
        if isinstance(reply, tuple):
            reply, reason = reply
        return httpx.Response(200, json={'choices': [
            {'index': 0, 'finish_reason': reason, 'message': {'role': 'assistant', 'content': reply}}
        ]})

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        monkeypatch.setattr(_openaicompat, 'OpenAI', lambda **kw: OpenAI(http_client=client, max_retries=0, **kw))
        yield requests, replies


def run(model=None, is_test=True):
    return translator.run(translate_type=BF16_INDEX, is_test=is_test, model_name=model,
                          text_list=[item.copy() for item in CUES], source_code='en', target_code='zh-cn')


def test_registration():
    registry = translator.ID_NAME_DICT
    indices = [v for k, v in vars(_constants).items() if k.endswith('_INDEX')]
    assert sorted(indices) == list(registry) == list(range(len(registry)))
    assert BF16_INDEX == 48
    assert translator.AI_TRANS_CHANNELS.count(BF16_INDEX) == 1
    assert translator.TRANSLASTE_NAME_LIST[BF16_INDEX] == 'bf16.ai'
    assert registry[BF16_INDEX].key_name == 'bf16_key'
    assert registry[BF16_INDEX].win == 'bf16'
    assert get_class(BF16_INDEX, 'translator', registry) is BF16
    assert ('bf16', 'bf16.ai', None) in MENU_CFG_AGG
    assert channel_default_params('bf16') == {'bf16_key': '', 'bf16_model': 'bf16/auto'}


def test_srt_context_glossary_and_task_model(api, tmp_path, monkeypatch):
    requests, replies = api
    # Point only the glossary lookup at the fixture. Keep the real prompt files.
    prompt = help_misc.get_prompt_file('bf16', True)
    monkeypatch.setattr(help_misc, 'get_prompt_file', lambda **kw: prompt)
    monkeypatch.setattr(help_misc, 'ROOT_DIR', str(tmp_path))
    (tmp_path / 'videotrans').mkdir()
    (tmp_path / 'videotrans/glossary.txt').write_text('Nori=诺里', encoding='utf-8')
    replies.extend([f'<think>…</think><TRANSLATED_TEXT>{FIRST}</TRANSLATED_TEXT>', LAST])
    result = run('bf16/auto:fast')
    assert [(c['line'], c['time']) for c in result] == [(c['line'], c['time']) for c in CUES]
    assert [c['text'] for c in result] == ['等诺里…', '…到了，', '就出发！']
    prompts = []
    for request in requests:
        assert str(request.url) == 'https://api.bf16.ai/v1/chat/completions'
        assert request.headers['authorization'] == 'Bearer ' + KEY
        assert KEY.encode() not in request.content
        body = json.loads(request.content)
        assert body['model'] == 'bf16/auto:fast'
        assert body['max_tokens'] == 16384
        prompts.append(body['messages'][-1]['content'])
    assert 'NEXT: \n9\n' in prompts[0] and '出発！' in prompts[0]
    assert 'PREV: \n7\n' in prompts[1] and 'When Nori' in prompts[1]
    assert all('|Nori|诺里|' in p and '{lang}' not in p for p in prompts)
    assert params.bf16_model == 'bf16/auto'


@pytest.mark.parametrize('reply', [
    FIRST.split('\n\n')[0], FIRST.replace('\n8\n', '\n7\n'), FIRST.replace('02,320', '02,321'),
    FIRST.replace('…到了，', ''), 'plain text',
])
def test_invalid_srt_is_not_cached(api, reply, tmp_path):
    api[1].append(reply)
    with pytest.raises(TranslateSrtError):
        run()
    assert not list((tmp_path / 'translate_cache').iterdir())


def test_short_text_batch_keeps_next_batch_aligned(api, monkeypatch):
    monkeypatch.setattr(settings, 'aisendsrt', False)
    monkeypatch.setattr(params, 'bf16_model', '')
    api[1].extend(['[0] 等诺里…', '[0] 就出发！'])
    result = run()
    assert [c['text'] for c in result] == ['等诺里…', '', '就出发！']
    assert json.loads(api[0][0].content)['model'] == 'bf16/auto'


@pytest.mark.parametrize('key', [None, '', '   '])
def test_no_environment_key_fallback(api, monkeypatch, key):
    monkeypatch.setattr(params, 'bf16_key', key)
    with pytest.raises(StopTask):
        run()
    assert not api[0]


def test_key_not_in_debug_output_or_error(api):
    assert KEY not in repr(BF16())
    assert KEY not in redact('bf16_key=' + KEY)
    api[1].append(401)
    with pytest.raises(StopTask) as error:
        run()
    assert KEY not in ''.join(traceback.format_exception(error.value))
    assert len(api[0]) == 1


def test_numbered_text_with_missing_middle_line(api, monkeypatch):
    monkeypatch.setattr(settings, 'aisendsrt', False)
    monkeypatch.setattr(settings, 'trans_thread', 3)
    api[1].append('[0] 等诺里…\n[2] 就出发！')
    assert [c['text'] for c in run()] == ['等诺里…', '', '就出发！']


def test_no_unrelated_custom_headers(api, monkeypatch):
    monkeypatch.setenv('OPENAI_CUSTOM_HEADERS', 'X-Other: unrelated-test-value')
    with pytest.raises(StopTask):
        run()
    assert not api[0]


def test_truncated_reply_stops_before_caching(api, tmp_path):
    api[1].append((FIRST, 'length'))
    with pytest.raises(StopTask):
        run()
    assert not list((tmp_path / 'translate_cache').iterdir())


def test_cache_respects_glossary_changes(api, monkeypatch):
    monkeypatch.setattr(_base, 'get_prompt', lambda **kw: 'Nori=诺里 {batch_input}')
    api[1].extend([FIRST, LAST])
    assert run(is_test=False) == run(is_test=False)
    assert len(api[0]) == 2
    monkeypatch.setattr(_base, 'get_prompt', lambda **kw: 'Nori=诺莉 {batch_input}')
    api[1].extend([FIRST.replace('诺里', '诺莉'), LAST])
    assert run(is_test=False)[0]['text'] == '等诺莉…'
    assert len(api[0]) == 4
