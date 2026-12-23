from unittest.mock import MagicMock

import pytest

from videotrans.configure.constants import MINIMAX_MODELS
from videotrans.translator import _minimaxi, _openaicompat


def test_m4_is_optional_in_translation_catalog():
    models = MINIMAX_MODELS.split(',')
    assert models[0] == 'MiniMax-M3.1-Flash'
    assert 'MiniMax-M4' in models


@pytest.mark.parametrize('model,effort,expected_effort,temperature', [
    ('MiniMax-M4', 'none', 'low', 1.0),
    ('MiniMax-M4', 'high', 'high', 1.0),
    ('MiniMax-M4', 'default', None, 1.0),
    ('MiniMax-M2.7', 'none', 'none', 0.1),
])
def test_translation_request(monkeypatch, model, effort, expected_effort, temperature):
    monkeypatch.setattr(_minimaxi, 'params', {
        'minimaxi_text_model': model, 'minimaxi_reasoning_effort': effort,
        'minimaxi_api': 'https://test.invalid/v1', 'minimaxi_max_token': 2048,
    })
    monkeypatch.setattr(_openaicompat.settings, 'aitrans_temperature', 0.1)
    monkeypatch.setattr(_minimaxi.MiniMax, '_set_proxy', lambda *a, **kw: None)
    client = MagicMock()
    monkeypatch.setattr(_openaicompat, 'OpenAI', client)
    create = client.return_value.chat.completions.create
    create.return_value.choices[0].message.content = '<TRANSLATED_TEXT>Hello</TRANSLATED_TEXT>'
    translator = _minimaxi.MiniMax()
    monkeypatch.setattr(translator, '_get_prompt', lambda data, *_: data)

    assert translator._item_task('你好') == 'Hello'
    assert client.call_args.kwargs['base_url'] == 'https://test.invalid/v1'
    request = create.call_args.kwargs
    assert request['model'] == model
    assert request['temperature'] == temperature
    assert request['max_tokens'] == 2048
    assert request.get('reasoning_effort') == expected_effort
    if expected_effort is None:
        assert not request['extra_body']
    else:
        mode = 'disabled' if expected_effort == 'none' else 'adaptive'
        assert request['extra_body'] == {'thinking': {'type': mode}}
