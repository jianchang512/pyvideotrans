from types import SimpleNamespace

import pytest

from videotrans import translator
from videotrans.configure import config
from videotrans.configure.config import app_cfg
from videotrans.configure.excepts import StopTask
from videotrans.translator import _base, _llama
from videotrans.translator._llama import LLAMATrans


def _llama_channel(monkeypatch, tmp_path, content):
    calls = 0
    response = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))]
    )

    class FakeCompletions:
        def create(self, **kwargs):
            nonlocal calls
            calls += 1
            return response

    class FakeOpenAI:
        def __init__(self, **kwargs):
            self.chat = SimpleNamespace(completions=FakeCompletions())

    monkeypatch.setattr(_llama, "activate_llama_server", lambda: None)
    monkeypatch.setattr(_llama, "OpenAI", FakeOpenAI)
    monkeypatch.setattr(app_cfg, "exec_mode", "cli")
    monkeypatch.setattr(_base, "TEMP_ROOT", tmp_path.as_posix())
    monkeypatch.setattr(
        config,
        "LLAMA_SERVER_CFG",
        SimpleNamespace(api_endpoint="http://127.0.0.1:8080"),
    )

    channel = LLAMATrans(
        text_list=[],
        translate_type=translator.LLAMA_CPP_INDEX,
        source_code="English",
        target_code="French",
        is_test=True,
    )
    return channel, lambda: calls


@pytest.mark.parametrize(
    "content",
    [None, "", "  "],
    ids=["null", "empty-string", "whitespace-only"],
)
def test_empty_llama_completion_stops(monkeypatch, tmp_path, content):
    channel, call_count = _llama_channel(monkeypatch, tmp_path, content)

    with pytest.raises(StopTask):
        channel._item_task("hello")

    assert call_count() == 1


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        ("<think>x</think><TRANSLATED_TEXT>bonjour</TRANSLATED_TEXT>", "bonjour"),
        ("bonjour", "bonjour"),
    ],
    ids=["tagged-with-think", "plain"],
)
def test_llama_completion_returns_translation(
    monkeypatch, tmp_path, content, expected
):
    channel, call_count = _llama_channel(monkeypatch, tmp_path, content)

    assert channel._item_task("hello") == expected
    assert call_count() == 1
