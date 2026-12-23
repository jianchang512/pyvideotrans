from types import SimpleNamespace

import pytest
from tenacity import stop_after_attempt, wait_none

from videotrans import translator
from videotrans.configure.config import app_cfg, settings
from videotrans.configure.excepts import TranslateSrtError
from videotrans.translator import _base, _gemini

FIRST = '1\n00:00:01,000 --> 00:00:02,000\nAt the station.'
SECOND = '2\n00:00:03,000 --> 00:00:04,000\nThe train is here.'
SRT = f'{FIRST}\n\n{SECOND}'


def _translate(monkeypatch, tmp_path, output, *, send_srt=True):
    response = SimpleNamespace(output_text=output, status='completed')
    fake = SimpleNamespace(
        interactions=SimpleNamespace(create=lambda **_: response), close=lambda: None,
    )
    monkeypatch.setattr(_gemini.genai, 'Client', lambda **_: fake)
    monkeypatch.setattr(_gemini.Gemini, '_set_proxy', lambda *a, **k: None)
    monkeypatch.setattr(_gemini.Gemini, 'signal', lambda *a, **k: None)
    monkeypatch.setattr(_gemini.Gemini._item_task.retry, 'wait', wait_none())
    monkeypatch.setattr(_gemini.Gemini._item_task.retry, 'stop', stop_after_attempt(1))
    monkeypatch.setattr(_base, 'TEMP_ROOT', tmp_path.as_posix())
    monkeypatch.setattr(app_cfg, 'exit_soft', False)
    monkeypatch.setattr(settings, 'aisendsrt', send_srt)
    monkeypatch.setattr(settings, 'aitrans_thread', 5)
    monkeypatch.setattr(settings, 'trans_thread', 5)
    return translator.run(
        translate_type=translator.GEMINI_INDEX,
        source_code='fr', target_code='en', is_test=True,
        text_list=[
            {'text': 'A la gare.', 'line': 1, 'time': '00:00:01,000 --> 00:00:02,000'},
            {'text': 'Le train est la.', 'line': 2, 'time': '00:00:03,000 --> 00:00:04,000'},
        ],
    )


@pytest.mark.parametrize('output', [
    f'<TRANSLATED_TEXT>\n{SRT}\n</TRANSLATED_TEXT>',
    SRT,
    '<think>I should use <TRANSLATED_TEXT> tags.</think>\r\n' + SRT.replace('\n', '\r\n'),
], ids=['tagged', 'bare', 'bare-after-reasoning-crlf'])
def test_gemini_reads_complete_srt(monkeypatch, tmp_path, output):
    got = _translate(monkeypatch, tmp_path, output)
    assert [(item['time'], item['text']) for item in got] == [
        ('00:00:01,000 --> 00:00:02,000', 'At the station.'),
        ('00:00:03,000 --> 00:00:04,000', 'The train is here.'),
    ]


@pytest.mark.parametrize('output', [
    None, '', '<TRANSLATED_TEXT> </TRANSLATED_TEXT>', 'Here is your translation.',
    FIRST, f'{SECOND}\n\n{FIRST}', SRT.replace('00:00:04', '00:00:05'),
], ids=['missing', 'empty', 'empty-tag', 'prose', 'partial', 'out-of-order', 'changed-time'])
def test_gemini_rejects_incomplete_or_invalid_srt(monkeypatch, tmp_path, output):
    with pytest.raises(TranslateSrtError, match='empty or invalid'):
        _translate(monkeypatch, tmp_path, output)
    assert not list((tmp_path / 'translate_cache').iterdir())


def test_gemini_preserves_tagged_line_mode(monkeypatch, tmp_path):
    output = '<TRANSLATED_TEXT>\n[0] At the station.\n[1] The train is here.\n</TRANSLATED_TEXT>'
    got = _translate(monkeypatch, tmp_path, output, send_srt=False)
    assert [item['text'] for item in got] == ['At the station.', 'The train is here.']
