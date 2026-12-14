from types import SimpleNamespace

import pytest

from videotrans import translator
from videotrans.configure.config import app_cfg, params
from videotrans.configure.excepts import StopTask
from videotrans.translator import _base
from videotrans.translator._chatgpt import ChatGPT


def _chatgpt(monkeypatch, tmp_path, content):
    calls = 0
    response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content=content),
                finish_reason="content_filter" if content is None else "stop",
            )
        ]
    )

    def complete(self, kwargs):
        nonlocal calls
        calls += 1
        return response

    monkeypatch.setattr(ChatGPT, "_create_completion", complete)
    monkeypatch.setattr(app_cfg, "exec_mode", "cli")
    monkeypatch.setattr(_base, "TEMP_ROOT", tmp_path.as_posix())
    for key, value in {
        "chatgpt_key": "test-key",
        "chatgpt_api": "https://api.openai.com/v1",
        "chatgpt_model": "gpt-4.1",
        "chatgpt_max_token": "8192",
        "chatgpt_reasoning_effort": "default",
    }.items():
        monkeypatch.setitem(params, key, value)

    channel = ChatGPT(
        text_list=[],
        translate_type=translator.CHATGPT_INDEX,
        source_code="English",
        target_code="French",
        is_test=True,
    )
    return channel, lambda: calls


@pytest.mark.parametrize("content", [None, ""], ids=["null", "empty-string"])
def test_empty_chat_completion_stops_without_retry(monkeypatch, tmp_path, content):
    channel, call_count = _chatgpt(monkeypatch, tmp_path, content)

    with pytest.raises(StopTask):
        channel._item_task("hello")

    assert call_count() == 1


def test_tagged_chat_completion_returns_translation(monkeypatch, tmp_path):
    channel, call_count = _chatgpt(
        monkeypatch,
        tmp_path,
        "<TRANSLATED_TEXT>bonjour</TRANSLATED_TEXT>",
    )

    assert channel._item_task("hello") == "bonjour"
    assert call_count() == 1
